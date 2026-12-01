# LinkedIn UGC Post & 90-Second Demo Checklist

---

## 1. LinkedIn `#BuildwithGemini` Post (Copy-Paste Ready)

88% of Indian manufacturing plants suffer unplanned machine breakdowns every month—and up to 60% of that downtime happens just hunting for the right English OEM manual section and spare part.

When a fitter is standing next to a howling CNC spindle with coolant on their gloves, they cannot pause to type English queries into a 150-page PDF or a desktop CMMS form.

So for the **Build with Gemini – Shape What's Next** hackathon by **@Google Cloud**, **@YourStory**, and **@Hack2skill**, I built **YantraVani** — a real-time, voice-first shop-floor maintenance & spare-parts decision agent powered by the **Gemini Live API** (`BidiGenerateContent` WebSockets).

Here is what happens in under 60 seconds:
- **Code-Switched Vernacular Reasoning:** A fitter speaks Hinglish or Tenglish (*"VMC-04 pe Alarm 4012 aa raha hai, motor garam hai aur bearing awaz kar raha hai"*)—YantraVani bridges vernacular symptoms to English Fanuc/Siemens OEM manuals and LOTO safety SOPs with exact page citations.
- **True Mid-Sentence Barge-In:** Interrupt the agent mid-readout (*"Rukko, coolant green hai—bearing stock check karo!"*)—our 24 kHz Web Audio `AudioWorklet` ring buffer flushes instantly and pivots the diagnosis.
- **Safety-First Two-Phase DB Writes:** Before locking out a ₹18,000/hr CNC line or reserving bearings in SQLite, YantraVani enforces a spoken read-back confirmation guardrail, then commits atomically with live before/after row diffs and latency (`ms`) telemetry on screen.

**The Unit Economics:** ~₹2 per voice triage vs ₹18,000/hr line downtime and ₹5,000–₹15,000 emergency call-outs avoided.

Excited to share the live demo video below! Would love feedback from manufacturing & AI builders. 👇

#BuildwithGemini #GeminiLiveAPI #VoiceAI #GoogleCloud #MSME #IndiaAI #ManufacturingAI #Hack2skill

---

## 2. 3-Point Pre-Recording Checklist (90-Second Demo Video)

1. **Clean Reset & Audio Check:** Click **Reset Demo DB** (`VMC-04` should pulse red `ALARM 4012`, `SKF-6205-2RS` at `Avail: 4 / Rsv: 0`), confirm browser speakers & mic don't clip, and set **CNC Noise** to `75 dB` (or `OFF` for crisp narration + `75 dB` on Turn 2).
2. **1080p Full-Viewport Framing:** Maximize Chrome/Edge at `1920×1080` (`F11` optional) so the **Top Telemetry Bar** (`First-Audio ms`, `Tool RT ms`) and all **3 HUD Panes** (Transcript, DB Mutation Diffs, Cited Sources + ROI) are legible without scrolling.
3. **Hit All 4 Judging Beats Under 90s:** Capture (a) Hinglish alarm query + cited `OEM-FANUC-04` source, (b) an unmistakable mid-sentence **barge-in** (`BARGE-IN DETECTED` badge), (c) **spoken read-back confirmation** (`AWAITING_SPEECH_CONFIRM` → `COMMITTED`), and (d) final **SQLite row diffs** + **Session Unit Economics** close.
