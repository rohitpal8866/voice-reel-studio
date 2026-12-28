"""Neural Indian Text-to-Speech engine with reference-matched personas, studio mastering & optional ElevenLabs."""

from __future__ import annotations

import asyncio
import json
import re
import subprocess
import tempfile
import urllib.request
import uuid
from pathlib import Path

import edge_tts

from bgm_mixer import _probe_duration, mix_voice_with_bgm

TEMP_DIR = Path(tempfile.gettempdir()) / "bharatvoice_temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

SHARED_PERSONAS: list[dict[str, str]] = [
    {
        "id": "persona_viral_reel_male",
        "name": "Viral Tech Reel (Male • Matched to Reference)",
        "tag": "Crisp, Fast, 178Hz Punchy",
    },
    {
        "id": "persona_viral_reel_female",
        "name": "Viral Tech Reel (Female • Fast & Punchy)",
        "tag": "Tight Cuts & Energetic",
    },
    {
        "id": "persona_doc_intense",
        "name": "Intense Documentary (Rudra-style Male)",
        "tag": "Deep, Authoritative, Steady",
    },
    {
        "id": "persona_suspense_deep",
        "name": "Deep Suspenseful (Viraj-style Male)",
        "tag": "Dark Bass & Dramatic Pauses",
    },
]

MULTILINGUAL_VOICES: list[dict[str, str]] = [
    {
        "id": "en-US-AndrewMultilingualNeural",
        "name": "Andrew Multilingual (Male)",
        "tag": "Warm & Hinglish Ready",
    },
    {
        "id": "en-US-AvaMultilingualNeural",
        "name": "Ava Multilingual (Female)",
        "tag": "Expressive & Friendly",
    },
    {
        "id": "en-US-BrianMultilingualNeural",
        "name": "Brian Multilingual (Male)",
        "tag": "Casual & Sincere",
    },
    {
        "id": "en-US-EmmaMultilingualNeural",
        "name": "Emma Multilingual (Female)",
        "tag": "Clear & Conversational",
    },
]

VOICE_CATALOG: dict[str, dict[str, object]] = {
    "en-IN": {
        "label": "English (Indian)",
        "voices": SHARED_PERSONAS
        + [
            {
                "id": "en-IN-NeerjaExpressiveNeural",
                "name": "Neerja Expressive (Female)",
                "tag": "Best for Indian Reels",
            },
            {
                "id": "en-IN-NeerjaNeural",
                "name": "Neerja (Female)",
                "tag": "Warm & Clear",
            },
            {
                "id": "en-IN-PrabhatNeural",
                "name": "Prabhat (Male)",
                "tag": "Confident & Natural",
            },
        ]
        + MULTILINGUAL_VOICES,
    },
    "hi-IN": {
        "label": "Hindi / Hinglish (हिन्दी)",
        "voices": SHARED_PERSONAS
        + [
            {
                "id": "hi-IN-SwaraNeural",
                "name": "Swara (Female)",
                "tag": "Natural & Engaging",
            },
            {
                "id": "hi-IN-MadhurNeural",
                "name": "Madhur (Male)",
                "tag": "Crisp & Authoritative",
            },
        ]
        + MULTILINGUAL_VOICES,
    },
    "gu-IN": {
        "label": "Gujarati (ગુજરાતી)",
        "voices": SHARED_PERSONAS
        + [
            {
                "id": "gu-IN-DhwaniNeural",
                "name": "Dhwani (Female)",
                "tag": "Natural & Melodic",
            },
            {
                "id": "gu-IN-NiranjanNeural",
                "name": "Niranjan (Male)",
                "tag": "Warm & Clear",
            },
        ],
    },
}

PACE_OFFSETS: dict[str, int] = {
    "reel_punchy": 4,
    "natural": 0,
    "luxury_slow": -6,
}

