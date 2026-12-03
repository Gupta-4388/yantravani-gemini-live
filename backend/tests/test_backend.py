from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google.genai import types
from websockets.exceptions import ConnectionClosedError
from websockets.frames import Close

from db import get_connection, get_floor_state, init_db
from live_adapter import (
    DOMAIN_CUSTOM_VOCABULARY,
    SYSTEM_INSTRUCTION,
    TRANSCRIPTION_LANGUAGE_CODES,
    LiveSessionAdapter,
    build_tool_declarations,
    normalize_display_transcript,
)
from main import app, is_idle_inactivity_close, process_tool_calls
from transliterator import ControlTokenBreaker, sanitize_transcript_chunk, to_roman_script
from tools import (
    cancel_pending_action,
    check_spare_parts,
    commit_maintenance_action,
    execute_tool,
    get_machine_context,
    propose_maintenance_action,
    search_enterprise_kb,
)


@pytest.fixture()
def temp_db(tmp_path: Path) -> Path:
    db_file = tmp_path / "test_yantravani.db"
    init_db(db_path=db_file, reset=True)
    return db_file


def test_wal_mode_and_seed_data(temp_db: Path) -> None:
    conn = get_connection(temp_db)
    try:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert str(mode).lower() == "wal"
    finally:
        conn.close()

    state = get_floor_state(temp_db)
    machine_ids = {m["machine_id"]: m for m in state["machines"]}
    assert {"VMC-04", "CNC-02", "LATHE-01", "COMP-01"} <= set(machine_ids.keys())
    assert machine_ids["VMC-04"]["status"] == "ALARM"
    assert machine_ids["VMC-04"]["active_alarm_code"] == "4012"
    assert machine_ids["VMC-04"]["downtime_cost_per_hr_inr"] == 18000

    parts = {p["part_sku"]: p for p in state["spare_parts"]}
    assert parts["SKF-6205-2RS"]["bin_location"] == "Bin B-12"
    assert parts["SKF-6205-2RS"]["available_qty"] == 4
    assert parts["SKF-6205-2RS"]["unit_cost_inr"] == 4800
    assert parts["SKF-6205-2RS"]["emergency_markup_cost_inr"] == 16500
    assert "FANUC-COOL-SNS" in parts


def test_fts5_cross_lingual_hinglish_and_tenglish_retrieval(temp_db: Path) -> None:
    # Hinglish thermal + humming query should retrieve OEM-FANUC-04 p.47 §4.2
    res_hi = search_enterprise_kb(
        query="motor bahut garam ho rahi hai aur humming awaz aa rahi hai",
        machine_model="Fanuc 0i-MF Plus",
        alarm_code="4012",
        db_path=temp_db,
    )
    assert res_hi["status"] == "ok"
    assert res_hi["retryable"] is False
    doc_refs = {(c["doc_id"], c["section_ref"], c["page_ref"]) for c in res_hi["citations"]}
    assert ("OEM-FANUC-04", "§4.2", "p.47") in doc_refs

    # Tenglish thermal + sound query should also resolve to OEM-FANUC-04 §4.2
    res_te = search_enterprise_kb(
        query="spindle chala vedi avuthundi shabdham vasthundi",
        db_path=temp_db,
    )
    assert res_te["status"] == "ok"
    assert any(c["doc_id"] == "OEM-FANUC-04" and c["section_ref"] == "§4.2" for c in res_te["citations"])

    # LOTO safety search in Hinglish
    res_loto = search_enterprise_kb(query="415V suraksha lockout", db_path=temp_db)
    assert res_loto["status"] == "ok"
    assert any(c["doc_id"] == "SOP-LOTO-01" and c["section_ref"] == "§2.1" for c in res_loto["citations"])


def test_check_spare_parts_and_machine_context(temp_db: Path) -> None:
    ctx = get_machine_context("vmc-04", db_path=temp_db)
    assert ctx["status"] == "ok"
    assert ctx["machine"]["machine_id"] == "VMC-04"
    assert len(ctx["recent_work_orders"]) == 1

    parts = check_spare_parts("bearing awaz", db_path=temp_db)
    assert parts["status"] == "ok"
    assert parts["parts"][0]["part_sku"] == "SKF-6205-2RS"

    missing = get_machine_context("NON-EXISTENT", db_path=temp_db)
    assert missing["status"] == "not_found"
    assert missing["retryable"] is False


