# Local Voice Memos

A privacy-first, on-device voice memo and transcription app built with FastAPI, `faster-whisper`, and a local browser UI. All audio recordings, transcripts, and speech recognition run locally on your machine with no external API calls.

## Features

- **Local Audio Recording:** Record voice memos directly from your microphone with a live waveform meter and elapsed timer.
- **On-Device Transcription:** Transcribes recordings locally using `faster-whisper` with word-level timestamps.
- **Click-to-Seek Playback:** Click any word in the transcript to jump straight to that point in the audio, with live word highlighting during playback.
- **Search & Copy:** Filter words in the active transcript or copy the full transcript to your clipboard.
- **Saved Memo History:** Sidebar list of recordings stored locally (`memos.json` and `recordings/`), with title editing, memo filtering, audio downloads, and deletion.

## Project Structure

```text
voice-memos-local/
├── app.py           # FastAPI backend, Whisper transcription, and web UI
├── memos.json       # Local metadata and transcripts (gitignored)
├── recordings/      # Saved audio files (gitignored)
└── README.md

## Setup 

Create and activate a virtual environment:

cd ~/voice-memos-local
python3 -m venv .venv
source .venv/bin/activate

Install dependencies:

pip install fastapi uvicorn faster-whisper python-multipart

## Run

Start local server: uvicorn app:app --host 127.0.0.1 --port 8000

Open http://127.0.0.1:8000 in your browser and grant microphone access when prompted.

## Privacy

The server binds to 127.0.0.1 (localhost) and transcribes audio locally via faster-whisper
```