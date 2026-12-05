# ClipGenius AI — full-stack starter

A working local-first video clipping starter with:
- FastAPI upload API and background processing
- Faster-Whisper speech-to-text (real model inference)
- Transcript-based candidate moment ranking
- FFmpeg vertical 1080x1920 H.264/AAC clip rendering
- Clip previews, MP4 downloads and SRT caption downloads
- Responsive dark dashboard

## Important reality check
This is a functional MVP, not a complete commercial AI editor. Moment ranking is a transparent transcript heuristic, not a trained viral/emotion classifier. Vertical framing currently uses a centered crop; face tracking, animated word-highlight captions, music, transitions, manual timeline editing, accounts, cloud storage and production authentication are not included yet.

## Requirements
- Python 3.10+
- FFmpeg and ffprobe installed and available on PATH
- Internet connection on first run so Faster-Whisper can download its model
- Recommended: 4+ GB RAM for the `base` model; larger models need more resources

## Run locally
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```
Open http://127.0.0.1:8000

On first processing, Faster-Whisper downloads the model. Set `WHISPER_MODEL=tiny` for a lighter/faster test or `small` for better transcription quality. Environment variables:
- `WHISPER_MODEL` (default `base`)
- `WHISPER_DEVICE` (default `cpu`; use `cuda` only with a compatible NVIDIA setup)
- `WHISPER_COMPUTE_TYPE` (default `int8`)

## Android tablet note
Acode can edit this project, but running FFmpeg + Whisper directly inside a normal Android browser or Acode preview is not supported by this setup. Easiest path: run the backend on a computer or deploy it to a Python host with FFmpeg installed, then open the hosted URL on your tablet. Free hosting tiers may sleep, restrict upload size, or lack enough RAM/CPU for Whisper.

## Production checklist
Before making this public: add user authentication, per-user storage isolation, upload quotas, file retention/deletion controls, malware scanning, HTTPS, rate limits, a durable job queue (Redis/Celery or RQ), object storage, database-backed job state, worker timeouts, and monitoring. Never expose this development server directly to the public internet.