def test_two_phase_write_safety_propose_vs_commit(temp_db: Path) -> None:
    # Phase 1: propose_maintenance_action must NOT mutate stock, machines, or work_orders
    proposal, propose_events = execute_tool(
        "propose_maintenance_action",
        {
            "machine_id": "VMC-04",
            "fault_summary": "Front spindle bearing seizure under Alarm 4012",
            "cited_doc_id": "OEM-FANUC-04",
            "part_sku": "SKF-6205-2RS",
            "qty_to_reserve": 2,
            "loto_required": True,
            "priority": "CRITICAL",
        },
        db_path=temp_db,
    )
    assert proposal["status"] == "confirmation_required"
    assert proposal["retryable"] is False
    assert any(e["type"] == "pending_action" for e in propose_events)
    action_id = proposal["action_id"]

    state_after_propose = get_floor_state(temp_db)
    vmc_before = next(m for m in state_after_propose["machines"] if m["machine_id"] == "VMC-04")
    bearing_before = next(p for p in state_after_propose["spare_parts"] if p["part_sku"] == "SKF-6205-2RS")
    assert vmc_before["status"] == "ALARM"
    assert bearing_before["available_qty"] == 4
    assert bearing_before["reserved_qty"] == 0
    assert len(state_after_propose["work_orders"]) == 1  # only seeded WO-1041

    # Guardrail check: commit with technician_confirmed=False must be rejected
    blocked = commit_maintenance_action(action_id=action_id, technician_confirmed=False, db_path=temp_db)
    assert blocked["status"] == "confirmation_required"
    assert blocked["retryable"] is False

    # Phase 2: commit with technician_confirmed=True atomically mutates all 3 tables + audit_mutations
    committed, commit_events = execute_tool(
        "commit_maintenance_action",
        {"action_id": action_id, "technician_confirmed": True},
        db_path=temp_db,
    )
    assert committed["status"] == "ok"
    assert committed["retryable"] is False
    assert committed["work_order"]["wo_id"] == "WO-1042"
    assert committed["work_order"]["reserved_part_sku"] == "SKF-6205-2RS"
    assert committed["work_order"]["reserved_qty"] == 2
    assert any(e["type"] == "db_mutation" for e in commit_events)
    assert any(e["type"] == "floor_state" for e in commit_events)

    state_after_commit = get_floor_state(temp_db)
    vmc_after = next(m for m in state_after_commit["machines"] if m["machine_id"] == "VMC-04")
    bearing_after = next(p for p in state_after_commit["spare_parts"] if p["part_sku"] == "SKF-6205-2RS")
    assert vmc_after["status"] == "UNDER_MAINTENANCE"
    assert bearing_after["available_qty"] == 2
    assert bearing_after["reserved_qty"] == 2
    assert len(state_after_commit["work_orders"]) == 2
    assert len(state_after_commit["audit_mutations"]) == 3

    mut_tables = {m["table_name"]: m for m in state_after_commit["audit_mutations"]}
    assert set(mut_tables.keys()) == {"machines", "spare_parts_inventory", "work_orders"}
    assert json.loads(mut_tables["spare_parts_inventory"]["before_json"])["available_qty"] == 4
    assert json.loads(mut_tables["spare_parts_inventory"]["after_json"])["available_qty"] == 2


def test_cancel_pending_action_and_stock_validation(temp_db: Path) -> None:
    too_many = propose_maintenance_action(
        machine_id="VMC-04",
        fault_summary="Bearing overhaul",
        cited_doc_id="OEM-FANUC-04",
        part_sku="SKF-6205-2RS",
        qty_to_reserve=99,
        db_path=temp_db,
    )
    assert too_many["status"] == "error"
    assert too_many["retryable"] is False

    draft = propose_maintenance_action(
        machine_id="VMC-04",
        fault_summary="Coolant switch swap",
        cited_doc_id="OEM-FANUC-04",
        part_sku="FANUC-COOL-SNS",
        qty_to_reserve=1,
        db_path=temp_db,
    )
    cancelled = cancel_pending_action(draft["action_id"], reason="Coolant gauge is green", db_path=temp_db)
    assert cancelled["status"] == "ok"
    assert cancelled["pending_action"]["status"] == "CANCELLED"


