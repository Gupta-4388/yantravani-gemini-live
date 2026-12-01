# Stage 1: Problem Statement Deep Research & Use-Case Selection Matrix

**Event:** Build with Gemini – Shape What's Next (Google Cloud, YourStory & Hack2skill)  
**Date:** December 1, 2026  
**Builder Profile & Constraints:** Solo working professional · Idea submission due **December 3, 2026 (48h)** · Working prototype + 90s demo video due **December 6, 2026 (5 days)** · Target runtime: Windows 11 laptop, Google AI Studio / Gemini Live API (`BidiGenerateContent` WebSockets + function calling) & Google Cloud-compatible architecture, local SQLite + FastAPI backend, zero paid external SaaS dependencies.

---

## 1. Hackathon Landscape & Official Judging Rubric

Verified from the **Build with Gemini – Shape What's Next** event documentation (Google Cloud, YourStory, Hack2skill):

### 1.1 The 4 Problem Statement Tracks
1. **PS1 — Voice-Powered Enterprise Knowledge & Decision Agent:** Help employees instantly surface, parse, reason over, and act on scattered enterprise sources (OEM manuals, SOPs, support tickets, policies, logs) through natural voice interaction.
2. **PS2 — Voice-Driven Agentic Workflow Automation:** Execute multi-step operational workflows across connected systems (updating ledgers, logging field events, filing deviations/claims, managing compliance checks) driven by voice.
3. **PS3 — Customer & Frontline Voice Agents:** Resilient, low-latency voice agents tailored for fast-moving, noisy frontline settings to assist service reps, field technicians, and counter/site operators.
4. **PS4 — Open Innovation: Real-World Voice AI with Google Gemini:** Native audio-to-audio voice agents built around Indian vernacular and code-switched speech (`Hinglish`, `Tanglish`/`Tenglish`) that handle mid-sentence interruptions, real-world acoustic noise, and connected backend transactions with measurable unit economics and ROI.

### 1.2 Official Judging Criteria & Weights
| Criterion | Weight | What Judges Score In a 90-Second Demo |
|---|---:|---|
| **Gemini Enterprise Capability** | **25%** | Deep, irreplaceable use of Gemini Live API native audio-to-audio, mid-sentence barge-in, cross-lingual reasoning, and structured function calling (not a thin STT → LLM → TTS wrapper). |
| **Product Quality & Execution** | **25%** | Smooth live audio turn-taking, real backend mutations (SQLite), visible latency telemetry (`ms`), error-safe confirmation before writes, and zero-crash UX. |
| **Use Case & Business Impact** | **20%** | Specific target user, physical setting where hands/eyes are busy, credible Indian operational data, and clear unit economics / ROI at scale. |
| **Innovation & Presentation** | **20%** | Clear 10-second problem grasp, sharp differentiation vs. existing Indian voice startups, and crisp 90-second story arc. |
| **User Generated Content (UGC)** | **10%** | Public build-in-public narrative (e.g., `#BuildwithGemini` LinkedIn post showing live architecture and real impact). |

---

## 2. Verified Facts & Market Data Ledger

Every quantitative claim in Stage 1 and Stage 2 traces to verified sources gathered on December 1, 2026:

- **Indian MSME Scale:** ~63 million MSMEs and ~1.4 crore (14 million) kirana stores across India (*Ministry of MSME / Fortune India / Kalaari*).
- **Manufacturing Unplanned Downtime:** Unplanned machine breakdowns cost Indian MSME manufacturers **10% to 25% of available production capacity** annually; **88% of Indian industrial operations** experience unplanned outages at least once per month (vs. ~69% global average), and ~19–20% still run purely reactive ("run-to-fail") maintenance (*ABB Value of Reliability Survey / ERPDrive*).
- **MSME Downtime Financial & Parts Bottlenecks:** Unavailability or delayed sourcing of spare parts accounts for **40% to 60% of total maintenance downtime** in Indian MSME factories; **35% to 40% of emergency repairs** hit out-of-stock parts, inflating component costs 3–4× (e.g., ₹5,000 standard bearing rising to ₹15,000–₹20,000 with emergency freight/markups); an emergency external field technician call-out adds **₹5,000–₹15,000 per intervention**, while MSME production lines lose **₹5,000 to ₹50,000+ per hour** of downtime (*ERPDrive / BeyondBoxAI / Yuverse*).
- **Pharma Logistics & Cold Chain:** India's pharmaceutical logistics market is valued at **$19.35 billion** (projected $25.35B by 2031); road transport accounts for **~54%** of logistics functions; domestic distribution spans ~65,000 stockists and 550,000+ retail chemists (*Mordor Intelligence / BioPharm International*).
- **Vernacular Voice Multiplier in Logistics/Trade:** Language-matched vernacular/Hinglish AI driver interactions deliver **35% to 40% higher response rates** than standard English IVRs (*Intugine*). In B2B pharma/OTC general trade, voice AI outreach (e.g., *SquadStack x Bizom*) reached 88% connection rate across 14,000+ outlets and recovered ₹16 lakh incremental monthly orders (*IANS / Business Standard*).
- **Tier-2 Clinics & Diagnostics:** Tier-2/3 diagnostic demand grows at **~25% annually** (vs. ~10% in metros), with **60% to 80% walk-in patients**, **45 to 60 minutes** average OPD registration/triage wait vs. 3–5 min consultations, and **30 to 63 minutes** report-collection delays (*Adrine / ResearchGate / CrelioHealth*).
- **Gemini Live API Pricing & Economics (Google AI Studio reference):** ~25 audio tokens/sec; Audio Input **~$3.00 / 1M tokens (~$0.005/min)**, Audio Output **~$12.00 / 1M tokens (~$0.018/min)** — roughly **$0.023/min (~₹1.95/min at ₹85/USD)** base streaming rate before context growth, mitigated by `contextWindowCompression.slidingWindow`.

---

## 3. Prior-Art Sweep (Why Generic Voice Bots Lose)

To avoid building an already-crowded startup clone, all candidate use cases were tested against active Indian Voice AI players:
- **SquadStack & Bolna:** Already operate automated outbound B2B kirana/chemist order-recovery calls (*SquadStack x Bizom*) and batch logistics notification APIs. Building a basic "voice cart builder for kiranas" risks looking like an existing commercial product with thin reasoning depth.
- **Gnani.ai & Sarvam AI:** Provide sovereign Indic ASR/TTS infrastructure (`Bulbul`, voice order apps like `BolBahi`). Competing purely on speech recognition loses; winning requires **native audio-to-audio reasoning + barge-in + cross-lingual enterprise document grounding + transactional state mutation**.
- **CMMS & ERP Apps (MaintainX, Facilio, Tally, Marg ERP):** Screen-heavy English forms unusable when a worker's hands are covered in coolant/oil, carrying cargo, or serving a noisy counter.

**White-Space Opportunity:** Real-time **cross-lingual decision + execution** — where a worker speaks code-switched **Hinglish or Tenglish** in a high-noise environment, Gemini reasons across **English technical manuals / policy SOPs / live SQLite ledgers** simultaneously (returning exact citations), handles **mid-sentence interruptions** when field conditions change, and enforces a **spoken read-back confirmation guardrail** before mutating enterprise state.

---

## 4. Candidate Pool: 8 Indian Enterprise & Commercial Use Cases (2 per Track)

### Track 1 (PS1): Voice-Powered Enterprise Knowledge & Decision Agent

