# Hack2skill Idea Submission — YantraVani

**Hackathon:** Build with Gemini – Shape What's Next (Google Cloud, YourStory & Hack2skill)  
**Selected Problem Statement:** **PS1 — Voice-Powered Enterprise Knowledge & Decision Agent**  
**Project Name:** **YantraVani** — *Vernacular Shop-Floor Maintenance & Spare-Parts Decision Agent*

---

## 1. Problem Statement & Track Fit
**PS1 — Voice-Powered Enterprise Knowledge & Decision Agent:**  
Indian MSME manufacturing shop floors run on scattered English OEM manuals, Lockout-Tagout (LOTO) safety SOPs, historical breakdown logs, and separate spare-parts ledgers. **YantraVani** gives maintenance fitters and shift supervisors instant, hands-free voice access to this enterprise knowledge in natural **Hinglish, Tenglish, and English**, turning chaotic machine breakdowns into cited diagnostic decisions and verified work-order actions in under 60 seconds.

---

## 2. Target User & Physical Setting
- **Target User:** Multi-skilled maintenance fitters and shift supervisors at Indian MSME manufacturing units (CNC machining, auto-components, plastics, and precision engineering clusters such as Peenya, Coimbatore, Rajkot, Pune, and Ludhiana).
- **Physical Setting:** Standing beside an alarmed CNC/VMC machine in **75–85 dB ambient shop-floor noise**, wearing PPE gloves with coolant and oil on their hands while holding a multimeter or wrench.

---

## 3. Operational Friction & Why Voice Is Essential
- **Massive Downtime Bleed:** Unplanned machine breakdowns cost Indian MSME manufacturers **10%–25% of available production capacity** annually; **88% of Indian industrial operations** face unplanned outages at least once a month (vs. ~69% global average), with lines losing **₹5,000–₹50,000+ per hour**.
- **Spare-Parts & Language Bottlenecks:** Delayed spare-part identification accounts for **40%–60% of maintenance downtime**, and **35%–40% of emergency repairs** hit out-of-stock parts—inflating component costs 3–4× (e.g., a ₹5,000 bearing spiking to ₹15,000–₹20,000) and triggering **₹5,000–₹15,000** external OEM call-out fees.
- **Why Screens & Standard Chatbots Fail:** Fitters wearing oily gloves cannot pause to type English search terms into 150-page Fanuc/Siemens PDFs or desktop CMMS forms. Legacy `STT → LLM → TTS` bots introduce multi-second lag and break on code-switched technical Hinglish/Tenglish (*"VMC-04 pe Spindle Alarm 4012 aa raha hai, motor garam ho rahi hai"*) and mid-sentence field corrections.

---

## 4. Proposed Solution (`YantraVani`)
A real-time, bidirectional **native audio-to-audio** shop-floor decision agent with a live **Telemetry & Operations HUD**:
1. **Vernacular Cross-Lingual Retrieval:** Understands Hinglish and Tenglish voice queries amid ambient machine noise and searches English OEM manuals, LOTO safety SOPs, and historical breakdown tickets via an FTS5 + vernacular fault-alias bridge, returning **exact document/page citations** in the HUD.
2. **Mid-Sentence Barge-In Pivoting:** Supports natural interruptions—if the fitter checks a gauge mid-readout and cuts in (*"Rukko, coolant green hai, spindle motor bahut garam hai!"*), playback stops immediately and reasoning pivots to bearing/thermal diagnostics.
3. **Spoken Read-Back Guardrail Before Writes:** Before mutating inventory or locking out a machine, YantraVani speaks back the exact machine ID, part SKU, quantity, and LOTO action for verbal confirmation.
4. **Live Telemetry HUD:** Displays sub-second **first-audio latency (`ms`)**, **tool roundtrip (`ms`)**, **cited enterprise sources**, and **real-time SQLite row mutations**.

---

## 5. How Gemini Enterprise & Gemini Live API Are Used
- **Native Bidirectional Audio (`Gemini Live API` / `BidiGenerateContent` WebSockets):** Uses `gemini-2.5-flash-native-audio-preview-12-2025` (Google AI Studio) and a toggleable **Google Cloud / Vertex AI** adapter (`gemini-3.8-live` / `gemini-live-2.5-flash-native-audio` on regional `us-central1` with `sessionResumption` and `contextWindowCompression`) for low-latency 16 kHz PCM in / 24 kHz PCM out audio streaming with server-side VAD and `interrupted` handling.
- **Cross-Lingual Reasoning & Structured Function Calling:** Gemini translates spoken Hinglish/Tenglish symptoms into normalized English technical queries, coordinates 5 typed tools (`get_machine_context`, `search_enterprise_kb`, `check_spare_parts`, `propose_maintenance_action`, `commit_maintenance_action`), and synthesizes concise vernacular guidance grounded strictly in retrieved SOPs.

---

## 6. Action Execution Path (Voice → Database Transaction)
```text
Spoken Hinglish/Tenglish ("VMC-04 pe Alarm 4012, bearing stock check karo")
  └─▶ Gemini Live API (Native Audio + VAD + Barge-In)
        ├─▶ search_enterprise_kb() ──▶ English OEM Manual + LOTO SOP (Cited in HUD)
        ├─▶ check_spare_parts()    ──▶ Live SQLite Stock (SKF-6205-2RS, Bin B-12, Qty: 4)
        ├─▶ propose_maintenance_action() ──▶ Creates Pending Draft (ACT-xxx)
        │                                    + Spoken Read-Back Confirmation
        └─▶ [Tech speaks: "Haan, confirm karo"]
              └─▶ commit_maintenance_action() ──▶ Atomic SQLite Transaction:
                    • INSERT work_orders (WO-xxxx, LOTO verified)
                    • UPDATE spare_parts_inventory (available: 4 → 2, reserved: 0 → 2)
                    • UPDATE machines (status: ALARM → UNDER_MAINTENANCE)
                    • INSERT audit_mutations (before/after JSON diff → HUD)
```

---

## 7. Commercial Viability & Unit Economics at Scale
- **AI Cost per Incident:** At Gemini Live API base pricing (~25 audio tokens/sec; ~$0.005/min input + ~$0.018/min output ≈ **$0.023/min / ~₹1.95/min**), a 2-minute noisy shop-floor triage including context and tool tokens costs **₹4–₹7 (~$0.05–$0.08)** per breakdown (bounded via `contextWindowCompression`).
- **Customer ROI per Incident:** Avoiding 30–60 minutes of diagnostic downtime on a ₹10,000/hr line saves **₹5,000–₹10,000**, and verifying in-stock spares prevents **₹5,000–₹15,000** emergency OEM call-outs and 3× emergency part markups.
- **B2B SaaS Model:** **₹2,999/month per factory floor** (500 triage minutes + unlimited OEM manual indexing). At blended COGS of ~₹3.50/min, even 100% quota utilization yields **~42% gross margin** (**>75% gross margin** at typical MSME utilization of ~150 mins/month). A single avoided 1-hour breakdown pays for **2–6 months** of subscription.
