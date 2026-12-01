# Stage 2: Selected Solution Blueprint — `YantraVani`

**Selected Track:** **PS1 — Voice-Powered Enterprise Knowledge & Decision Agent** *(with native coverage of PS3 Frontline & PS4 Open Innovation criteria)*  
**Product Name:** **YantraVani** — Vernacular Shop-Floor Maintenance & Spare-Parts Decision Agent  
**Target Environment:** Windows 11 local prototype (FastAPI + SQLite + React HUD) connecting directly to real **Gemini Live API** (`BidiGenerateContent` WebSockets + Function Calling), with zero paid external SaaS dependencies.

---

## 1. Problem-Solution Fit & Value Proposition

### Target User & Setting
- **User:** Multi-skilled shop-floor maintenance fitters and shift supervisors in Indian MSME manufacturing units (auto-component, CNC machining, plastics, and precision engineering clusters such as Peenya, Coimbatore, Rajkot, Pune, and Ludhiana).
- **Physical Setting:** Next to an alarmed CNC/VMC machine on a 75–85 dB shop floor, wearing PPE gloves with coolant and machine oil on their hands, holding a multimeter or wrench.

### Operational Friction & Why Native Voice Is Essential
- **Why text/screens fail:** Fitters cannot take off greasy gloves to type English search queries into a 150-page Fanuc/Siemens OEM PDF or navigate multi-screen desktop CMMS forms while a production line sits idle at **₹5,000–₹50,000+/hour** in lost output.
- **Why traditional chatbots fail:** Classic `STT → Text LLM → TTS` chains break on Indian code-switched technical speech (*"VMC-04 pe Spindle Alarm 4012 aa raha hai, motor garam ho rahi hai"*), introduce 2–4 second turn gaps, and cannot handle **mid-sentence interruptions** when the fitter inspects a gauge and corrects the symptom live.
- **Full Loop Demonstrated:**  
  `Hinglish/Tenglish Voice (with shop-floor noise)` → `Gemini Live API Native Audio Understanding` → `Cross-Lingual Reasoning over English OEM Manuals + LOTO SOPs + Live SQLite Stock` → `Spoken Read-Back Confirmation` → `Atomic SQLite Work Order & Spare-Part Reservation` → `Live HUD Telemetry (Latency ms, Citations, DB Diffs, ROI)`.

---

## 2. System Architecture (Windows 11 Local + Dual-Backend Live API)

```text
+-----------------------------------------------------------------------------------+
|                        BROWSER FRONTEND (Vite + React + TS)                       |
|  +-----------------------+  +-----------------------+  +-----------------------+  |
|  | Web Audio AudioWorklet|  | Shop-Floor Noise Mixer|  |   Live Telemetry HUD  |  |
|  | - Mic: 16kHz PCM Mono |  | - Optional 75/85 dB   |  | - First-Audio ms      |  |
|  | - Out: 24kHz PCM +    |  |   CNC ambient mixer   |  | - Cited OEM Sources   |  |
|  |   180ms jitter buffer |  |   for deterministic   |  | - SQLite Row Diffs    |  |
|  | - Flush on interrupt  |  |   barge-in testing    |  | - Read-Back Banner    |  |
|  +-----------+-----------+  +-----------+-----------+  +-----------^-----------+  |
+--------------|--------------------------|--------------------------|--------------+
               | Binary PCM / JSON        |                          | Server Events
               v                          v                          | (HUD JSON)
+-----------------------------------------------------------------------------------+
|                   FASTAPI BACKEND (Python 3.11+ / uvicorn / Win11)                |
|  +-----------------------------------------------------------------------------+  |
|  | /ws/live Session Orchestrator & Latency Tracer                              |  |
|  | - Measures speech_end -> first_audio_ms & tool_roundtrip_ms                 |  |
|  | - Guards <500ms noise spikes; handles toolCallCancellation on barge-in      |  |
|  +-----------------+-----------------------------------------+-----------------+  |
|                    |                                         |                    |
|                    v                                         v                    |
|  +-----------------------------------+   +-------------------------------------+  |
|  | Dual-Mode LiveSessionAdapter      |   | Local Enterprise Engine (SQLite)    |  |
|  | - Mode A (Local): Google AI Studio|   | - FTS5 Cross-Lingual Knowledge Base |  |
|  |   generativelanguage.googleapis   |   |   (English OEM Manuals + LOTO SOPs) |  |
|  |   (gemini-2.5-flash-native-audio) |   | - Hinglish/Tenglish Fault Alias Map |  |
|  | - Mode B (Cloud): Vertex AI v1    |   | - Two-Phase Write Guardrail:        |  |
|  |   {loc}-aiplatform.googleapis.com |   |   pending_actions -> atomic commit  |  |
|  |   (gemini-3.8-live / 2.5-native)  |   |   (work_orders + inventory + audit) |  |
|  +-----------------------------------+   +-------------------------------------+  |
+-----------------------------------------------------------------------------------+
```