#### Use Case 1A — **YantraVani**: Shop-Floor CNC & Utility Maintenance Decision Agent
- **Target User & Setting:** Multi-skilled maintenance fitters and shift supervisors in Indian MSME manufacturing clusters (Peenya–Bengaluru, Coimbatore, Rajkot, Pune, Ludhiana) working beside noisy CNC/VMC machines (75–85 dB ambient noise), wearing PPE gloves with coolant/oil on their hands.
- **Operational Friction:** When a spindle alarms or hydraulic pressure drops, fitters cannot pause to type English queries into a 150-page Fanuc/Siemens OEM PDF or log into a desktop CMMS. Unplanned outages hit 88% of Indian plants monthly, and 40–60% of downtime stems from spare-part delays and misdiagnosis.
- **Full Loop (Voice → Reasoning → Action):**
  - *Hinglish/Tenglish Voice:* *"Bhai, VMC-04 pe Spindle Alarm 4012 aa raha hai aur coolant pressure low dikha raha hai — manual mein kya check karna hai aur store mein sensor ya bearing hai kya?"*
  - *Cross-Lingual Retrieval + Reasoning:* Gemini queries English OEM manuals + Lockout-Tagout (LOTO) safety SOPs + past machine breakdown tickets (FTS5 with cited Doc ID & section) AND live SQLite spare-parts stock.
  - *Barge-In Pivot:* Mid-readout, fitter interrupts: *"Rukko, coolant gauge toh green hai — motor bahut garam ho rahi hai aur humming awaz aa rahi hai!"* Gemini halts playback instantly, pivots from coolant valve check to thermal/bearing seizure protocol, finds `SKF-6205-2RS` bearing (`qty: 4`) in Bin B-12.
  - *Spoken Read-Back + Atomic Write:* Proposes work order + part reservation, reads back exact machine ID, part SKU, qty, and LOTO status, waits for spoken *"Haan confirm karo"*, then commits `work_orders` + decrements `spare_parts_inventory` + sets `machines.status = 'UNDER_MAINTENANCE'`.

#### Use Case 1B — **NitiLedger**: Tier-2/3 NBFC Branch Credit & RBI Compliance Officer Agent
- **Target User & Setting:** Branch loan officers and credit managers in Tier-2/3 NBFCs evaluating informal MSME Working Capital / LAP applications.
- **Operational Friction:** Officers interview borrowers in Hinglish/Tenglish while trying to cross-check English RBI Master Directions, internal credit-risk thresholds, and borrower cashflow sheets.
- **Limitation:** Desk-bound office setting—weak physical urgency for hands-free voice vs. typing, and fewer compelling real-time interruption moments in a 90s video.

---

### Track 2 (PS2): Voice-Driven Agentic Workflow Automation

#### Use Case 2A — **SheetChain**: Cold-Chain Pharma & Reefer Excursion Automation Agent
- **Target User & Setting:** Cold-chain fleet dispatchers & highway reefer truck drivers hauling 2–8°C biologics/vaccines on NH-44/NH-48.
- **Operational Friction:** When a reefer compressor faults mid-route, drivers code-switch in Hinglish/Tenglish and fail to navigate English TMS apps. Every 15-minute delay risks lakhs in vaccine spoilage and SLA penalties.
- **Full Loop:** Driver reports temperature spike -> Gemini checks live shipment telemetry (`+8.6°C`), CDSCO/WHO stability window SOPs (cited), and nearest authorized cold-hub within 30 km -> after spoken confirmation, atomically logs QA deviation ticket, reassigns backup reefer hub, and notifies consignee SLA status in SQLite.
- **Limitation:** Requires framing a two-actor highway + dispatch story in 90 seconds; slightly less visual immediacy on a single laptop screen than a machine-alarm shop-floor console.

#### Use Case 2B — **KshatiFlow**: Commercial Motor & Warehouse Insurance Field Surveyor Agent
- **Target User & Setting:** Independent insurance loss assessors inspecting damaged commercial trucks or godowns on site.
- **Operational Friction:** Surveyors take rough vernacular voice/paper notes on site and spend 2+ hours back at the desk typing English IRDAI claim sheets and matching OEM part depreciation tables.
- **Limitation:** Heavy dependence on visual damage photos for authentic adjudication; voice-only version feels close to structured form dictation.

---

### Track 3 (PS3): Customer & Frontline Voice Agents

#### Use Case 3A — **BayMaster**: Commercial EV & Tractor Service-Bay Advisor Agent
- **Target User & Setting:** Frontline service advisors in Tier-2 commercial EV / tractor workshops doing bay-side walkaround intake with vernacular fleet drivers.
- **Operational Friction:** Drivers describe symptoms in Hinglish/Tenglish (*"pickup toot raha hai aur battery 40% ke baad drop hoti hai"*); advisors must check English OEM Technical Service Bulletins (TSBs), warranty entitlement, bay slots, and spare stock.
- **Limitation:** Strong frontline fit, though narrower industry footprint and slightly less multi-document safety/SOP depth than factory shop-floor maintenance.

