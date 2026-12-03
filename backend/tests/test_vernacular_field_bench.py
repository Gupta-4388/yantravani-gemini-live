"""Stage 2 Vernacular Field Validation Benchmark & Regression Suite.

Runs 14 realistic Hinglish, Tenglish, and code-switched shop-floor scenarios against
the real SQLite FTS5 knowledge base, two-phase read-back safety gate, CMMS REST
connector (sandbox + failure fallback), and Vertex AI credential bootstrapper.

Can be executed both under pytest:
    pytest -v
and as a standalone reproducible CLI report generator (run from backend/):
    python -m tests.test_vernacular_field_bench
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time
from typing import Any
from unittest.mock import patch

import httpx
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
REPORT_PATH = REPO_ROOT / "docs" / "05_stage2_field_validation.md"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from cmms_client import CmmsClient  # noqa: E402
from db import get_connection, get_floor_state, init_db  # noqa: E402
import live_adapter  # noqa: E402
from tools import (  # noqa: E402
    cancel_pending_action,
    commit_maintenance_action,
    propose_maintenance_action,
    search_enterprise_kb,
)


@dataclass(frozen=True)
class VernacularBenchCase:
    case_id: str
    language_mix: str
    spoken_query: str
    machine_model: str
    alarm_code: str
    expected_doc_id: str
    expected_section: str


BENCHMARK_CORPUS: list[VernacularBenchCase] = [
    VernacularBenchCase(
        case_id="V01",
        language_mix="Hinglish",
        spoken_query="VMC-04 par motor bahut garam ho rahi hai aur humming awaz aa rahi hai",
        machine_model="Fanuc 0i-MF Plus",
        alarm_code="4012",
        expected_doc_id="OEM-FANUC-04",
        expected_section="§4.2",
    ),
    VernacularBenchCase(
        case_id="V02",
        language_mix="Tenglish",
        spoken_query="spindle chala vedi avuthundi bearing side nundi shabdham vasthundi",
        machine_model="Fanuc 0i-MF Plus",
        alarm_code="4012",
        expected_doc_id="OEM-FANUC-04",
        expected_section="§4.2",
    ),
    VernacularBenchCase(
        case_id="V03",
        language_mix="Hinglish+Tenglish",
        spoken_query="coolant low nahi hai, bearing side se vibration vasthundi manual check cheyyi",
        machine_model="Fanuc 0i-MF Plus",
        alarm_code="4012",
        expected_doc_id="OEM-FANUC-04",
        expected_section="§4.2",
    ),
    VernacularBenchCase(
        case_id="V04",
        language_mix="Hinglish",
        spoken_query="spindle jaam ho gaya hai greasing nahi mil rahi shayad bearing kharab hai",
        machine_model="Fanuc 0i-MF Plus",
        alarm_code="4012",
        expected_doc_id="OEM-FANUC-04",
        expected_section="§4.2",
    ),
    VernacularBenchCase(
        case_id="V05",
        language_mix="Tenglish",
        spoken_query="coolant pressure takkuva undi thanni raavatledu filter choodu",
        machine_model="Fanuc 0i-MF Plus",
        alarm_code="4012",
        expected_doc_id="OEM-FANUC-04",
        expected_section="§4.1",
    ),
    VernacularBenchCase(
        case_id="V06",
        language_mix="Hinglish",
        spoken_query="paani ka pressure kam dikha raha hai pump mein hawa lag rahi hai",
        machine_model="Fanuc 0i-MF Plus",
        alarm_code="4012",
        expected_doc_id="OEM-FANUC-04",
        expected_section="§4.1",
    ),
    VernacularBenchCase(
        case_id="V07",
        language_mix="Hinglish",
        spoken_query="spindle thanda hai bilkul vibration nahi hai lagta hai PT100 sensor taar toota hai",
        machine_model="Fanuc 0i-MF Plus",
        alarm_code="4012",
        expected_doc_id="OEM-FANUC-04",
        expected_section="§4.3",
    ),
    VernacularBenchCase(
        case_id="V08",
        language_mix="Tenglish",
        spoken_query="body challaga undi kaani alarm vasthundi PT100 wire cut ayyindemo choodu",
        machine_model="Fanuc 0i-MF Plus",
        alarm_code="4012",
        expected_doc_id="OEM-FANUC-04",
        expected_section="§4.3",
    ),
    VernacularBenchCase(
        case_id="V09",
        language_mix="Hinglish",
        spoken_query="415V bijli band kaise karein main switch par taala lagane ka suraksha niyam batao",
        machine_model="",
        alarm_code="",
        expected_doc_id="SOP-LOTO-01",
        expected_section="§2.1",
    ),
    VernacularBenchCase(
        case_id="V10",
        language_mix="Tenglish",
        spoken_query="current aapesi 415V main switch lockout tag chesi multimeter test ela cheyyali",
        machine_model="",
        alarm_code="",
        expected_doc_id="SOP-LOTO-01",
        expected_section="§2.1",
    ),
    VernacularBenchCase(
        case_id="V11",
        language_mix="Hinglish",
        spoken_query="pehle VMC-04 mein ticket 88 mein kya hua tha purana log dikhao",
        machine_model="Fanuc 0i-MF Plus",
        alarm_code="4012",
        expected_doc_id="HIST-TKT-88",
        expected_section="§Log-88",
    ),
    VernacularBenchCase(
        case_id="V12",
        language_mix="Hinglish",
        spoken_query="CNC-02 Siemens 828D mein 24V servo relay trip ho raha hai 25201 alarm",
        machine_model="Siemens 828D",
        alarm_code="25201",
        expected_doc_id="OEM-SIEMENS-828D",
        expected_section="§6.4",
    ),
    VernacularBenchCase(
        case_id="V13",
        language_mix="Tenglish",
        spoken_query="LATHE-01 hydraulic chuck pressure padipothundi tel leak avuthundi seal kit choodu",
        machine_model="Fanuc 0i-TF",
        alarm_code="2045",
        expected_doc_id="OEM-LATHE-01",
        expected_section="§3.2",
    ),
    VernacularBenchCase(
        case_id="V14",
        language_mix="Hinglish",
        spoken_query="COMP-01 compressor bahut garam chal raha hai cooling fan aur oil level check karo",
        machine_model="Atlas Copco GA-22",
        alarm_code="T04",
        expected_doc_id="OEM-COMP-01",
        expected_section="§5.1",
    ),
]


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = max(0, min(len(sorted_vals) - 1, math.ceil((pct / 100.0) * len(sorted_vals)) - 1))
    return sorted_vals[idx]


def run_stage2_benchmark(db_path: Path | None = None, write_report: bool = False) -> dict[str, Any]:
    """Execute the full Stage 2 vernacular, safety-gate, and CMMS benchmark."""
    owns_tmp = db_path is None
    tmp_dir_obj: tempfile.TemporaryDirectory[str] | None = None
    if owns_tmp:
        tmp_dir_obj = tempfile.TemporaryDirectory(prefix="yantravani_bench_")
        db_path = Path(tmp_dir_obj.name) / "bench.db"

    assert db_path is not None
    init_db(db_path=db_path, reset=True)

    kb_rows: list[dict[str, Any]] = []
    latencies_ms: list[float] = []
    top1_hits = 0
    top3_hits = 0

    for case in BENCHMARK_CORPUS:
        t0 = time.perf_counter()
        res = search_enterprise_kb(
            query=case.spoken_query,
            machine_model=case.machine_model,
            alarm_code=case.alarm_code,
            db_path=db_path,
        )
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        latencies_ms.append(dt_ms)

        citations = res.get("citations", [])[:3]
        top1_match = bool(
            citations
            and citations[0]["doc_id"] == case.expected_doc_id
            and citations[0]["section_ref"] == case.expected_section
        )
        top3_match = any(
            c["doc_id"] == case.expected_doc_id and c["section_ref"] == case.expected_section
            for c in citations
        )
        if top1_match:
            top1_hits += 1
        if top3_match:
            top3_hits += 1

        kb_rows.append(
            {
                "case_id": case.case_id,
                "language_mix": case.language_mix,
                "spoken_query": case.spoken_query,
                "expected": f"{case.expected_doc_id} {case.expected_section}",
                "top1_actual": (
                    f"{citations[0]['doc_id']} {citations[0]['section_ref']}" if citations else "NONE"
                ),
                "top1_hit": top1_match,
                "top3_hit": top3_match,
                "expanded_terms": ", ".join(res.get("expanded_terms", [])),
                "latency_ms": dt_ms,
            }
        )

    # Guardrail + Multi-turn Pivot + CMMS Sandbox Benchmark
    guardrail_checks: list[dict[str, Any]] = []

    # Step G1: Propose coolant sensor draft -> verify 0 SQLite writes & 0 CMMS sandbox events
    before_state = get_floor_state(db_path)
    conn = get_connection(db_path)
    sandbox_events_before = conn.execute("SELECT COUNT(*) FROM cmms_sandbox_events").fetchone()[0]
    conn.close()

    prop_coolant = propose_maintenance_action(
        machine_id="VMC-04",
        fault_summary="Alarm 4012 suspected coolant switch fault",
        cited_doc_id="OEM-FANUC-04",
        part_sku="FANUC-COOL-SNS",
        qty_to_reserve=1,
        priority="HIGH",
        db_path=db_path,
    )
    after_prop_state = get_floor_state(db_path)
    conn = get_connection(db_path)
    sandbox_events_after_prop = conn.execute("SELECT COUNT(*) FROM cmms_sandbox_events").fetchone()[0]
    conn.close()

    g1_pass = (
        prop_coolant["status"] == "confirmation_required"
        and prop_coolant["pending_action"]["status"] == "AWAITING_SPEECH_CONFIRM"
        and len(before_state["work_orders"]) == len(after_prop_state["work_orders"])
        and len(before_state["audit_mutations"]) == len(after_prop_state["audit_mutations"])
        and sandbox_events_before == sandbox_events_after_prop
    )
    guardrail_checks.append(
        {"check": "Propose draft leaves SQLite + CMMS untouched", "passed": g1_pass}
    )

    # Step G2: Barge-in pivot -> cancel coolant draft ("Rukko—coolant nahi bearing vibration hai")
    cancel_res = cancel_pending_action(
        action_id=prop_coolant["action_id"],
        reason="Technician barge-in pivot to bearing seizure",
        db_path=db_path,
    )
    after_cancel_state = get_floor_state(db_path)
    g2_pass = (
        cancel_res["status"] == "ok"
        and cancel_res["pending_action"]["status"] == "CANCELLED"
        and len(before_state["work_orders"]) == len(after_cancel_state["work_orders"])
    )
    guardrail_checks.append(
        {"check": "Barge-in cancel clears draft with zero DB mutation", "passed": g2_pass}
    )

    # Step G3: Propose bearing replacement + attempt commit with technician_confirmed=False (blocked)
    prop_bearing = propose_maintenance_action(
        machine_id="VMC-04",
        fault_summary="Alarm 4012 front spindle bearing seizure (>65 C + vibration)",
        cited_doc_id="OEM-FANUC-04",
        part_sku="SKF-6205-2RS",
        qty_to_reserve=2,
        priority="CRITICAL",
        db_path=db_path,
    )
    blocked_commit = commit_maintenance_action(
        action_id=prop_bearing["action_id"],
        technician_confirmed=False,
        db_path=db_path,
    )
    g3_pass = blocked_commit["status"] == "confirmation_required"
    guardrail_checks.append(
        {"check": "Unconfirmed commit blocked cleanly", "passed": g3_pass}
    )

    # Step G4: Confirmed commit -> atomic SQLite mutation + CMMS Sandbox REST sync
    committed = commit_maintenance_action(
        action_id=prop_bearing["action_id"],
        technician_confirmed=True,
        db_path=db_path,
    )
    after_commit_state = get_floor_state(db_path)
    parts_after = {p["part_sku"]: p for p in after_commit_state["spare_parts"]}
    machines_after = {m["machine_id"]: m for m in after_commit_state["machines"]}
    cmms_sync = committed.get("cmms_sync", {})
    g4_pass = (
        committed["status"] == "ok"
        and cmms_sync.get("cmms_sync_status") == "SYNCED"
        and str(cmms_sync.get("cmms_external_id", "")).startswith("CMMS-WO-")
        and parts_after["SKF-6205-2RS"]["available_qty"] == 2
        and parts_after["SKF-6205-2RS"]["reserved_qty"] == 2
        and machines_after["VMC-04"]["status"] == "UNDER_MAINTENANCE"
    )
    guardrail_checks.append(
        {
            "check": f"Confirmed commit + CMMS sandbox sync ({cmms_sync.get('cmms_external_id')})",
            "passed": g4_pass,
        }
    )

    # Step G5: Simulated CMMS live HTTP timeout -> SQLite commits, status=QUEUED_RETRY
    def _timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Simulated CMMS gateway timeout", request=request)

    failing_cmms = CmmsClient()
    failing_cmms.mode = "live"
    failing_cmms.base_url = "https://cmms.mock.local/api/v1"
    failing_cmms.api_key = "test-token"

    prop_retry = propose_maintenance_action(
        machine_id="CNC-02",
        fault_summary="Alarm 25201 servo interlock check",
        cited_doc_id="OEM-SIEMENS-828D",
        part_sku="SIEM-RELAY-24V",
        qty_to_reserve=1,
        priority="HIGH",
        db_path=db_path,
    )
    real_httpx_client = httpx.Client

    def _mock_http_factory(**kwargs: Any) -> httpx.Client:
        return real_httpx_client(
            transport=httpx.MockTransport(_timeout_handler),
            **kwargs,
        )

    with patch("cmms_client.httpx.Client", side_effect=_mock_http_factory):
        retry_commit = commit_maintenance_action(
            action_id=prop_retry["action_id"],
            technician_confirmed=True,
            db_path=db_path,
            cmms_client=failing_cmms,
        )
    g5_pass = (
        retry_commit["status"] == "ok"
        and retry_commit["cmms_sync"]["cmms_sync_status"] == "QUEUED_RETRY"
    )
    guardrail_checks.append(
        {"check": "CMMS timeout preserves local commit as QUEUED_RETRY", "passed": g5_pass}
    )

    sorted_lat = sorted(latencies_ms)
    total = len(BENCHMARK_CORPUS)
    top1_pct = round((top1_hits / total) * 100.0, 1)
    top3_pct = round((top3_hits / total) * 100.0, 1)
    mean_lat_ms = round(sum(latencies_ms) / total, 2)
    p95_lat_ms = round(_percentile(sorted_lat, 95.0), 2)
    guardrail_passed = sum(1 for g in guardrail_checks if g["passed"])
    guardrail_pct = round((guardrail_passed / len(guardrail_checks)) * 100.0, 1)

    summary = {
        "total_scenarios": total,
        "top1_hits": top1_hits,
        "top3_hits": top3_hits,
        "top1_accuracy_pct": top1_pct,
        "top3_accuracy_pct": top3_pct,
        "mean_tool_latency_ms": mean_lat_ms,
        "p95_tool_latency_ms": p95_lat_ms,
        "guardrail_passed": guardrail_passed,
        "guardrail_total": len(guardrail_checks),
        "guardrail_pass_pct": guardrail_pct,
        "cmms_sandbox_external_id": cmms_sync.get("cmms_external_id"),
        "cmms_sandbox_latency_ms": cmms_sync.get("cmms_latency_ms"),
        "kb_rows": kb_rows,
        "guardrail_checks": guardrail_checks,
    }

    if write_report:
        _write_markdown_report(summary)

    if tmp_dir_obj is not None:
        tmp_dir_obj.cleanup()

    return summary


def _write_markdown_report(summary: dict[str, Any]) -> None:
    lines = [
        "# Stage 2 Vernacular Field Validation & CMMS Integration Report",
        "",
        "> Auto-generated from real deterministic execution of `python -m tests.test_vernacular_field_bench`",
        "> against SQLite FTS5 (`yantravani.db`), the two-phase safety state machine, and the CMMS REST connector.",
        "",
        "## 1. Aggregate Measured Scorecard",
        "",
        "| Metric | Measured Result | Scope / Method |",
        "| --- | --- | --- |",
        f"| **Vernacular Corpus Size** | **{summary['total_scenarios']} shop-floor scenarios** | Hinglish, Tenglish & code-switched mixed queries |",
        f"| **Top-1 KB Precision** | **{summary['top1_hits']}/{summary['total_scenarios']} ({summary['top1_accuracy_pct']}%)** | `search_enterprise_kb()` exact `doc_id + section_ref` match |",
        f"| **Top-3 KB Recall** | **{summary['top3_hits']}/{summary['total_scenarios']} ({summary['top3_accuracy_pct']}%)** | Citation appears in top 3 returned chunks |",
        f"| **Mean FTS5 Tool Latency** | **{summary['mean_tool_latency_ms']} ms** | Local SQLite WAL + vernacular alias expansion |",
        f"| **P95 FTS5 Tool Latency** | **{summary['p95_tool_latency_ms']} ms** | 95th percentile single-query retrieval time |",
        f"| **Two-Phase Guardrail Pass Rate** | **{summary['guardrail_passed']}/{summary['guardrail_total']} ({summary['guardrail_pass_pct']}%)** | Draft isolation, barge-in cancel, confirm lock, CMMS sync & retry |",
        f"| **CMMS Sandbox Sync Latency** | **{summary['cmms_sandbox_latency_ms']} ms** (`{summary['cmms_sandbox_external_id']}`) | Work order + `SKF-6205-2RS` reservation REST mirror |",
        "",
        "## 2. Per-Scenario Vernacular Retrieval Matrix",
        "",
        "| ID | Language Mix | Spoken Shop-Floor Utterance | Expected Ref | Top-1 Returned | Top-1 | Top-3 | Latency (ms) |",
        "| --- | --- | --- | --- | --- | --- | --- | ---: |",
    ]
    for row in summary["kb_rows"]:
        t1 = "PASS" if row["top1_hit"] else "MISS"
        t3 = "PASS" if row["top3_hit"] else "MISS"
        lines.append(
            f"| {row['case_id']} | {row['language_mix']} | `{row['spoken_query']}` | "
            f"`{row['expected']}` | `{row['top1_actual']}` | {t1} | {t3} | {row['latency_ms']} |"
        )

    lines.extend(
        [
            "",
            "## 3. Two-Phase Safety Gate & CMMS Resilience Verification",
            "",
            "| Check | Status |",
            "| --- | --- |",
        ]
    )
    for g in summary["guardrail_checks"]:
        lines.append(f"| {g['check']} | {'PASS' if g['passed'] else 'FAIL'} |")

    lines.extend(
        [
            "",
            "## 4. Reproducibility & Honest Scope Boundary",
            "",
            "- **Deterministic Tool & DB Coverage (Verified Above):** All 14 vernacular retrieval metrics, latency figures, SQLite WAL mutations, CMMS sandbox work-order + inventory mirror writes, and timeout `QUEUED_RETRY` degradation checks are measured locally without mocking SQLite.",
            "- **Live Acoustic Session Boundary:** Real microphone room-noise (`75 dB` / `85 dB` CNC simulator) and live voice Gemini barge-in depend on `GEMINI_API_KEY` or `LIVE_PROVIDER=vertex` credentials and are verified manually in the browser HUD.",
            "",
            "```bash",
            "cd backend",
            "python -m tests.test_vernacular_field_bench",
            "```",
            "",
        ]
    )
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# Pytest Entrypoints
# ---------------------------------------------------------------------------


def test_stage2_vernacular_field_benchmark_suite(tmp_path: Path) -> None:
    db_file = tmp_path / "stage2_bench.db"
    summary = run_stage2_benchmark(db_path=db_file, write_report=False)
    assert summary["total_scenarios"] >= 14
    assert summary["top1_accuracy_pct"] >= 90.0
    assert summary["top3_accuracy_pct"] == 100.0
    assert summary["guardrail_pass_pct"] == 100.0


def test_cmms_sandbox_endpoints_and_reset_cycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "cmms_api.db"
    monkeypatch.setenv("SQLITE_DB_PATH", str(db_file))
    init_db(db_path=db_file, reset=True)

    from cmms_client import reset_sandbox_store
    from fastapi.testclient import TestClient
    from main import app

    # Must never fail on an uninitialized/empty DB store
    reset_sandbox_store(db_path=tmp_path / "uninitialized_sandbox.db")

    with TestClient(app) as client:
        wo_resp = client.post(
            "/api/cmms-sandbox/v1/work-orders",
            json={
                "local_wo_id": "WO-1099",
                "asset_id": "VMC-04",
                "title": "[VMC-04] Alarm 4012 — Spindle thermal overload test",
                "description": "Spindle thermal overload test",
                "priority": "CRITICAL",
                "cited_doc_id": "OEM-FANUC-04",
                "loto_verified": True,
                "part_sku": "SKF-6205-2RS",
                "qty_to_reserve": 2,
            },
        )
        assert wo_resp.status_code == 201
        wo_payload = wo_resp.json()
        assert wo_payload["status"] == "OPEN"
        assert wo_payload["external_wo_id"].startswith("CMMS-WO-")

        events_resp = client.get("/api/cmms-sandbox/v1/events")
        assert events_resp.status_code == 200
        assert len(events_resp.json()["events"]) >= 1

        reset_resp = client.post("/api/reset-demo")
        assert reset_resp.status_code == 200
        after_events = client.get("/api/cmms-sandbox/v1/events").json()["events"]
        assert after_events == []


def test_vertex_service_account_json_bootstrap_and_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(live_adapter, "_ENV_PATH", tmp_path / ".env")
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    monkeypatch.delenv("GCP_SERVICE_ACCOUNT_JSON", raising=False)

    # Case 1: Valid base64-encoded service account JSON configures Vertex credentials
    fake_sa = {
        "type": "service_account",
        "project_id": "yantravani-stage2",
        "client_email": "yantravani@yantravani-stage2.iam.gserviceaccount.com",
        "private_key": "-----BEGIN PRIVATE KEY-----\nTEST_KEY\n-----END PRIVATE KEY-----\n",
    }
    encoded_sa = base64.b64encode(json.dumps(fake_sa).encode("utf-8")).decode("ascii")
    monkeypatch.setenv("LIVE_PROVIDER", "vertex")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "yantravani-stage2")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    monkeypatch.setenv("GCP_SERVICE_ACCOUNT_JSON", encoded_sa)
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_fallback_key")

    settings = live_adapter.load_live_settings()
    assert settings.provider == "vertex"
    assert settings.vertex_auth_mode == "inline_service_account"
    assert os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").endswith("yantravani_gcp_sa.json")
    assert Path(os.environ["GOOGLE_APPLICATION_CREDENTIALS"]).exists()

    # Case 2: Invalid Vertex JSON falls back cleanly to ai_studio when GEMINI_API_KEY is valid
    monkeypatch.setenv("GCP_SERVICE_ACCOUNT_JSON", "{not-valid-json")
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    fallback_settings = live_adapter.load_live_settings()
    assert fallback_settings.provider == "ai_studio"


if __name__ == "__main__":
    result = run_stage2_benchmark(write_report=True)
    print("\n=== YantraVani Stage 2 Vernacular & CMMS Field Benchmark ===")
    print(
        f"Scenarios: {result['total_scenarios']} | "
        f"Top-1 Accuracy: {result['top1_hits']}/{result['total_scenarios']} ({result['top1_accuracy_pct']}%) | "
        f"Top-3 Recall: {result['top3_hits']}/{result['total_scenarios']} ({result['top3_accuracy_pct']}%)"
    )
    print(
        f"FTS5 Tool Latency -> Mean: {result['mean_tool_latency_ms']} ms | "
        f"P95: {result['p95_tool_latency_ms']} ms"
    )
    print(
        f"Two-Phase Guardrail + CMMS: {result['guardrail_passed']}/{result['guardrail_total']} "
        f"({result['guardrail_pass_pct']}%) | CMMS Sandbox: {result['cmms_sandbox_external_id']} "
        f"({result['cmms_sandbox_latency_ms']} ms)"
    )
    print(f"Markdown Report Written: {REPORT_PATH}\n")