### Dual-Mode Live API Strategy (Local Velocity + Enterprise Portability)
1. **Mode A — Google AI Studio (`GEMINI_API_KEY`, default for Windows 11 local dev):**  
   Connects via `google-genai` (`client.aio.live.connect`) or WebSocket `wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent` using `gemini-2.5-flash-native-audio-preview-12-2025`. Zero cloud billing friction during 5-day local prototyping.
2. **Mode B — Google Cloud / Vertex AI (`GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION=us-central1`):**  
   Switches cleanly via `.env` (`LIVE_PROVIDER=vertex`) to `wss://{location}-aiplatform.googleapis.com/ws/google.cloud.aiplatform.v1.LlmBidiService/BidiGenerateContent` with ADC Bearer auth, targeting `gemini-3.8-live` (GA) or `gemini-live-2.5-flash-native-audio`, with `sessionResumption.transparent = true` and `contextWindowCompression`.

---

## 3. Gemini Live API Configuration & Barge-In Guardrails

To ensure crystal-clear audio, reliable Hinglish/Tenglish switching, and zero demo glitches, the Live API session follows strict protocol rules:

| Parameter / Rule | Exact Implementation | Why It Matters |
|---|---|---|
| **Audio Framing** | Mic input: `audio/pcm;rate=16000` (16-bit signed mono, 20–40 ms frames). Output: `audio/pcm;rate=24000`. | Native Live API format; eliminates transcoding latency. |
| **Playback & Echo Control** | Browser `getUserMedia` with `echoCancellation: true, noiseSuppression: true, autoGainControl: true`, plus `AudioWorklet` **180 ms jitter buffer**. | Prevents choppy playback and stops speaker output from self-triggering barge-in. |
| **Voice & Accent Pinning** | `speechConfig.languageCode: "en-IN"` + prebuilt voice `"Orus"` (male) matched to a male senior maintenance engineer persona (*"Vikram"*). | Prevents accent drift to `en-US` and avoids turn-1 voice gender flips. |
| **System Instruction Hygiene** | Plain-spoken prose `< 1,200` tokens; **no `#` Markdown headers, XML tags, or IPA slashes**; `temperature: 0.85`. | Prevents unspoken Markdown/code leakage into `outputTranscription` and avoids tonal humming loops (`<=0.3`). |
| **Barge-In Handling** | On `serverContent.interrupted == true`: immediately flush browser `AudioWorklet` ring buffer, freeze the active model transcript bubble, and abort any `toolCallCancellation.ids`. | Produces crisp, sub-second mid-sentence cutoffs without audio overlap. |
| **Turn & Bubble Discipline** | Append `inputTranscription` / `outputTranscription` while `finished` is false; close bubble only on `finished == true` and `turnComplete == true`. | Keeps bilingual Hinglish/Tenglish transcripts aligned with spoken turns. |
| **Anti-Retry Tool Contract** | Every tool returns `{"status": "ok"|"not_found"|"confirmation_required"|"error", "retryable": false, ...}` (never `{}`). | Prevents Gemini Live from silently re-sweeping tool calls 2–5×. |

### Cross-Lingual Hinglish / Tenglish Retrieval Bridge
When a fitter speaks Hinglish (*"motor bahut garam ho rahi hai aur humming awaz hai"*) or Tenglish (*"spindle chala heat avuthundi, bearing stock unda?"*), two mechanisms work together:
1. **Gemini Native Cross-Lingual Query Formulation:** The system prompt instructs Gemini to extract normalized English engineering terms (`"spindle overheating thermal overload bearing humming"`) alongside raw fault codes (`"4012"`, `"VMC-04"`) when calling `search_enterprise_kb`.
2. **Backend FTS5 + Vernacular Alias Expansion:** Before running SQLite `FTS5` BM25 search, a deterministic synonym dictionary expands common shop-floor Hinglish/Tenglish descriptors (`garam / heat / vedi -> thermal overload temperature`, `awaz / sound / shabdham -> vibration bearing noise`, `paani / tel / coolant -> coolant pressure pump`, `band / trip -> breaker interlock servo`) so even partial vernacular phrases match the exact English OEM manual section.

