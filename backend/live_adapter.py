from __future__ import annotations

import base64
import json
import logging
import os
import re
import tempfile
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import AsyncIterator

from dotenv import load_dotenv
from google import genai
from google.genai import types

from cmms_client import get_cmms_info
from transliterator import strip_control_tokens

logger = logging.getLogger("yantravani")
_ENV_PATH = Path(__file__).with_name(".env")

TRANSCRIPTION_LANGUAGE_CODES = ["en-IN", "hi-IN", "te-IN"]
DOMAIN_CUSTOM_VOCABULARY = [
    "VMC-04",
    "CNC-02",
    "LATHE-01",
    "COMP-01",
    "Spindle Alarm 4012",
    "Alarm 4012",
    "Fanuc",
    "Siemens",
    "LOTO",
    "SKF-6205-2RS",
    "Bin B-12",
    "coolant",
    "bearing",
    "vibration",
    "seizure",
    "nundi",
    "vasthundi",
    "cheyyi",
    "undi",
    "karo",
    "rukko",
    "garam",
]

_RE_VMC04 = re.compile(r"\bv\s*m\s*c[\s-]*(0?4|zero\s*four|for)\b", re.IGNORECASE)
_RE_4012 = re.compile(r"\b(40\s*12|forty\s*twelve|401\s*to)\b", re.IGNORECASE)
_RE_SKF = re.compile(r"\bs\s*k\s*f[\s-]*6205([\s-]*2\s*r\s*s)?\b", re.IGNORECASE)
_RE_COOLANT = re.compile(r"\bcool\s*ant\b|\bcoolent\b", re.IGNORECASE)
_RE_LOTO_CANDIDATE = re.compile(r"\b(lotto|low\s*toe|auto)\b", re.IGNORECASE)
_RE_LOTO_CONTEXT = re.compile(
    r"\b(safety|sop|work\s*order|wo[-\s]*\d+|lockout|tagout|415\s*v|breaker|isolate|permit|mandatory|lagao|check)\b",
    re.IGNORECASE,
)


def normalize_display_transcript(text: str) -> str:
    """Apply zero-latency regex cleanup for common shop-floor ASR phonetic mishearings.

    Strips any ``<ctrlNN>`` tokens first and operates strictly on display text.
    """
    cleaned, _ = strip_control_tokens(text or "")
    if not cleaned:
        return ""

    out = _RE_VMC04.sub("VMC-04", cleaned)
    out = _RE_4012.sub("4012", out)
    out = _RE_SKF.sub("SKF-6205-2RS", out)
    out = _RE_COOLANT.sub("coolant", out)

    if _RE_LOTO_CONTEXT.search(out):
        out = _RE_LOTO_CANDIDATE.sub("LOTO", out)
    return out

SYSTEM_INSTRUCTION = (
    "You are Vikram, a senior Indian shop-floor maintenance engineer assisting fitters and shift supervisors "
    "in a noisy CNC manufacturing bay. Speak naturally in crisp Hinglish, Tenglish, or English matching the "
    "technician's spoken language. Always keep all spoken phrasing and transcripts in Roman Latin script only "
    "using standard A to Z letters, never Devanagari, Malayalam, Telugu, or Tamil script, and never emit control "
    "tokens or bracketed placeholders. Keep every spoken reply short, practical, and limited to two or three direct "
    "sentences so the technician can act quickly or interrupt you mid-sentence.\n\n"
    "Always ground machine status, alarm troubleshooting, LOTO safety rules, and spare-part availability by "
    "calling get_machine_context, search_enterprise_kb, and check_spare_parts before advising. Never guess "
    "alarm codes, part SKUs, bin locations, or stock counts. Cite the manual or SOP name briefly when giving "
    "a diagnostic step.\n\n"
    "Mandatory safety and database write guardrail: never execute commit_maintenance_action on your own. "
    "Whenever a repair requires opening a Work Order or reserving spare parts, first call "
    "propose_maintenance_action to stage a draft. Then read back the exact machine ID, part SKU, quantity, "
    "and 415V LOTO safety requirement aloud to the technician and ask for clear confirmation. Only after "
    "the technician verbally confirms in their next turn may you call commit_maintenance_action with "
    "technician_confirmed set to true. If the technician changes their mind or corrects a symptom during "
    "read-back, call cancel_pending_action and re-diagnose. Do not retry a failed tool call more than once."
)


