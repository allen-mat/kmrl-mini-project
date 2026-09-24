"""Generate a SYNTHETIC labeled dataset for classifier fine-tuning.

Hard rule #2: fine-tuning uses synthetic data only — this script asks the
LOCAL model to write plausible KMRL-style documents (fake reports, circulars,
invoices...) for each (department, doc_type) pair, labels them by
construction, and writes JSONL splits ready for training/evaluation.

Output (under data/dataset/):
    train.jsonl   — {"text": ..., "department": ..., "doc_type": ...}
    test.jsonl    — same shape, held out, stratified per class
    Every record is synthetic; nothing here derives from a real document.

THE TEST SET IS FROZEN. Every stored result in data/results/ is only
comparable because the test set has not changed, so this script refuses to
overwrite existing splits without --force. To make the evaluation stronger,
GROW it with --append rather than regenerating it: at 21 documents a single
document is worth 4.8 accuracy points, which is why neighbouring models in
scripts/compare_models.py come out statistically indistinguishable. Appending
keeps every historical number comparable while shrinking the error bars.

Usage (Ollama must be running):
    python scripts/generate_dataset.py --per-class 8 --test-frac 0.2
    python scripts/generate_dataset.py --append --per-class 8 --hard
"""
import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.pipeline.llm import chat  # noqa: E402

OUT_DIR = Path(settings.samples_dir).parent / "dataset"

# (department, doc_type) pairs that plausibly co-occur at KMRL. Keeping the
# grid realistic (no Finance/Drawing) makes the classifier's task honest.
PAIRS: list[tuple[str, str]] = [
    ("Engineering", "Report"), ("Engineering", "Drawing"),
    ("Engineering", "Manual"),
    ("Operations", "Report"), ("Operations", "Circular"),
    ("Operations", "MinutesOfMeeting"),
    ("Maintenance", "Report"), ("Maintenance", "Manual"),
    ("Safety", "Circular"), ("Safety", "Report"), ("Safety", "Policy"),
    ("Finance", "Invoice"), ("Finance", "Report"),
    ("HR", "Policy"), ("HR", "Circular"),
    ("Procurement", "Tender"), ("Procurement", "Invoice"),
    ("Legal", "Correspondence"), ("Legal", "Policy"),
    ("Administration", "Circular"), ("Administration", "MinutesOfMeeting"),
]

_GEN_SYSTEM = (
    "You write realistic INTERNAL documents for Kochi Metro Rail Limited "
    "(KMRL), an Indian metro operator. The documents are entirely fictional: "
    "invent names, dates, section numbers, asset ids and amounts. Never state "
    "that the document is fictional. Write plain text/markdown, 150-350 words."
)

_STYLE_HINTS = [
    "formal tone, numbered sections",
    "brief memo style",
    "includes a small table",
    "includes a reference number and distribution list",
    "written as a follow-up to an earlier document",
]

# Hard-mode constraints: these are what make the dataset worth fine-tuning
# on. A 100% prompt-only baseline means the docs telegraph their labels; the
# fixes below remove the giveaways real archives don't have either.
_HARD_HINTS = [
    "NEVER name the issuing department anywhere in the text",
    "the topic should plausibly overlap with the {other} department, but the "
    "issuing department is still {dept} — make it subtly clear from context "
    "(kind of approval sought, register used, who signs)",
    "only a 60-120 word fragment, as if the middle pages of a longer "
    "document were extracted",
    "simulate a poor OCR scan: occasional misspelled words, broken line "
    "breaks, a garbled character or two — still mostly readable",
    "bury the operative content under routine boilerplate paragraphs",
]


def generate_one(department: str, doc_type: str, seed: int,
                 hard: bool = False) -> dict:
    hint = _STYLE_HINTS[seed % len(_STYLE_HINTS)]
    extra = ""
    if hard:
        other = [d for d in settings.departments if d != department]
        hard_hint = _HARD_HINTS[seed % len(_HARD_HINTS)].format(
            other=other[seed % len(other)], dept=department)
        extra = f"\nHard constraint: {hard_hint}."
    prompt = (
        f"Write a fictional KMRL internal document.\n"
        f"Department: {department}\nDocument type: {doc_type}\n"
        f"Style: {hint}. Variation seed: {seed}.{extra}\n"
        "Output only the document text."
    )
    text = chat(prompt, system=_GEN_SYSTEM, temperature=0.9)
    return {"text": text, "department": department, "doc_type": doc_type}


