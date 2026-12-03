from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from google.genai import errors as genai_errors
from google.genai import types
from websockets.exceptions import ConnectionClosedError, ConnectionClosedOK

from cmms_client import cmms_sandbox_router, reset_sandbox_store
from db import get_floor_state, init_db, reset_demo_db
from live_adapter import LiveSessionAdapter, normalize_display_transcript
from tools import execute_tool
from transliterator import ControlTokenBreaker, sanitize_transcript_chunk

load_dotenv(Path(__file__).with_name(".env"), override=True)

logger = logging.getLogger("yantravani")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


class _SessionResetRequired(Exception):
    """Raised when the Live API enters a <ctrlNN> degeneration loop and needs a fresh session."""


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db(reset=False)
    yield


app = FastAPI(title="YantraVani Backend", version="0.3.0", lifespan=lifespan)
app.include_router(cmms_sandbox_router)

cors_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip()
]
allow_wildcard_cors = "*" in cors_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if allow_wildcard_cors else cors_origins,
    allow_credentials=not allow_wildcard_cors,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, Any]:
    """Return service liveness and active Gemini Live provider metadata."""
    adapter = LiveSessionAdapter()
    return {"status": "ok", "service": "yantravani-backend", **adapter.info()}


@app.get("/api/state")
async def api_state() -> dict[str, Any]:
    """Hydrate initial HUD state on page load."""
    init_db(reset=False)
    adapter = LiveSessionAdapter()
    return {**get_floor_state(), "provider": adapter.info()}


@app.post("/api/reset-demo")
async def api_reset_demo() -> dict[str, Any]:
    """Atomically re-seed SQLite tables and CMMS sandbox store cleanly in place."""
    try:
        reset_demo_db()
        reset_sandbox_store()
        adapter = LiveSessionAdapter()
        return {"status": "ok", **get_floor_state(), "provider": adapter.info()}
    except Exception as exc:
        logger.exception("Failed to reset demo DB: %s", exc)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to reset demo DB: {exc}",
        ) from exc


async def _send_json(ws: WebSocket, payload: dict[str, Any]) -> None:
    await ws.send_text(json.dumps(payload, ensure_ascii=False))


def is_idle_inactivity_close(exc: BaseException) -> bool:
    """Return True when Gemini Live closed the socket due to normal 1008 client inactivity."""
    seen: set[int] = set()
    cur: BaseException | None = exc
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        msg = str(cur).lower()
        rcvd = getattr(cur, "rcvd", None)
        rcvd_code = getattr(rcvd, "code", None) if rcvd is not None else None
        code = rcvd_code if rcvd_code is not None else (
            None if isinstance(cur, (ConnectionClosedError, ConnectionClosedOK)) else getattr(cur, "code", None)
        )

        if isinstance(cur, (ConnectionClosedError, ConnectionClosedOK, genai_errors.APIError)):
            if code == 1008 or "inactivity" in msg:
                return True
        if "1008" in msg and ("inactivity" in msg or "session closed" in msg):
            return True
        cur = cur.__cause__ or cur.__context__
    return False


async def process_tool_calls(
    function_calls: list[Any],
    cancelled_ids: set[str],
    in_flight_ids: set[str] | None = None,
    executor: Callable[[str, dict[str, Any]], tuple[dict[str, Any], list[dict[str, Any]]]] = execute_tool,
) -> tuple[list[types.FunctionResponse], list[dict[str, Any]]]:
    """Execute non-cancelled tool calls and filter out any calls cancelled on barge-in."""
    responses: list[types.FunctionResponse] = []
    outbound_events: list[dict[str, Any]] = []

    for call in function_calls:
        call_id = getattr(call, "id", None)
        call_name = getattr(call, "name", "")
        call_args = dict(getattr(call, "args", None) or {})

        if call_id and call_id in cancelled_ids:
            cancelled_ids.discard(call_id)
            logger.info("Skipping pre-cancelled tool call %s (%s)", call_name, call_id)
            continue

        if call_id and in_flight_ids is not None:
            in_flight_ids.add(call_id)

        logger.info("Executing Live tool %s args=%s", call_name, call_args)
        t0 = time.perf_counter()
        try:
            result, hud_events = await asyncio.to_thread(executor, call_name, call_args)
        finally:
            if call_id and in_flight_ids is not None:
                in_flight_ids.discard(call_id)

        tool_rt_ms = max(1, int((time.perf_counter() - t0) * 1000))

        # Re-check cancellation after tool completes so cancelled responses are never sent
        if call_id and call_id in cancelled_ids:
            cancelled_ids.discard(call_id)
            logger.info("Dropping FunctionResponse for barge-in cancelled call %s (%s)", call_name, call_id)
            continue

        outbound_events.append(
            {
                "type": "tool_rt_ms",
                "tool": call_name,
                "tool_rt_ms": tool_rt_ms,
                "status": result.get("status", "ok"),
            }
        )
        outbound_events.extend(hud_events)
        responses.append(
            types.FunctionResponse(
                id=call_id,
                name=call_name,
                response=result,
            )
        )

    return responses, outbound_events


