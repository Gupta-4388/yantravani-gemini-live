from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "yantravani.db"


def resolve_db_path(db_path: str | Path | None = None) -> Path:
    """Resolve SQLite database path from explicit argument or environment."""
    if db_path is not None:
        return Path(db_path)
    env_path = os.getenv("SQLITE_DB_PATH", "").strip()
    if env_path:
        candidate = Path(env_path)
        if not candidate.is_absolute():
            candidate = Path(__file__).resolve().parent / candidate
        return candidate
    return DEFAULT_DB_PATH


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp with second precision."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection configured with WAL mode and foreign keys."""
    resolved = resolve_db_path(db_path)
    db_dir = os.path.dirname(os.path.abspath(str(resolved)))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(str(resolved), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS machines (
    machine_id TEXT PRIMARY KEY,
    model_name TEXT NOT NULL,
    bay_location TEXT NOT NULL,
    status TEXT NOT NULL,
    active_alarm_code TEXT,
    downtime_cost_per_hr_inr INTEGER NOT NULL,
    last_service_date TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS spare_parts_inventory (
    part_sku TEXT PRIMARY KEY,
    part_name TEXT NOT NULL,
    compatible_models TEXT NOT NULL,
    bin_location TEXT NOT NULL,
    available_qty INTEGER NOT NULL,
    reserved_qty INTEGER NOT NULL DEFAULT 0,
    unit_cost_inr INTEGER NOT NULL,
    emergency_markup_cost_inr INTEGER NOT NULL,
    reorder_threshold INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT NOT NULL,
    doc_title TEXT NOT NULL,
    section_ref TEXT NOT NULL,
    page_ref TEXT NOT NULL,
    machine_model TEXT NOT NULL,
    alarm_codes TEXT NOT NULL,
    content_en TEXT NOT NULL,
    safety_critical INTEGER NOT NULL DEFAULT 0
);

CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
    doc_id,
    doc_title,
    section_ref,
    machine_model,
    alarm_codes,
    content_en,
    content='knowledge_chunks',
    content_rowid='id',
    tokenize='unicode61'
);

CREATE TABLE IF NOT EXISTS pending_actions (
    action_id TEXT PRIMARY KEY,
    action_type TEXT NOT NULL,
    machine_id TEXT NOT NULL,
    fault_summary TEXT NOT NULL,
    cited_doc_id TEXT NOT NULL,
    part_sku TEXT,
    qty_to_reserve INTEGER NOT NULL DEFAULT 0,
    loto_required INTEGER NOT NULL DEFAULT 1,
    priority TEXT NOT NULL,
    readback_summary_en TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    resolved_at TEXT,
    FOREIGN KEY (machine_id) REFERENCES machines(machine_id)
);

CREATE TABLE IF NOT EXISTS work_orders (
    wo_id TEXT PRIMARY KEY,
    machine_id TEXT NOT NULL,
    fault_summary TEXT NOT NULL,
    cited_doc_id TEXT NOT NULL,
    reserved_part_sku TEXT,
    reserved_qty INTEGER NOT NULL DEFAULT 0,
    loto_verified INTEGER NOT NULL DEFAULT 1,
    priority TEXT NOT NULL,
    status TEXT NOT NULL,
    cmms_sync_status TEXT NOT NULL DEFAULT 'PENDING',
    cmms_external_id TEXT,
    cmms_latency_ms INTEGER,
    created_at TEXT NOT NULL,
    FOREIGN KEY (machine_id) REFERENCES machines(machine_id)
);

CREATE TABLE IF NOT EXISTS cmms_sandbox_orders (
    external_wo_id TEXT PRIMARY KEY,
    local_wo_id TEXT NOT NULL,
    machine_id TEXT NOT NULL,
    fault_summary TEXT NOT NULL,
    priority TEXT NOT NULL,
    cited_doc_id TEXT NOT NULL,
    loto_verified INTEGER NOT NULL,
    part_sku TEXT,
    reserved_qty INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cmms_sandbox_events (
    event_id TEXT PRIMARY KEY,
    endpoint TEXT NOT NULL,
    method TEXT NOT NULL,
    http_status INTEGER NOT NULL,
    request_json TEXT NOT NULL,
    response_json TEXT NOT NULL,
    latency_ms INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_mutations (
    mutation_id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    table_name TEXT NOT NULL,
    record_key TEXT NOT NULL,
    before_json TEXT NOT NULL,
    after_json TEXT NOT NULL,
    trigger_context TEXT NOT NULL
);
"""


def _seed_data(conn: sqlite3.Connection) -> None:
    now = utc_now_iso()

    machines = [
        ("VMC-04", "Fanuc 0i-MF Plus / Bharat VMC-850", "Bay A · Spindle Cell", "ALARM", "4012", 18000, "2026-09-14", now),
        ("CNC-02", "Siemens 828D / Jyoti DX-200", "Bay A · Turning Line", "RUNNING", None, 12000, "2026-10-22", now),
        ("LATHE-01", "Fanuc 0i-TF / Ace Micromatic", "Bay B · Roughing Cell", "RUNNING", None, 9500, "2026-11-05", now),
        ("COMP-01", "Atlas Copco GA-22 Screw Compressor", "Utility Bay", "RUNNING", None, 14000, "2026-10-08", now),
    ]
    conn.executemany(
        """
        INSERT INTO machines (
            machine_id, model_name, bay_location, status, active_alarm_code,
            downtime_cost_per_hr_inr, last_service_date, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        machines,
    )

    parts = [
        (
            "SKF-6205-2RS",
            "SKF Deep Groove Spindle Bearing (6205-2RS)",
            "Fanuc 0i-MF Plus / Bharat VMC-850",
            "Bin B-12",
            4,
            0,
            4800,
            16500,
            2,
            now,
        ),
        (
            "FANUC-COOL-SNS",
            "Fanuc Coolant Flow & Pressure Switch (FC-24V)",
            "Fanuc 0i-MF Plus / Bharat VMC-850",
            "Bin C-04",
            3,
            0,
            3200,
            9800,
            1,
            now,
        ),
        (
            "FANUC-THERM-PT100",
            "PT100 Spindle Housing Thermal Probe",
            "Fanuc 0i-MF Plus / Bharat VMC-850",
            "Bin B-14",
            2,
            0,
            2100,
            6800,
            1,
            now,
        ),
        (
            "SIEM-RELAY-24V",
            "Siemens 24V DC Servo Interlock Relay",
            "Siemens 828D / Jyoti DX-200",
            "Bin A-08",
            6,
            0,
            1450,
            4500,
            2,
            now,
        ),
        (
            "HYD-SEAL-KIT",
            "Hydraulic Chuck Pressure Seal Kit",
            "Fanuc 0i-TF / Ace Micromatic",
            "Bin D-02",
            2,
            0,
            2900,
            8900,
            1,
            now,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO spare_parts_inventory (
            part_sku, part_name, compatible_models, bin_location,
            available_qty, reserved_qty, unit_cost_inr,
            emergency_markup_cost_inr, reorder_threshold, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        parts,
    )

    knowledge = [
        (
            "OEM-FANUC-04",
            "Fanuc 0i-MF Plus Spindle & Drive OEM Manual",
            "§4.2",
            "p.47",
            "Fanuc 0i-MF Plus / Bharat VMC-850",
            "4012, SPINDLE_OVERHEAT, BEARING_SEIZURE",
            (
                "Alarm 4012 Spindle Thermal & Bearing Overload (Secondary Mechanical Check): "
                "When coolant pressure gauge reads normal in the green band (>= 2.5 bar) yet spindle housing "
                "temperature exceeds 65 C with audible humming, grinding noise, or high vibration, "
                "suspect front spindle bearing seizure or grease starvation. Immediately stop the spindle, "
                "apply 415V Lockout-Tagout (LOTO), inspect bearing raceways, and replace matched pair "
                "SKF-6205-2RS (2 units required per spindle cartridge overhaul)."
            ),
            1,
        ),
        (
            "OEM-FANUC-04",
            "Fanuc 0i-MF Plus Spindle & Drive OEM Manual",
            "§4.1",
            "p.46",
            "Fanuc 0i-MF Plus / Bharat VMC-850",
            "4012, COOLANT_LOW, FLOW_INTERLOCK",
            (
                "Alarm 4012 Primary Coolant & Flow Interlock Check: "
                "First verify coolant sump level and inline Y-strainer mesh. If the analog coolant pressure "
                "gauge reads below 1.8 bar, bleed trapped air from the pump manifold and inspect the 24V DC "
                "coolant flow pressure switch (part SKU FANUC-COOL-SNS) before resetting the alarm."
            ),
            0,
        ),
        (
            "OEM-FANUC-04",
            "Fanuc 0i-MF Plus Spindle & Drive OEM Manual",
            "§4.3",
            "p.48",
            "Fanuc 0i-MF Plus / Bharat VMC-850",
            "4012, THERMISTOR_OPEN, PT100",
            (
                "Alarm 4012 False Thermal Trip Diagnostics: "
                "If spindle housing is cool to touch (< 40 C) and vibration is absent, measure resistance across "
                "the PT100 thermal probe (FANUC-THERM-PT100). Open circuit or > 150 ohm at ambient indicates "
                "a broken probe harness rather than mechanical bearing failure."
            ),
            0,
        ),
        (
            "SOP-LOTO-01",
            "MSME Plant Electrical & Mechanical Safety SOP",
            "§2.1",
            "p.3",
            "ALL",
            "LOTO, LOCKOUT, 415V, SAFETY",
            (
                "Mandatory 415V Lockout-Tagout (LOTO) Procedure: Before opening any spindle cartridge, "
                "drive cabinet, or coolant manifold electrical junction, isolate the 415V 3-phase main rotary "
                "disconnect, apply a personal safety padlock and red danger tag, verify zero voltage across "
                "L1-L2-L3 with a CAT-III multimeter, and wait 5 minutes for DC link capacitor discharge."
            ),
            1,
        ),
        (
            "HIST-TKT-88",
            "Historical Breakdown Log — Peenya Bay A",
            "§Log-88",
            "Ticket #88",
            "Fanuc 0i-MF Plus / Bharat VMC-850",
            "4012, VMC-04, BEARING",
            (
                "Historical Breakdown VMC-04 (2026-09-14): Shift fitter noticed Alarm 4012 and coolant trip warning. "
                "Coolant gauge was green at 2.8 bar, but spindle motor was hot with low humming vibration. "
                "Replaced 2 units of SKF-6205-2RS from Bin B-12 after LOTO; machine resumed production in 55 minutes, "
                "saving Rs 18,000/hr downtime and avoiding Rs 12,000 external OEM call-out."
            ),
            0,
        ),
        (
            "OEM-SIEMENS-828D",
            "Siemens Sinumerik 828D Turning Diagnostics Manual",
            "§6.4",
            "p.112",
            "Siemens 828D / Jyoti DX-200",
            "25201, SERVO_FAULT, RELAY_TRIP",
            (
                "Alarm 25201 Axis Servo Drive Fault & Interlock Trip: Check 24V DC control supply stability "
                "and inspect the servo enable interlock relay (SIEM-RELAY-24V) for pitted contacts or coil overheat. "
                "Follow SOP-LOTO-01 before swapping relay module in Bin A-08."
            ),
            1,
        ),
        (
            "OEM-LATHE-01",
            "Ace Micromatic Fanuc 0i-TF Hydraulic Chuck Manual",
            "§3.2",
            "p.29",
            "Fanuc 0i-TF / Ace Micromatic",
            "2045, CHUCK_PRESSURE_LOW, HYDRAULIC",
            (
                "Alarm 2045 Hydraulic Chuck Pressure Drop: Verify hydraulic power-pack pressure (target 24-28 bar). "
                "Visible oil weep around rotary union or pressure drop during clamping indicates worn O-rings; "
                "install HYD-SEAL-KIT from Bin D-02 after isolating hydraulic accumulator."
            ),
            1,
        ),
        (
            "OEM-COMP-01",
            "Atlas Copco GA-22 Screw Compressor Utility Manual",
            "§5.1",
            "p.61",
            "Atlas Copco GA-22 Screw Compressor",
            "T04, COMPRESSOR_OVERHEAT, HIGH_TEMP",
            (
                "Compressor High Element Discharge Temperature (> 105 C): Check cooling fan airflow, clean intake "
                "dust mat, and inspect thermostatic oil bypass valve. Shut down unit if oil level sight-glass is below min."
            ),
            1,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO knowledge_chunks (
            doc_id, doc_title, section_ref, page_ref,
            machine_model, alarm_codes, content_en, safety_critical
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        knowledge,
    )
    conn.execute("INSERT INTO knowledge_fts(knowledge_fts) VALUES('rebuild');")

    # Seed closed historical work order so sequential numbering begins cleanly at WO-1042
    conn.execute(
        """
        INSERT INTO work_orders (
            wo_id, machine_id, fault_summary, cited_doc_id,
            reserved_part_sku, reserved_qty, loto_verified, priority, status,
            cmms_sync_status, cmms_external_id, cmms_latency_ms, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (
            "WO-1041",
            "VMC-04",
            "Preventive spindle runout inspection and coolant strainer flush",
            "HIST-TKT-88",
            None,
            0,
            1,
            "MEDIUM",
            "CLOSED",
            "SYNCED",
            "CMMS-WO-1000",
            12,
            "2026-09-14T11:30:00Z",
        ),
    )


def _ensure_work_order_cmms_columns(conn: sqlite3.Connection) -> None:
    """Migrate existing pre-Stage-2 SQLite databases non-destructively."""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(work_orders);").fetchall()}
    if "cmms_sync_status" not in cols:
        conn.execute("ALTER TABLE work_orders ADD COLUMN cmms_sync_status TEXT NOT NULL DEFAULT 'PENDING';")
    if "cmms_external_id" not in cols:
        conn.execute("ALTER TABLE work_orders ADD COLUMN cmms_external_id TEXT;")
    if "cmms_latency_ms" not in cols:
        conn.execute("ALTER TABLE work_orders ADD COLUMN cmms_latency_ms INTEGER;")


def _reset_existing_tables(conn: sqlite3.Connection) -> None:
    """Atomically clear operational/seeded rows and re-seed baseline inside BEGIN IMMEDIATE."""
    conn.execute("BEGIN IMMEDIATE;")
    try:
        conn.execute("DELETE FROM cmms_sandbox_events;")
        conn.execute("DELETE FROM cmms_sandbox_orders;")
        conn.execute("DELETE FROM audit_mutations;")
        conn.execute("DELETE FROM work_orders;")
        conn.execute("DELETE FROM pending_actions;")
        conn.execute("DELETE FROM knowledge_chunks;")
        conn.execute("DELETE FROM spare_parts_inventory;")
        conn.execute("DELETE FROM machines;")
        has_seq = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence';"
        ).fetchone()
        if has_seq is not None:
            conn.execute("DELETE FROM sqlite_sequence WHERE name='knowledge_chunks';")
        _seed_data(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def reset_demo_db(db_path: str | Path | None = None) -> Path:
    """Reset shop-floor SQLite database atomically in place without unlinking active WAL files."""
    return init_db(db_path=db_path, reset=True)


def init_db(db_path: str | Path | None = None, reset: bool = False) -> Path:
    """Create schema if missing and seed MSME shop-floor data.

    When ``reset=True``, clears operational/catalog rows inside an atomic ``BEGIN IMMEDIATE``
    transaction and restores the deterministic demo baseline without removing active DB/WAL files.
    """
    resolved = resolve_db_path(db_path)
    conn = get_connection(resolved)
    try:
        conn.executescript(SCHEMA_SQL)
        _ensure_work_order_cmms_columns(conn)
        if reset:
            _reset_existing_tables(conn)
        else:
            existing = conn.execute("SELECT COUNT(*) FROM machines;").fetchone()[0]
            if existing == 0:
                conn.execute("BEGIN IMMEDIATE;")
                try:
                    # Re-check under write lock so concurrent startup workers do not double-seed
                    if conn.execute("SELECT COUNT(*) FROM machines;").fetchone()[0] == 0:
                        _seed_data(conn)
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise
    finally:
        conn.close()
    return resolved


def get_floor_state(db_path: str | Path | None = None) -> dict[str, Any]:
    """Return full shop-floor state for UI hydration and WebSocket broadcasts."""
    conn = get_connection(db_path)
    try:
        machines = [
            dict(row)
            for row in conn.execute("SELECT * FROM machines ORDER BY machine_id ASC;").fetchall()
        ]
        spare_parts = [
            dict(row)
            for row in conn.execute("SELECT * FROM spare_parts_inventory ORDER BY part_sku ASC;").fetchall()
        ]
        work_orders = [
            dict(row)
            for row in conn.execute("SELECT * FROM work_orders ORDER BY created_at DESC, wo_id DESC;").fetchall()
        ]
        pending_actions = [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM pending_actions ORDER BY created_at DESC LIMIT 10;"
            ).fetchall()
        ]
        audit_mutations = [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM audit_mutations ORDER BY timestamp DESC, mutation_id DESC LIMIT 25;"
            ).fetchall()
        ]
        return {
            "machines": machines,
            "spare_parts": spare_parts,
            "work_orders": work_orders,
            "pending_actions": pending_actions,
            "audit_mutations": audit_mutations,
        }
    finally:
        conn.close()
