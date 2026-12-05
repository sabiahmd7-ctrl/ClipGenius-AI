import os, uuid, json, shutil, subprocess, threading, re
from pathlib import Path
from typing import Dict, Any
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).parent
UPLOADS = BASE / "uploads"
OUTPUTS = BASE / "outputs"
UPLOADS.mkdir(exist_ok=True)
OUTPUTS.mkdir(exist_ok=True)

app = FastAPI(title="ClipGenius AI")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
JOBS: Dict[str, Dict[str, Any]] = {}
CLIPS: Dict[str, list] = {}
MODEL = None
MODEL_LOCK = threading.Lock()

def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout or "Command failed")[-1800:])
    return p.stdout

def get_model():
    global MODEL
    with MODEL_LOCK:
        if MODEL is None:
            from faster_whisper import WhisperModel
            # CPU mode is compatible with ordinary servers; set WHISPER_DEVICE=cuda if configured.
            MODEL = WhisperModel(os.getenv("WHISPER_MODEL", "tiny"),
                                 device=os.getenv("WHISPER_DEVICE", "cpu"),
                                 compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"))
    return MODEL

def duration_of(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=noprint_wrappers=1:nokey=1", str(path)])
    return float(out.strip())

def transcribe(path):
    model = get_model()
    segments, info = model.transcribe(
    str(path),
    vad_filter=True,
    word_timestamps=True,
    beam_size=1,
    condition_on_previous_text=False
    )
    rows = []
    for s in segments:
        words = []
        if s.words:
            for w in s.words:
                words.append({"word": w.word, "start": round(w.start, 2), "end": round(w.end, 2)})
        rows.append({"start": float(s.start), "end": float(s.end),
                     "text": s.text.strip(), "words": words})
    return rows, getattr(info, "language", "unknown")

def make_funny_commentary(transcript):
    import random

    jokes = [
        "Bro really thought that was going to work. 💀",
        "The confidence is there. The skills are still loading.",
        "Nah, someone explain what just happened. 😂",
        "This is not going according to the plan.",
        "Bro just unlocked a brand new level of chaos.",
        "I was not ready for that plot twist.",
        "Somebody give this moment an award.",
        "The legendary fail has entered the chat."
    ]

    if not transcript.strip():
        return "No speech detected. The mystery continues. 💀"

    return random.choice(jokes)
def generate_commentary_voice(text, output_path):
    import asyncio
    import edge_tts

    async def create_voice():
        voice = edge_tts.Communicate(
            text,
            voice="en-US-GuyNeural"
        )
        await voice.save(str(output_path))

    asyncio.run(create_voice())
def make_candidates(segments, total):
    # Rank transcript windows using speech density and attention-word signals.
    # This is a practical baseline, not a claim of human-level viral prediction.
    tokens = ("wow", "wait", "why", "how", "secret", "best", "worst", "never",
              "impossible", "amazing", "crazy", "funny", "love", "hate", "actually",
              "finally", "mistake", "truth", "surprise", "important")
    windows = []
    start = 0.0
    while start < total:
        end = min(start + 42, total)
        text = " ".join(s["text"] for s in segments if s["end"] > start and s["start"] < end)
        if text.strip():
            words = re.findall(r"\w+", text.lower())
            hits = sum(1 for w in words if w in tokens)
            density = len(words) / max(1, end-start)
            # Prefer clips with enough speech, a manageable length and attention words.
            score = min(55, density * 12) + min(35, hits * 7) + (10 if 12 <= end-start <= 38 else 0)
            windows.append((score, start, end, text))
        start += 25
    windows.sort(reverse=True, key=lambda x: x[0])
    chosen = []
    for item in windows:
        _, a, b, _ = item
        if all(b <= x[1] or a >= x[2] for x in chosen):
            chosen.append(item)
        if len(chosen) >= 6:
            break
    if not chosen and total > 0:
        chosen = [(1, 0, min(total, 35), "")]
    chosen.sort(key=lambda x: x[1])
    return chosen

def escape_ass(s):
    return s.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}").replace("\n", " ")


def ass_time(seconds):
    cs = max(0, int(seconds * 100))
    h = cs // 360000
    m = (cs // 6000) % 60
    s = (cs // 100) % 60
    c = cs % 100
    return f"{h}:{m:02}:{s:02}.{c:02}"


def build_ass(segments, start, end, path):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,58,&H0000FFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,1,4,2,5,30,30,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]

    for seg in segments:
        words = [
            w for w in seg.get("words", [])
            if w["end"] > start and w["start"] < end
        ]

        for i in range(0, len(words), 5):
            group = words[i:i + 5]
            if not group:
                continue

            first = max(start, group[0]["start"]) - start
            last = min(end, group[-1]["end"]) - start

            if last <= first:
                continue

            caption = []
            for w in group:
                duration = max(1, int((w["end"] - w["start"]) * 100))
                word = w["word"].replace("{", "").replace("}", "")
                caption.append(f"{{\\kf{duration}}}{word}")

            animation = (
                r"{\an5\pos(360,1030)\fscx80\fscy80"
                r"\t(0,100,\fscx112\fscy112)"
                r"\t(100,180,\fscx100\fscy100)}"
            )

            text = animation + " ".join(caption)

            lines.append(
                f"Dialogue: 0,{ass_time(first)},{ass_time(last)},"
                f"Default,,0,0,0,,{text}\n"
            )

    path.write_text("".join(lines), encoding="utf-8")

def process_job(job_id, source):
    job = JOBS[job_id]
    try:
        job.update(status="processing", progress=5, stage="Checking video")
        total = duration_of(source)
        if total < 5:
            raise ValueError("Video is too short. Upload a video at least 5 seconds long.")
        job.update(progress=12, stage="Transcribing speech with Whisper AI")
        segments, language = transcribe(source)
        job.update(progress=48, stage="Finding promising moments")
        candidates = make_candidates(segments, total)
        results = []
        for i, (score, start, end, transcript) in enumerate(candidates, 1):
            job.update(progress=50 + int(45*i/max(1,len(candidates))),
                       stage=f"Rendering clip {i} of {len(candidates)}")
            clip_id = f"{job_id}_{i}"
            out = OUTPUTS / f"{clip_id}.mp4"
            ass = OUTPUTS / f"{clip_id}.ass"
            build_ass(segments, start, end, ass)
            # Center crop to a 9:16 portrait frame. Face tracking can be added as a separate vision service.
            ass_path = str(ass).replace("\\", "/").replace(":", "\\:")
            vf = (
                  "scale=720:1280:force_original_aspect_ratio=increase,"
                   f"crop=720:1280,ass='{ass_path}'"
            )
            cmd = ["ffmpeg", "-y", "-ss", str(start), "-i", str(source), "-t", str(end-start),
                   "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "21",
                   "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)]
            run(cmd)
                        # Generate and add funny voice commentary
            voice_path = OUTPUTS / f"{clip_id}_commentary.mp3"
            mixed_path = OUTPUTS / f"{clip_id}_mixed.mp4"

            try:
                commentary_text = make_funny_commentary(transcript)
                generate_commentary_voice(commentary_text, voice_path)

                mix_cmd = [
                    "ffmpeg", "-y",
                    "-i", str(out),
                    "-i", str(voice_path),
                    "-filter_complex",
                    "[0:a]volume=0.35[a0];"
                    "[1:a]volume=1.3[a1];"
                    "[a0][a1]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                    "-map", "0:v:0",
                    "-map", "[aout]",
                    "-c:v", "copy",
                    "-c:a", "aac",
                    "-b:a", "160k",
                    "-movflags", "+faststart",
                    str(mixed_path)
                ]

                run(mix_cmd)
                mixed_path.replace(out)

            except Exception as commentary_error:
                print(f"Commentary skipped: {commentary_error}")

            finally:
                voice_path.unlink(missing_ok=True)
                mixed_path.unlink(missing_ok=True)
            results.append({"id": clip_id, "title": f"Clip {i}", "start": round(start,1),
                            "end": round(end,1), "score": round(score,1),
                            "transcript": transcript[:420], "url": f"/clips/{clip_id}/video"})
        CLIPS[job_id] = results
        job.update(status="completed", progress=100, stage="Ready",
                   language=language, clips=results)
    except Exception as e:
        job.update(status="failed", stage="Processing failed", error=str(e))
    finally:
        try: source.unlink(missing_ok=True)
        except Exception: pass

@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE / "static" / "index.html").read_text(encoding="utf-8")

@app.post("/api/upload")
async def upload_video(background_tasks: BackgroundTasks, video: UploadFile = File(...)):
    allowed = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
    suffix = Path(video.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(400, "Unsupported file type. Use MP4, MOV, MKV, WEBM or M4V.")
    job_id = uuid.uuid4().hex[:12]
    source = UPLOADS / f"{job_id}{suffix}"
    size = 0
    try:
        with source.open("wb") as f:
            while chunk := await video.read(1024 * 1024):
                size += len(chunk)
                if size > 2 * 1024 * 1024 * 1024:
                    raise HTTPException(413, "File is larger than the 2 GB starter limit.")
                f.write(chunk)
    except Exception:
        source.unlink(missing_ok=True)
        raise
    JOBS[job_id] = {"id": job_id, "filename": video.filename, "status": "queued",
                    "progress": 0, "stage": "Waiting to start"}
    background_tasks.add_task(process_job, job_id, source)
    return {"job_id": job_id}

@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    if job_id not in JOBS: raise HTTPException(404, "Job not found")
    return JOBS[job_id]

@app.get("/api/clips")
def list_clips():
    return [clip for group in CLIPS.values() for clip in group]

@app.get("/clips/{clip_id}/video")
def get_clip(clip_id: str):
    path = OUTPUTS / f"{clip_id}.mp4"
    if not path.exists(): raise HTTPException(404, "Clip not found")
    return FileResponse(path, media_type="video/mp4", filename=f"{clip_id}.mp4")

@app.get("/clips/{clip_id}/captions")
def get_captions(clip_id: str):
    path = OUTPUTS / f"{clip_id}.srt"
    if not path.exists(): raise HTTPException(404, "Captions not found")
    return FileResponse(path, media_type="text/plain", filename=f"{clip_id}.srt")
