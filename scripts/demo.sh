#!/bin/bash
# One-command demo: checks the local LLM, seeds sample documents, starts the
# backend (with the inbox watcher) and the frontend, and opens the browser.
#
#   scripts/demo.sh            # normal demo
#   scripts/demo.sh --reset    # wipe processed data first (fresh archive)
#
# Sign in as admin/admin@2026, officer/officer@2026, or viewer/viewer@2026.
set -euo pipefail
cd "$(dirname "$0")/.."       # project root

PY=backend/.venv/bin/python

if [ "${1:-}" = "--reset" ]; then
  echo "== Resetting archive (chroma index + document store) =="
  rm -rf data/chroma_db data/documents.db data/inbox
fi

echo "== 1/4 Local LLM =="
if ! curl -s --max-time 2 http://localhost:11434/api/tags >/dev/null; then
  echo "   starting ollama serve..."
  nohup ollama serve >/dev/null 2>&1 &
  sleep 3
fi
ollama list | grep -q qwen2.5:7b-instruct || {
  echo "   model missing — run: ollama pull qwen2.5:7b-instruct"; exit 1; }
echo "   ok: qwen2.5:7b-instruct via Ollama"

echo "== 2/4 Backend (port 8000, inbox watcher on) =="
pkill -f "uvicorn app.main:app" 2>/dev/null || true
(cd backend && nohup .venv/bin/uvicorn app.main:app --port 8000 \
    > ../data/backend.log 2>&1 &)
for i in $(seq 1 20); do
  curl -s --max-time 1 http://localhost:8000/health >/dev/null && break
  sleep 0.5
done
echo "   ok: http://localhost:8000 (docs at /docs)"

echo "== 3/4 Seed sample documents =="
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin@2026"}' | $PY -c \
  "import json,sys; print(json.load(sys.stdin)['token'])")
COUNT=$(curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/documents/stats | $PY -c \
  "import json,sys; print(json.load(sys.stdin).get('total', 0))")
if [ "$COUNT" -eq 0 ] && [ -d data/samples ]; then
  mkdir -p data/inbox
  cp data/samples/* data/inbox/ 2>/dev/null || true
  echo "   samples dropped into data/inbox — the watcher will ingest them"
else
  echo "   archive already has $COUNT documents, skipping seed"
fi

echo "== 4/4 Frontend (port 4173) =="
pkill -f "vite preview" 2>/dev/null || true
(cd frontend && npm run build --silent >/dev/null && \
    nohup npm run preview >/dev/null 2>&1 &)
sleep 2
echo "   ok: http://localhost:4173"

open http://localhost:4173 2>/dev/null || true
echo
echo "Demo up. Sign in: admin/admin@2026 · officer/officer@2026 · viewer/viewer@2026"
echo "Drop any PDF/DOCX/TXT into data/inbox/ and watch it appear in Documents."
