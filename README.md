# BharatVoice Reel Studio

AI Text-to-Speech web app built with Python, FastAPI, `edge-tts`, and `ffmpeg` for **Instagram Branding Reels** in **English (Indian)**, **Hindi (हिन्दी)**, and **Gujarati (ગુજરાતી)**.

## Features
- **Smart Reel Script Analyzer**: Automatically parses `[0-3 sec]`, `Scene:`, `Feel:` / `Tone:`, `Hook:`, `Diag:` / `Dialogue:`, `CTA:`, and `[pause]` cues. Visual directions and timestamps are never spoken aloud; `Hook` and `Feel` tags dynamically adjust voice rate, pitch, volume, and pauses.
- **Natural Indian Neural Voices**:
  - **English (Indian)**: `en-IN-NeerjaExpressiveNeural`, `en-IN-NeerjaNeural`, `en-IN-PrabhatNeural`
  - **Hindi**: `hi-IN-SwaraNeural`, `hi-IN-MadhurNeural`
  - **Gujarati**: `gu-IN-DhwaniNeural`, `gu-IN-NiranjanNeural`
- **Browser Studio UI**: Upload `.txt`/`.md` scripts or paste directly, preview the parsed script breakdown, listen in-browser, and download the final `192kbps` **MP3**.

## Run Locally
```bash
cd /var/www/html/speech
.venv/bin/python app.py
```
This starts the server on `http://127.0.0.1:8000` and opens it in your browser.
