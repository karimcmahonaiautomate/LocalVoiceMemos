#!/bin/bash
APP_DIR="$HOME/Documents/AI/voice-memos-local"
LOG_FILE="/tmp/voice-memos.log"
cd "$APP_DIR" || exit 1
nohup "$APP_DIR/.venv/bin/uvicorn" app:app --host 127.0.0.1 --port 8000 </dev/null >"$LOG_FILE" 2>&1 &
for _ in $(seq 1 30); do
if curl -sf http://127.0.0.1:8000/api/memos >/dev/null 2>&1; then
break
fi
sleep 0.5
done
open "http://127.0.0.1:8000"