# Warm studio-mic mastering chain
STUDIO_MASTER_FILTER = (
    "highpass=f=75,"
    "equalizer=f=185:t=q:w=1.2:g=2.5,"
    "equalizer=f=3400:t=q:w=1.4:g=2.0,"
    "acompressor=threshold=-18dB:ratio=2.4:attack=15:release=130:makeup=1.5,"
    "loudnorm=I=-16:TP=-1.5:LRA=11"
)

# Tight, punchy viral reel mastering (matched to Video-51520.mp4 acoustics)
VIRAL_REEL_MASTER_FILTER = (
    "highpass=f=85,"
    "equalizer=f=200:t=q:w=1.2:g=2.0,"
    "equalizer=f=3800:t=q:w=1.4:g=3.0,"
    "acompressor=threshold=-16dB:ratio=3.0:attack=10:release=100:makeup=2.0,"
    "loudnorm=I=-15:TP=-1.2:LRA=9"
)

# Deep cinematic bass mastering for Documentary / Suspense personas
CINEMATIC_DEEP_FILTER = (
    "highpass=f=60,"
    "equalizer=f=140:t=q:w=1.1:g=3.8,"
    "equalizer=f=2800:t=q:w=1.3:g=1.8,"
    "acompressor=threshold=-19dB:ratio=2.6:attack=18:release=150:makeup=1.8,"
    "loudnorm=I=-16:TP=-1.5:LRA=11"
)

PERSONA_CONFIGS: dict[str, dict[str, object]] = {
    "persona_viral_reel_male": {
        "voices": {"hi-IN": "hi-IN-MadhurNeural", "en-IN": "en-IN-PrabhatNeural", "gu-IN": "gu-IN-NiranjanNeural"},
        "rate_offset": 12,
        "pitch_offset": 5,
        "pause_scale": 0.45,
        "filter": VIRAL_REEL_MASTER_FILTER,
    },
    "persona_viral_reel_female": {
        "voices": {"hi-IN": "hi-IN-SwaraNeural", "en-IN": "en-IN-NeerjaExpressiveNeural", "gu-IN": "gu-IN-DhwaniNeural"},
        "rate_offset": 10,
        "pitch_offset": 2,
        "pause_scale": 0.45,
        "filter": VIRAL_REEL_MASTER_FILTER,
    },
    "persona_doc_intense": {
        "voices": {"hi-IN": "hi-IN-MadhurNeural", "en-IN": "en-IN-PrabhatNeural", "gu-IN": "gu-IN-NiranjanNeural"},
        "rate_offset": -5,
        "pitch_offset": -6,
        "pause_scale": 1.15,
        "filter": CINEMATIC_DEEP_FILTER,
    },
    "persona_suspense_deep": {
        "voices": {"hi-IN": "hi-IN-MadhurNeural", "en-IN": "en-IN-PrabhatNeural", "gu-IN": "gu-IN-NiranjanNeural"},
        "rate_offset": -9,
        "pitch_offset": -9,
        "pause_scale": 1.30,
        "filter": CINEMATIC_DEEP_FILTER,
    },
}


def _shift_unit(base_val: str, offset: int, unit: str, low: int, high: int) -> str:
    try:
        numeric = int(base_val.replace(unit, "").replace("+", ""))
    except ValueError:
        numeric = 0
    total = max(low, min(high, numeric + offset))
    return f"{total:+d}{unit}"


def _pick_fallback_voice(text: str, current_voice: str) -> str:
    """Choose a compatible Indian neural voice matching the segment's script and gender."""
    is_male = any(m in current_voice for m in ("Prabhat", "Madhur", "Niranjan", "Andrew", "Brian"))
    if re.search(r"[\u0900-\u097F]", text):
        return "hi-IN-MadhurNeural" if is_male else "hi-IN-SwaraNeural"
    if re.search(r"[\u0A80-\u0AFF]", text):
        return "gu-IN-NiranjanNeural" if is_male else "gu-IN-DhwaniNeural"
    return "en-IN-PrabhatNeural" if is_male else "en-IN-NeerjaNeural"