def test_rest_api_state_and_reset_demo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "api_yantravani.db"
    monkeypatch.setenv("SQLITE_DB_PATH", str(db_file))
    init_db(db_path=db_file, reset=True)

    client = TestClient(app)
    res_state = client.get("/api/state")
    assert res_state.status_code == 200
    body = res_state.json()
    assert len(body["machines"]) == 4
    assert body["provider"]["voice"] == "Orus"

    # Mutate state then verify POST /api/reset-demo restores baseline
    draft = propose_maintenance_action(
        machine_id="VMC-04",
        fault_summary="Test bearing",
        cited_doc_id="OEM-FANUC-04",
        part_sku="SKF-6205-2RS",
        qty_to_reserve=2,
        db_path=db_file,
    )
    commit_maintenance_action(draft["action_id"], technician_confirmed=True, db_path=db_file)

    res_reset = client.post("/api/reset-demo")
    assert res_reset.status_code == 200
    reset_body = res_reset.json()
    assert reset_body["status"] == "ok"
    vmc = next(m for m in reset_body["machines"] if m["machine_id"] == "VMC-04")
    bearing = next(p for p in reset_body["spare_parts"] if p["part_sku"] == "SKF-6205-2RS")
    assert vmc["status"] == "ALARM"
    assert vmc["active_alarm_code"] == "4012"
    assert bearing["available_qty"] == 4
    assert bearing["reserved_qty"] == 0
    assert reset_body["audit_mutations"] == []
    assert [wo["wo_id"] for wo in reset_body["work_orders"]] == ["WO-1041"]

    # Calling POST /api/reset-demo a second time back-to-back must remain idempotent and 200 OK
    res_reset_twice = client.post("/api/reset-demo")
    assert res_reset_twice.status_code == 200
    twice_body = res_reset_twice.json()
    assert twice_body["status"] == "ok"
    assert len(twice_body["machines"]) == 4
    assert [wo["wo_id"] for wo in twice_body["work_orders"]] == ["WO-1041"]
    assert client.get("/api/cmms-sandbox/v1/events").json()["events"] == []

    # FTS5 index must remain intact after consecutive in-place resets
    kb_after = search_enterprise_kb(
        query="motor garam humming awaz",
        machine_model="Fanuc 0i-MF Plus",
        alarm_code="4012",
        db_path=db_file,
    )
    assert kb_after["status"] == "ok"
    assert kb_after["citations"][0]["doc_id"] == "OEM-FANUC-04"


def test_live_adapter_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    # Ensure system instruction stays plain prose (no Markdown headings or XML tags) and under 1200 tokens
    assert "#" not in SYSTEM_INSTRUCTION
    assert "<" not in SYSTEM_INSTRUCTION
    assert len(SYSTEM_INSTRUCTION.split()) < 300

    tools = build_tool_declarations()
    decl_names = [d.name for d in tools[0].function_declarations]
    assert decl_names == [
        "get_machine_context",
        "search_enterprise_kb",
        "check_spare_parts",
        "propose_maintenance_action",
        "commit_maintenance_action",
        "cancel_pending_action",
    ]

    monkeypatch.setattr("live_adapter._ENV_PATH", Path("/nonexistent/.env"))
    monkeypatch.setenv("LIVE_PROVIDER", "ai_studio")
    adapter = LiveSessionAdapter()
    cfg = adapter.build_live_config()
    assert cfg.temperature == 0.75
    assert cfg.speech_config.language_code is None
    assert cfg.speech_config.voice_config.prebuilt_voice_config.voice_name == "Orus"

    monkeypatch.setenv("LIVE_PROVIDER", "vertex")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "global")
    with pytest.raises(ValueError):
        LiveSessionAdapter()

    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    v_adapter = LiveSessionAdapter()
    v_cfg = v_adapter.build_live_config()
    assert v_cfg.speech_config.language_code == "en-IN"
    assert v_cfg.session_resumption.transparent is True
    assert v_cfg.context_window_compression.sliding_window.target_tokens == 50000


def test_transliterator_to_roman_script() -> None:
    # Malayalam phonetic rendering of VMC 04 should convert cleanly to ASCII/Latin
    mal = to_roman_script("വി എം സി 0 4")
    assert mal.isascii()
    assert "0 4" in mal

    dev = to_roman_script("अलार्म 4012")
    assert dev.isascii()
    assert "4012" in dev

    plain = "VMC-04 par Alarm 4012 aa raha hai"
    assert to_roman_script(plain) == plain


def test_control_token_stripping_and_degeneration_breaker() -> None:
    cleaned, count = sanitize_transcript_chunk(" <ctrl46> <ctrl46> VMC-04 ok <ctrl12>")
    assert count == 3
    assert "<ctrl" not in cleaned
    assert "VMC-04 ok" in cleaned

    empty_only, empty_count = sanitize_transcript_chunk("<ctrl46> <ctrl46>")
    assert empty_only == ""
    assert empty_count == 2

    breaker = ControlTokenBreaker(threshold=3)
    t1, trip1 = breaker.feed("<ctrl46>")
    t2, trip2 = breaker.feed("<ctrl46>")
    t3, trip3 = breaker.feed("<ctrl46>")
    assert (t1, t2, t3) == ("", "", "")
    assert (trip1, trip2, trip3) == (False, False, True)

    # Valid words reset control counter and do not trip
    breaker.reset()
    _, _ = breaker.feed("<ctrl46>")
    txt, tripped = breaker.feed("Bearing stock check karo")
    assert txt == "Bearing stock check karo"
    assert tripped is False