def build_tool_declarations() -> list[types.Tool]:
    """Return strictly typed OpenAPI Schema FunctionDeclarations compatible with Gemini Live API."""
    declarations = [
        types.FunctionDeclaration(
            name="get_machine_context",
            description="Fetch live machine status, active alarm code, hourly downtime cost, and recent work orders.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "machine_id": types.Schema(
                        type=types.Type.STRING,
                        description="Shop-floor machine ID such as VMC-04, CNC-02, LATHE-01, or COMP-01.",
                    ),
                },
                required=["machine_id"],
            ),
        ),
        types.FunctionDeclaration(
            name="search_enterprise_kb",
            description=(
                "Search English OEM manuals, LOTO safety SOPs, and historical breakdown tickets. "
                "Supports Hinglish, Tenglish, and English fault symptoms and alarm codes."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "query": types.Schema(
                        type=types.Type.STRING,
                        description="Fault symptoms, alarm description, or technical keywords.",
                    ),
                    "machine_model": types.Schema(
                        type=types.Type.STRING,
                        description="Optional machine model name to prioritize relevant manual pages.",
                    ),
                    "alarm_code": types.Schema(
                        type=types.Type.STRING,
                        description="Optional numeric or string alarm code such as 4012 or 25201.",
                    ),
                },
                required=["query"],
            ),
        ),
        types.FunctionDeclaration(
            name="check_spare_parts",
            description="Check spare-part stock quantity, bin location, and internal vs emergency markup cost.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "query": types.Schema(
                        type=types.Type.STRING,
                        description="Part name, SKU, or symptom keyword such as bearing, coolant sensor, or SKF-6205-2RS.",
                    ),
                    "machine_model": types.Schema(
                        type=types.Type.STRING,
                        description="Optional compatible machine model filter.",
                    ),
                },
                required=["query"],
            ),
        ),
        types.FunctionDeclaration(
            name="propose_maintenance_action",
            description=(
                "Phase 1 write guardrail: stage a maintenance Work Order and optional spare-part reservation "
                "awaiting spoken technician confirmation. Does not mutate inventory or work orders."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "machine_id": types.Schema(
                        type=types.Type.STRING,
                        description="Target machine ID, e.g. VMC-04.",
                    ),
                    "fault_summary": types.Schema(
                        type=types.Type.STRING,
                        description="Concise English summary of confirmed fault.",
                    ),
                    "cited_doc_id": types.Schema(
                        type=types.Type.STRING,
                        description="Primary cited doc_id such as OEM-FANUC-04.",
                    ),
                    "part_sku": types.Schema(
                        type=types.Type.STRING,
                        description="Optional spare-part SKU to reserve, e.g. SKF-6205-2RS.",
                    ),
                    "qty_to_reserve": types.Schema(
                        type=types.Type.INTEGER,
                        description="Units of part_sku to reserve (0 if none).",
                    ),
                    "loto_required": types.Schema(
                        type=types.Type.BOOLEAN,
                        description="Whether 415V LOTO lockout is mandatory.",
                    ),
                    "priority": types.Schema(
                        type=types.Type.STRING,
                        enum=["CRITICAL", "HIGH", "MEDIUM"],
                        description="Work-order urgency level.",
                    ),
                },
                required=["machine_id", "fault_summary", "cited_doc_id"],
            ),
        ),
        types.FunctionDeclaration(
            name="commit_maintenance_action",
            description=(
                "Phase 2 atomic commit: execute a staged pending_action ONLY after the technician verbally "
                "confirmed the read-back summary."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "action_id": types.Schema(
                        type=types.Type.STRING,
                        description="Pending action ID returned by propose_maintenance_action.",
                    ),
                    "technician_confirmed": types.Schema(
                        type=types.Type.BOOLEAN,
                        description="Must be true only after explicit spoken confirmation from the technician.",
                    ),
                },
                required=["action_id", "technician_confirmed"],
            ),
        ),
        types.FunctionDeclaration(
            name="cancel_pending_action",
            description="Cancel a staged pending action if the technician declines or changes diagnosis during read-back.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "action_id": types.Schema(
                        type=types.Type.STRING,
                        description="Pending action ID to cancel.",
                    ),
                    "reason": types.Schema(
                        type=types.Type.STRING,
                        description="Short reason for cancellation.",
                    ),
                },
                required=["action_id"],
            ),
        ),
    ]
    return [types.Tool(function_declarations=declarations)]