@app.websocket("/ws/live")
async def websocket_live(ws: WebSocket) -> None:
    """Bidirectional audio + HUD telemetry bridge between browser and Gemini Live API."""
    await ws.accept()
    init_db(reset=False)
    adapter = LiveSessionAdapter()

    await _send_json(ws, {"type": "floor_state", "state": get_floor_state()})

    try:
        reset_attempts = 0
        while True:
            try:
                async with adapter.connect() as session:
                    if reset_attempts == 0:
                        await _send_json(ws, {"type": "session_ready", "provider": adapter.info()})
                    else:
                        await _send_json(
                            ws,
                            {
                                "type": "session_recovered",
                                "provider": adapter.info(),
                                "message": "Control-token loop detected and cleared. Ready for next turn.",
                            },
                        )

                    metrics: dict[str, Any] = {
                        "speech_end_ts": None,
                        "last_voice_ts": None,
                        "last_mic_audio_ts": None,
                        "turn_audio_started": False,
                        "cancelled_ids": set(),
                        "in_flight_ids": set(),
                    }
                    ctrl_breaker = ControlTokenBreaker(threshold=3)

                    async def browser_to_gemini() -> None:
                        while True:
                            packet = await ws.receive()
                            if packet.get("type") == "websocket.disconnect":
                                raise WebSocketDisconnect()

                            raw_bytes = packet.get("bytes")
                            if raw_bytes is not None:
                                if not raw_bytes:
                                    continue
                                metrics["last_mic_audio_ts"] = time.perf_counter()
                                await session.send_realtime_input(
                                    audio=types.Blob(data=raw_bytes, mime_type="audio/pcm;rate=16000")
                                )
                                continue

                            raw_text = packet.get("text")
                            if raw_text is None:
                                continue

                            try:
                                msg = json.loads(raw_text)
                            except json.JSONDecodeError:
                                continue

                            msg_type = msg.get("type")
                            if msg_type == "audio" and msg.get("data"):
                                pcm_bytes = base64.b64decode(str(msg["data"]))
                                if pcm_bytes:
                                    metrics["last_mic_audio_ts"] = time.perf_counter()
                                    await session.send_realtime_input(
                                        audio=types.Blob(data=pcm_bytes, mime_type="audio/pcm;rate=16000")
                                    )
                            elif msg_type == "speech_active":
                                metrics["last_voice_ts"] = time.perf_counter()
                            elif msg_type == "speech_end":
                                metrics["speech_end_ts"] = time.perf_counter()
                                metrics["turn_audio_started"] = False
                            elif msg_type == "audio_stream_end":
                                metrics["speech_end_ts"] = time.perf_counter()
                                await session.send_realtime_input(audio_stream_end=True)
                            elif msg_type == "text" and msg.get("text"):
                                metrics["speech_end_ts"] = time.perf_counter()
                                metrics["last_voice_ts"] = metrics["speech_end_ts"]
                                metrics["turn_audio_started"] = False
                                ctrl_breaker.reset()
                                await session.send_client_content(
                                    turns=types.Content(
                                        role="user",
                                        parts=[types.Part.from_text(text=str(msg["text"]))],
                                    ),
                                    turn_complete=True,
                                )

                    async def gemini_to_browser() -> None:
                        # session.receive() stops after each turn_complete; outer loop keeps multi-turn live sessions open
                        while True:
                            received_any = False
                            async for server_msg in session.receive():
                                received_any = True
                                sc = getattr(server_msg, "server_content", None)
                                if sc is not None:
                                    if getattr(sc, "interrupted", False):
                                        metrics["turn_audio_started"] = False
                                        metrics["speech_end_ts"] = None
                                        metrics["cancelled_ids"].update(metrics["in_flight_ids"])
                                        ctrl_breaker.reset()
                                        await _send_json(ws, {"type": "barge_in", "interrupted": True})

                                    in_tr = getattr(sc, "input_transcription", None)
                                    if in_tr and (in_tr.text or in_tr.finished):
                                        now = time.perf_counter()
                                        metrics["last_voice_ts"] = now
                                        if in_tr.finished and metrics["speech_end_ts"] is None:
                                            metrics["speech_end_ts"] = now
                                        clean_in, _ = sanitize_transcript_chunk(in_tr.text or "")
                                        clean_in = normalize_display_transcript(clean_in)
                                        if clean_in or in_tr.finished:
                                            await _send_json(
                                                ws,
                                                {
                                                    "type": "transcript",
                                                    "role": "user",
                                                    "text": clean_in,
                                                    "finished": bool(in_tr.finished),
                                                },
                                            )

                                    out_tr = getattr(sc, "output_transcription", None)
                                    if out_tr and (out_tr.text or out_tr.finished):
                                        clean_out, tripped = ctrl_breaker.feed(out_tr.text or "")
                                        if tripped:
                                            logger.warning(
                                                "Control-token degeneration tripped (%d <ctrl> tokens); resetting Live session.",
                                                ctrl_breaker.ctrl_count,
                                            )
                                            await _send_json(ws, {"type": "barge_in", "interrupted": True})
                                            raise _SessionResetRequired()
                                        if clean_out or out_tr.finished:
                                            await _send_json(
                                                ws,
                                                {
                                                    "type": "transcript",
                                                    "role": "model",
                                                    "text": clean_out,
                                                    "finished": bool(out_tr.finished),
                                                },
                                            )

                                    model_turn = getattr(sc, "model_turn", None)
                                    if model_turn and getattr(model_turn, "parts", None):
                                        for part in model_turn.parts:
                                            part_text = getattr(part, "text", None)
                                            if part_text and not getattr(part, "thought", False):
                                                _, tripped = ctrl_breaker.feed(part_text)
                                                if tripped:
                                                    logger.warning(
                                                        "Control-token degeneration in model_turn (%d <ctrl> tokens); resetting Live session.",
                                                        ctrl_breaker.ctrl_count,
                                                    )
                                                    await _send_json(ws, {"type": "barge_in", "interrupted": True})
                                                    raise _SessionResetRequired()

                                            inline = getattr(part, "inline_data", None)
                                            if inline and inline.data:
                                                if not metrics["turn_audio_started"]:
                                                    ref_ts = (
                                                        metrics["speech_end_ts"]
                                                        or metrics["last_voice_ts"]
                                                        or metrics["last_mic_audio_ts"]
                                                    )
                                                    if ref_ts is not None:
                                                        latency_ms = max(1, int((time.perf_counter() - ref_ts) * 1000))
                                                        await _send_json(
                                                            ws,
                                                            {"type": "latency_ms", "first_audio_ms": latency_ms},
                                                        )
                                                    metrics["turn_audio_started"] = True
                                                await ws.send_bytes(inline.data)

                                    if getattr(sc, "turn_complete", False):
                                        metrics["turn_audio_started"] = False
                                        metrics["speech_end_ts"] = None
                                        ctrl_breaker.reset()
                                        await _send_json(ws, {"type": "turn_complete"})

                                cancellation = getattr(server_msg, "tool_call_cancellation", None)
                                if cancellation and getattr(cancellation, "ids", None):
                                    ids = list(cancellation.ids)
                                    metrics["cancelled_ids"].update(ids)
                                    await _send_json(ws, {"type": "tool_cancelled", "ids": ids})

                                tool_call = getattr(server_msg, "tool_call", None)
                                if tool_call and getattr(tool_call, "function_calls", None):
                                    responses, outbound_events = await process_tool_calls(
                                        list(tool_call.function_calls),
                                        metrics["cancelled_ids"],
                                        metrics["in_flight_ids"],
                                    )
                                    for evt in outbound_events:
                                        await _send_json(ws, evt)
                                    if responses:
                                        await session.send_tool_response(function_responses=responses)

                            if not received_any:
                                break

                    b2g = asyncio.create_task(browser_to_gemini())
                    g2b = asyncio.create_task(gemini_to_browser())
                    done, pending = await asyncio.wait({b2g, g2b}, return_when=asyncio.FIRST_COMPLETED)
                    for task in pending:
                        task.cancel()
                    for task in done:
                        exc = task.exception()
                        if exc is not None:
                            raise exc
                    break

            except _SessionResetRequired:
                reset_attempts += 1
                if reset_attempts > 3:
                    raise RuntimeError("Repeated Live API control-token degeneration; please restart session.")
                continue

    except WebSocketDisconnect:
        logger.info("Browser disconnected from /ws/live.")
    except Exception as exc:
        if is_idle_inactivity_close(exc):
            logger.info("Gemini Live session closed due to client inactivity (idle_timeout): %s", exc)
            try:
                await _send_json(ws, {"type": "session_closed", "reason": "idle_timeout"})
            except Exception:
                pass
            return
        logger.exception("Live session error: %s", exc)
        try:
            await _send_json(ws, {"type": "error", "message": str(exc)})
        except Exception:
            pass
