"""Export the synthetic dataset into MLX-LM fine-tuning format.

Takes data/dataset/train.jsonl (from generate_dataset.py) and writes the
chat-format JSONL that `mlx_lm.lora` expects, phrasing each example exactly
like classify.py phrases inference — train/inference symmetry is what makes
the adapter transfer.

Output (under data/finetune/):
    train.jsonl, valid.jsonl   — {"messages": [system, user, assistant]}

Then (Week 6, on the M4):
    mlx_lm.lora --model mlx-community/Qwen2.5-7B-Instruct-4bit \
        --train --data data/finetune --iters 600 --batch-size 1 \
        --grad-checkpoint

Usage:
    python scripts/export_finetune_data.py --valid-frac 0.1
"""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.pipeline.classify import _SYSTEM  # noqa: E402  (same system prompt!)

DATASET_DIR = Path(settings.samples_dir).parent / "dataset"
OUT_DIR = Path(settings.samples_dir).parent / "finetune"


def to_example(rec: dict) -> dict:
    """Mirror classify.classify()'s prompt shape exactly."""
    excerpt = rec["text"][:4000]
    user = (
        f"Allowed departments: {settings.departments}\n"
        f"Allowed doc_types: {settings.doc_types}\n\n"
        f"Document text:\n'''\n{excerpt}\n'''\n\n"
        "Return only the JSON object."
    )
    assistant = json.dumps({
        "department": rec["department"],
        "doc_type": rec["doc_type"],
        "date": rec.get("date"),
        "subject": rec.get("subject", "untitled"),
        "confidence": 1.0,
    })
    return {"messages": [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": user},
        {"role": "assistant", "content": assistant},
    ]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--valid-frac", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    src = DATASET_DIR / "train.jsonl"
    if not src.exists():
        sys.exit(f"No dataset at {src} — run generate_dataset.py first.")

    records = [json.loads(line) for line in src.open()]
    random.seed(args.seed)
    random.shuffle(records)
    n_valid = max(1, int(len(records) * args.valid_frac))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with (OUT_DIR / "valid.jsonl").open("w") as f:
        for rec in records[:n_valid]:
            f.write(json.dumps(to_example(rec)) + "\n")
    with (OUT_DIR / "train.jsonl").open("w") as f:
        for rec in records[n_valid:]:
            f.write(json.dumps(to_example(rec)) + "\n")

    print(f"Wrote {len(records) - n_valid} train / {n_valid} valid examples "
          f"to {OUT_DIR}/")
    print("NOTE: test.jsonl is NOT exported — the frozen test set is only "
          "ever used by evaluate_classifier.py.")


if __name__ == "__main__":
    main()