---

## 4. SQLite Database Schema & Two-Phase Write Safety

All enterprise state lives in `backend/data/yantravani.db` (SQLite WAL mode) with seeded, realistic MSME shop-floor data.

### 4.1 Core Tables
1. **`machines`**: `machine_id` (`VMC-04`, `CNC-02`, `LATHE-01`, `COMP-01`), `model_name` (`Fanuc 0i-MF Plus / Bharat VMC-850`, `Siemens 828D`), `bay_location`, `status` (`RUNNING`, `ALARM`, `UNDER_MAINTENANCE`), `active_alarm_code`, `downtime_cost_per_hr_inr`.
2. **`spare_parts_inventory`**: `part_sku` (`SKF-6205-2RS`, `FANUC-COOL-SNS`, `SIEM-RELAY-24V`, `HYD-SEAL-KIT`), `part_name`, `compatible_models`, `bin_location`, `available_qty`, `reserved_qty`, `unit_cost_inr`, `emergency_markup_cost_inr`, `reorder_threshold`.
3. **`knowledge_chunks` + `knowledge_fts` (FTS5)**: `doc_id` (`OEM-FANUC-04`, `SOP-LOTO-01`, `HIST-TKT-88`), `doc_title`, `section_ref`, `page_ref`, `machine_model`, `content_en`, `safety_critical` (bool).
4. **`pending_actions` (Confirmation Guardrail Table)**: `action_id` (`ACT-xxxx`), `action_type` (`CREATE_WO_AND_RESERVE`), `payload_json`, `readback_summary_en`, `status` (`AWAITING_SPEECH_CONFIRM` | `COMMITTED` | `CANCELLED`), `created_at`.
5. **`work_orders`**: `wo_id` (`WO-1042`), `machine_id`, `fault_summary`, `cited_doc_id`, `reserved_part_sku`, `reserved_qty`, `loto_verified`, `priority` (`CRITICAL` | `HIGH`), `status` (`OPEN`), `created_at`.
6. **`audit_mutations`**: `mutation_id`, `timestamp`, `tool_name`, `table_name`, `record_key`, `before_json`, `after_json`, `trigger_utterance`.

### 4.2 Function-Calling Tools (5 Focused Declarations)
1. `get_machine_context(machine_id: str)`  
   Returns live machine telemetry, active alarm code, hourly downtime burn rate (`₹/hr`), and last 3 breakdown logs.
2. `search_enterprise_kb(query: str, machine_model: str | None, alarm_code: str | None)`  
   Runs SQLite FTS5 + vernacular alias expansion; returns top 3 English OEM manual / LOTO SOP / historical ticket snippets with `doc_id`, `section_ref`, `page_ref`. **Pushes citations to HUD immediately.**
3. `check_spare_parts(query: str, machine_model: str | None)`  
   Checks live `available_qty`, `bin_location`, and `unit_cost_inr` vs `emergency_markup_cost_inr` in SQLite.
4. `propose_maintenance_action(machine_id: str, fault_summary: str, cited_doc_id: str, part_sku: str | None, qty_to_reserve: int, priority: str)` *(Phase 1 — Draft Only)*  
   Validates stock & LOTO requirements, inserts a row into `pending_actions` (`AWAITING_SPEECH_CONFIRM`), pushes a **Pending Read-Back Banner** to the HUD, and returns `status: "confirmation_required"` with exact numbers/IDs Gemini must read back aloud in Hinglish/Tenglish. **Mutates zero inventory or work-order tables.**
5. `commit_maintenance_action(action_id: str, technician_confirmed: bool)` *(Phase 2 — Atomic DB Write)*  
   Only called after the technician verbally confirms in the following turn. Inside a single SQLite `BEGIN IMMEDIATE` transaction: creates `work_orders` row, updates `spare_parts_inventory` (`available_qty -= qty`, `reserved_qty += qty`), sets `machines.status = 'UNDER_MAINTENANCE'`, marks `pending_actions.status = 'COMMITTED'`, logs exact before/after diffs to `audit_mutations`, and streams the **DB Mutation Diff** card to the HUD. *(Paired with `cancel_pending_action(action_id)` if the technician rejects or edits quantities.)*

