set -e
cd "$HOME/Documents/AI/voice-memos-local"
source .venv/bin/activate
(sleep 2 && open "http://127.0.0.1:8000") &
exec uvicorn app:app --host 127.0.0.1 --port 8000