async def _synthesize_edge_segment(
    text: str,
    voice: str,
    rate: str,
    pitch: str,
    volume: str,
    dest_mp3: Path,
    semaphore: asyncio.Semaphore,
) -> None:
    async with semaphore:
        target_voice = voice
        if (voice.startswith("en-IN") or voice.startswith("en-US")) and re.search(r"[\u0900-\u097F\u0A80-\u0AFF]", text):
            if "Multilingual" not in voice:
                target_voice = _pick_fallback_voice(text, voice)

        attempts = [
            (target_voice, rate, pitch, volume),
            (target_voice, rate, "+0Hz", "+0%"),
            (_pick_fallback_voice(text, target_voice), rate, "+0Hz", "+0%"),
        ]
        last_err: Exception | None = None
        for idx, (v, r, p, vol) in enumerate(attempts):
            try:
                communicate = edge_tts.Communicate(
                    text=text,
                    voice=v,
                    rate=r,
                    pitch=p,
                    volume=vol,
                )
                await communicate.save(str(dest_mp3))
                if dest_mp3.exists() and dest_mp3.stat().st_size > 0:
                    return
            except Exception as exc:
                last_err = exc
                if idx < len(attempts) - 1:
                    await asyncio.sleep(0.35)
                continue
        if last_err:
            raise last_err


def _synthesize_elevenlabs_segment(
    text: str,
    api_key: str,
    voice_id: str,
    dest_mp3: Path,
) -> None:
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    payload = json.dumps(
        {
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                "stability": 0.42,
                "similarity_boost": 0.78,
                "style": 0.45,
                "use_speaker_boost": True,
            },
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        dest_mp3.write_bytes(resp.read())


def _create_silence_mp3(duration_ms: int, dest_mp3: Path) -> None:
    seconds = max(0.05, duration_ms / 1000.0)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=24000:cl=mono",
            "-t",
            f"{seconds:.3f}",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(dest_mp3),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _concat_and_master_mp3(parts: list[Path], final_mp3: Path, master_filter: str) -> None:
    if len(parts) == 1:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(parts[0]),
                "-af",
                master_filter,
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                "-ar",
                "44100",
                str(final_mp3),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as list_file:
        for p in parts:
            list_file.write(f"file '{p.as_posix()}'\n")
        list_path = Path(list_file.name)

    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_path),
                "-af",
                master_filter,
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                "-ar",
                "44100",
                str(final_mp3),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        list_path.unlink(missing_ok=True)


def _format_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def _build_srt_content(seg_files: list[Path], segments: list[dict[str, object]], pause_scale: float) -> str:
    """Build frame-accurate SRT subtitles from synthesized segment durations and pauses."""
    lines: list[str] = []
    cursor = 0.0
    for idx, (seg_path, seg) in enumerate(zip(seg_files, segments)):
        dur = _probe_duration(seg_path)
        start_s = cursor
        end_s = cursor + dur
        lines.append(f"{idx + 1}")
        lines.append(f"{_format_srt_time(start_s)} --> {_format_srt_time(end_s)}")
        lines.append(str(seg["spoken_text"]))
        lines.append("")
        cursor = end_s
        if idx < len(seg_files) - 1:
            raw_pause = int(seg.get("pause_ms", 280))
            pause_ms = max(110, int(raw_pause * pause_scale))
            cursor += pause_ms / 1000.0
    return "\n".join(lines)


