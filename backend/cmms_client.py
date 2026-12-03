from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from db import get_connection, utc_now_iso

logger = logging.getLogger("yantravani.cmms")

cmms_sandbox_router = APIRouter(prefix="/api/cmms-sandbox/v1", tags=["CMMS Sandbox"])


class CmmsWorkOrderRequest(BaseModel):
    local_wo_id: str
    asset_id: str
    title: str
    description: str
    priority: str = "CRITICAL"
    cited_doc_id: str
    loto_verified: bool = True
    part_sku: str | None = None
    qty_to_reserve: int = 0


class CmmsReserveRequest(BaseModel):
    external_wo_id: str
    part_sku: str
    quantity: int = Field(gt=0)
    asset_id: str


def resolve_cmms_mode() -> str:
    raw = os.getenv("CMMS_MODE", "sandbox").strip().lower()
    return "live" if raw == "live" else "sandbox"


def get_cmms_info() -> dict[str, str]:
    mode = resolve_cmms_mode()
    return {
        "cmms_mode": mode,
        "cmms_endpoint": os.getenv("CMMS_BASE_URL", "/api/cmms-sandbox/v1").strip()
        if mode == "live"
        else "/api/cmms-sandbox/v1",
    }


def _next_sandbox_wo_id(conn) -> str:
    rows = conn.execute("SELECT external_wo_id FROM cmms_sandbox_orders;").fetchall()
    max_num = 1000
    for r in rows:
        match = re.search(r"(\d+)$", r["external_wo_id"])
        if match:
            max_num = max(max_num, int(match.group(1)))
    return f"CMMS-WO-{max_num + 1}"


