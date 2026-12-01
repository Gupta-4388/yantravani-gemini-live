# YantraVani — Vernacular Shop-Floor Maintenance & Spare-Parts Decision Agent

> **Track:** PS1 — Voice-Powered Enterprise Knowledge & Decision Agent (*Build with Gemini – Shape What's Next*)  
> **Core Stack:** Gemini Live API (`BidiGenerateContent` WebSockets + Function Calling) · FastAPI · SQLite WAL + FTS5 · React + TypeScript + Web Audio `AudioWorklet`

---

## 10-Second Overview

On Indian MSME CNC shop floors, **88% of industrial units face monthly unplanned outages** and **40%–60% of maintenance downtime comes from spare-part delays**. Fitters wearing oily PPE gloves in 75–85 dB noise cannot type English queries into 150-page Fanuc/Siemens OEM PDFs or desktop CMMS forms while production bleeds **₹5,000–₹50,000+/hour**.

**YantraVani** lets technicians speak naturally in **Hinglish, Tenglish, or English**, retrieves exact English OEM manual & Lockout-Tagout (LOTO) SOP citations in milliseconds, supports **mid-sentence barge-in interruptions**, enforces a **two-phase spoken read-back confirmation** before mutating inventory or work orders, and streams live **latency (`ms`), cited sources, and SQLite row diffs** to a 3-pane control-room HUD.

---

## System Architecture

```text
+-----------------------------------------------------------------------------------+
|                        BROWSER HUD (Vite + React + TS + Tailwind)                 |
|  16kHz PCM Mic AudioWorklet  |  24kHz Playback AudioWorklet (180ms jitter buffer) |
|  Procedural 75/85dB CNC Noise|  Instant Ring-Buffer Flush on server `barge_in`     |
+-----------------------------------------+-----------------------------------------+
                                          | Binary PCM + JSON Telemetry (/ws/live)
                                          v
+-----------------------------------------------------------------------------------+
|                         FASTAPI BACKEND (backend/main.py)                         |
|  - Dual-Mode LiveSessionAdapter (backend/live_adapter.py):                        |
|      Mode A (Local): Google AI Studio (gemini-2.5-flash-native-audio-preview)     |
|      Mode B (Cloud): Google Cloud Vertex AI (gemini-3.8-live / us-central1 + ADC) |
|  - Phonetic Roman Transliterator (backend/transliterator.py)                      |
|  - Vernacular Alias Bridge + FTS5 BM25 Search (backend/tools.py)                  |
|  - Two-Phase Write Guardrail + Atomic SQLite WAL (backend/db.py)                  |
+-----------------------------------------------------------------------------------+
```

### Dual-Mode AI Studio / Vertex AI Switch (`backend/.env`)

Switch between local Google AI Studio prototyping and Google Cloud Vertex AI without changing application code:

```env
# Mode A — Google AI Studio (Default for local Windows 11 prototype)
LIVE_PROVIDER=ai_studio
GEMINI_API_KEY=your_google_ai_studio_api_key
AISTUDIO_LIVE_MODEL=gemini-2.5-flash-native-audio-preview-12-2025

# Mode B — Google Cloud / Vertex AI (Enterprise deployment)
# LIVE_PROVIDER=vertex
# GOOGLE_CLOUD_PROJECT=your-gcp-project-id
# GOOGLE_CLOUD_LOCATION=us-central1
# VERTEX_LIVE_MODEL=gemini-3.8-live
```

---

## Key Capabilities Demonstrated

- **Native Bidirectional Audio & Barge-In:** Streams 16 kHz mono PCM in and 24 kHz PCM out over `/ws/live`; cutting off the agent mid-sentence (`server_content.interrupted`) immediately flushes the browser's 180 ms playback ring buffer and flashes `BARGE-IN DETECTED`.
- **Hinglish / Tenglish ↔ English Cross-Lingual Grounding:** Expands shop-floor terms (`garam`/`vedi` → `thermal/overheat`, `awaz`/`shabdham`/`vasthundi` → `bearing/humming/seizure`, `paani`/`neeru` → `coolant/pressure`) before running local SQLite `FTS5` BM25 search, while [transliterator.py](backend/transliterator.py) guarantees clean Roman/Latin transcripts.
- **Two-Phase Spoken Read-Back Safety Guardrail:** `propose_maintenance_action` creates an `AWAITING_SPEECH_CONFIRM` draft without touching stock or machine status. Only after spoken confirmation does `commit_maintenance_action` run an atomic `BEGIN IMMEDIATE` SQLite transaction across `machines`, `spare_parts_inventory`, `work_orders`, and `audit_mutations`.
- **Live Telemetry & Noise Resilience:** Top HUD bar reports real-time `First-Audio Latency (ms)`, `Tool RT (ms)`, a procedural `OFF / 75 dB / 85 dB` CNC shop-floor ambient noise mixer, and one-click `Reset Demo DB` (`POST /api/reset-demo`).

---

## Quick Start

### Windows 11 (One-Click Launcher)

1. **Configure Python environment & API key once:**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   Copy-Item .env.example .env
   # Add your GEMINI_API_KEY inside backend\.env
   ```
2. **Launch both backend (`:8000`) and frontend (`:5173`) from repo root:**
   ```powershell
   cd ..
   .\run.ps1
   ```
3. Open **`http://localhost:5173`** in Chrome or Edge.

### macOS / Linux (2 Terminals)

**Terminal 1 — Backend:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Add GEMINI_API_KEY
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — Frontend:**
```bash
cd frontend
npm install
npm run dev
```

### Run Backend Tests & Frontend Build Check

```powershell
# Backend (9 unit tests covering FTS5 retrieval, two-phase safety, transliteration, & API reset)
cd backend
.\.venv\Scripts\pytest.exe -v

# Frontend TypeScript + Vite production build
cd ..\frontend
npm run build
```

---

## Verified Unit Economics & ROI

| Metric | Value | Source / Basis |
|---|---|---|
| **Gemini Live API Base Cost** | **~$0.023 / min (~₹1.95 / min)** | ~25 audio tokens/sec (~$0.005/min in + ~$0.018/min out) |
| **Cost per 2-Min Breakdown Triage** | **₹4–₹7** | Base streaming + tool/context tokens (bounded via compression) |
| **MSME Line Downtime Cost** | **₹5,000–₹50,000+ / hr** | `VMC-04` seeded at ₹18,000/hr (*ERPDrive / Yuverse*) |
| **Spare-Part Markup Avoided** | **₹11,700 per bearing** | `SKF-6205-2RS` ₹4,800 store stock vs ₹16,500 emergency buy |
| **External OEM Call-Out Avoided** | **₹5,000–₹15,000 / visit** | Field intervention benchmark (*BeyondBoxAI*) |
| **Target B2B SaaS Pricing** | **₹2,999 / month / floor** | 500 triage mins (~42%–75%+ gross margin; 1 avoided hour pays for 2–6 months) |

---

## 90-Second Demo Script Cues

1. **0:00–0:15 (Hook & Noise):** Click **Start Live Mic** (optionally toggle **75 dB / 85 dB CNC Noise**). Point out `VMC-04` pulsing `ALARM 4012 · ₹18,000/hr`.
2. **0:15–0:35 (Hinglish Retrieval):** Speak: *"Vikram, VMC-04 pe Spindle Alarm 4012 aa raha hai, manual check karke batao kya karna hai."* → Watch `First-Audio ms`, `Tool RT ms`, and `OEM-FANUC-04` citations pin in Pane 3.
3. **0:35–0:55 (Mid-Sentence Barge-In):** Interrupt Vikram while he speaks coolant steps: *"Rukko rukko—coolant green hai, spindle motor chala vedi avuthundi aur bearing sound vasthundi! Bearing stock check karo."* → Watch `BARGE-IN DETECTED` flash, audio cut off instantly, and `SKF-6205-2RS` (`Bin B-12 · Avail: 4`) surface.
4. **0:55–1:15 (Read-Back & Atomic Commit):** Let Vikram stage the Work Order (`AWAITING_SPEECH_CONFIRM` amber banner in Pane 2) and read it back, then speak: *"Haan, confirm karo."* → Watch `VMC-04 → UNDER_MAINTENANCE`, `SKF-6205-2RS: 4 → 2`, and `+WO-1042 OPEN` diff live.
5. **1:15–1:30 (ROI Close):** Highlight the **Session Unit Economics** card (`~₹2/triage` vs `₹18,000/hr` downtime saved).
