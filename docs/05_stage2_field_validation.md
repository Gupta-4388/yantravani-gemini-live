# Stage 2 Vernacular Field Validation & CMMS Integration Report

> Auto-generated from real deterministic execution of `python -m tests.test_vernacular_field_bench`
> against SQLite FTS5 (`yantravani.db`), the two-phase safety state machine, and the CMMS REST connector.

## 1. Aggregate Measured Scorecard

| Metric | Measured Result | Scope / Method |
| --- | --- | --- |
| **Vernacular Corpus Size** | **14 shop-floor scenarios** | Hinglish, Tenglish & code-switched mixed queries |
| **Top-1 KB Precision** | **14/14 (100.0%)** | `search_enterprise_kb()` exact `doc_id + section_ref` match |
| **Top-3 KB Recall** | **14/14 (100.0%)** | Citation appears in top 3 returned chunks |
| **Mean FTS5 Tool Latency** | **1.77 ms** | Local SQLite WAL + vernacular alias expansion |
| **P95 FTS5 Tool Latency** | **3.97 ms** | 95th percentile single-query retrieval time |
| **Two-Phase Guardrail Pass Rate** | **5/5 (100.0%)** | Draft isolation, barge-in cancel, confirm lock, CMMS sync & retry |
| **CMMS Sandbox Sync Latency** | **25 ms** (`CMMS-WO-1001`) | Work order + `SKF-6205-2RS` reservation REST mirror |

## 2. Per-Scenario Vernacular Retrieval Matrix

| ID | Language Mix | Spoken Shop-Floor Utterance | Expected Ref | Top-1 Returned | Top-1 | Top-3 | Latency (ms) |
| --- | --- | --- | --- | --- | --- | --- | ---: |
| V01 | Hinglish | `VMC-04 par motor bahut garam ho rahi hai aur humming awaz aa rahi hai` | `OEM-FANUC-04 §4.2` | `OEM-FANUC-04 §4.2` | PASS | PASS | 3.97 |
| V02 | Tenglish | `spindle chala vedi avuthundi bearing side nundi shabdham vasthundi` | `OEM-FANUC-04 §4.2` | `OEM-FANUC-04 §4.2` | PASS | PASS | 1.68 |
| V03 | Hinglish+Tenglish | `coolant low nahi hai, bearing side se vibration vasthundi manual check cheyyi` | `OEM-FANUC-04 §4.2` | `OEM-FANUC-04 §4.2` | PASS | PASS | 1.79 |
| V04 | Hinglish | `spindle jaam ho gaya hai greasing nahi mil rahi shayad bearing kharab hai` | `OEM-FANUC-04 §4.2` | `OEM-FANUC-04 §4.2` | PASS | PASS | 1.62 |
| V05 | Tenglish | `coolant pressure takkuva undi thanni raavatledu filter choodu` | `OEM-FANUC-04 §4.1` | `OEM-FANUC-04 §4.1` | PASS | PASS | 2.03 |
| V06 | Hinglish | `paani ka pressure kam dikha raha hai pump mein hawa lag rahi hai` | `OEM-FANUC-04 §4.1` | `OEM-FANUC-04 §4.1` | PASS | PASS | 1.79 |
| V07 | Hinglish | `spindle thanda hai bilkul vibration nahi hai lagta hai PT100 sensor taar toota hai` | `OEM-FANUC-04 §4.3` | `OEM-FANUC-04 §4.3` | PASS | PASS | 1.52 |
| V08 | Tenglish | `body challaga undi kaani alarm vasthundi PT100 wire cut ayyindemo choodu` | `OEM-FANUC-04 §4.3` | `OEM-FANUC-04 §4.3` | PASS | PASS | 1.5 |
| V09 | Hinglish | `415V bijli band kaise karein main switch par taala lagane ka suraksha niyam batao` | `SOP-LOTO-01 §2.1` | `SOP-LOTO-01 §2.1` | PASS | PASS | 1.42 |
| V10 | Tenglish | `current aapesi 415V main switch lockout tag chesi multimeter test ela cheyyali` | `SOP-LOTO-01 §2.1` | `SOP-LOTO-01 §2.1` | PASS | PASS | 1.57 |
| V11 | Hinglish | `pehle VMC-04 mein ticket 88 mein kya hua tha purana log dikhao` | `HIST-TKT-88 §Log-88` | `HIST-TKT-88 §Log-88` | PASS | PASS | 1.53 |
| V12 | Hinglish | `CNC-02 Siemens 828D mein 24V servo relay trip ho raha hai 25201 alarm` | `OEM-SIEMENS-828D §6.4` | `OEM-SIEMENS-828D §6.4` | PASS | PASS | 1.47 |
| V13 | Tenglish | `LATHE-01 hydraulic chuck pressure padipothundi tel leak avuthundi seal kit choodu` | `OEM-LATHE-01 §3.2` | `OEM-LATHE-01 §3.2` | PASS | PASS | 1.44 |
| V14 | Hinglish | `COMP-01 compressor bahut garam chal raha hai cooling fan aur oil level check karo` | `OEM-COMP-01 §5.1` | `OEM-COMP-01 §5.1` | PASS | PASS | 1.46 |

## 3. Two-Phase Safety Gate & CMMS Resilience Verification

| Check | Status |
| --- | --- |
| Propose draft leaves SQLite + CMMS untouched | PASS |
| Barge-in cancel clears draft with zero DB mutation | PASS |
| Unconfirmed commit blocked cleanly | PASS |
| Confirmed commit + CMMS sandbox sync (CMMS-WO-1001) | PASS |
| CMMS timeout preserves local commit as QUEUED_RETRY | PASS |

## 4. Reproducibility & Honest Scope Boundary

- **Deterministic Tool & DB Coverage (Verified Above):** All 14 vernacular retrieval metrics, latency figures, SQLite WAL mutations, CMMS sandbox work-order + inventory mirror writes, and timeout `QUEUED_RETRY` degradation checks are measured locally without mocking SQLite.
- **Live Acoustic Session Boundary:** Real microphone room-noise (`75 dB` / `85 dB` CNC simulator) and live voice Gemini barge-in depend on `GEMINI_API_KEY` or `LIVE_PROVIDER=vertex` credentials and are verified manually in the browser HUD.

```bash
cd backend
python -m tests.test_vernacular_field_bench
```
