import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from faster_whisper import WhisperModel

BASE_DIR = Path(__file__).parent
REC_DIR = BASE_DIR / "recordings"
DB_FILE = BASE_DIR / "memos.json"

REC_DIR.mkdir(parents=True, exist_ok=True)
if not DB_FILE.exists():
    DB_FILE.write_text("[]", encoding="utf-8")

app = FastAPI()
app.mount("/recordings", StaticFiles(directory=str(REC_DIR)), name="recordings")

# Choose "base", "small", or "medium" depending on speed vs. accuracy on your Mac
MODEL_SIZE = "base"
model = WhisperModel(MODEL_SIZE, device="cpu", compute_type="int8")


def load_memos() -> List[Dict[str, Any]]:
    try:
        return json.loads(DB_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_memos(memos: List[Dict[str, Any]]) -> None:
    DB_FILE.write_text(json.dumps(memos, indent=2, ensure_ascii=False), encoding="utf-8")


class RenamePayload(BaseModel):
    title: str


@app.get("/api/memos")
def list_memos():
    memos = load_memos()
    # Return newest first
    return sorted(memos, key=lambda m: m.get("created_at", ""), reverse=True)


@app.post("/api/transcribe")
async def transcribe_audio(audio: UploadFile = File(...)):
    file_id = str(uuid.uuid4())
    filename = f"{file_id}.webm"
    filepath = REC_DIR / filename

    content = await audio.read()
    with open(filepath, "wb") as f:
        f.write(content)

    segments, _ = model.transcribe(
        str(filepath),
        word_timestamps=True,
        vad_filter=True,
    )

    words = []
    full_text_parts = []
    for seg in segments:
        if seg.text:
            full_text_parts.append(seg.text.strip())
        if seg.words:
            for w in seg.words:
                words.append({
                    "word": w.word.strip(),
                    "start": round(w.start, 2),
                    "end": round(w.end, 2),
                })

    now = datetime.now()
    memo = {
        "id": file_id,
        "title": now.strftime("Recording %b %d, %I:%M %p"),
        "created_at": now.isoformat(),
        "display_date": now.strftime("%b %d, %Y · %I:%M %p"),
        "filename": filename,
        "audio_url": f"/recordings/{filename}",
        "text": " ".join(full_text_parts),
        "words": words,
    }

    memos = load_memos()
    memos.append(memo)
    save_memos(memos)

    return memo


@app.patch("/api/memos/{memo_id}")
def rename_memo(memo_id: str, payload: RenamePayload):
    memos = load_memos()
    for memo in memos:
        if memo["id"] == memo_id:
            clean_title = payload.title.strip()
            if not clean_title:
                raise HTTPException(status_code=400, detail="Title cannot be empty")
            memo["title"] = clean_title
            save_memos(memos)
            return memo
    raise HTTPException(status_code=404, detail="Memo not found")


@app.delete("/api/memos/{memo_id}")
def delete_memo(memo_id: str):
    memos = load_memos()
    target = next((m for m in memos if m["id"] == memo_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Memo not found")

    audio_path = REC_DIR / target.get("filename", "")
    if audio_path.exists():
        audio_path.unlink()

    memos = [m for m in memos if m["id"] != memo_id]
    save_memos(memos)
    return {"deleted": memo_id}


@app.get("/", response_class=HTMLResponse)
def index():
    return """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Local Voice Memos</title>
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif;
      margin: 0;
      display: flex;
      height: 100vh;
      color: #1d1d1f;
      background: #ffffff;
    }
    /* Sidebar */
    #sidebar {
      width: 300px;
      border-right: 1px solid #e5e5ea;
      background: #f5f5f7;
      display: flex;
      flex-direction: column;
      padding: 16px;
    }
    #sidebar h2 {
      font-size: 18px;
      margin: 0 0 12px;
    }
    #memoFilter {
      width: 100%;
      padding: 8px 10px;
      border-radius: 8px;
      border: 1px solid #d2d2d7;
      font-size: 13px;
      margin-bottom: 12px;
      background: #fff;
    }
    #memoList {
      flex: 1;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .memo-item {
      padding: 10px 12px;
      border-radius: 8px;
      cursor: pointer;
      background: transparent;
      border: 1px solid transparent;
    }
    .memo-item:hover { background: #e8e8ed; }
    .memo-item.selected {
      background: #0071e3;
      color: #ffffff;
    }
    .memo-item-title {
      font-weight: 600;
      font-size: 14px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .memo-item-date {
      font-size: 11px;
      opacity: 0.75;
      margin-top: 3px;
    }
    /* Main Workspace */
    #main {
      flex: 1;
      display: flex;
      flex-direction: column;
      padding: 28px 36px;
      overflow-y: auto;
      max-width: 900px;
    }
    .top-bar {
      display: flex;
      gap: 10px;
      align-items: center;
      margin-bottom: 14px;
    }
    button {
      padding: 9px 14px;
      font-size: 13px;
      font-weight: 500;
      border-radius: 8px;
      border: 1px solid #d2d2d7;
      cursor: pointer;
      background: #f5f5f7;
      color: #1d1d1f;
    }
    button.record { background: #ff3b30; color: white; border-color: #ff3b30; }
    button.danger { color: #ff3b30; }
    button:disabled { opacity: 0.45; cursor: not-allowed; }
    .status { font-size: 13px; color: #6e6e73; margin-bottom: 18px; }
    .memo-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 8px;
    }
    #memoTitleInput {
      font-size: 22px;
      font-weight: 700;
      border: 1px solid transparent;
      border-radius: 6px;
      padding: 4px 6px;
      width: 100%;
      color: #1d1d1f;
    }
    #memoTitleInput:hover, #memoTitleInput:focus {
      border-color: #d2d2d7;
      outline: none;
      background: #fafafa;
    }
    audio { width: 100%; margin: 10px 0 20px; }
    .search-row { display: flex; gap: 8px; margin-bottom: 14px; }
    #searchInput {
      flex: 1;
      padding: 8px 12px;
      font-size: 14px;
      border-radius: 8px;
      border: 1px solid #d2d2d7;
    }
    #transcript {
      line-height: 1.85;
      padding: 18px;
      border: 1px solid #e5e5ea;
      border-radius: 10px;
      background: #fafafa;
      min-height: 220px;
      user-select: text;
      font-size: 15px;
    }
    .word { cursor: pointer; padding: 1px 2px; border-radius: 4px; }
    .word:hover { background: #e3f2fd; }
    .match { background: #fff176; font-weight: 600; }
    .active { background: #bbdefb; }

    @keyframes pulse {
        0%, 100% { opacity: 1; transform: scale(1); }
        50% { opacity: 0.35; transform: scale(0.85); }
    }
  </style>
</head>
<body>
  <div id="sidebar">
    <h2>All Recordings</h2>
    <input type="text" id="memoFilter" placeholder="Filter saved memos..." />
    <div id="memoList"></div>
  </div>

  <div id="main">
    <div class="top-bar">
      <button id="recordBtn" class="record">● Record New Memo</button>
      <button id="stopBtn" disabled>■ Stop & Transcribe</button>
      <button id="copyBtn">Copy Transcript</button>
      <button id="deleteBtn" class="danger" disabled>Delete</button>
      <button id="downloadBtn" disabled>Download Audio</button>
    </div>
    <div id="meterWrap" style="display: none; align-items: center; gap: 12px; padding: 10px 14px; border: 1px solid #ffd6d4; background: #fff5f5; border-radius: 10px; margin-bottom: 14px;">
        <span id="recDot" style="width: 10px; height: 10px; border-radius: 50%; background: #ff3b30; display: inline-block; animation: pulse 1s infinite;"></span>
         <span style="font-size: 13px; font-weight: 600; color: #c41e16;">Recording</span>
        <span id="recTimer" style="font-size: 13px; font-weight: 600; font-variant-numeric: tabular-nums; color: #1d1d1f;">00:00</span>
         <canvas id="waveCanvas" width="320" height="36" style="flex: 1; height: 36px; border-radius: 6px;"></canvas>
    </div>

    <div class="status" id="status">100% local on this laptop. Select a memo or record a new one.</div>

    <div class="memo-header">
      <input type="text" id="memoTitleInput" value="No Memo Selected" disabled />
    </div>

    <audio id="player" controls></audio>

    <div class="search-row">
      <input type="text" id="searchInput" placeholder="Find words in current transcript..." />
      <button id="clearSearchBtn">Clear</button>
    </div>

    <div id="transcript">Select a saved recording on the left or click Record New Memo.</div>
  </div>

  <script>
    let mediaRecorder;
    let chunks = [];
    let allMemos = [];
    let activeMemo = null;

    let audioCtx = null;
    let analyser = null;
    let meterAnimId = null;
    let isRecording = false;

    let timerInterval = null;
    let recStartTime = null;

    const memoListEl = document.getElementById("memoList");
    const memoFilterEl = document.getElementById("memoFilter");
    const recordBtn = document.getElementById("recordBtn");
    const stopBtn = document.getElementById("stopBtn");
    const copyBtn = document.getElementById("copyBtn");
    const deleteBtn = document.getElementById("deleteBtn");
    const statusEl = document.getElementById("status");
    const memoTitleInput = document.getElementById("memoTitleInput");
    const player = document.getElementById("player");
    const transcriptEl = document.getElementById("transcript");
    const searchInput = document.getElementById("searchInput");
    const clearSearchBtn = document.getElementById("clearSearchBtn");

    const downloadBtn = document.getElementById("downloadBtn");
    const meterWrap = document.getElementById("meterWrap");
    const waveCanvas = document.getElementById("waveCanvas");
    const waveCtx = waveCanvas.getContext("2d");
    const recDot = document.getElementById("recDot");
    const recTimerEl = document.getElementById("recTimer");


    async function fetchMemos(selectId = null) {
      const res = await fetch("/api/memos");
      allMemos = await res.json();
      renderSidebar();
      if (selectId) {
        const found = allMemos.find(m => m.id === selectId);
        if (found) selectMemo(found);
      } else if (!activeMemo && allMemos.length > 0) {
        selectMemo(allMemos[0]);
      }
    }

    function renderSidebar() {
      const q = memoFilterEl.value.trim().toLowerCase();
      memoListEl.innerHTML = "";
      const filtered = allMemos.filter(m =>
        !q ||
        m.title.toLowerCase().includes(q) ||
        (m.text && m.text.toLowerCase().includes(q))
      );

      filtered.forEach(memo => {
        const div = document.createElement("div");
        div.className = "memo-item" + (activeMemo && activeMemo.id === memo.id ? " selected" : "");
        div.innerHTML = `
          <div class="memo-item-title">${escapeHtml(memo.title)}</div>
          <div class="memo-item-date">${escapeHtml(memo.display_date || "")}</div>
        `;
        div.onclick = () => selectMemo(memo);
        memoListEl.appendChild(div);
      });
    }

    function selectMemo(memo) {
      activeMemo = memo;
      memoTitleInput.disabled = false;
      memoTitleInput.value = memo.title;
      deleteBtn.disabled = false;
      player.src = memo.audio_url;
      renderSidebar();
      renderTranscript(searchInput.value.trim().toLowerCase());
      statusEl.textContent = "Loaded locally. Click any word to jump to that point in the audio.";
    }

    function renderTranscript(query = "") {
      const words = (activeMemo && activeMemo.words) || [];
      if (!words.length) {
        transcriptEl.textContent = activeMemo ? "No speech detected in this recording." : "Select a saved recording on the left or click Record New Memo.";
        return;
      }
      transcriptEl.innerHTML = "";
      words.forEach((w, idx) => {
        const span = document.createElement("span");
        span.className = "word";
        span.textContent = w.word + " ";
        span.dataset.start = w.start;
        span.dataset.idx = idx;

        if (query && w.word.toLowerCase().includes(query)) {
          span.classList.add("match");
        }

        span.onclick = () => {
          player.currentTime = w.start;
          player.play();
        };

        transcriptEl.appendChild(span);
      });
    }

    recordBtn.onclick = async () => {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      chunks = [];
      mediaRecorder = new MediaRecorder(stream);
      mediaRecorder.ondataavailable = e => { if (e.data.size > 0) chunks.push(e.data); };
      mediaRecorder.onstop = async () => {
        stopTimer();
        stopWaveform();
        stream.getTracks().forEach(t => t.stop());
        const blob = new Blob(chunks, { type: "audio/webm" });
        const formData = new FormData();
        formData.append("audio", blob, "memo.webm");

        statusEl.textContent = "Saving & transcribing locally...";
        const res = await fetch("/api/transcribe", { method: "POST", body: formData });
        const savedMemo = await res.json();
        await fetchMemos(savedMemo.id);
      };
      mediaRecorder.start();
      startWaveform(stream);
      startTimer();
      recordBtn.disabled = true;
      stopBtn.disabled = false;
      statusEl.textContent = "Recording...";
    };

    stopBtn.onclick = () => {
      mediaRecorder.stop();
       stopTimer();
       stopWaveform();
      recordBtn.disabled = false;
      stopBtn.disabled = true;
    };

    memoTitleInput.onchange = async () => {
      if (!activeMemo) return;
      const newTitle = memoTitleInput.value.trim();
      if (!newTitle) return;
      const res = await fetch(`/api/memos/${activeMemo.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: newTitle })
      });
      if (res.ok) {
        activeMemo.title = newTitle;
        renderSidebar();
        statusEl.textContent = "Title updated.";
      }
    };

    deleteBtn.onclick = async () => {
      if (!activeMemo) return;
      if (!confirm(`Delete "${activeMemo.title}" permanently from disk?`)) return;
      const res = await fetch(`/api/memos/${activeMemo.id}`, { method: "DELETE" });
      if (res.ok) {
        activeMemo = null;
        memoTitleInput.value = "No Memo Selected";
        memoTitleInput.disabled = true;
        deleteBtn.disabled = true;
        player.removeAttribute("src");
        player.load();
        transcriptEl.textContent = "Memo deleted.";
        statusEl.textContent = "Deleted from disk.";
        await fetchMemos();
      }
    };

    player.ontimeupdate = () => {
      if (!activeMemo || !activeMemo.words) return;
      const t = player.currentTime;
      const spans = transcriptEl.querySelectorAll(".word");
      spans.forEach(s => s.classList.remove("active"));
      for (let i = 0; i < activeMemo.words.length; i++) {
        const w = activeMemo.words[i];
        if (t >= w.start && t <= w.end + 0.15) {
          if (spans[i]) spans[i].classList.add("active");
          break;
        }
      }
    };

    memoFilterEl.oninput = renderSidebar;
    searchInput.oninput = () => renderTranscript(searchInput.value.trim().toLowerCase());
    clearSearchBtn.onclick = () => {
      searchInput.value = "";
      renderTranscript("");
    };

    copyBtn.onclick = async () => {
      if (!activeMemo || !activeMemo.words) return;
      const text = activeMemo.words.map(w => w.word).join(" ");
      await navigator.clipboard.writeText(text);
      statusEl.textContent = "Transcript copied to clipboard.";
    };

    function escapeHtml(str) {
      return str.replace(/[&<>"']/g, m => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
      }[m]));
    }

    // Inside selectMemo(memo):
    downloadBtn.disabled = false;

    // Inside deleteBtn.onclick (after deleting):
    downloadBtn.disabled = true;

    downloadBtn.onclick = () => {
    if (!activeMemo) return;
    const link = document.createElement("a");
    link.href = activeMemo.audio_url;
    link.download = `${activeMemo.title.replace(/[^a-z0-9]/gi, "_")}.webm`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    };

    function startWaveform(stream) {
  audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  const source = audioCtx.createMediaStreamSource(stream);
  analyser = audioCtx.createAnalyser();
  analyser.fftSize = 128;
  source.connect(analyser);

  const bufferLength = analyser.frequencyBinCount;
  const dataArray = new Uint8Array(bufferLength);
  meterWrap.style.display = "flex";

  function draw() {
    meterAnimId = requestAnimationFrame(draw);
    analyser.getByteFrequencyData(dataArray);

    const w = waveCanvas.width;
    const h = waveCanvas.height;
    waveCtx.clearRect(0, 0, w, h);

    const barCount = 36;
    const step = Math.max(1, Math.floor(bufferLength / barCount));
    const barWidth = Math.max(3, Math.floor((w - barCount * 3) / barCount));

    for (let i = 0; i < barCount; i++) {
      const val = dataArray[i * step] / 255;
      const barHeight = Math.max(4, val * (h - 6));
      const x = i * (barWidth + 3);
      const y = (h - barHeight) / 2;

      waveCtx.fillStyle = val > 0.05 ? "#ff3b30" : "#e5b5b2";
      waveCtx.beginPath();
      waveCtx.roundRect(x, y, barWidth, barHeight, 2);
      waveCtx.fill();
    }
  }

  draw();
}

function stopWaveform() {
  if (meterAnimId) {
    cancelAnimationFrame(meterAnimId);
    meterAnimId = null;
  }
  if (audioCtx) {
    audioCtx.close().catch(() => {});
    audioCtx = null;
  }
  analyser = null;
  meterWrap.style.display = "none";
  waveCtx.clearRect(0, 0, waveCanvas.width, waveCanvas.height);
}

function formatElapsed(totalSeconds) {
  const mins = Math.floor(totalSeconds / 60);
  const secs = totalSeconds % 60;
  return String(mins).padStart(2, "0") + ":" + String(secs).padStart(2, "0");
}

function startTimer() {
  recStartTime = Date.now();
  recTimerEl.textContent = "00:00";
  clearInterval(timerInterval);
  timerInterval = setInterval(() => {
    const elapsed = Math.floor((Date.now() - recStartTime) / 1000);
    recTimerEl.textContent = formatElapsed(elapsed);
  }, 250);
}

function stopTimer() {
  if (timerInterval) {
    clearInterval(timerInterval);
    timerInterval = null;
  }
  recTimerEl.textContent = "00:00";
}

    fetchMemos();
  </script>
</body>
</html>
"""