#### Use Case 3B — **SwasthyaDesk**: Tier-2 Diagnostic Lab & OPD Front-Desk Triage Agent
- **Target User & Setting:** Reception desk at high-volume Tier-2 pathology labs & clinics handling 60–80% walk-in morning surges.
- **Operational Friction:** Manual registration causes 45–60 minute queues, misspelled patient names, missed fasting checks (lipid/FBS), and post-test comprehension bottlenecks.
- **Limitation:** Very crowded hackathon category ("AI clinic receptionist"), plus medical/PII hallucination concerns from enterprise judges.

---

### Track 4 (PS4): Open Innovation — Real-World Voice AI with Google Gemini

#### Use Case 4A — **VyaparVani**: B2B Pharma Stockist & Chemist Counter + Udhar Khata Agent
- **Target User & Setting:** Billing counter operators and van salesmen at India's 65,000+ pharma stockists and 550,000+ chemist/kirana outlets during chaotic 6–9 PM rush hours.
- **Operational Friction:** Retailers call or stand at the counter rattling off 10-line Hinglish/Tenglish orders mixed with credit/khata inquiries and mid-sentence SKU swaps (*"Dolo 20 strip, Azithral chhodo Augmentin 625 daalo aur scheme batao"*).
- **Limitation:** Overlap with commercial B2B voice bots (*SquadStack x Bizom*, *BolBahi*), and lighter "cited enterprise document" depth compared to technical OEM manuals & SOPs.

#### Use Case 4B — **MandiHaul**: APMC Freight Mandi & Return-Load Dispatch Agent
- **Target User & Setting:** Transport brokers and commission agents at noisy APMC agricultural/freight mandis (Vashi, Azadpur, Indore) matching returning trucks with perishable loads.
- **Operational Friction:** Brokers juggle 3 phones at once in loud yards, negotiating freight rates, checking truck capacity, GST e-Way bill thresholds (₹50,000), and logging advance diesel/halting ledgers.
- **Limitation:** Niche domain jargon can confuse non-logistics judges in a 90s pitch unless carefully framed, and compliance/rate docs are thinner than industrial engineering manuals.

---

## 5. Weighted Scoring Matrix (100-Point Objective Evaluation)

### Scoring Rubric (Aligned to Hackathon Criteria + Solo 5-Day Constraints)
| Dimension | Max Pts | Evaluation Criteria |
|---|---:|---|
| **1. Gemini Live & Cross-Lingual Depth** | **25** | Necessity of native audio-to-audio, mid-sentence barge-in, Hinglish/Tenglish → English technical/policy reasoning, and multi-tool orchestration. |
| **2. Product Execution & HUD Fit** | **20** | Natural showcase for **latency (`ms`)**, **cited enterprise sources**, **spoken read-back confirmation**, and **real-time SQLite DB mutations** on Windows 11. |
| **3. Business Impact & Verified ROI** | **20** | Quantifiable downtime/cost/error savings with cited Indian macro stats and clear unit economics (`₹/min` vs. cost saved). |
| **4. Innovation & Prior-Art Differentiation** | **15** | Non-crowded niche; passes the "why not SquadStack / generic chatbot / typing?" test cleanly. |
| **5. 5-Day Solo Buildability & 90s Demo Punch** | **20** | 10-second judge comprehension, clean mock enterprise data, deterministic local demo reliability by Dec 6. |

### Scoreboard Across All 8 Candidates

