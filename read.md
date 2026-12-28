# Voice Reel Studio

AI Text-to-Speech & Audio Mastering Studio built with Python, FastAPI, `edge-tts`, and `ffmpeg` for **Instagram Branding Reels** in **English (Indian)**, **Hindi / Hinglish (हिन्दी)**, and **Gujarati (ગુજરાતી)**.

## Features
- **Smart Reel Script Analyzer**: Parses `[0-3 sec]`, `Scene:`, `Feel:` / `Tone:`, `Hook:`, `Diag:` / `Dialogue:`, `CTA:`, and inline `[pause]` cues. Visual directions and timestamps are never spoken aloud; `Hook`, `Feel`, `?`, and `!` dynamically shape pacing, pitch, and pauses.
- **Free Indian Neural Voices & Personas**:
  - **Viral Tech Reel (Male • Matched to Reference)** & **Viral Tech Reel (Female)**
  - **Intense Documentary (Rudra-style Male)** & **Deep Suspenseful (Viraj-style Male)**
  - All free Indian (`Swara`, `Madhur`, `Neerja Expressive`, `Neerja`, `Prabhat`, `Dhwani`, `Niranjan`) and Multilingual (`Andrew`, `Ava`, `Brian`, `Emma`) voices.
- **Background Music & Auto-Ducking**: Built-in royalty-free BGM presets (`Upbeat Brand & Tech`, `Warm Lo-Fi Lifestyle`, `Cinematic Inspire Pad`) or custom `.mp3`/`.wav` upload with `ffmpeg` sidechain auto-ducking and outro fade.
- **Frame-Synced Subtitles & Temp Cleanup**: Exports both a `192kbps` mastered **MP3** and a frame-accurate **`script.srt`** file from `/tmp/bharatvoice_temp`, automatically deleting temp files after download.
- **Optional ElevenLabs Support**: Supports plugging in an `xi-api-key` and Voice ID using `eleven_multilingual_v2`.

## Setup & Run
```bash
cd /var/www/html/speech
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
```
Open **http://127.0.0.1:8000** in your browser (note: `ffmpeg` and `ffprobe` must be installed on the system).

---
© 2026 Victorpaltech Technology. All rights reserved.  
Built by **Rohit Pal**.
