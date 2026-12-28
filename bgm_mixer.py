"""Royalty-free Instagram Reel BGM generator and ffmpeg auto-ducking mixer."""

from __future__ import annotations

import math
import struct
import subprocess
import wave
from pathlib import Path

BGM_DIR = Path(__file__).parent / "bgm_library"
BGM_DIR.mkdir(parents=True, exist_ok=True)

BGM_CATALOG: list[dict[str, str]] = [
    {"id": "upbeat_brand", "name": "Upbeat Brand & Tech (115 BPM)"},
    {"id": "lofi_chill", "name": "Warm Lo-Fi Lifestyle (85 BPM)"},
    {"id": "cinematic_inspire", "name": "Cinematic Inspire Pad (75 BPM)"},
    {"id": "none", "name": "No Background Music (Voice Only)"},
]

BGM_LEVELS: dict[str, float] = {
    "subtle": 0.14,
    "balanced": 0.22,
    "energetic": 0.30,
}

SAMPLE_RATE = 44100


def _soft_synth_sample(freq: float, t: float) -> float:
    """Warm Rhodes/pad-like harmonic blend (fundamental + soft 2nd/3rd harmonics)."""
    return (
        0.65 * math.sin(2.0 * math.pi * freq * t)
        + 0.25 * math.sin(2.0 * math.pi * (freq * 2.0) * t)
        + 0.10 * math.sin(2.0 * math.pi * (freq * 3.0) * t)
    )


def _generate_loop_wav(preset_id: str, dest_wav: Path) -> None:
    """Synthesize a smooth 8-second stereo musical loop for the given preset."""
    if preset_id == "upbeat_brand":
        # Cmaj9 -> G6 -> Am7 -> Fmaj7 at ~120 BPM (2s per chord)
        chords = [
            [130.81, 261.63, 329.63, 392.00, 493.88],
            [98.00, 246.94, 293.66, 392.00, 440.00],
            [110.00, 220.00, 261.63, 329.63, 392.00],
            [87.31, 220.00, 261.63, 349.23, 440.00],
        ]
        pulse_hz = 2.0  # 120 BPM quarter-note groove
        pulse_depth = 0.28
    elif preset_id == "lofi_chill":
        # Dm9 -> G13 -> Cmaj9 -> A7sus4
        chords = [
            [146.83, 261.63, 329.63, 349.23, 440.00],
            [98.00, 246.94, 329.63, 349.23, 440.00],
            [130.81, 246.94, 293.66, 329.63, 392.00],
            [110.00, 220.00, 293.66, 329.63, 392.00],
        ]
        pulse_hz = 1.416  # ~85 BPM gentle sway
        pulse_depth = 0.16
    else:  # cinematic_inspire
        # Fmaj7 -> G6 -> Am9 -> Em7
        chords = [
            [87.31, 174.61, 261.63, 329.63, 440.00],
            [98.00, 196.00, 293.66, 329.63, 440.00],
            [110.00, 220.00, 261.63, 329.63, 493.88],
            [82.41, 164.81, 246.94, 293.66, 392.00],
        ]
        pulse_hz = 1.25  # 75 BPM ambient swell
        pulse_depth = 0.12

    duration_s = 8.0
    total_frames = int(SAMPLE_RATE * duration_s)
    chord_dur = duration_s / len(chords)
    raw_wav = dest_wav.with_suffix(".raw.wav")

    with wave.open(str(raw_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)

        frames = bytearray()
        for i in range(total_frames):
            t = i / SAMPLE_RATE
            chord_idx = min(len(chords) - 1, int(t / chord_dur))
            local_t = t - chord_idx * chord_dur

            # Smooth attack/release envelope per chord so transitions never click
            env = 1.0
            if local_t < 0.12:
                env = local_t / 0.12
            elif local_t > chord_dur - 0.12:
                env = max(0.0, (chord_dur - local_t) / 0.12)

            # Subtle rhythmic pulse
            beat_phase = (t * pulse_hz) % 1.0
            groove = (1.0 - pulse_depth) + pulse_depth * math.exp(-beat_phase * 4.5)

            chord = chords[chord_idx]
            left = 0.0
            right = 0.0
            for idx, freq in enumerate(chord):
                s = _soft_synth_sample(freq, t)
                pan = 0.5 + (0.18 if idx % 2 == 0 else -0.18)
                left += s * (1.0 - pan * 0.4)
                right += s * (0.6 + pan * 0.4)

            scale = (0.28 / len(chord)) * env * groove
            l_val = max(-32767, min(32767, int(left * scale * 32767)))
            r_val = max(-32767, min(32767, int(right * scale * 32767)))
            frames.extend(struct.pack("<hh", l_val, r_val))

        wf.writeframes(bytes(frames))

    # Warm low-pass filter + subtle studio room echo
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(raw_wav),
            "-af",
            "lowpass=f=1900,aecho=0.8:0.7:45:0.22",
            str(dest_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    raw_wav.unlink(missing_ok=True)


def get_bgm_path(preset_id: str) -> Path:
    path = BGM_DIR / f"{preset_id}.wav"
    if not path.exists():
        _generate_loop_wav(preset_id, path)
    return path


def _probe_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        text=True,
    ).strip()
    return float(out)


def mix_voice_with_bgm(
    voice_mp3: Path,
    final_mp3: Path,
    bgm_preset: str = "upbeat_brand",
    bgm_level: str = "balanced",
    custom_bgm_path: Path | None = None,
) -> None:
    """Mix mastered voiceover with looped BGM, auto-ducking under speech, and smooth outro fade."""
    if bgm_preset == "none" and not custom_bgm_path:
        voice_mp3.replace(final_mp3)
        return

    bgm_source = custom_bgm_path if (custom_bgm_path and custom_bgm_path.exists()) else get_bgm_path(bgm_preset)
    vol = BGM_LEVELS.get(bgm_level, 0.22)
    voice_dur = _probe_duration(voice_mp3)
    total_dur = voice_dur + 1.1  # 1.1s musical outro tail
    fade_start = max(0.2, total_dur - 1.1)

    filter_complex = (
        f"[0:a]apad=pad_dur=1.1,asplit=2[voice_sc][voice_mix];"
        f"[1:a]volume={vol:.2f},afade=t=in:st=0:d=0.4,afade=t=out:st={fade_start:.2f}:d=1.1[bgm_pre];"
        f"[bgm_pre][voice_sc]sidechaincompress=threshold=0.025:ratio=5:attack=25:release=320:makeup=1[bgm_ducked];"
        f"[voice_mix][bgm_ducked]amix=inputs=2:duration=first:normalize=0,"
        f"loudnorm=I=-15:TP=-1.2:LRA=10[out]"
    )

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(voice_mp3),
            "-stream_loop",
            "-1",
            "-i",
            str(bgm_source),
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-t",
            f"{total_dur:.3f}",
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
