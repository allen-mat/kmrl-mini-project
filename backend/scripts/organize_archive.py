"""Batch-organize an existing messy folder of documents.

For every file in the input folder it: converts → classifies → summarizes →
indexes, then proposes a consistent name + destination folder. By default it
runs in DRY-RUN mode and only prints the plan — nothing is moved or renamed
until you pass --apply. Originals are COPIED (never deleted) into data/organized.

Usage:
    python scripts/organize_archive.py data/samples            # dry run
    python scripts/organize_archive.py data/samples --apply    # actually copy
"""
import argparse
import shutil
import sys
from pathlib import Path

# Make `app` importable when run as a script from backend/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.pipeline import convert, organize  # noqa: E402
from app.pipeline.process import process_file  # noqa: E402

SKIP = {".ds_store"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="folder of files to organize")
    ap.add_argument("--apply", action="store_true",
                    help="actually copy files (default: dry run)")
    args = ap.parse_args()

    folder = Path(args.folder)
    files = [p for p in folder.rglob("*")
             if p.is_file() and p.name.lower() not in SKIP
             and not p.name.startswith(".")]
    if not files:
        print(f"No files found in {folder}")
        return

    print(f"Found {len(files)} files. Mode: "
          f"{'APPLY (copying)' if args.apply else 'DRY RUN'}\n")

    for path in files:
        try:
            record = process_file(path)
        except Exception as e:
            print(f"  ! {path.name}: FAILED ({e})")
            continue

        if record["kind"] == "cad":
            print(f"  [CAD]  {path.name}  -> catalogued (not converted)")
            continue

        cls = record["classification"]
        dest = organize.plan_destination(cls, path)
        print(f"  [DOC]  {path.name}")
        print(f"         {cls['department']}/{cls['doc_type']} "
              f"(conf {cls['confidence']})")
        print(f"         -> {dest.relative_to(Path.cwd()) if dest.is_relative_to(Path.cwd()) else dest}")

        if args.apply:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)  # copy, never move/delete the original

    print("\nDone." + ("" if args.apply else "  (dry run — re-run with --apply)"))


if __name__ == "__main__":
    main()
