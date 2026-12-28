const SAMPLES = {
  "en-IN": `[0-3 sec] [Scene: Close-up of glowing skincare bottle in sunlight] [Feel: Energetic & Urgent]
Hook: Stop scrolling! If your skin looks tired every morning, this one drop changes everything.

[3-10 sec] [Scene: Creator applying serum on cheek] [Feel: Warm & Conversational]
Diag: Most brands fill their bottles with harsh chemicals. Ours blends pure Kashmiri saffron and Vitamin C, crafted specially for Indian skin.

[10-15 sec] [Scene: Brand logo with 20% off badge] [Feel: Confident & Bold]
CTA: Tap the link in bio and grab yours today!`,

  "hi-IN": `[0-3 sec] [Scene: Founder holding coffee cup in studio] [Feel: Curious & Energetic]
Hook: रुकिए! क्या आप जानते हैं कि आपका ब्रांड इंस्टाग्राम रील्स पर वायरल क्यों नहीं होता?

[3-11 sec] [Scene: Laptop showing reel analytics] [Feel: Warm & Storytelling]
Diag: क्योंकि ज़्यादातर लोग पहले तीन सेकंड में ही हुक मिस कर देते हैं। सही स्क्रिप्ट और नेचुरल आवाज़ आपके ब्रांड को हर दिल तक पहुँचाती है।

[11-15 sec] [Scene: Brand logo animation] [Feel: Bold & Confident]
CTA: आज ही अपनी पहली रील लॉन्च करें, लिंक बायो में है!`,

  "gu-IN": `[0-3 sec] [Scene: Traditional handloom silk fabric close-up] [Feel: Excited & Energetic]
Hook: એક મિનિટ! શું તમે પણ તમારા બિઝનેસ માટે પરફેક્ટ બ્રાન્ડિંગ રીલ બનાવવા માંગો છો?

[3-10 sec] [Scene: Artisan workshop with warm lighting] [Feel: Warm & Storytelling]
Diag: સારી સ્ક્રિપ્ટ અને નેચરલ ગુજરાતી અવાજ તમારા બ્રાન્ડને સીધો લોકોના દિલ સુધી પહોંચાડે છે.

[10-15 sec] [Scene: Brand logo & WhatsApp CTA] [Feel: Confident]
CTA: અત્યારે જ બાયોમાં આપેલી લિંક પર ક્લિક કરો અને તમારો ઓર્ડર બુક કરો!`
};

const scriptInput = document.getElementById("scriptInput");
const scriptFileInput = document.getElementById("scriptFileInput");
const languageSelect = document.getElementById("languageSelect");
const voiceSelect = document.getElementById("voiceSelect");
const paceSelect = document.getElementById("paceSelect");
const bgmSelect = document.getElementById("bgmSelect");
const bgmLevelSelect = document.getElementById("bgmLevelSelect");
const bgmFileInput = document.getElementById("bgmFileInput");
const bgmUploadLabel = document.getElementById("bgmUploadLabel");
const elevenKeyInput = document.getElementById("elevenKeyInput");
const elevenVoiceInput = document.getElementById("elevenVoiceInput");
const analyzeBtn = document.getElementById("analyzeBtn");
const generateBtn = document.getElementById("generateBtn");
const statusBox = document.getElementById("statusBox");
const audioCard = document.getElementById("audioCard");
const audioPlayer = document.getElementById("audioPlayer");
const audioFileName = document.getElementById("audioFileName");
const audioDetails = document.getElementById("audioDetails");
const downloadBtn = document.getElementById("downloadBtn");
const downloadSrtBtn = document.getElementById("downloadSrtBtn");
const analysisList = document.getElementById("analysisList");
const segmentCount = document.getElementById("segmentCount");

let voiceCatalog = {};
let customBgmId = null;

function showStatus(message, isError = false) {
  statusBox.textContent = message;
  statusBox.classList.remove("hidden", "error");
  if (isError) statusBox.classList.add("error");
}

function hideStatus() {
  statusBox.classList.add("hidden");
}

function populateVoices(langCode) {
  const entry = voiceCatalog[langCode];
  voiceSelect.innerHTML = "";
  if (!entry || !entry.voices) return;
  entry.voices.forEach((v) => {
    const opt = document.createElement("option");
    opt.value = v.id;
    opt.textContent = `${v.name} — ${v.tag}`;
    voiceSelect.appendChild(opt);
  });
}

async function loadVoices() {
  const res = await fetch("/api/voices");
  const data = await res.json();
  voiceCatalog = data.languages || {};
  populateVoices(languageSelect.value);
}

