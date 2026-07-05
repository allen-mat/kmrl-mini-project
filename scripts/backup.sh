#!/bin/bash
# Backup / restore the whole archive state: SQLite store (documents, users,
# conversations, audit) + Chroma vector index. Originals under data/archive
# and data/organized are plain files — copy those separately if desired.
#
#   scripts/backup.sh                     # -> data/backups/kmrl-YYYYmmdd-HHMM.tar.gz
#   scripts/backup.sh restore <file.tar.gz>
set -euo pipefail
cd "$(dirname "$0")/.."

if [ "${1:-}" = "restore" ]; then
  [ -f "${2:-}" ] || { echo "usage: scripts/backup.sh restore <file.tar.gz>"; exit 1; }
  echo "Stopping backend (if running)…"
  pkill -f "uvicorn app.main:app" 2>/dev/null || true
  tar -xzf "$2" -C data
  echo "Restored $(basename "$2"). Start the backend again (scripts/demo.sh)."
  exit 0
fi

mkdir -p data/backups
OUT="data/backups/kmrl-$(date +%Y%m%d-%H%M).tar.gz"
tar -czf "$OUT" -C data documents.db chroma_db
echo "Backed up store + vector index -> $OUT ($(du -h "$OUT" | cut -f1))"