def _log_sandbox_event(
    conn,
    endpoint: str,
    method: str,
    http_status: int,
    request_payload: dict[str, Any],
    response_payload: dict[str, Any],
    latency_ms: int,
) -> None:
    conn.execute(
        """
        INSERT INTO cmms_sandbox_events (
            event_id, endpoint, method, http_status,
            request_json, response_json, latency_ms, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (
            f"EVT-{uuid.uuid4().hex[:8].upper()}",
            endpoint,
            method,
            http_status,
            json.dumps(request_payload, ensure_ascii=False),
            json.dumps(response_payload, ensure_ascii=False),
            latency_ms,
            utc_now_iso(),
        ),
    )


def reset_sandbox_store(
    conn: sqlite3.Connection | None = None,
    db_path: str | Path | None = None,
) -> None:
    """Safely clear CMMS sandbox orders/events without failing if empty or uninitialized."""
    owns_conn = conn is None
    target_conn = conn
    if owns_conn:
        try:
            target_conn = get_connection(db_path)
        except Exception as exc:
            logger.debug("Skipping CMMS sandbox reset on uninitialized store: %s", exc)
            return

    assert target_conn is not None
    try:
        existing_tables = {
            row["name"]
            for row in target_conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('cmms_sandbox_events', 'cmms_sandbox_orders');"
            ).fetchall()
        }
        if "cmms_sandbox_events" in existing_tables:
            target_conn.execute("DELETE FROM cmms_sandbox_events;")
        if "cmms_sandbox_orders" in existing_tables:
            target_conn.execute("DELETE FROM cmms_sandbox_orders;")
        if owns_conn:
            target_conn.commit()
    except sqlite3.OperationalError as exc:
        logger.debug("CMMS sandbox tables not ready during reset: %s", exc)
    finally:
        if owns_conn:
            target_conn.close()


def sandbox_create_work_order(
    payload: CmmsWorkOrderRequest,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Persist a MaintainX/UpKeep-style work order into the local CMMS sandbox store."""
    t0 = time.perf_counter()
    conn = get_connection(db_path)
    try:
        external_wo_id = _next_sandbox_wo_id(conn)
        now = utc_now_iso()
        conn.execute(
            """
            INSERT INTO cmms_sandbox_orders (
                external_wo_id, local_wo_id, machine_id, fault_summary,
                priority, cited_doc_id, loto_verified, part_sku, reserved_qty, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                external_wo_id,
                payload.local_wo_id,
                payload.asset_id,
                payload.description,
                payload.priority,
                payload.cited_doc_id,
                1 if payload.loto_verified else 0,
                payload.part_sku,
                payload.qty_to_reserve,
                "OPEN",
                now,
            ),
        )
        latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
        resp = {
            "external_wo_id": external_wo_id,
            "local_wo_id": payload.local_wo_id,
            "asset_id": payload.asset_id,
            "status": "OPEN",
            "priority": payload.priority,
            "loto_verified": payload.loto_verified,
            "created_at": now,
        }
        _log_sandbox_event(
            conn,
            "/api/cmms-sandbox/v1/work-orders",
            "POST",
            201,
            payload.model_dump(),
            resp,
            latency_ms,
        )
        conn.commit()
        return resp
    finally:
        conn.close()


def sandbox_reserve_inventory(
    payload: CmmsReserveRequest,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Record a part-reservation REST call inside the CMMS sandbox store."""
    t0 = time.perf_counter()
    conn = get_connection(db_path)
    try:
        now = utc_now_iso()
        res_id = f"CMMS-RSV-{uuid.uuid4().hex[:6].upper()}"
        latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
        resp = {
            "reservation_id": res_id,
            "external_wo_id": payload.external_wo_id,
            "part_sku": payload.part_sku,
            "qty_reserved": payload.quantity,
            "asset_id": payload.asset_id,
            "status": "RESERVED",
            "created_at": now,
        }
        _log_sandbox_event(
            conn,
            "/api/cmms-sandbox/v1/inventory/reserve",
            "POST",
            201,
            payload.model_dump(),
            resp,
            latency_ms,
        )
        conn.commit()
        return resp
    finally:
        conn.close()


@cmms_sandbox_router.post("/work-orders", status_code=201)
async def api_sandbox_create_work_order(payload: CmmsWorkOrderRequest) -> dict[str, Any]:
    return sandbox_create_work_order(payload)


@cmms_sandbox_router.post("/inventory/reserve", status_code=201)
async def api_sandbox_reserve_inventory(payload: CmmsReserveRequest) -> dict[str, Any]:
    return sandbox_reserve_inventory(payload)


@cmms_sandbox_router.get("/events")
async def api_sandbox_events(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
    conn = get_connection()
    try:
        orders = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM cmms_sandbox_orders ORDER BY created_at DESC, external_wo_id DESC LIMIT ?;",
                (limit,),
            ).fetchall()
        ]
        events = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM cmms_sandbox_events ORDER BY created_at DESC LIMIT ?;",
                (limit,),
            ).fetchall()
        ]
        return {"cmms_mode": resolve_cmms_mode(), "orders": orders, "events": events}
    finally:
        conn.close()