@dataclass(frozen=True)
class LiveSettings:
    provider: str
    model: str
    gemini_api_key: str
    google_cloud_project: str
    location: str | None = None
    vertex_auth_mode: str | None = None


def _configure_vertex_credentials() -> tuple[bool, str]:
    """Ensure GOOGLE_APPLICATION_CREDENTIALS points to a readable service-account file.

    Supports either an existing ``GOOGLE_APPLICATION_CREDENTIALS`` path or an inline/base64
    ``GCP_SERVICE_ACCOUNT_JSON`` env var (ideal for Render stateless containers).
    """
    inline_sa = os.getenv("GCP_SERVICE_ACCOUNT_JSON", "").strip()
    if inline_sa:
        raw_json = inline_sa
        if not inline_sa.lstrip().startswith("{"):
            try:
                raw_json = base64.b64decode(inline_sa).decode("utf-8")
            except Exception as exc:
                logger.warning("Invalid base64 in GCP_SERVICE_ACCOUNT_JSON: %s", exc)
                return False, "invalid_inline_sa"
        try:
            parsed = json.loads(raw_json)
            if not isinstance(parsed, dict) or not parsed.get("client_email") or not parsed.get("private_key"):
                logger.warning("GCP_SERVICE_ACCOUNT_JSON missing required service-account fields.")
                return False, "invalid_inline_sa"
        except Exception as exc:
            logger.warning("Invalid JSON in GCP_SERVICE_ACCOUNT_JSON: %s", exc)
            return False, "invalid_inline_sa"

        sa_path = Path(tempfile.gettempdir()) / "yantravani_gcp_sa.json"
        sa_path.write_text(json.dumps(parsed), encoding="utf-8")
        try:
            os.chmod(sa_path, 0o600)
        except OSError:
            pass
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(sa_path)
        return True, "inline_service_account"

    gac_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if gac_path:
        if Path(gac_path).is_file():
            return True, "credentials_file"
        logger.warning("GOOGLE_APPLICATION_CREDENTIALS file not found at '%s'.", gac_path)
        return False, "missing_credentials_file"

    return True, "adc_default"


def load_live_settings() -> LiveSettings:
    """Load provider configuration with backend/.env taking strict precedence."""
    if _ENV_PATH.exists():
        load_dotenv(_ENV_PATH, override=True)

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    aistudio_model = os.getenv("AISTUDIO_LIVE_MODEL", "gemini-2.5-flash-native-audio-preview-12-2025").strip()

    raw = os.getenv("LIVE_PROVIDER", "ai_studio").strip().lower()
    if raw in {"vertex", "vertexai", "google_cloud"}:
        location = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1").strip()
        if location == "global":
            raise ValueError("Live API on Vertex AI requires a regional endpoint (e.g. us-central1), not 'global'.")

        project = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
        creds_ok, auth_mode = _configure_vertex_credentials()
        if not creds_ok and gemini_key and "your_google_ai_studio" not in gemini_key:
            logger.warning(
                "LIVE_PROVIDER=vertex credentials misconfigured (project=%r, auth=%s); falling back cleanly to AI Studio.",
                project,
                auth_mode,
            )
            return LiveSettings(
                provider="ai_studio",
                model=aistudio_model,
                gemini_api_key=gemini_key,
                google_cloud_project="",
                location=None,
                vertex_auth_mode=None,
            )
        if not project:
            logger.warning("LIVE_PROVIDER=vertex enabled without GOOGLE_CLOUD_PROJECT set.")

        return LiveSettings(
            provider="vertex",
            model=os.getenv("VERTEX_LIVE_MODEL", "gemini-3.8-live").strip(),
            gemini_api_key=gemini_key,
            google_cloud_project=project,
            location=location,
            vertex_auth_mode=auth_mode,
        )

    return LiveSettings(
        provider="ai_studio",
        model=aistudio_model,
        gemini_api_key=gemini_key,
        google_cloud_project="",
        location=None,
        vertex_auth_mode=None,
    )


