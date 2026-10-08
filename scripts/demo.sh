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
API_BASE=${KMRL_API_BASE:-http://127.0.0.1:8000}
BACKEND_PATTERN='uvicorn .*app.main:app.*--port 8000'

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

echo "== Memory preflight =="
"$PY" backend/scripts/preflight.py --model "qwen2.5:7b-instruct" --port 8000 || true

echo "== 2/4 Backend (port 8000, inbox watcher on) =="
pkill -f "$BACKEND_PATTERN" 2>/dev/null || true
for i in $(seq 1 20); do
  if ! pgrep -f "$BACKEND_PATTERN" >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done
if pgrep -f "$BACKEND_PATTERN" >/dev/null 2>&1; then
  echo "   previous backend process is still shutting down"
  exit 1
fi
nohup backend/.venv/bin/uvicorn --app-dir backend app.main:app --port 8000 --timeout-graceful-shutdown 3 \
    > data/backend.log 2>&1 &
BACKEND_PID=$!
backend_ready=0
for i in $(seq 1 20); do
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "   backend process exited before becoming ready"
    echo "   tail of data/backend.log:"
    tail -n 40 data/backend.log 2>/dev/null || true
    exit 1
  fi
  if curl -fsS --max-time 1 "$API_BASE/health" >/dev/null 2>&1; then
    backend_ready=1
    break
  fi
  sleep 0.5
done
if [ "$backend_ready" -ne 1 ]; then
  echo "   backend did not become ready on $API_BASE"
  echo "   tail of data/backend.log:"
  tail -n 40 data/backend.log 2>/dev/null || true
  exit 1
fi
echo "   ok: $API_BASE (docs at /docs)"

echo "== 3/4 Seed sample documents =="
if ! LOGIN_JSON=$(curl -fsS -X POST "$API_BASE/auth/login" \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin@2026"}'); then
  echo "   login request failed against $API_BASE"
  exit 1
fi
TOKEN=$("$PY" -c \
  "import json,sys; print(json.loads(sys.argv[1])['token'])" \
  "$LOGIN_JSON") || {
    echo "   login response was not valid JSON:"
    printf '%s\n' "$LOGIN_JSON"
    exit 1
  }
if ! STATS_JSON=$(curl -fsS -H "Authorization: Bearer $TOKEN" \
  "$API_BASE/documents/stats"); then
  echo "   stats request failed against $API_BASE"
  exit 1
fi
COUNT=$("$PY" -c \
  "import json,sys; print(json.loads(sys.argv[1]).get('total', 0))" \
  "$STATS_JSON") || {
    echo "   stats response was not valid JSON:"
    printf '%s\n' "$STATS_JSON"
    exit 1
  }
sample_files=()
if [ -d data/samples ]; then
  for path in data/samples/*; do
    [ -f "$path" ] || continue
    [ "$(basename "$path")" = ".gitkeep" ] && continue
    sample_files+=("$path")
  done
fi
if [ "$COUNT" -eq 0 ] && [ "${#sample_files[@]}" -gt 0 ]; then
  mkdir -p data/inbox
  cp "${sample_files[@]}" data/inbox/
  echo "   copied ${#sample_files[@]} sample document(s) into data/inbox"
elif [ "$COUNT" -eq 0 ]; then
  echo "   no sample documents found in data/samples, skipping seed"
else
  echo "   archive already has $COUNT documents, skipping seed"
fi

echo "== 4/4 Frontend (port 4173) =="
pkill -f "vite preview" 2>/dev/null || true
(cd frontend && npm run build --silent >/dev/null && \
    nohup npm run preview >/dev/null 2>&1 &)
# the build runs in the background; say "ok" only once the UI answers
ui_ready=0
for i in $(seq 1 90); do
  if curl -fsS --max-time 1 "http://localhost:4173/" >/dev/null 2>&1; then
    ui_ready=1; break
  fi
  sleep 1
done
if [ "$ui_ready" -eq 1 ]; then
  echo "   ok: http://localhost:4173"
else
  echo "   frontend not answering on :4173 yet — check: (cd frontend && npm run build)"
fi

open http://localhost:4173 2>/dev/null || true
echo
echo "Demo up. Sign in: admin/admin@2026 · officer/officer@2026 · viewer/viewer@2026"
echo "Drop any PDF/DOCX/TXT into data/inbox/ and watch it appear in Documents."
