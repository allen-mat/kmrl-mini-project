"""Generate a SYNTHETIC labeled dataset for classifier fine-tuning.

Hard rule #2: fine-tuning uses synthetic data only — this script asks the
LOCAL model to write plausible KMRL-style documents (fake reports, circulars,
invoices...) for each (department, doc_type) pair, labels them by
construction, and writes JSONL splits ready for training/evaluation.

Output (under data/dataset/):
    train.jsonl   — {"text": ..., "department": ..., "doc_type": ...}
    test.jsonl    — same shape, held out, stratified per class
    Every record is synthetic; nothing here derives from a real document.

Usage (Ollama must be running):
    python scripts/generate_dataset.py --per-class 8 --test-frac 0.2
"""
import argparse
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
    args = ap.parse_args()

    random.seed(args.seed)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    train_f = (OUT_DIR / "train.jsonl").open("w")
    test_f = (OUT_DIR / "test.jsonl").open("w")

    total = len(PAIRS) * args.per_class
    done = 0
    for dept, dtype in PAIRS:
        records = []
        for i in range(args.per_class):
            try:
                rec = generate_one(dept, dtype, seed=i, hard=args.hard)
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
        for rec in records[:n_test]:
            test_f.write(json.dumps(rec) + "\n")
        for rec in records[n_test:]:
            train_f.write(json.dumps(rec) + "\n")

    train_f.close()
    test_f.close()
    print(f"\nWrote {OUT_DIR}/train.jsonl and test.jsonl "
          f"({len(PAIRS)} classes, {args.per_class}/class, "
          f"{args.test_frac:.0%} held out per class).")
    print("The test set is FROZEN: never train on it, never tune against it.")


if __name__ == "__main__":
    main()
