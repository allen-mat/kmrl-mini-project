"""Measure classifier accuracy on the frozen test set.

This is the project's central measurement: run it BEFORE the fine-tune
(prompt-only baseline, the "before" number) and AFTER (adapter loaded, the
"after" number). Same script, same test set, apples-to-apples.

Reports overall accuracy, per-class accuracy, and a confusion matrix for
departments — so we can see WHICH departments get mistaken for which.

Usage (Ollama running; data/dataset/test.jsonl exists):
    python scripts/evaluate_classifier.py
    python scripts/evaluate_classifier.py --label results/after_finetune
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.pipeline.classify import classify  # noqa: E402

DATASET = Path(settings.samples_dir).parent / "dataset" / "test.jsonl"
RESULTS_DIR = Path(settings.samples_dir).parent / "results"


def evaluate(records: list[dict]) -> dict:
    dept_correct = type_correct = both_correct = 0
    per_class: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # dept -> [ok, n]
    confusion: Counter = Counter()  # (true_dept, predicted_dept)
    failures = []

    for i, rec in enumerate(records):
        true_d, true_t = rec["department"], rec["doc_type"]
        try:
            pred = classify(rec["text"])
        except Exception as e:
            failures.append({"index": i, "error": str(e)})
            confusion[(true_d, "ERROR")] += 1
            per_class[true_d][1] += 1
            continue

        pd, pt = pred.get("department"), pred.get("doc_type")
        dept_ok, type_ok = pd == true_d, pt == true_t
        dept_correct += dept_ok
        type_correct += type_ok
        both_correct += dept_ok and type_ok
        per_class[true_d][0] += dept_ok
        per_class[true_d][1] += 1
        confusion[(true_d, pd or "None")] += 1
        print(f"  [{i + 1}/{len(records)}] true={true_d}/{true_t} "
              f"pred={pd}/{pt} {'OK' if dept_ok and type_ok else 'X'}")

    n = len(records)
    return {
        "n": n,
        "department_accuracy": round(dept_correct / n, 4) if n else 0,
        "doc_type_accuracy": round(type_correct / n, 4) if n else 0,
        "joint_accuracy": round(both_correct / n, 4) if n else 0,
        "per_department": {
            d: {"accuracy": round(ok / total, 4) if total else 0, "n": total}
            for d, (ok, total) in sorted(per_class.items())
        },
        "confusion": {f"{t} -> {p}": c
                      for (t, p), c in confusion.most_common() if t != p},
        "llm_failures": failures,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test-file", default=str(DATASET))
    ap.add_argument("--label", default="baseline",
                    help="name for this run (e.g. baseline, after_finetune)")
    ap.add_argument("--limit", type=int, default=0,
                    help="evaluate only the first N records (0 = all)")
    args = ap.parse_args()

    test_path = Path(args.test_file)
    if not test_path.exists():
        sys.exit(f"No test set at {test_path} — run generate_dataset.py first.")

    records = [json.loads(line) for line in test_path.open()]
    if args.limit:
        records = records[: args.limit]
    print(f"Evaluating {len(records)} held-out records "
          f"(model: {settings.llm_model}, run: {args.label})\n")

    report = evaluate(records)
    report["label"] = args.label
    report["backend"] = settings.llm_backend
    if settings.llm_backend == "mlx":
        report["model"] = settings.mlx_model
        report["adapter"] = settings.mlx_adapter_path or None
    else:
        report["model"] = settings.llm_model
    report["timestamp"] = datetime.now(timezone.utc).isoformat()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out = RESULTS_DIR / f"{args.label}.json"
    out.write_text(json.dumps(report, indent=2))

    print(f"\n=== {args.label} ===")
    print(f"  department accuracy : {report['department_accuracy']:.1%}")
    print(f"  doc_type accuracy   : {report['doc_type_accuracy']:.1%}")
    print(f"  joint accuracy      : {report['joint_accuracy']:.1%}")
    if report["confusion"]:
        print("  top confusions:")
        for pair, c in list(report["confusion"].items())[:8]:
            print(f"    {pair}: {c}")
    print(f"\nSaved full report to {out}")


if __name__ == "__main__":
    main()
