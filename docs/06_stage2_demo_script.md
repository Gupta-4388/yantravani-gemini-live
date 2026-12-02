# YantraVani Stage 2 Demo Script (90–105 Seconds, STAR / ABT Choreography)

> **Target Track:** Build with Google Gemini 2026 (Hack2skill — PS 01: Voice-Powered Enterprise Knowledge & Decision Agent)
> **Live Deployment:** Frontend `https://yantravani-gemini-live.vercel.app/` · Backend FastAPI `/ws/live` + `/api/cmms-sandbox/v1/*`

---

## Pre-Recording 20-Second Setup Checklist
1. Click **Reset Demo DB** in the top telemetry bar -> confirm `VMC-04` shows `ALARM 4012` (`₹18,000/hr`), `SKF-6205-2RS` shows `Avail: 4`, and top bar shows `CMMS: SANDBOX`.
2. Verify browser mic permission is granted; keep **CNC Noise** at `OFF` for the first 10 seconds, then flip to `75 dB` to prove acoustic robustness live on camera.
3. Keep all 3 HUD panes unobstructed at `1280×720` or `1440×900` so **Top Telemetry Bar** (`FIRST-AUDIO`, `TOOL RT`, `CMMS: SANDBOX`), **Pane 1 Transcript**, **Pane 2 Mutations & CMMS Mirror**, and **Pane 3 Pinned Citations** stay legible.

---

## Timestamped Script (`0:00` → `1:40`)

### 0:00 – 0:15 · Hook & Problem (ABT Setup)
- **Visual:** Wide view of the YantraVani 3-Pane Control-Room HUD showing `VMC-04` pulsing `ALARM 4012 · ₹18,000/hr`.
- **Voiceover:**
  > "On an Indian CNC shop floor, `VMC-04` stops with Fanuc `Alarm 4012`, burning ₹18,000 an hour. The OEM manual sits in an English PDF, the spare parts are in SQLite and a plant CMMS, **but** technicians work hands-dirty in 75–85 dB noise speaking Hinglish and Tenglish—**therefore** YantraVani turns Gemini Live into a grounded, read-back-guarded voice copilot that speaks their mix, pins exact manual pages, and writes safely to DB and CMMS."

### 0:15 – 0:35 · Noisy Shop-Floor Hinglish Diagnosis + Pinned Citations
- **Action:** Click **75 dB** CNC ambient noise toggle -> click **Start Voice Copilot** -> speak into mic:
  > *"Vikram, VMC-04 par Alarm 4012 aaya hai, motor bahut garam ho rahi hai aur humming awaz aa rahi hai. Check karo kya fault hai."*
- **Expected HUD Proof:**
  - `FIRST-AUDIO` updates live; `TOOL RT` displays `get_machine_context` and `search_enterprise_kb` latency (`ms`).
  - **Pane 3** pins `OEM-FANUC-04 p.47 §4.2` (Spindle Thermal & Bearing Overload) and `SOP-LOTO-01 §2.1` (Mandatory 415V LOTO).
  - Vikram responds in concise Roman-script Hinglish recommending LOTO + coolant/bearing check.

### 0:35 – 0:55 · Tenglish/Hinglish Mid-Sentence Barge-In Pivot
- **Action:** While Vikram is still speaking (or immediately after), interrupt mid-sentence:
  > *"Rukko Vikram—coolant low nahi hai, bearing side nundi vibration vasthundi. Bin B-12 lo SKF-6205-2RS bearing stock check cheyyi."*
- **Expected HUD Proof:**
  - `180 ms` playback jitter buffer + instant ring-buffer flush cuts Vikram's audio cleanly within milliseconds (tagged `INTERRUPTED`).
  - Negation-aware vernacular FTS5 query + `check_spare_parts` pins `OEM-FANUC-04 §4.2`, shows `SKF-6205-2RS` in `Bin B-12` (`Qty: 4`, ₹4,800 vs ₹16,500 emergency markup -> **₹11,700 avoided**).

### 0:55 – 1:15 · Phase 1 Read-Back Safety Gate (Zero Writes Before Speech Confirm)
- **Action:** Ask Vikram to log the repair order:
  > *"Theek hai, VMC-04 ke liye CRITICAL work order aur 2 SKF-6205-2RS bearings reserve karo."*
- **Expected HUD Proof:**
  - Vikram calls `propose_maintenance_action`.
  - **Pane 2** flashes amber **`READ-BACK GUARDRAIL · AWAITING_SPEECH_CONFIRM`** banner.
  - **Point on screen:** *"Zero SQLite rows and zero CMMS REST writes happen yet—every write is locked behind spoken read-back."*

### 1:15 – 1:32 · Phase 2 Spoken Confirm -> Atomic SQLite Commit + CMMS REST Sync
- **Action:** Confirm aloud:
  > *"Haan confirm hai, LOTO verify ho gaya—WO commit karo."*
- **Expected HUD Proof:**
  - Vikram calls `commit_maintenance_action`.
  - **Pane 2** updates instantaneously:
    - `VMC-04`: `ALARM` → `UNDER_MAINTENANCE`
    - `SKF-6205-2RS`: `available_qty: 4 → 2`, `reserved_qty: 0 → 2`
    - `Work Orders · CMMS Mirror`: **`WO-1042` → `CMMS-WO-1001 · SYNCED`** (plus live `ms` latency badge, degrading gracefully to `QUEUED_RETRY` on gateway 5xx/timeout).

### 1:32 – 1:40 · Stage 2 Field Proof & Architecture Close
- **Visual:** Quick glimpse of terminal/report showing `docs/05_stage2_field_validation.md` (`14/14 (100.0%) Top-1 KB Precision`, `1.82 ms` mean FTS5 latency, `5/5 Guardrail + CMMS`) + dual `ai_studio` / `vertex` backend switch.
- **Voiceover:**
  > "Built on `gemini-2.5-flash-native-audio`, dual-mode AI Studio & Vertex AI (`GCP_SERVICE_ACCOUNT_JSON` ready), 100% Top-1 across 14 Hinglish/Tenglish field queries, and an atomic REST-synced CMMS write path. Thank you."