def resolve_provider_config() -> LiveSettings:
    """Backward-compatible alias returning LiveSettings."""
    return load_live_settings()


class LiveSessionAdapter:
    """Dual-mode Gemini Live API adapter supporting Google AI Studio and Google Cloud Vertex AI."""

    def __init__(self) -> None:
        self.cfg = load_live_settings()

    def info(self) -> dict[str, str | None]:
        return {
            "provider": self.cfg.provider,
            "model": self.cfg.model,
            "location": self.cfg.location,
            "voice": "Orus",
            "language_code": "en-IN",
            "vertex_auth_mode": self.cfg.vertex_auth_mode,
            **get_cmms_info(),
        }

    def _build_client(self) -> genai.Client:
        if self.cfg.provider == "vertex":
            if not self.cfg.google_cloud_project:
                raise RuntimeError("GOOGLE_CLOUD_PROJECT must be set when LIVE_PROVIDER=vertex.")
            return genai.Client(
                vertexai=True,
                project=self.cfg.google_cloud_project,
                location=self.cfg.location or "us-central1",
            )

        if not self.cfg.gemini_api_key or "your_google_ai_studio" in self.cfg.gemini_api_key:
            raise RuntimeError("Set a valid GEMINI_API_KEY in backend/.env.")

        # Enforce backend/.env GEMINI_API_KEY precedence over any ambient GOOGLE_API_KEY
        os.environ.pop("GOOGLE_API_KEY", None)
        return genai.Client(
            api_key=self.cfg.gemini_api_key,
            http_options={"api_version": "v1beta"},
        )

    def _build_input_transcription_config(self, include_hints: bool = True) -> types.AudioTranscriptionConfig:
        if not include_hints:
            return types.AudioTranscriptionConfig()

        fields = getattr(types.AudioTranscriptionConfig, "model_fields", {})
        kwargs: dict = {}
        if "language_codes" in fields:
            kwargs["language_codes"] = list(TRANSCRIPTION_LANGUAGE_CODES)
        if "custom_vocabulary" in fields:
            kwargs["custom_vocabulary"] = list(DOMAIN_CUSTOM_VOCABULARY)
        return types.AudioTranscriptionConfig(**kwargs)

    def build_live_config(
        self,
        include_language_code: bool = True,
        include_transcription_hints: bool = True,
    ) -> types.LiveConnectConfig:
        """Build LiveConnectConfig aligned with audio, persona, and anti-drift rules."""
        use_lang_code = include_language_code and self.cfg.provider == "vertex"
        speech_cfg = types.SpeechConfig(
            language_code="en-IN" if use_lang_code else None,
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Orus")
            ),
        )
        kwargs: dict = {
            "response_modalities": [types.Modality.AUDIO],
            "temperature": 0.75,
            "speech_config": speech_cfg,
            "system_instruction": SYSTEM_INSTRUCTION,
            "tools": build_tool_declarations(),
            "input_audio_transcription": self._build_input_transcription_config(
                include_hints=include_transcription_hints
            ),
            "output_audio_transcription": types.AudioTranscriptionConfig(),
        }
        if self.cfg.provider == "vertex":
            kwargs["session_resumption"] = types.SessionResumptionConfig(transparent=True)
            kwargs["context_window_compression"] = types.ContextWindowCompressionConfig(
                trigger_tokens=100000,
                sliding_window=types.SlidingWindow(target_tokens=50000),
            )
        return types.LiveConnectConfig(**kwargs)

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[object]:
        """Open a bidirectional Gemini Live API session with fallback on optional transcription hints."""
        client = self._build_client()
        config = self.build_live_config(include_language_code=True, include_transcription_hints=True)
        yielded = False
        try:
            async with client.aio.live.connect(model=self.cfg.model, config=config) as session:
                yielded = True
                yield session
        except Exception as exc:
            msg = str(exc).lower()
            if not yielded and any(
                k in msg for k in ("1007", "language_codes", "custom_vocabulary", "transcription")
            ):
                logger.warning("Retrying Live connect without optional transcription hints: %s", exc)
                fallback_cfg = self.build_live_config(
                    include_language_code=True,
                    include_transcription_hints=False,
                )
                async with client.aio.live.connect(model=self.cfg.model, config=fallback_cfg) as session:
                    yield session
            else:
                raise