async def generate_reel_mp3(
    segments: list[dict[str, object]],
    voice_id: str,
    language: str = "hi-IN",
    pace_preset: str = "reel_punchy",
    bgm_preset: str = "upbeat_brand",
    bgm_level: str = "balanced",
    custom_bgm_path: Path | None = None,
    elevenlabs_api_key: str | None = None,
    elevenlabs_voice_id: str | None = None,
) -> dict[str, object]:
    """Synthesize all analyzed segments, mix with auto-ducked BGM, and export temp MP3 + SRT."""
    if not segments:
        raise ValueError("No spoken dialogue found after analyzing the script.")

    persona = PERSONA_CONFIGS.get(voice_id)
    if persona:
        resolved_voice = str(persona["voices"].get(language, persona["voices"]["hi-IN"]))
        rate_offset = PACE_OFFSETS.get(pace_preset, 0) + int(persona["rate_offset"])
        pitch_offset = int(persona["pitch_offset"])
        pause_scale = float(persona["pause_scale"])
        master_filter = str(persona["filter"])
    else:
        resolved_voice = voice_id
        rate_offset = PACE_OFFSETS.get(pace_preset, 0)
        pitch_offset = 0
        pause_scale = 1.0
        master_filter = STUDIO_MASTER_FILTER

    file_id = uuid.uuid4().hex[:12]
    final_path = TEMP_DIR / f"reel_voiceover_{file_id}.mp3"
    srt_path = TEMP_DIR / f"script_{file_id}.srt"

    use_eleven = bool(elevenlabs_api_key and elevenlabs_api_key.strip())
    el_voice = (elevenlabs_voice_id or "").strip() or "pNInz6obpgDQGcFmaJgB"

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        seg_files: list[Path] = []

        if use_eleven:
            for idx, seg in enumerate(segments):
                seg_path = tmp_dir / f"seg_{idx:03d}.mp3"
                seg_files.append(seg_path)
                await asyncio.to_thread(
                    _synthesize_elevenlabs_segment,
                    str(seg["spoken_text"]),
                    elevenlabs_api_key.strip(),
                    el_voice,
                    seg_path,
                )
        else:
            semaphore = asyncio.Semaphore(3)
            tasks = []
            for idx, seg in enumerate(segments):
                seg_path = tmp_dir / f"seg_{idx:03d}.mp3"
                seg_files.append(seg_path)
                adjusted_rate = _shift_unit(str(seg["rate"]), rate_offset, "%", -28, 35)
                adjusted_pitch = _shift_unit(str(seg["pitch"]), pitch_offset, "Hz", -18, 16)
                tasks.append(
                    _synthesize_edge_segment(
                        text=str(seg["spoken_text"]),
                        voice=resolved_voice,
                        rate=adjusted_rate,
                        pitch=adjusted_pitch,
                        volume=str(seg["volume"]),
                        dest_mp3=seg_path,
                        semaphore=semaphore,
                    )
                )
            await asyncio.gather(*tasks)

        concat_parts: list[Path] = []
        for idx, seg_path in enumerate(seg_files):
            concat_parts.append(seg_path)
            if idx < len(seg_files) - 1:
                raw_pause = int(segments[idx].get("pause_ms", 280))
                pause_ms = max(110, int(raw_pause * pause_scale))
                silence_path = tmp_dir / f"silence_{idx:03d}.mp3"
                _create_silence_mp3(pause_ms, silence_path)
                concat_parts.append(silence_path)

        srt_content = await asyncio.to_thread(_build_srt_content, seg_files, segments, pause_scale)
        srt_path.write_text(srt_content, encoding="utf-8")

        voice_master_path = tmp_dir / "voice_master.mp3"
        _concat_and_master_mp3(concat_parts, voice_master_path, master_filter)

        await asyncio.to_thread(
            mix_voice_with_bgm,
            voice_master_path,
            final_path,
            bgm_preset,
            bgm_level,
            custom_bgm_path,
        )

    return {
        "file_id": file_id,
        "filename": final_path.name,
        "srt_filename": "script.srt",
        "size_bytes": final_path.stat().st_size,
        "engine": "elevenlabs" if use_eleven else "indian_studio_neural",
        "bgm_preset": "custom" if custom_bgm_path else bgm_preset,
    }