---

## 5. Live Telemetry HUD Layout

```text
+---------------------------------------------------------------------------------------+
| YANTRAVANI | Model: Gemini Live 2.5 | First-Audio: 420ms | Tool RT: 38ms | Noise: 80dB|
+---------------------------+------------------------------+----------------------------+
| 1. LIVE VOICE & TRANSCRIPT| 2. FLOOR STATE & DB MUTATIONS| 3. CITED SOURCES & ROI     |
|                           |                              |                            |
| [Mic Live / Waveform]     | [VMC-04] ALARM 4012 (₹18k/hr)| [OEM-FANUC-04 · p.47 §4.2] |
| [BARGE-IN DETECTED] badge | [CNC-02] RUNNING             | "Spindle Thermal / Bearing |
|                           |                              |  Overload Check: Verify..."|
| Tech (Hinglish):          | >> PENDING READ-BACK <<      |                            |
| "VMC-04 pe Alarm 4012..." | Reserve 2x SKF-6205-2RS      | [SOP-LOTO-01 · §2.1]       |
|                           | Lockout VMC-04 [Confirm?]    | "Mandatory 415V main LOTO" |
| YantraVani:               |                              |                            |
| "Manual ke page 47 ke..." | >> REAL-TIME DB DIFFS <<     | --- SESSION UNIT ECON ---  |
| [INTERRUPTED BY USER]     | spare_parts: SKF-6205-2RS    | Triage Time: 52s vs 4.5h   |
|                           |   avail: 4 -> 2 | rsv: 0->2  | Live API Cost: ~₹1.90      |
| Tech (Tenglish/Hinglish): | work_orders: +WO-1042 OPEN   | Downtime Averted: ₹18,000+ |
+---------------------------+------------------------------+----------------------------+
```

### Key HUD Telemetry Metrics Captured in Real Time
- **Voice Turn Latency (`ms`):** Measured from VAD `speech_end` (or `turn_complete` proxy) to the first `24 kHz` model audio byte arriving at the backend WebSocket.
- **Tool Execution Latency (`ms`):** Exact SQLite + FTS5 query/transaction wall-clock duration (`toolCall` received → `toolResponse` sent).
- **Cited Enterprise Sources:** Every `search_enterprise_kb` hit renders a pinned source card (`Doc ID`, `Page`, `Section`, `Matched Snippet`) so judges verify zero hallucination.
- **Real-Time DB Mutations:** Every `commit_maintenance_action` renders an immutable before/after JSON diff card (`available_qty: 4 → 2`, `status: ALARM → UNDER_MAINTENANCE`).

---

## 6. 90-Second Demo Video Choreography

| Time | Beat & Voice Script (Live Mic + 80 dB CNC Floor Audio Mix) | On-Screen HUD Proof |
|---|---|---|
| **0:00–0:15** | **Hook & Setting:** Split/overlay showing noisy CNC floor context (`80 dB` ambient toggle ON). One-line pain: *"88% of Indian factories hit monthly outages—greasy gloves can't type English OEM searches."* | HUD shows `VMC-04` blinking red `ALARM 4012` (`₹18,000/hr` burn rate). |
| **0:15–0:35** | **Hinglish Cross-Lingual Retrieval:** Speak Hinglish: *"Vikram, VMC-04 pe Spindle Alarm 4012 aa raha hai aur coolant bhi low dikha raha hai—manual check karke batao kya karna hai."* | First-Audio Latency badge flashes (`~450 ms`); Right pane pins `OEM-FANUC-04 (p.47)` + `SOP-LOTO-01`. |
| **0:35–0:52** | **Mid-Sentence Barge-In (Hinglish/Tenglish):** While agent starts explaining coolant pump check, interrupt mid-sentence: *"Rukko rukko—coolant green hai, spindle motor chala heat avuthundi aur bearing sound vasthundi! Bearing stock check karo."* | Audio cuts off instantly (`BARGE-IN` badge); agent pivots to bearing seizure & queries `check_spare_parts` (`SKF-6205-2RS`, Bin B-12, `qty: 4`). |
| **0:52–1:15** | **Spoken Read-Back + Atomic Write:** Agent drafts `ACT-901`, reads back: *"Confirm karne ke liye: VMC-04 pe LOTO Work Order banaoon aur Bin B-12 se 2 SKF-6205 bearings reserve karoon?"* User speaks: *"Haan, confirm karo."* | `Pending Read-Back` card flips green; **DB Mutation Diff** streams live (`SKF-6205-2RS: 4 → 2`, `+WO-1042`, `VMC-04 → UNDER_MAINTENANCE`). |
| **1:15–1:30** | **ROI & Architecture Close:** Show Vertex AI / AI Studio dual-adapter diagram & ROI ticker: **~₹2/triage** vs **₹18,000/hr** downtime + **₹10,000** emergency call-out saved. | Final summary overlay + `#BuildwithGemini` callout. |

