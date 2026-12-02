from __future__ import annotations

import json
import re
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from cmms_client import CmmsClient
from db import get_connection, get_floor_state, utc_now_iso

VERNACULAR_ALIAS_MAP: dict[str, list[str]] = {
    # Heat / Thermal (Hinglish + Tenglish)
    "garam": ["thermal", "overheat", "temperature", "65"],
    "garmi": ["thermal", "overheat", "temperature"],
    "heat": ["thermal", "overheat", "temperature"],
    "vedi": ["thermal", "overheat", "temperature"],
    "vechaga": ["thermal", "overheat", "temperature"],
    "tapman": ["thermal", "temperature"],
    "tapa": ["thermal", "overheat"],
    "jal": ["overheat", "coil", "thermal"],
    "avuthundi": ["overheat", "alarm"],
    # Sound / Bearing / Vibration / Screech / Jam (Hinglish + Tenglish)
    "awaz": ["bearing", "humming", "vibration", "seizure", "noise"],
    "aawaz": ["bearing", "humming", "vibration", "seizure", "noise"],
    "shor": ["bearing", "humming", "vibration", "noise"],
    "shabdham": ["bearing", "humming", "vibration", "noise"],
    "chappudu": ["bearing", "humming", "vibration", "noise"],
    "nundi": ["bearing", "spindle", "front", "side"],
    "cheyyi": ["check", "inspect", "verify", "diagnose"],
    "ghunghun": ["humming", "bearing", "vibration"],
    "humming": ["humming", "bearing", "seizure", "vibration"],
    "kichkich": ["bearing", "seizure", "grinding", "screech"],
    "screech": ["bearing", "seizure", "grinding"],
    "grinding": ["grinding", "bearing", "seizure"],
    "jam": ["seizure", "bearing", "spindle"],
    "jaam": ["seizure", "bearing", "spindle"],
    "stuck": ["seizure", "bearing", "spindle"],
    "vibration": ["vibration", "bearing", "humming", "seizure", "runout"],
    "kampan": ["vibration", "bearing", "runout"],
    "aduru": ["vibration", "bearing", "humming"],
    "adhirindi": ["vibration", "bearing", "humming"],
    "katkat": ["bearing", "seizure", "chuck"],
    "bearing": ["bearing", "skf", "6205", "spindle", "seizure"],
    # False Thermal Trip / Probe / Wiring (Hinglish + Tenglish)
    "thanda": ["cool", "thermistor", "pt100", "probe", "harness"],
    "challaga": ["cool", "thermistor", "pt100", "probe", "harness"],
    "taar": ["harness", "probe", "pt100", "thermistor"],
    "wire": ["harness", "probe", "pt100", "thermistor"],
    "pt100": ["pt100", "thermistor", "probe", "harness"],
    "thermistor": ["thermistor", "pt100", "probe", "harness"],
    "toota": ["open", "broken", "harness"],
    "cut": ["open", "broken", "harness"],
    # Coolant / Oil / Pressure Drop (Hinglish + Tenglish)
    "paani": ["coolant", "flow", "pressure", "pump"],
    "pani": ["coolant", "flow", "pressure", "pump"],
    "neeru": ["coolant", "flow", "pressure", "pump"],
    "nillu": ["coolant", "flow", "pressure"],
    "tel": ["oil", "hydraulic", "grease", "coolant"],
    "takkuva": ["low", "drop", "pressure", "coolant"],
    "kam": ["low", "drop", "pressure", "coolant"],
    "low": ["low", "pressure", "drop", "coolant"],
    "drop": ["drop", "pressure", "coolant", "hydraulic"],
    "leak": ["weep", "seal", "hydraulic", "coolant"],
    "pressure": ["pressure", "coolant", "hydraulic", "bar"],
    "coolant": ["coolant", "flow", "pressure", "strainer", "pump"],
    # Faults / Trips / LOTO Lockout Safety
    "band": ["alarm", "fault", "trip", "interlock", "isolate"],
    "bandh": ["alarm", "fault", "trip", "interlock", "isolate"],
    "aapandi": ["isolate", "loto", "lockout", "415v"],
    "trip": ["overload", "interlock", "relay", "alarm"],
    "suraksha": ["loto", "lockout", "415v", "safety"],
    "safety": ["loto", "lockout", "415v", "safety"],
    "loto": ["loto", "lockout", "tagout", "415v", "multimeter"],
    "lockout": ["lockout", "loto", "415v", "breaker"],
    "current": ["415v", "loto", "voltage", "multimeter"],
    "bijli": ["415v", "loto", "voltage", "breaker"],
    "breaker": ["breaker", "415v", "loto", "isolate"],
    # Store Bin & Parts Lookup
    "bin": ["bin", "bearing", "skf", "sensor", "relay"],
    "godown": ["bin", "bearing", "skf", "spare"],
    "stock": ["bearing", "skf", "coolant", "relay"],
    "undi": ["available", "bearing", "stock"],
    "kitna": ["available", "stock", "bearing"],
}

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_NEGATION_MARKERS = {"nahi", "nhi", "ledu", "kaadu", "kadu", "illa", "mat"}
_VERNACULAR_STOPWORDS = {
    "lo", "par", "pe", "ke", "ka", "ki", "ko", "mein", "me", "hai", "nahi",
    "se", "aur", "aa", "raha", "rahi", "karo", "batao", "side", "manual",
    "wait", "stop", "check", "fault", "haan", "avunu", "vaddu", "aagandi",
    "ruko", "rukko", "cancel", "confirm", "chala", "bahut", "ee", "inka",
    "vasthundi", "avuthundi", "bilkul", "lagta", "kaani", "ayyindemo", "choodu",
}


