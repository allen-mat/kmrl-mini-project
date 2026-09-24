"""Bake off several models on the frozen classification test set.

`evaluate_classifier.py` answers "how good is the model we ship". This answers
the question that comes before it: "which model should we ship at all". It
runs the same frozen test set through N models back-to-back and reports
accuracy AND latency side by side, because model choice is a two-axis
decision and the project had no way to see both axes at once.

Two things it reports that the single-model eval does not:

1. **Confidence intervals.** On a 21-document test set one document is 4.8
   points. 90.5% and 100% are three documents apart and their intervals
   overlap almost completely — treating that gap as a real improvement is the
   easiest mistake to make here. The Wilson interval is printed next to every
   score so a difference that the test set cannot support is visible as such.
2. **Median per-document latency**, measured on the same documents. A model
   that is two points worse and three times faster is often the right call for
   a batch archive job; you cannot make that trade without both numbers.

Usage:
    python scripts/compare_models.py                      # default candidates
    python scripts/compare_models.py --models qwen2.5:7b-instruct granite4.2:3b
    python scripts/compare_models.py --limit 5            # quick smoke run
"""
import argparse
import json
import math
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.pipeline import classify as classify_mod  # noqa: E402

DATASET = Path(settings.samples_dir).parent / "dataset" / "test.jsonl"
RESULTS_DIR = Path(settings.samples_dir).parent / "results"

# Candidates worth the disk on a 16 GB machine. Small-and-recent beats
# large-and-old often enough that it has to be measured, not assumed.
DEFAULT_MODELS = ["qwen2.5:7b-instruct", "granite4.2:3b", "qwen3:4b",
                  "qwen3:8b"]


def wilson(correct: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval — honest small-sample error bars.

    The naive interval collapses to zero width at 100% accuracy, which is
    exactly where this test set most needs error bars.
    """
    if n == 0:
        return (0.0, 0.0)
    p = correct / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def run_model(model: str, records: list[dict]) -> dict:
    """Evaluate one model over the test set, timing every document."""
    previous = settings.llm_model
    settings.llm_model = model
    dept_ok = type_ok = both_ok = 0
    latencies: list[float] = []
    failures: list[dict] = []
    confusion: dict[str, int] = {}

    try:
        for i, rec in enumerate(records):
            started = time.perf_counter()
            try:
                pred = classify_mod.classify(rec["text"])
            except Exception as e:
                failures.append({"index": i, "error": str(e)})
                continue
            finally:
                latencies.append(time.perf_counter() - started)

            d_ok = pred.get("department") == rec["department"]
            t_ok = pred.get("doc_type") == rec["doc_type"]
            dept_ok += d_ok
            type_ok += t_ok
            both_ok += d_ok and t_ok
            if not d_ok:
                key = f"{rec['department']} -> {pred.get('department')}"
                confusion[key] = confusion.get(key, 0) + 1
            print(f"    [{i + 1}/{len(records)}] {latencies[-1]:5.2f}s "
                  f"{'OK' if d_ok and t_ok else 'X '} "
                  f"true={rec['department']}/{rec['doc_type']} "
                  f"pred={pred.get('department')}/{pred.get('doc_type')}")
    finally:
        settings.llm_model = previous

    n = len(records)
    lo, hi = wilson(both_ok, n)
    return {
        "model": model,
        "n": n,
        "department_accuracy": round(dept_ok / n, 4) if n else 0,
        "doc_type_accuracy": round(type_ok / n, 4) if n else 0,
        "joint_accuracy": round(both_ok / n, 4) if n else 0,
        "joint_ci95": [round(lo, 4), round(hi, 4)],
        "median_latency_s": round(statistics.median(latencies), 2)
        if latencies else None,
        "total_latency_s": round(sum(latencies), 1),
        "confusion": confusion,
        "failures": failures,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    ap.add_argument("--limit", type=int, default=0,
                    help="evaluate only the first N documents (smoke run)")
    ap.add_argument("--label", default="model_comparison")
    args = ap.parse_args()

    if not DATASET.exists():
        sys.exit(f"No test set at {DATASET} — run generate_dataset.py first.")

    records = [json.loads(line) for line in DATASET.read_text().splitlines()
               if line.strip()]
    if args.limit:
        records = records[: args.limit]

    results = []
    for model in args.models:
        print(f"\n=== {model} ===")
        results.append(run_model(model, records))

    # Rank by joint accuracy, then by speed — the tie-break that matters when
    # the accuracy difference is inside the confidence interval anyway.
    results.sort(key=lambda r: (-r["joint_accuracy"],
                                r["median_latency_s"] or 1e9))

    print(f"\n{'model':<24} {'dept':>7} {'type':>7} {'joint':>7} "
          f"{'95% CI':>15} {'med s':>7}")
    print("-" * 72)
    for r in results:
        lo, hi = r["joint_ci95"]
        print(f"{r['model']:<24} {r['department_accuracy']:>7.1%} "
              f"{r['doc_type_accuracy']:>7.1%} {r['joint_accuracy']:>7.1%} "
              f"{f'[{lo:.0%}-{hi:.0%}]':>15} {r['median_latency_s'] or 0:>7.2f}")

    if len(records) < 100:
        print(f"\nNOTE: {len(records)} test documents. The 95% intervals above "
              "are wide enough\nthat neighbouring models are statistically "
              "indistinguishable — treat this as\na shortlist, not a ranking, "
              "until the test set is larger.")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out = RESULTS_DIR / f"{args.label}.json"
    out.write_text(json.dumps({
        "label": args.label,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "n_documents": len(records),
        "results": results,
    }, indent=2))
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
