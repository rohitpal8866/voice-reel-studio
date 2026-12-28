"""FastAPI server for the Indian Branding Reel AI Text-to-Speech Studio."""

from __future__ import annotations

import argparse
import re
import threading
import webbrowser
import uuid
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from bgm_mixer import BGM_CATALOG, BGM_DIR
from script_analyzer import analyze_script
from tts_engine import TEMP_DIR, VOICE_CATALOG, generate_reel_mp3

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="BharatVoice Reel Studio", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ScriptRequest(BaseModel):
    script: str = Field(..., min_length=1, description="Raw branding reel script")
    language: str = Field("en-IN", description="Language key: en-IN, hi-IN, gu-IN")
    voice_id: str | None = Field(None, description="Specific edge-tts Indian neural voice")
    pace: str = Field("reel_punchy", description="reel_punchy, natural, or luxury_slow")
    bgm_preset: str = Field("upbeat_brand", description="upbeat_brand, lofi_chill, cinematic_inspire, or none")
    bgm_level: str = Field("balanced", description="subtle, balanced, or energetic")
    custom_bgm_id: str | None = Field(None, description="Uploaded custom BGM file ID")
    elevenlabs_api_key: str | None = Field(None, description="Optional ElevenLabs API key")
    elevenlabs_voice_id: str | None = Field(None, description="Optional ElevenLabs Voice ID")


def _resolve_voice(language: str, voice_id: str | None) -> str:
    lang_entry = VOICE_CATALOG.get(language)
    if not lang_entry:
        raise HTTPException(status_code=400, detail=f"Unsupported language: {language}")
    voices = lang_entry["voices"]
    valid_ids = {v["id"] for v in voices}
    if voice_id and voice_id in valid_ids:
        return voice_id
    return str(voices[0]["id"])


def _safe_temp_path(file_id: str, prefix: str, ext: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{12}", file_id):
        raise HTTPException(status_code=400, detail="Invalid file ID.")
    path = TEMP_DIR / f"{prefix}_{file_id}.{ext}"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Temp file not found or already downloaded.")
    return path


def _delete_temp_file(path: Path) -> None:
    path.unlink(missing_ok=True)


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    html_path = STATIC_DIR / "index.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


@app.get("/api/voices")
async def get_voices() -> dict[str, object]:
    return {"languages": VOICE_CATALOG, "bgm_presets": BGM_CATALOG}


@app.post("/api/upload-bgm")
async def upload_bgm(file: UploadFile = File(...)) -> dict[str, str]:
    ext = Path(file.filename or "bgm.mp3").suffix.lower()
    if ext not in {".mp3", ".wav", ".m4a", ".ogg", ".aac"}:
        raise HTTPException(status_code=400, detail="Unsupported audio format. Use MP3, WAV, M4A, or OGG.")
    bgm_id = uuid.uuid4().hex[:10]
    dest = BGM_DIR / f"custom_{bgm_id}{ext}"
    dest.write_bytes(await file.read())
    return {"custom_bgm_id": f"custom_{bgm_id}{ext}", "filename": file.filename or dest.name}


@app.post("/api/upload-script")
async def upload_script(file: UploadFile = File(...)) -> dict[str, str]:
    raw = await file.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    return {"filename": file.filename or "script.txt", "script": text}


@app.post("/api/analyze")
async def analyze_only(payload: ScriptRequest) -> dict[str, object]:
    segments = analyze_script(payload.script)
    return {"segments": segments, "count": len(segments)}


@app.post("/api/generate")
async def generate_audio(payload: ScriptRequest) -> dict[str, object]:
    segments = analyze_script(payload.script)
    if not segments:
        raise HTTPException(
            status_code=400,
            detail="No spoken dialogue found. Add dialogue, hook, or script lines.",
        )

    custom_bgm_path: Path | None = None
    if payload.custom_bgm_id and re.fullmatch(r"custom_[a-f0-9]{10}\.[a-z0-9]+", payload.custom_bgm_id):
        candidate = BGM_DIR / payload.custom_bgm_id
        if candidate.exists():
            custom_bgm_path = candidate

    voice_id = _resolve_voice(payload.language, payload.voice_id)
    try:
        result = await generate_reel_mp3(
            segments=segments,
            voice_id=voice_id,
            language=payload.language,
            pace_preset=payload.pace,
            bgm_preset=payload.bgm_preset,
            bgm_level=payload.bgm_level,
            custom_bgm_path=custom_bgm_path,
            elevenlabs_api_key=payload.elevenlabs_api_key,
            elevenlabs_voice_id=payload.elevenlabs_voice_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"TTS generation failed: {exc}") from exc

    file_id = str(result["file_id"])
    return {
        "file_id": file_id,
        "filename": result["filename"],
        "srt_filename": result["srt_filename"],
        "size_bytes": result["size_bytes"],
        "voice_id": voice_id,
        "language": payload.language,
        "audio_url": f"/api/audio/{file_id}",
        "download_url": f"/api/download/{file_id}",
        "srt_url": f"/api/download-srt/{file_id}",
        "segments": segments,
    }


@app.get("/api/audio/{file_id}")
async def stream_audio(file_id: str) -> FileResponse:
    path = _safe_temp_path(file_id, "reel_voiceover", "mp3")
    return FileResponse(path, media_type="audio/mpeg", filename=path.name)


@app.get("/api/download/{file_id}")
async def download_audio(file_id: str) -> FileResponse:
    path = _safe_temp_path(file_id, "reel_voiceover", "mp3")
    return FileResponse(
        path,
        media_type="audio/mpeg",
        filename=path.name,
        headers={"Content-Disposition": f'attachment; filename="{path.name}"'},
        background=BackgroundTask(_delete_temp_file, path),
    )


@app.get("/api/download-srt/{file_id}")
async def download_srt(file_id: str) -> FileResponse:
    path = _safe_temp_path(file_id, "script", "srt")
    return FileResponse(
        path,
        media_type="application/x-subrip",
        filename="script.srt",
        headers={"Content-Disposition": 'attachment; filename="script.srt"'},
        background=BackgroundTask(_delete_temp_file, path),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run BharatVoice Reel Studio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
