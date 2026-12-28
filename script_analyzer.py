"""Script analyzer for Instagram & branding reel voiceover scripts.

Parses timestamps (sec), visual cues (scene), emotional direction (feel/tone),
section roles (hook, diag/dialogue, cta), inline [pause] markers, and applies
human-like prosody variation for natural Indian reel delivery.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

# Prosody presets mapped from "feel" / "tone" / "mood" keywords for natural Indian reel delivery.
FEEL_PROSODY: dict[str, dict[str, object]] = {
    "energetic": {"rate": "+7%", "pitch": "+4Hz", "volume": "+6%", "pause_ms": 240},
    "engaging": {"rate": "+5%", "pitch": "+3Hz", "volume": "+4%", "pause_ms": 260},
    "excited": {"rate": "+8%", "pitch": "+5Hz", "volume": "+6%", "pause_ms": 230},
    "exciting": {"rate": "+7%", "pitch": "+4Hz", "volume": "+5%", "pause_ms": 250},
    "urgent": {"rate": "+9%", "pitch": "+3Hz", "volume": "+6%", "pause_ms": 200},
    "bold": {"rate": "+2%", "pitch": "-1Hz", "volume": "+5%", "pause_ms": 300},
    "confident": {"rate": "+3%", "pitch": "+1Hz", "volume": "+4%", "pause_ms": 300},
    "inspiring": {"rate": "+1%", "pitch": "+2Hz", "volume": "+4%", "pause_ms": 340},
    "curious": {"rate": "+4%", "pitch": "+4Hz", "volume": "+2%", "pause_ms": 300},
    "happy": {"rate": "+6%", "pitch": "+4Hz", "volume": "+4%", "pause_ms": 250},
    "playful": {"rate": "+7%", "pitch": "+5Hz", "volume": "+4%", "pause_ms": 230},
    "warm": {"rate": "-2%", "pitch": "+2Hz", "volume": "+1%", "pause_ms": 320},
    "friendly": {"rate": "+2%", "pitch": "+2Hz", "volume": "+2%", "pause_ms": 280},
    "helpful": {"rate": "+1%", "pitch": "+2Hz", "volume": "+2%", "pause_ms": 290},
    "clear": {"rate": "-1%", "pitch": "+0Hz", "volume": "+2%", "pause_ms": 310},
    "guiding": {"rate": "+0%", "pitch": "+1Hz", "volume": "+2%", "pause_ms": 300},
    "crisp": {"rate": "+4%", "pitch": "+1Hz", "volume": "+3%", "pause_ms": 250},
    "smooth": {"rate": "-2%", "pitch": "+0Hz", "volume": "+0%", "pause_ms": 320},
    "conversational": {"rate": "+3%", "pitch": "+2Hz", "volume": "+2%", "pause_ms": 270},
    "steady": {"rate": "-3%", "pitch": "-1Hz", "volume": "+1%", "pause_ms": 330},
    "direct": {"rate": "+2%", "pitch": "-1Hz", "volume": "+3%", "pause_ms": 260},
    "simple": {"rate": "+0%", "pitch": "+1Hz", "volume": "+1%", "pause_ms": 290},
    "calm": {"rate": "-6%", "pitch": "-2Hz", "volume": "-1%", "pause_ms": 400},
    "luxury": {"rate": "-7%", "pitch": "-3Hz", "volume": "+0%", "pause_ms": 440},
    "soft": {"rate": "-5%", "pitch": "-2Hz", "volume": "-3%", "pause_ms": 360},
    "emotional": {"rate": "-5%", "pitch": "+0Hz", "volume": "+0%", "pause_ms": 380},
    "storytelling": {"rate": "-3%", "pitch": "+1Hz", "volume": "+0%", "pause_ms": 350},
    "hook": {"rate": "+6%", "pitch": "+4Hz", "volume": "+6%", "pause_ms": 260},
    "cta": {"rate": "+3%", "pitch": "+2Hz", "volume": "+5%", "pause_ms": 280},
    "natural": {"rate": "+1%", "pitch": "+1Hz", "volume": "+0%", "pause_ms": 280},
}

DEFAULT_PROSODY = FEEL_PROSODY["natural"]

SEC_PATTERN = re.compile(
    r"(?:\[|\()?\b(?:sec(?:ond)?s?|time(?:stamp)?)\s*[:\-]?\s*([0-9]+(?::[0-9]{2})?(?:\s*[-–to]+\s*[0-9]+(?::[0-9]{2})?)?\s*(?:sec|s)?)(?:\]|\))?"
    r"|(?:\[|\()\s*([0-9]+(?::[0-9]{2})?\s*[-–to]+\s*[0-9]+(?::[0-9]{2})?\s*(?:sec|s)?)\s*(?:\]|\))"
    r"|^\s*([0-9]+\s*[-–]\s*[0-9]+\s*(?:sec|s))\s*[:\-]?",
    re.IGNORECASE,
)

SCENE_LINE_PATTERN = re.compile(
    r"^\s*(?:\[|\()?(?:scene|visual|camera|b-?roll|shot|sfx|music|bgm|video|action)\s*(?:[0-9]+)?\s*[:\-]\s*(.+?)(?:\]|\))?\s*$",
    re.IGNORECASE,
)

INLINE_SCENE_PATTERN = re.compile(
    r"(?:\[|\()\s*(?:scene|visual|camera|b-?roll|shot|sfx|music|bgm|video|action)\s*(?:[0-9]+)?\s*[:\-]\s*([^\]\)]+)(?:\]|\))",
    re.IGNORECASE,
)

FEEL_LINE_PATTERN = re.compile(
    r"^\s*(?:\[|\()?(?:feel|tone|mood|emotion|vibe|style|delivery)\s*[:\-]\s*(.+?)(?:\]|\))?\s*$",
    re.IGNORECASE,
)

INLINE_FEEL_PATTERN = re.compile(
    r"(?:\[|\()\s*(?:feel|tone|mood|emotion|vibe|style|delivery)\s*[:\-]\s*([^\]\)]+)(?:\]|\))",
    re.IGNORECASE,
)

PAUSE_PATTERN = re.compile(
    r"(?:\[|\()\s*(?:pause|beat|break)\s*(?:[:\-]?\s*([0-9]+(?:\.[0-9]+)?)\s*(?:s|sec|ms)?)?\s*(?:\]|\))",
    re.IGNORECASE,
)

ROLE_PREFIX_PATTERN = re.compile(
    r"^\s*(?:\[|\()? *(hook|diag(?:logue)?|vo|voiceover|audio|script|speaker|narrator|body|cta|call\s*to\s*action|outro) *(?:\]|\))?\s*[:\-]\s*",
    re.IGNORECASE,
)

INLINE_TAG_CLEANUP = re.compile(r"\[[^\]]{1,60}\]|\([^\)]{1,40}\)")
EMOJI_PATTERN = re.compile(
    "[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]+",
    flags=re.UNICODE,
)


@dataclass
class ScriptSegment:
    index: int
    role: str  # HOOK, DIALOGUE, CTA, BODY
    sec: str
    scene: str
    feel: str
    spoken_text: str
    rate: str
    pitch: str
    volume: str
    pause_ms: int


def _shift_int_unit(val: str, delta: int, unit: str, low: int, high: int) -> str:
    try:
        num = int(val.replace(unit, "").replace("+", ""))
    except ValueError:
        num = 0
    clamped = max(low, min(high, num + delta))
    return f"{clamped:+d}{unit}"


def _resolve_prosody(feel_text: str, role: str, spoken_text: str, seg_idx: int) -> dict[str, object]:
    lowered = feel_text.lower()
    matched = [preset for kw, preset in FEEL_PROSODY.items() if kw in lowered]

    if matched:
        # Average multiple matched feels (e.g., "Warm & Exciting")
        avg_rate = round(sum(int(str(p["rate"]).replace("%", "").replace("+", "")) for p in matched) / len(matched))
        avg_pitch = round(sum(int(str(p["pitch"]).replace("Hz", "").replace("+", "")) for p in matched) / len(matched))
        avg_vol = round(sum(int(str(p["volume"]).replace("%", "").replace("+", "")) for p in matched) / len(matched))
        avg_pause = round(sum(int(p["pause_ms"]) for p in matched) / len(matched))
        base = {
            "rate": f"{avg_rate:+d}%",
            "pitch": f"{avg_pitch:+d}Hz",
            "volume": f"{avg_vol:+d}%",
            "pause_ms": avg_pause,
        }
    elif role == "HOOK":
        base = dict(FEEL_PROSODY["hook"])
    elif role == "CTA":
        base = dict(FEEL_PROSODY["cta"])
    else:
        base = dict(DEFAULT_PROSODY)

    # Human cadence micro-variation: avoid robotic sameness across consecutive lines
    cadence_pattern = [(0, 1), (-2, -1), (2, 2), (-1, 0)]
    r_delta, p_delta = cadence_pattern[seg_idx % len(cadence_pattern)]

    # Questions naturally rise slightly in pitch; exclamations carry a touch more energy
    if "?" in spoken_text:
        p_delta += 2
        r_delta += 1
    elif "!" in spoken_text:
        r_delta += 1
        p_delta += 1

    base["rate"] = _shift_int_unit(str(base["rate"]), r_delta, "%", -25, 30)
    base["pitch"] = _shift_int_unit(str(base["pitch"]), p_delta, "Hz", -12, 14)
    return base


def _normalize_role(raw_role: str) -> str:
    r = raw_role.lower().strip()
    if "hook" in r:
        return "HOOK"
    if "cta" in r or "call" in r or "outro" in r:
        return "CTA"
    if "diag" in r or "vo" in r or "voice" in r or "speaker" in r or "narrator" in r:
        return "DIALOGUE"
    return "BODY"


def _clean_spoken_text(text: str) -> str:
    text = INLINE_SCENE_PATTERN.sub(" ", text)
    text = INLINE_FEEL_PATTERN.sub(" ", text)
    text = PAUSE_PATTERN.sub(" ", text)
    text = INLINE_TAG_CLEANUP.sub(" ", text)
    text = EMOJI_PATTERN.sub(" ", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    # Remove single/double quotes around UI button labels so TTS flows naturally
    text = re.sub(r"['\"]([^'\"]{1,40})['\"]", r"\1", text)
    # Natural domain pronunciation (e.g., Cineyard.in -> Cineyard dot in)
    text = re.sub(r"\b([A-Za-z0-9-]+)\.(in|com|org|io|co)\b", r"\1 dot \2", text, flags=re.IGNORECASE)
    text = text.strip().strip('"').strip("'")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _split_inline_pauses(text: str) -> list[tuple[str, int | None]]:
    """Split a line on inline [pause] markers so pauses are actually rendered as silence."""
    parts: list[tuple[str, int | None]] = []
    last_end = 0
    for m in PAUSE_PATTERN.finditer(text):
        chunk = text[last_end:m.start()].strip()
        val = m.group(1)
        if val:
            ms = int(float(val) * 1000) if float(val) < 15 else int(float(val))
            pause_ms = max(180, min(ms, 2500))
        else:
            pause_ms = 360
        if chunk:
            parts.append((chunk, pause_ms))
        last_end = m.end()

    tail = text[last_end:].strip()
    if tail:
        parts.append((tail, None))
    return parts if parts else [(text, None)]


def analyze_script(raw_script: str) -> list[dict[str, object]]:
    """Parse a branding reel script into structured segments ready for TTS."""
    lines = raw_script.splitlines()
    segments: list[ScriptSegment] = []

    pending_sec = ""
    pending_scene: list[str] = []
    pending_feel = ""
    pending_role = ""

    def flush_segment(spoken: str, role: str, sec: str, scene: str, feel: str, pause_override: int | None) -> None:
        cleaned = _clean_spoken_text(spoken)
        if not cleaned or not re.search(r"[A-Za-z0-9\u0900-\u097F\u0A80-\u0AFF]", cleaned):
            return
        inferred_role = role or ("HOOK" if len(segments) == 0 else "BODY")
        prosody = _resolve_prosody(feel, inferred_role, cleaned, len(segments))
        segments.append(
            ScriptSegment(
                index=len(segments) + 1,
                role=inferred_role,
                sec=sec,
                scene=scene,
                feel=feel or ("Hook Punch" if inferred_role == "HOOK" else "Natural Indian"),
                spoken_text=cleaned,
                rate=str(prosody["rate"]),
                pitch=str(prosody["pitch"]),
                volume=str(prosody["volume"]),
                pause_ms=pause_override if pause_override is not None else int(prosody["pause_ms"]),
            )
        )

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue

        sec_match = SEC_PATTERN.search(line)
        if sec_match:
            extracted_sec = next((g for g in sec_match.groups() if g), "")
            if extracted_sec:
                pending_sec = extracted_sec.strip()
                line = SEC_PATTERN.sub(" ", line).strip()

        for m in INLINE_SCENE_PATTERN.finditer(line):
            pending_scene.append(m.group(1).strip())
        line = INLINE_SCENE_PATTERN.sub(" ", line).strip()

        for m in INLINE_FEEL_PATTERN.finditer(line):
            pending_feel = m.group(1).strip()
        line = INLINE_FEEL_PATTERN.sub(" ", line).strip()

        if not line:
            continue

        scene_line = SCENE_LINE_PATTERN.match(line)
        if scene_line:
            pending_scene.append(scene_line.group(1).strip())
            continue

        feel_line = FEEL_LINE_PATTERN.match(line)
        if feel_line:
            pending_feel = feel_line.group(1).strip()
            continue

        role_match = ROLE_PREFIX_PATTERN.match(line)
        if role_match:
            pending_role = _normalize_role(role_match.group(1))
            line = line[role_match.end():].strip()
            if not line:
                continue

        if re.fullmatch(r"(?:\[|\()? *(?:hook|diag(?:logue)?|cta|outro|body|scene\s*[0-9]*) *(?:\]|\))?", line, re.IGNORECASE):
            if "hook" in line.lower():
                pending_role = "HOOK"
            elif "cta" in line.lower() or "outro" in line.lower():
                pending_role = "CTA"
            elif "diag" in line.lower():
                pending_role = "DIALOGUE"
            continue

        sub_parts = _split_inline_pauses(line)
        scene_str = " | ".join(pending_scene)
        for idx, (chunk_text, chunk_pause) in enumerate(sub_parts):
            flush_segment(
                spoken=chunk_text,
                role=pending_role,
                sec=pending_sec if idx == 0 else "",
                scene=scene_str if idx == 0 else "",
                feel=pending_feel,
                pause_override=chunk_pause,
            )

        pending_sec = ""
        pending_scene = []
        pending_feel = ""
        pending_role = ""

    return [asdict(seg) for seg in segments]