| ID | Track | Use Case Name | Gemini Depth (25) | HUD & Execution (20) | Impact & ROI (20) | Differentiation (15) | 5-Day Build & 90s Demo (20) | **Total (/100)** | Rank |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| **1A** | **PS1** | **YantraVani — Shop-Floor CNC & Utility Maintenance Agent** | **24** | **20** | **19** | **14** | **19** | **96** | **#1** |
| **2A** | **PS2** | **SheetChain — Cold-Chain Pharma Excursion Automation** | 23 | 18 | 19 | 13 | 16 | **89** | **#2** |
| **3A** | **PS3** | **BayMaster — Commercial EV / Tractor Service-Bay Advisor** | 21 | 18 | 16 | 12 | 17 | **84** | **#3** |
| **4A** | **PS4** | **VyaparVani — B2B Pharma Stockist & Udhar Khata Agent** | 21 | 16 | 18 | 9 | 18 | **82** | **#4** |
| **4B** | **PS4** | **MandiHaul — APMC Freight Mandi & E-Way Dispatch Agent** | 19 | 15 | 16 | 13 | 14 | **77** | **#5** |
| **2B** | **PS2** | **KshatiFlow — Insurance Field Loss-Assessor Agent** | 18 | 16 | 15 | 11 | 14 | **74** | **#6** |
| **1B** | **PS1** | **NitiLedger — NBFC Branch Credit & RBI Compliance Agent** | 20 | 17 | 15 | 10 | 11 | **73** | **#7** |
| **3B** | **PS3** | **SwasthyaDesk — Tier-2 Diagnostic Lab & OPD Triage Agent** | 18 | 16 | 16 | 7 | 15 | **72** | **#8** |

---

## 6. Why #1 Wins — And Why Runner-Up (#2) & #4 Lost

### Winner: **PS1 — Use Case 1A: `YantraVani` (Vernacular Shop-Floor Maintenance & Spare-Parts Decision Agent)** — **96/100**
1. **1:1 Fit with PS1 + Every Mandatory Demo Requirement:**
   - **Cited Enterprise Sources** aren't decorative—fitters literally need exact English OEM Fanuc/Siemens alarm codes, torque/tolerance specs, Lockout-Tagout (LOTO) safety rules, and past breakdown logs cited in real time while speaking Hinglish or Tenglish.
   - **Real-Time DB Mutations** happen naturally across 3 linked enterprise tables (`machines`, `spare_parts_inventory`, `work_orders` + `pending_actions` audit log), protected by a mandatory **spoken read-back confirmation** before reserving expensive spare parts or locking a machine out for repair.
   - **Barge-In Feels Real:** A technician inspecting a hot spindle interrupting a coolant diagnostic step mid-sentence (*"Coolant green hai, motor garam ho rahi hai!"*) is an unmistakable, visceral 10-second "aha" moment for judges.
2. **Passes Sponsor-Removal & Prior-Art Tests:** Standard text RAG fails because grease-covered, gloved hands in 80 dB noise cannot type English queries; standard STT→LLM→TTS breaks turn-taking and barge-in. Gemini Live API's native bidirectional audio + cross-lingual reasoning + async function calling is structurally irreplaceable here.
3. **Unassailable Indian Enterprise ROI:** Converting a 4-hour breakdown caused by OEM manual language barriers and part-lookup delays into a 90-second voice triage saves ₹5,000–₹50,000/hr in line downtime and prevents ₹5,000–₹15,000 emergency call-outs, at **~₹2/minute** Gemini Live cost.

### Why Runner-Up (#2 `SheetChain` — 89/100) & #4 (`VyaparVani` — 82/100) Lost
- **`SheetChain` (PS2):** Strong enterprise depth, but demonstrating highway driver telemetry + dispatch hub coordination in 90 seconds splits attention across two roles and feels slightly more synthetic on a single Windows laptop compared to a live machine-bay console. *(Retained as our architectural fallback if industrial knowledge/OEM simulation were unavailable.)*
- **`VyaparVani` (PS4):** High commercial volume, but suffers from heavy prior art (*SquadStack x Bizom*, *Gnani BolBahi*), lower multi-document enterprise knowledge depth (mostly SKU catalog + ledger CRUD), and less authentic "cited sources" value.

### Cross-Track Positioning Note
While **PS1 (Voice-Powered Enterprise Knowledge & Decision Agent)** is the optimal #1 submission track for **YantraVani** (maximizing the 25% Gemini Enterprise Capability + knowledge grounding rubric), the architecture simultaneously satisfies **PS3** (noisy frontline site operators) and **PS4** (Indian vernacular code-switching + real-world DB execution + unit economics).