def expand_vernacular_query(query: str, alarm_code: str | None = None) -> tuple[list[str], list[str]]:
    """Expand Hinglish/Tenglish shop-floor tokens into safe English FTS5 terms.

    Handles negated vernacular symptoms (e.g. ``coolant low nahi hai``, ``vibration nahi hai``)
    by suppressing up to two immediately preceding non-numeric symptom words.
    Returns ``(fts_terms, expanded_aliases)``.
    """
    raw_tokens = [tok.lower() for tok in _TOKEN_RE.findall(query or "")]

    # Suppress explicitly negated preceding symptom tokens (e.g. "coolant low nahi")
    filtered_tokens: list[str] = []
    for tok in raw_tokens:
        if tok in _NEGATION_MARKERS:
            popped = 0
            while filtered_tokens and popped < 2:
                prev = filtered_tokens[-1]
                if prev.isdigit() or prev in {"vmc", "cnc", "lathe", "comp"}:
                    break
                filtered_tokens.pop()
                if prev not in _VERNACULAR_STOPWORDS:
                    popped += 1
            continue
        filtered_tokens.append(tok)

    if alarm_code:
        filtered_tokens.extend(tok.lower() for tok in _TOKEN_RE.findall(alarm_code))

    fts_terms: list[str] = []
    expanded_aliases: list[str] = []
    seen_terms: set[str] = set()
    seen_aliases: set[str] = set()

    for tok in filtered_tokens:
        if len(tok) < 2 and not tok.isdigit():
            continue
        if tok not in _VERNACULAR_STOPWORDS and tok not in seen_terms:
            seen_terms.add(tok)
            fts_terms.append(tok)
        for alias in VERNACULAR_ALIAS_MAP.get(tok, []):
            if alias not in seen_aliases:
                seen_aliases.add(alias)
                expanded_aliases.append(alias)
            if alias not in seen_terms:
                seen_terms.add(alias)
                fts_terms.append(alias)

    return fts_terms, expanded_aliases


def get_machine_context(machine_id: str, db_path: str | Path | None = None) -> dict[str, Any]:
    """Return live machine health, active alarm, downtime burn rate, and recent work orders."""
    clean_id = (machine_id or "").strip().upper()
    if not clean_id:
        return {
            "status": "error",
            "retryable": False,
            "message": "machine_id is required (for example VMC-04, CNC-02, LATHE-01, COMP-01).",
        }

    conn = get_connection(db_path)
    try:
        machine = conn.execute(
            "SELECT * FROM machines WHERE UPPER(machine_id) = ?;",
            (clean_id,),
        ).fetchone()
        if machine is None:
            return {
                "status": "not_found",
                "retryable": False,
                "message": f"Machine '{clean_id}' was not found in the plant registry.",
            }

        recent_wos = [
            dict(row)
            for row in conn.execute(
                """
                SELECT wo_id, fault_summary, cited_doc_id, reserved_part_sku, reserved_qty, status, created_at
                FROM work_orders
                WHERE UPPER(machine_id) = ?
                ORDER BY created_at DESC
                LIMIT 3;
                """,
                (clean_id,),
            ).fetchall()
        ]
        return {
            "status": "ok",
            "retryable": False,
            "machine": dict(machine),
            "recent_work_orders": recent_wos,
        }
    finally:
        conn.close()