---

## 7. Commercial Viability & Unit Economics at Scale

- **Cost per Triage Interaction (Verified Gemini Live Rates):**  
  At Google AI Studio Live API base rates (~25 audio tokens/sec; ~$0.005/min input + ~$0.018/min output ≈ **$0.023/min ≈ ₹1.95/min**), a typical **2-minute noisy shop-floor triage** including ~15k–25k cumulative context + tool tokens costs **₹4–₹7 (~$0.05–$0.08)** per incident (bounded via `contextWindowCompression`).
- **Value Created per Incident (Verified Indian MSME Benchmarks):**  
  - Eliminating 30–60 minutes of manual OEM lookup & spare-parts hunting on a ₹10,000/hr line saves **₹5,000–₹10,000** per breakdown.  
  - Identifying an in-stock bearing (`₹4,800`) before triggering an emergency OEM call-out (`₹5,000–₹15,000`) or 3× emergency local markup saves **₹10,000–₹15,000** directly.
- **SaaS Unit Economics (B2B MSME Pricing Model):**  
  - **Pricing:** **₹2,999/month per factory floor** (includes 500 triage minutes + unlimited Hindi/English/Tenglish/Tamil OEM manual indexing).  
  - **Gross Margin:** 500 mins × ₹3.50/min blended AI + hosting COGS ≈ **₹1,750/mo COGS** vs **₹2,999 revenue** (~42% base margin at full utilization; **>75% realized gross margin** at typical MSME usage of ~150 mins/month, i.e., ~75 breakdowns/mo).  
  - **Payback Period:** A single avoided 1-hour breakdown pays for **2–6 months** of subscription.

---

## 8. 5-Day Solo Execution Roadmap (Dec 1 – Dec 6, 2026)

| Date | Window | Concrete Deliverables & Verification Gate |
|---|---|---|
| **Dec 1 (Today)** | Stage 1 & 2 Lock | Sign off `01_ps_deep_research.md` & `02_selected_solution_blueprint.md`. Verify Gemini API key / Live API WebSocket connectivity with a 20-line Python smoke test. |
| **Dec 2** | Backend Core | Build `backend/` (`db.py` SQLite + FTS5 + seeded Fanuc/Siemens/LOTO corpus + alias map, `tools.py` two-phase read-back write safety, `live_adapter.py` supporting AI Studio + Vertex AI, `main.py` FastAPI `/ws/live` + latency tracer). Pass `pytest` unit tests on FTS5 retrieval & atomic mutations. |
| **Dec 3 (48h Gate)** | **Idea Submission + HUD MVP** | Submit **Idea Proposal** (architecture diagram, PS1 fit, unit economics, target ROI) before Dec 3 deadline. Complete `frontend/` React 3-pane HUD + `AudioWorklet` 16k/24k PCM streaming + `interrupted` flush. |
| **Dec 4** | Hardening & Noise Tuning | Add optional Web Audio 75/85 dB CNC floor ambient mixer, tune Hinglish/Tenglish prompt & `<500 ms` backchannel protection, verify 5 consecutive error-free barge-in + read-back + SQLite commit runs on Windows 11. |
| **Dec 5** | Polish & 90s Video Capture | Write `README.md` + `FACTS.md` audit, record crisp 90-second live demo video (OBS/screen + live mic + HUD overlays), watch back with audio to verify latency badges & DB diffs are legible. |
| **Dec 6 (Final Gate)** | **Submit + UGC Post** | Publish `#BuildwithGemini` LinkedIn build post (10% UGC rubric), final-check repo clean startup (`setup.ps1` / `README.md`), submit prototype + 90s video early with margin. |