class CmmsClient:
    """Enterprise CMMS REST connector supporting live external APIs and local sandbox mode."""

    def __init__(self, timeout_sec: float = 3.0) -> None:
        self.mode = resolve_cmms_mode()
        self.base_url = os.getenv("CMMS_BASE_URL", "").strip().rstrip("/")
        self.api_key = os.getenv("CMMS_API_KEY", "").strip()
        self.timeout_sec = float(os.getenv("CMMS_TIMEOUT_SEC", str(timeout_sec)))

    def _headers(self, idempotency_key: str) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "X-Idempotency-Key": idempotency_key,
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def check_external_part_availability(self, part_sku: str) -> dict[str, Any] | None:
        """Optionally enrich spare-part lookup from live external CMMS inventory endpoint."""
        if self.mode != "live" or not self.base_url:
            return None
        try:
            with httpx.Client(timeout=self.timeout_sec) as client:
                resp = client.get(
                    f"{self.base_url}/inventory/{part_sku}",
                    headers=self._headers(f"lookup-{part_sku}"),
                )
                if resp.status_code == 200:
                    return resp.json()
        except Exception as exc:
            logger.warning("Live CMMS inventory lookup failed for %s: %s", part_sku, exc)
        return None

    def sync_work_order_and_reservation(
        self,
        *,
        local_wo_id: str,
        machine_id: str,
        fault_summary: str,
        priority: str,
        cited_doc_id: str,
        loto_verified: bool,
        part_sku: str | None = None,
        qty_to_reserve: int = 0,
        db_path: str | Path | None = None,
    ) -> dict[str, Any]:
        """Push committed work order and part reservation to configured CMMS backend.

        Never raises on external timeout or 5xx; falls back cleanly to ``QUEUED_RETRY``.
        """
        wo_req = CmmsWorkOrderRequest(
            local_wo_id=local_wo_id,
            asset_id=machine_id,
            title=f"[{machine_id}] {fault_summary[:80]}",
            description=fault_summary,
            priority=priority,
            cited_doc_id=cited_doc_id,
            loto_verified=loto_verified,
            part_sku=part_sku,
            qty_to_reserve=qty_to_reserve,
        )

        t0 = time.perf_counter()
        if self.mode == "sandbox":
            wo_resp = sandbox_create_work_order(wo_req, db_path=db_path)
            ext_id = wo_resp["external_wo_id"]
            rsv_resp = None
            if part_sku and qty_to_reserve > 0:
                rsv_req = CmmsReserveRequest(
                    external_wo_id=ext_id,
                    part_sku=part_sku,
                    quantity=qty_to_reserve,
                    asset_id=machine_id,
                )
                rsv_resp = sandbox_reserve_inventory(rsv_req, db_path=db_path)
            latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
            return {
                "cmms_sync_status": "SYNCED",
                "cmms_external_id": ext_id,
                "cmms_latency_ms": latency_ms,
                "cmms_mode": "sandbox",
                "reservation": rsv_resp,
            }

        if not self.base_url:
            logger.warning("CMMS_MODE=live set without CMMS_BASE_URL; queuing %s for retry.", local_wo_id)
            return {
                "cmms_sync_status": "QUEUED_RETRY",
                "cmms_external_id": None,
                "cmms_latency_ms": max(1, int((time.perf_counter() - t0) * 1000)),
                "cmms_mode": "live",
                "error": "CMMS_BASE_URL is not configured.",
            }

        try:
            with httpx.Client(timeout=self.timeout_sec) as client:
                wo_http = client.post(
                    f"{self.base_url}/work-orders",
                    json=wo_req.model_dump(),
                    headers=self._headers(local_wo_id),
                )
                if wo_http.status_code >= 500 or wo_http.status_code not in {200, 201}:
                    raise httpx.HTTPStatusError(
                        f"CMMS HTTP {wo_http.status_code}",
                        request=wo_http.request,
                        response=wo_http,
                    )
                wo_data = wo_http.json()
                ext_id = str(wo_data.get("external_wo_id") or wo_data.get("id") or f"EXT-{local_wo_id}")

                rsv_resp = None
                if part_sku and qty_to_reserve > 0:
                    rsv_req = CmmsReserveRequest(
                        external_wo_id=ext_id,
                        part_sku=part_sku,
                        quantity=qty_to_reserve,
                        asset_id=machine_id,
                    )
                    rsv_http = client.post(
                        f"{self.base_url}/inventory/reserve",
                        json=rsv_req.model_dump(),
                        headers=self._headers(f"{local_wo_id}-rsv"),
                    )
                    if rsv_http.status_code >= 500 or rsv_http.status_code not in {200, 201}:
                        raise httpx.HTTPStatusError(
                            f"CMMS inventory HTTP {rsv_http.status_code}",
                            request=rsv_http.request,
                            response=rsv_http,
                        )
                    rsv_resp = rsv_http.json()

                latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
                return {
                    "cmms_sync_status": "SYNCED",
                    "cmms_external_id": ext_id,
                    "cmms_latency_ms": latency_ms,
                    "cmms_mode": "live",
                    "reservation": rsv_resp,
                }
        except Exception as exc:
            latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
            logger.warning("External CMMS sync deferred (%s -> QUEUED_RETRY): %s", local_wo_id, exc)
            return {
                "cmms_sync_status": "QUEUED_RETRY",
                "cmms_external_id": None,
                "cmms_latency_ms": latency_ms,
                "cmms_mode": "live",
                "error": str(exc),
            }