def search_enterprise_kb(
    query: str,
    machine_model: str | None = None,
    alarm_code: str | None = None,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Search English OEM manuals, LOTO SOPs, and historical tickets using FTS5 BM25 + vernacular aliases."""
    fts_terms, expanded_aliases = expand_vernacular_query(query, alarm_code)
    if not fts_terms:
        return {
            "status": "not_found",
            "retryable": False,
            "message": "Query contained no searchable terms. Ask for symptom, machine ID, or alarm code.",
            "citations": [],
        }

    # Build safe FTS5 OR expression (quoted tokens avoid '-' or syntax errors)
    match_expr = " OR ".join(f'"{term}"' for term in fts_terms[:16])

    conn = get_connection(db_path)
    try:
        sql = """
            SELECT
                kc.doc_id,
                kc.doc_title,
                kc.section_ref,
                kc.page_ref,
                kc.machine_model,
                kc.alarm_codes,
                kc.content_en,
                kc.safety_critical,
                bm25(knowledge_fts, 1.5, 1.2, 0.8, 1.0, 2.5, 1.0) AS bm25_score
            FROM knowledge_fts
            JOIN knowledge_chunks kc ON kc.id = knowledge_fts.rowid
            WHERE knowledge_fts MATCH ?
        """
        params: list[Any] = [match_expr]
        if machine_model and machine_model.strip():
            sql += " AND (kc.machine_model = 'ALL' OR LOWER(kc.machine_model) LIKE ?)"
            params.append(f"%{machine_model.strip().lower()}%")

        sql += " ORDER BY bm25_score ASC, kc.safety_critical DESC LIMIT 4;"

        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]

        # Fallback without machine_model filter if model string didn't match exact wording
        if not rows and machine_model:
            fallback_sql = """
                SELECT
                    kc.doc_id, kc.doc_title, kc.section_ref, kc.page_ref,
                    kc.machine_model, kc.alarm_codes, kc.content_en, kc.safety_critical,
                    bm25(knowledge_fts, 1.5, 1.2, 0.8, 1.0, 2.5, 1.0) AS bm25_score
                FROM knowledge_fts
                JOIN knowledge_chunks kc ON kc.id = knowledge_fts.rowid
                WHERE knowledge_fts MATCH ?
                ORDER BY bm25_score ASC, kc.safety_critical DESC
                LIMIT 4;
            """
            rows = [dict(r) for r in conn.execute(fallback_sql, (match_expr,)).fetchall()]

        if not rows:
            return {
                "status": "not_found",
                "retryable": False,
                "expanded_terms": expanded_aliases,
                "message": "No matching OEM manual or SOP sections found for those symptoms.",
                "citations": [],
            }

        citations = [
            {
                "doc_id": r["doc_id"],
                "doc_title": r["doc_title"],
                "section_ref": r["section_ref"],
                "page_ref": r["page_ref"],
                "machine_model": r["machine_model"],
                "alarm_codes": r["alarm_codes"],
                "snippet": r["content_en"],
                "safety_critical": bool(r["safety_critical"]),
            }
            for r in rows
        ]
        return {
            "status": "ok",
            "retryable": False,
            "expanded_terms": expanded_aliases,
            "citations": citations,
        }
    finally:
        conn.close()


def check_spare_parts(
    query: str,
    machine_model: str | None = None,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Check spare-part stock quantity, bin location, and internal vs emergency markup cost."""
    fts_terms, expanded_aliases = expand_vernacular_query(query)
    search_tokens = fts_terms or [tok.lower() for tok in _TOKEN_RE.findall(query or "")]

    conn = get_connection(db_path)
    try:
        all_parts = [dict(r) for r in conn.execute("SELECT * FROM spare_parts_inventory;").fetchall()]
        scored: list[tuple[int, dict[str, Any]]] = []
        for part in all_parts:
            haystack = (
                f"{part['part_sku']} {part['part_name']} {part['compatible_models']}"
            ).lower()
            score = sum(1 for tok in search_tokens if tok in haystack)
            if machine_model and machine_model.strip().lower() in part["compatible_models"].lower():
                score += 1
            if score > 0:
                scored.append((score, part))

        scored.sort(key=lambda item: (-item[0], item[1]["part_sku"]))
        matches = [item[1] for item in scored[:4]]

        if not matches:
            return {
                "status": "not_found",
                "retryable": False,
                "expanded_terms": expanded_aliases,
                "message": f"No spare parts matched '{query}'.",
                "parts": [],
            }

        cmms = CmmsClient()
        if cmms.mode == "live":
            for item in matches:
                ext = cmms.check_external_part_availability(item["part_sku"])
                if ext is not None:
                    item["cmms_live_stock"] = ext

        return {
            "status": "ok",
            "retryable": False,
            "expanded_terms": expanded_aliases,
            "parts": matches,
        }
    finally:
        conn.close()


def propose_maintenance_action(
    machine_id: str,
    fault_summary: str,
    cited_doc_id: str,
    part_sku: str | None = None,
    qty_to_reserve: int = 0,
    loto_required: bool = True,
    priority: str = "CRITICAL",
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Phase 1 write guardrail: record a pending draft awaiting spoken technician confirmation.

    Does NOT mutate ``work_orders``, ``spare_parts_inventory``, or ``machines``.
    """
    clean_machine = (machine_id or "").strip().upper()
    clean_sku = (part_sku or "").strip().upper() or None
    qty = max(0, int(qty_to_reserve or 0))
    norm_priority = (priority or "CRITICAL").strip().upper()
    if norm_priority not in {"CRITICAL", "HIGH", "MEDIUM"}:
        norm_priority = "HIGH"

    conn = get_connection(db_path)
    try:
        machine = conn.execute(
            "SELECT * FROM machines WHERE UPPER(machine_id) = ?;",
            (clean_machine,),
        ).fetchone()
        if machine is None:
            return {
                "status": "not_found",
                "retryable": False,
                "message": f"Cannot draft action: machine '{clean_machine}' does not exist.",
            }

        part_row = None
        if clean_sku and qty > 0:
            part_row = conn.execute(
                "SELECT * FROM spare_parts_inventory WHERE UPPER(part_sku) = ?;",
                (clean_sku,),
            ).fetchone()
            if part_row is None:
                return {
                    "status": "not_found",
                    "retryable": False,
                    "message": f"Cannot draft action: spare part '{clean_sku}' does not exist.",
                }
            if part_row["available_qty"] < qty:
                return {
                    "status": "error",
                    "retryable": False,
                    "message": (
                        f"Insufficient stock for {clean_sku}: requested {qty}, "
                        f"available {part_row['available_qty']} in {part_row['bin_location']}."
                    ),
                }

        action_id = f"ACT-{uuid.uuid4().hex[:6].upper()}"
        part_phrase = (
            f"reserve {qty}x {part_row['part_sku']} from {part_row['bin_location']}"
            if part_row is not None and qty > 0
            else "no spare parts reserved"
        )
        loto_phrase = "415V LOTO mandatory" if loto_required else "standard safety check"
        readback = (
            f"Mark {clean_machine} UNDER_MAINTENANCE, create {norm_priority} Work Order "
            f"(ref {cited_doc_id}), {part_phrase}, {loto_phrase}."
        )

        now = utc_now_iso()
        conn.execute(
            """
            INSERT INTO pending_actions (
                action_id, action_type, machine_id, fault_summary, cited_doc_id,
                part_sku, qty_to_reserve, loto_required, priority,
                readback_summary_en, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                action_id,
                "CREATE_WO_AND_RESERVE",
                clean_machine,
                fault_summary.strip(),
                cited_doc_id.strip(),
                clean_sku if qty > 0 else None,
                qty,
                1 if loto_required else 0,
                norm_priority,
                readback,
                "AWAITING_SPEECH_CONFIRM",
                now,
            ),
        )
        conn.commit()
        pending_row = dict(
            conn.execute("SELECT * FROM pending_actions WHERE action_id = ?;", (action_id,)).fetchone()
        )
        return {
            "status": "confirmation_required",
            "retryable": False,
            "action_id": action_id,
            "readback_summary": readback,
            "pending_action": pending_row,
            "message": (
                "Draft saved. Read back the exact machine ID, part SKU, quantity, and LOTO requirement "
                "aloud to the technician and wait for spoken confirmation before calling commit_maintenance_action."
            ),
        }
    finally:
        conn.close()


def _next_work_order_id(conn: sqlite3.Connection) -> str:
    rows = conn.execute("SELECT wo_id FROM work_orders;").fetchall()
    max_num = 1041
    for r in rows:
        match = re.search(r"(\d+)$", r["wo_id"])
        if match:
            max_num = max(max_num, int(match.group(1)))
    return f"WO-{max_num + 1}"


def commit_maintenance_action(
    action_id: str,
    technician_confirmed: bool,
    db_path: str | Path | None = None,
    cmms_client: CmmsClient | None = None,
) -> dict[str, Any]:
    """Phase 2 atomic write: execute confirmed pending action across SQLite and CMMS REST API."""
    clean_action_id = (action_id or "").strip().upper()
    if not technician_confirmed:
        return {
            "status": "confirmation_required",
            "retryable": False,
            "message": "Commit blocked: technician_confirmed must be true after spoken read-back.",
        }

    conn = get_connection(db_path)
    mutations: list[dict[str, Any]] = []
    wo_row: dict[str, Any] = {}
    wo_mut_id = ""
    draft_snapshot: dict[str, Any] = {}
    try:
        conn.execute("BEGIN IMMEDIATE;")
        draft = conn.execute(
            "SELECT * FROM pending_actions WHERE UPPER(action_id) = ?;",
            (clean_action_id,),
        ).fetchone()
        if draft is None:
            conn.rollback()
            return {
                "status": "not_found",
                "retryable": False,
                "message": f"Pending action '{clean_action_id}' was not found.",
            }
        if draft["status"] != "AWAITING_SPEECH_CONFIRM":
            conn.rollback()
            return {
                "status": "error",
                "retryable": False,
                "message": f"Pending action '{clean_action_id}' is already '{draft['status']}'.",
            }
        draft_snapshot = dict(draft)

        machine_row = conn.execute(
            "SELECT * FROM machines WHERE machine_id = ?;",
            (draft["machine_id"],),
        ).fetchone()
        if machine_row is None:
            conn.rollback()
            return {
                "status": "not_found",
                "retryable": False,
                "message": f"Machine '{draft['machine_id']}' not found during commit.",
            }

        now = utc_now_iso()
        before_machine = dict(machine_row)
        conn.execute(
            "UPDATE machines SET status = 'UNDER_MAINTENANCE', updated_at = ? WHERE machine_id = ?;",
            (now, draft["machine_id"]),
        )
        after_machine = dict(
            conn.execute("SELECT * FROM machines WHERE machine_id = ?;", (draft["machine_id"],)).fetchone()
        )
        mutations.append(
            _record_mutation(
                conn,
                now,
                "commit_maintenance_action",
                "machines",
                draft["machine_id"],
                before_machine,
                after_machine,
                draft["readback_summary_en"],
            )
        )

        if draft["part_sku"] and draft["qty_to_reserve"] > 0:
            part_row = conn.execute(
                "SELECT * FROM spare_parts_inventory WHERE part_sku = ?;",
                (draft["part_sku"],),
            ).fetchone()
            if part_row is None or part_row["available_qty"] < draft["qty_to_reserve"]:
                conn.rollback()
                return {
                    "status": "error",
                    "retryable": False,
                    "message": f"Stock changed for {draft['part_sku']}; cannot reserve {draft['qty_to_reserve']}.",
                }
            before_part = dict(part_row)
            conn.execute(
                """
                UPDATE spare_parts_inventory
                SET available_qty = available_qty - ?,
                    reserved_qty = reserved_qty + ?,
                    updated_at = ?
                WHERE part_sku = ?;
                """,
                (draft["qty_to_reserve"], draft["qty_to_reserve"], now, draft["part_sku"]),
            )
            after_part = dict(
                conn.execute(
                    "SELECT * FROM spare_parts_inventory WHERE part_sku = ?;",
                    (draft["part_sku"],),
                ).fetchone()
            )
            mutations.append(
                _record_mutation(
                    conn,
                    now,
                    "commit_maintenance_action",
                    "spare_parts_inventory",
                    draft["part_sku"],
                    before_part,
                    after_part,
                    draft["readback_summary_en"],
                )
            )

        wo_id = _next_work_order_id(conn)
        conn.execute(
            """
            INSERT INTO work_orders (
                wo_id, machine_id, fault_summary, cited_doc_id,
                reserved_part_sku, reserved_qty, loto_verified, priority, status,
                cmms_sync_status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                wo_id,
                draft["machine_id"],
                draft["fault_summary"],
                draft["cited_doc_id"],
                draft["part_sku"],
                draft["qty_to_reserve"],
                draft["loto_required"],
                draft["priority"],
                "OPEN",
                "PENDING",
                now,
            ),
        )
        wo_row = dict(conn.execute("SELECT * FROM work_orders WHERE wo_id = ?;", (wo_id,)).fetchone())
        wo_mut = _record_mutation(
            conn,
            now,
            "commit_maintenance_action",
            "work_orders",
            wo_id,
            {},
            wo_row,
            draft["readback_summary_en"],
        )
        wo_mut_id = wo_mut["mutation_id"]
        mutations.append(wo_mut)

        conn.execute(
            "UPDATE pending_actions SET status = 'COMMITTED', resolved_at = ? WHERE action_id = ?;",
            (now, clean_action_id),
        )
        conn.commit()
    except Exception as exc:
        conn.rollback()
        return {
            "status": "error",
            "retryable": False,
            "message": f"Database transaction failed: {exc}",
        }
    finally:
        conn.close()

    # Push to configured CMMS REST API after releasing SQLite write lock; degrade to QUEUED_RETRY on timeout/5xx
    client = cmms_client or CmmsClient()
    cmms_sync = client.sync_work_order_and_reservation(
        local_wo_id=wo_row["wo_id"],
        machine_id=draft_snapshot["machine_id"],
        fault_summary=draft_snapshot["fault_summary"],
        priority=draft_snapshot["priority"],
        cited_doc_id=draft_snapshot["cited_doc_id"],
        loto_verified=bool(draft_snapshot["loto_required"]),
        part_sku=draft_snapshot["part_sku"],
        qty_to_reserve=int(draft_snapshot["qty_to_reserve"] or 0),
        db_path=db_path,
    )

    conn2 = get_connection(db_path)
    try:
        conn2.execute(
            """
            UPDATE work_orders
            SET cmms_sync_status = ?, cmms_external_id = ?, cmms_latency_ms = ?
            WHERE wo_id = ?;
            """,
            (
                cmms_sync["cmms_sync_status"],
                cmms_sync.get("cmms_external_id"),
                cmms_sync.get("cmms_latency_ms"),
                wo_row["wo_id"],
            ),
        )
        wo_row = dict(conn2.execute("SELECT * FROM work_orders WHERE wo_id = ?;", (wo_row["wo_id"],)).fetchone())
        conn2.execute(
            "UPDATE audit_mutations SET after_json = ? WHERE mutation_id = ?;",
            (json.dumps(wo_row, ensure_ascii=False), wo_mut_id),
        )
        conn2.commit()
        for mut in mutations:
            if mut["mutation_id"] == wo_mut_id:
                mut["after"] = wo_row
    finally:
        conn2.close()

    ext_note = (
        f" CMMS {cmms_sync['cmms_sync_status']} ({cmms_sync['cmms_external_id']})."
        if cmms_sync.get("cmms_external_id")
        else f" CMMS status: {cmms_sync['cmms_sync_status']}."
    )
    return {
        "status": "ok",
        "retryable": False,
        "action_id": clean_action_id,
        "work_order": wo_row,
        "cmms_sync": cmms_sync,
        "mutations": mutations,
        "message": (
            f"Work Order {wo_row['wo_id']} committed and machine {draft_snapshot['machine_id']} "
            f"placed UNDER_MAINTENANCE.{ext_note}"
        ),
    }


def cancel_pending_action(
    action_id: str,
    reason: str = "Technician cancelled during read-back",
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Cancel an awaiting pending action without mutating floor tables."""
    clean_action_id = (action_id or "").strip().upper()
    conn = get_connection(db_path)
    try:
        draft = conn.execute(
            "SELECT * FROM pending_actions WHERE UPPER(action_id) = ?;",
            (clean_action_id,),
        ).fetchone()
        if draft is None:
            return {
                "status": "not_found",
                "retryable": False,
                "message": f"Pending action '{clean_action_id}' was not found.",
            }
        if draft["status"] != "AWAITING_SPEECH_CONFIRM":
            return {
                "status": "error",
                "retryable": False,
                "message": f"Pending action '{clean_action_id}' is already '{draft['status']}'.",
            }
        now = utc_now_iso()
        conn.execute(
            "UPDATE pending_actions SET status = 'CANCELLED', resolved_at = ? WHERE action_id = ?;",
            (now, clean_action_id),
        )
        conn.commit()
        updated = dict(
            conn.execute("SELECT * FROM pending_actions WHERE action_id = ?;", (clean_action_id,)).fetchone()
        )
        return {
            "status": "ok",
            "retryable": False,
            "pending_action": updated,
            "message": f"Cancelled draft {clean_action_id}: {reason}",
        }
    finally:
        conn.close()


def _record_mutation(
    conn: sqlite3.Connection,
    timestamp: str,
    tool_name: str,
    table_name: str,
    record_key: str,
    before_obj: dict[str, Any],
    after_obj: dict[str, Any],
    trigger_context: str,
) -> dict[str, Any]:
    mutation_id = f"MUT-{uuid.uuid4().hex[:8].upper()}"
    before_json = json.dumps(before_obj, ensure_ascii=False)
    after_json = json.dumps(after_obj, ensure_ascii=False)
    conn.execute(
        """
        INSERT INTO audit_mutations (
            mutation_id, timestamp, tool_name, table_name, record_key,
            before_json, after_json, trigger_context
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (mutation_id, timestamp, tool_name, table_name, record_key, before_json, after_json, trigger_context),
    )
    return {
        "mutation_id": mutation_id,
        "timestamp": timestamp,
        "tool_name": tool_name,
        "table_name": table_name,
        "record_key": record_key,
        "before": before_obj,
        "after": after_obj,
    }


def execute_tool(
    name: str,
    args: dict[str, Any],
    db_path: str | Path | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Dispatch a Gemini tool call and return ``(tool_response, hud_events)``."""
    hud_events: list[dict[str, Any]] = []
    safe_args = args or {}

    if name == "get_machine_context":
        result = get_machine_context(machine_id=str(safe_args.get("machine_id", "")), db_path=db_path)
        return result, hud_events

    if name == "search_enterprise_kb":
        result = search_enterprise_kb(
            query=str(safe_args.get("query", "")),
            machine_model=safe_args.get("machine_model"),
            alarm_code=safe_args.get("alarm_code"),
            db_path=db_path,
        )
        if result.get("citations"):
            hud_events.append(
                {
                    "type": "citation",
                    "query": safe_args.get("query", ""),
                    "expanded_terms": result.get("expanded_terms", []),
                    "citations": result["citations"],
                }
            )
        return result, hud_events

    if name == "check_spare_parts":
        result = check_spare_parts(
            query=str(safe_args.get("query", "")),
            machine_model=safe_args.get("machine_model"),
            db_path=db_path,
        )
        return result, hud_events

    if name == "propose_maintenance_action":
        result = propose_maintenance_action(
            machine_id=str(safe_args.get("machine_id", "")),
            fault_summary=str(safe_args.get("fault_summary", "")),
            cited_doc_id=str(safe_args.get("cited_doc_id", "OEM-FANUC-04")),
            part_sku=safe_args.get("part_sku"),
            qty_to_reserve=int(safe_args.get("qty_to_reserve") or 0),
            loto_required=bool(safe_args.get("loto_required", True)),
            priority=str(safe_args.get("priority") or "CRITICAL"),
            db_path=db_path,
        )
        if result.get("pending_action"):
            hud_events.append({"type": "pending_action", "pending_action": result["pending_action"]})
        return result, hud_events

    if name == "commit_maintenance_action":
        result = commit_maintenance_action(
            action_id=str(safe_args.get("action_id", "")),
            technician_confirmed=bool(safe_args.get("technician_confirmed", False)),
            db_path=db_path,
        )
        if result.get("status") == "ok":
            for mut in result.get("mutations", []):
                hud_events.append({"type": "db_mutation", "mutation": mut})
            hud_events.append({"type": "floor_state", "state": get_floor_state(db_path)})
        return result, hud_events

    if name == "cancel_pending_action":
        result = cancel_pending_action(
            action_id=str(safe_args.get("action_id", "")),
            reason=str(safe_args.get("reason", "Technician cancelled during read-back")),
            db_path=db_path,
        )
        if result.get("pending_action"):
            hud_events.append({"type": "pending_action", "pending_action": result["pending_action"]})
        return result, hud_events

    return {
        "status": "error",
        "retryable": False,
        "message": f"Unknown tool '{name}'.",
    }, hud_events