def test_cancelled_tool_call_guard() -> None:
    calls = [
        SimpleNamespace(id="call-cancelled-1", name="check_spare_parts", args={"query": "bearing"}),
        SimpleNamespace(id="call-cancelled-2", name="get_machine_context", args={"machine_id": "VMC-04"}),
        SimpleNamespace(id="call-valid-3", name="check_spare_parts", args={"query": "SKF-6205-2RS"}),
    ]
    cancelled_ids = {"call-cancelled-1"}
    in_flight_ids: set[str] = set()

    def fake_executor(name: str, args: dict) -> tuple[dict, list]:
        # Simulate barge-in cancelling call-cancelled-2 while it is in flight
        if "call-cancelled-2" in in_flight_ids:
            cancelled_ids.add("call-cancelled-2")
        return {"status": "ok", "retryable": False, "tool": name, "args": args}, []

    responses, events = asyncio.run(
        process_tool_calls(calls, cancelled_ids, in_flight_ids, executor=fake_executor)
    )
    assert [r.id for r in responses] == ["call-valid-3"]
    assert len(events) == 1
    assert events[0]["tool"] == "check_spare_parts"


def test_tenglish_bearing_barge_in_kb_retrieval(temp_db: Path) -> None:
    res = search_enterprise_kb(
        query="bearing side nundi vibration vasthundi. Manual lo bearing fault check cheyyi",
        db_path=temp_db,
    )
    assert res["status"] == "ok"
    assert res["retryable"] is False
    assert res["citations"][0]["doc_id"] == "OEM-FANUC-04"
    assert res["citations"][0]["section_ref"] == "§4.2"
    assert res["citations"][0]["page_ref"] == "p.47"
    assert {"spindle", "bearing", "vibration", "check"}.issubset(set(res["expanded_terms"]))


def test_idle_inactivity_close_detection() -> None:
    close_frame = Close(code=1008, reason="Session closed due to client inactivity")
    ws_err = ConnectionClosedError(rcvd=close_frame, sent=None)
    assert is_idle_inactivity_close(ws_err) is True

    wrapped = RuntimeError("wrapped")
    wrapped.__cause__ = RuntimeError("1008 None. Session closed due to client inactivity")
    assert is_idle_inactivity_close(wrapped) is True

    unrelated = RuntimeError("500 Internal Server Error")
    assert is_idle_inactivity_close(unrelated) is False


def test_env_key_precedence_and_audio_modality(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_env = tmp_path / ".env"
    fake_env.write_text("LIVE_PROVIDER=ai_studio\nGEMINI_API_KEY=dotenv-test-key-123\n", encoding="utf-8")
    monkeypatch.setattr("live_adapter._ENV_PATH", fake_env)
    monkeypatch.setenv("GOOGLE_API_KEY", "stale-ambient-google-key")

    adapter = LiveSessionAdapter()
    cfg = adapter.build_live_config()
    assert cfg.response_modalities == [types.Modality.AUDIO]
    assert adapter.cfg.gemini_api_key == "dotenv-test-key-123"

    client = adapter._build_client()
    assert "GOOGLE_API_KEY" not in os.environ
    assert client is not None


def test_normalize_display_transcript_and_transcription_hints(monkeypatch: pytest.MonkeyPatch) -> None:
    raw = " <ctrl46> vmc zero four pe forty twelve aur coolent low hai, s k f 6205 2rs safety lotto check"
    normalized = normalize_display_transcript(raw)
    assert "<ctrl" not in normalized
    assert "VMC-04" in normalized
    assert "4012" in normalized
    assert "coolant" in normalized
    assert "SKF-6205-2RS" in normalized
    assert "LOTO" in normalized

    # Unrelated "auto" without safety/SOP context must remain untouched
    assert normalize_display_transcript("auto component line running") == "auto component line running"
    assert normalize_display_transcript("VMC 4 alarm 401 to") == "VMC-04 alarm 4012"

    monkeypatch.setattr("live_adapter._ENV_PATH", Path("/nonexistent/.env"))
    monkeypatch.setenv("LIVE_PROVIDER", "ai_studio")
    adapter = LiveSessionAdapter()
    cfg_hints = adapter.build_live_config(include_transcription_hints=True)
    assert cfg_hints.input_audio_transcription.language_codes == TRANSCRIPTION_LANGUAGE_CODES
    assert cfg_hints.input_audio_transcription.custom_vocabulary == DOMAIN_CUSTOM_VOCABULARY

    cfg_bare = adapter.build_live_config(include_transcription_hints=False)
    assert cfg_bare.input_audio_transcription.language_codes is None
    assert cfg_bare.input_audio_transcription.custom_vocabulary is None