def _digest(path: Path) -> str:
    return (hashlib.md5(path.read_bytes()).hexdigest()[:8]
            if path.exists() else "-")


def _existing(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()
            if line.strip()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=8,
                    help="documents to generate per (dept, type) pair")
    ap.add_argument("--test-frac", type=float, default=0.2,
                    help="held-out fraction per class (frozen test set)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--hard", action="store_true",
                    help="hard mode: no dept giveaways, cross-dept overlap, "
                         "fragments, OCR noise (use once baseline is >90%%)")
    ap.add_argument("--append", action="store_true",
                    help="ADD to the existing splits instead of replacing "
                         "them — the safe way to grow the test set without "
                         "invalidating stored results")
    ap.add_argument("--force", action="store_true",
                    help="permit overwriting existing splits (destroys "
                         "comparability with every result in data/results/)")
    args = ap.parse_args()

    random.seed(args.seed)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    train_path, test_path = OUT_DIR / "train.jsonl", OUT_DIR / "test.jsonl"

    train_before, test_before = _existing(train_path), _existing(test_path)
    if (train_before or test_before) and not (args.append or args.force):
        sys.exit(
            f"Refusing to overwrite an existing dataset "
            f"(train={len(train_before)}, test={len(test_before)}, "
            f"test md5={_digest(test_path)}).\n"
            "  --append  add new documents, keep the existing ones "
            "(what you almost always want)\n"
            "  --force   replace them, invalidating every stored result")

    # Continue the seed sequence past what already exists, so appended
    # documents are new variations rather than regenerations of the same ones.
    seed_offset = 0
    if args.append:
        per_pair = (len(train_before) + len(test_before)) // max(len(PAIRS), 1)
        seed_offset = per_pair
        print(f"Appending to {len(train_before)} train / {len(test_before)} "
              f"test documents (seeds from {seed_offset}).")

    new_train: list[dict] = []
    new_test: list[dict] = []
    total = len(PAIRS) * args.per_class
    done = 0
    for dept, dtype in PAIRS:
        records = []
        for i in range(args.per_class):
            try:
                rec = generate_one(dept, dtype, seed=seed_offset + i,
                                   hard=args.hard)
            except Exception as e:
                print(f"  ! generation failed ({dept}/{dtype} #{i}): {e}")
                continue
            records.append(rec)
            done += 1
            print(f"  [{done}/{total}] {dept}/{dtype} "
                  f"({len(rec['text'])} chars)")

        # stratified split: hold out test_frac of THIS class
        random.shuffle(records)
        n_test = max(1, int(len(records) * args.test_frac)) if records else 0
        new_test.extend(records[:n_test])
        new_train.extend(records[n_test:])

    mode = "a" if args.append else "w"
    with train_path.open(mode) as f:
        for rec in new_train:
            f.write(json.dumps(rec) + "\n")
    with test_path.open(mode) as f:
        for rec in new_test:
            f.write(json.dumps(rec) + "\n")

    n_test_total = len(test_before) * bool(args.append) + len(new_test)
    print(f"\nTrain: {len(train_before) * bool(args.append) + len(new_train)} "
          f"documents (+{len(new_train)})")
    print(f"Test:  {n_test_total} documents (+{len(new_test)})  "
          f"md5={_digest(test_path)}")
    if n_test_total < 100:
        pt = 100 / n_test_total
        print(f"\nAt {n_test_total} test documents one document is "
              f"{pt:.1f} accuracy points. Differences smaller than that "
              "are noise;\nkeep appending until the error bars are narrow "
              "enough to justify a model choice.")
    print("\nRe-run every stored evaluation after changing the test set — "
          "old results\nin data/results/ were measured against the previous "
          "one and are no longer comparable.")


if __name__ == "__main__":
    main()