function renderSegments(segments) {
  segmentCount.textContent = `${segments.length} segment${segments.length === 1 ? "" : "s"}`;
  if (!segments.length) {
    analysisList.innerHTML = `<div class="empty-state">No spoken segments detected yet.</div>`;
    return;
  }

  analysisList.innerHTML = segments
    .map(
      (seg) => `
      <div class="seg-card">
        <div class="seg-top">
          <span class="role-badge role-${seg.role}">${seg.role}</span>
          ${seg.sec ? `<span class="meta-chip">⏱ ${escapeHtml(seg.sec)}</span>` : ""}
          <span class="meta-chip">🎭 ${escapeHtml(seg.feel)}</span>
          <span class="meta-chip">⚡ ${escapeHtml(seg.rate)} | ${escapeHtml(seg.pitch)}</span>
        </div>
        ${seg.scene ? `<div class="seg-scene">🎬 Scene: ${escapeHtml(seg.scene)}</div>` : ""}
        <div class="seg-text">${escapeHtml(seg.spoken_text)}</div>
      </div>`
    )
    .join("");
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function autoDetectLanguage(text) {
  if (/[\u0900-\u097F]/.test(text) && languageSelect.value !== "hi-IN") {
    languageSelect.value = "hi-IN";
    populateVoices("hi-IN");
  } else if (/[\u0A80-\u0AFF]/.test(text) && languageSelect.value !== "gu-IN") {
    languageSelect.value = "gu-IN";
    populateVoices("gu-IN");
  }
}

scriptInput.addEventListener("input", () => {
  autoDetectLanguage(scriptInput.value);
});

languageSelect.addEventListener("change", () => {
  populateVoices(languageSelect.value);
});

document.querySelectorAll(".pill-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const lang = btn.dataset.sample;
    if (SAMPLES[lang]) {
      scriptInput.value = SAMPLES[lang];
      languageSelect.value = lang;
      populateVoices(lang);
      analyzeScript();
    }
  });
});

scriptFileInput.addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch("/api/upload-script", { method: "POST", body: formData });
  if (res.ok) {
    const data = await res.json();
    scriptInput.value = data.script;
    autoDetectLanguage(data.script);
    showStatus(`Loaded script from ${data.filename}`);
    analyzeScript();
  }
});

async function analyzeScript() {
  const script = scriptInput.value.trim();
  if (!script) {
    showStatus("Please paste or upload a script first.", true);
    return;
  }
  hideStatus();
  const res = await fetch("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      script,
      language: languageSelect.value,
      voice_id: voiceSelect.value,
      pace: paceSelect.value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showStatus(data.detail || "Failed to analyze script.", true);
    return;
  }
  renderSegments(data.segments);
}

bgmFileInput.addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch("/api/upload-bgm", { method: "POST", body: formData });
  if (res.ok) {
    const data = await res.json();
    customBgmId = data.custom_bgm_id;
    bgmUploadLabel.textContent = `🎵 ${data.filename}`;
    showStatus(`Custom BGM loaded: ${data.filename}`);
  } else {
    showStatus("Unsupported BGM audio format.", true);
  }
});

analyzeBtn.addEventListener("click", analyzeScript);

generateBtn.addEventListener("click", async () => {
  const script = scriptInput.value.trim();
  if (!script) {
    showStatus("Please paste or upload a script first.", true);
    return;
  }

  generateBtn.disabled = true;
  generateBtn.querySelector(".btn-text").textContent = "Analyzing & Generating MP3...";
  showStatus("Analyzing sec/scene/hook/feel tags and synthesizing natural Indian voice...");

  try {
    const res = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        script,
        language: languageSelect.value,
        voice_id: voiceSelect.value,
        pace: paceSelect.value,
        bgm_preset: bgmSelect.value,
        bgm_level: bgmLevelSelect.value,
        custom_bgm_id: customBgmId,
        elevenlabs_api_key: elevenKeyInput?.value?.trim() || null,
        elevenlabs_voice_id: elevenVoiceInput?.value?.trim() || null,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      showStatus(data.detail || "Generation failed.", true);
      return;
    }

    renderSegments(data.segments);
    audioFileName.textContent = data.filename;
    const kb = (data.size_bytes / 1024).toFixed(1);
    audioDetails.textContent = `Voice: ${data.voice_id} • ${kb} KB MP3`;
    audioPlayer.src = data.audio_url;
    downloadBtn.href = data.download_url;
    downloadBtn.setAttribute("download", data.filename);
    downloadSrtBtn.href = data.srt_url;
    downloadSrtBtn.setAttribute("download", "script.srt");
    audioCard.classList.remove("hidden");
    showStatus("MP3 voiceover generated! Preview below or click Download MP3.");
  } catch (err) {
    showStatus(`Network error: ${err.message}`, true);
  } finally {
    generateBtn.disabled = false;
    generateBtn.querySelector(".btn-text").textContent = "Generate MP3 Voiceover";
  }
});

loadVoices();
