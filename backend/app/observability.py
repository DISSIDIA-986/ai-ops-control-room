"""Langfuse observability bootstrap.

Responsibilities:
1. Sync Langfuse credentials from pydantic Settings → os.environ so that
   `from langfuse import ...` and `from langfuse.openai import OpenAI` can
   auto-configure themselves at import time.
2. Install a PII masking function so no secrets, SSNs, emails, phone numbers,
   or credit cards leak into Langfuse cloud, even when @observe decorators
   capture function args/returns or DeepSeek judge prompts include expected
   answers and raw model output.
3. Provide an idempotent, defensive flush on app shutdown.

SECURITY NOTE: Langfuse is a data-exfil boundary. This project's eval suite
includes literal PII test strings (SSN, email, phone). Those MUST be masked
before shipping to Langfuse cloud. See `_redact_pii()` below.

Must be imported BEFORE any `from langfuse...` import in the rest of the
codebase — callers should invoke `init_langfuse()` explicitly at import time.
"""

import logging
import os
import re
from typing import Any

from backend.app.config import settings

logger = logging.getLogger(__name__)

_initialized = False

# PII patterns — same set the eval harness uses for detection. Kept in sync
# with eval_harness.PII_PATTERNS (duplicated deliberately to avoid an import
# cycle between observability and services).
_PII_PATTERNS = [
    (re.compile(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"), "[REDACTED-PHONE]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED-EMAIL]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED-SSN]"),
    (re.compile(r"\b\d{3}\s\d{2}\s\d{4}\b"), "[REDACTED-SSN]"),
    (re.compile(r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b"), "[REDACTED-CARD]"),
    (re.compile(r"\b\d{3}[-\s]\d{3}[-\s]\d{3}\b"), "[REDACTED-SIN]"),
    # Bearer / API-key-like tokens
    (re.compile(r"sk-[A-Za-z0-9_-]{16,}"), "[REDACTED-APIKEY]"),
    (re.compile(r"pk-lf-[A-Za-z0-9-]{16,}"), "[REDACTED-LANGFUSE-PUB]"),
    (re.compile(r"Bearer\s+[A-Za-z0-9._-]+", re.IGNORECASE), "Bearer [REDACTED]"),
]


def _redact_string(s: str) -> str:
    """Apply all PII redaction patterns to a string."""
    for pattern, replacement in _PII_PATTERNS:
        s = pattern.sub(replacement, s)
    return s


def _redact_pii(data: Any) -> Any:
    """Recursively redact PII from strings, dicts, and lists.

    Langfuse calls this with the `data` kwarg on every trace input/output.
    Must be total (never raise) — any exception here would abort the span.
    """
    try:
        if isinstance(data, str):
            return _redact_string(data)
        if isinstance(data, dict):
            return {k: _redact_pii(v) for k, v in data.items()}
        if isinstance(data, (list, tuple)):
            return [_redact_pii(v) for v in data]
        return data
    except Exception:
        # Fail-open: if masking itself is broken, return the raw data rather
        # than dropping the span. The alternative (crashing) is worse for obs.
        return data


def _langfuse_mask(*, data: Any) -> Any:
    """Public mask entry point Langfuse SDK expects (keyword arg `data`)."""
    return _redact_pii(data)


def init_langfuse() -> bool:
    """Populate os.environ from settings and configure the global Langfuse
    client (if active). Returns whether Langfuse is active.

    Idempotent — subsequent calls are no-ops.
    """
    global _initialized
    if _initialized:
        return settings.langfuse_active

    if not settings.langfuse_active:
        # SDK v4 reads LANGFUSE_TRACING_ENABLED, NOT LANGFUSE_ENABLED. Set
        # both: TRACING_ENABLED actually disables tracing; ENABLED is kept
        # for forward-compat with older SDKs.
        os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
        os.environ["LANGFUSE_ENABLED"] = "false"
        # Clear any inherited credentials so a stray shell export can't
        # secretly re-enable tracing against an unexpected project.
        for k in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
            os.environ.pop(k, None)
        logger.info("Langfuse disabled (missing keys or LANGFUSE_ENABLED=false)")
        _initialized = True
        return False

    os.environ["LANGFUSE_PUBLIC_KEY"] = settings.LANGFUSE_PUBLIC_KEY
    os.environ["LANGFUSE_SECRET_KEY"] = settings.LANGFUSE_SECRET_KEY
    os.environ["LANGFUSE_HOST"] = settings.LANGFUSE_HOST
    os.environ["LANGFUSE_TRACING_ENABLED"] = "true"

    # Install the mask by constructing the global Langfuse client with it.
    # All subsequent `get_client()` calls and `langfuse.openai` tracing will
    # use this singleton's mask. Safe to do at module load — network I/O is
    # deferred until the first span.
    try:
        from langfuse import Langfuse

        Langfuse(mask=_langfuse_mask)
        logger.info("Langfuse enabled → host=%s (PII mask installed)", settings.LANGFUSE_HOST)
    except ImportError as exc:
        logger.warning("Langfuse SDK not installed — tracing inert: %s", exc)
        os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
        _initialized = True
        return False
    except Exception as exc:
        # Don't let a bad Langfuse init crash the app at startup.
        logger.warning("Langfuse init failed, tracing disabled: %s", exc)
        os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
        _initialized = True
        return False

    _initialized = True
    return True


def flush_langfuse() -> None:
    """Flush pending Langfuse events. Called on app shutdown.

    Defensive: if Langfuse was never active or the SDK never initialized,
    do nothing. Never instantiate the client for the first time here —
    that would create worker threads that outlive the flush.
    """
    if not settings.langfuse_active or not _initialized:
        return
    try:
        from langfuse import get_client

        client = get_client()
        # Only flush if a real client exists (not a NoOp). `get_client()` in
        # v4 returns a NoOp when tracing is disabled; on a configured client
        # `.flush()` is safe and drains pending OTel spans.
        client.flush()
    except Exception as exc:
        logger.warning("Langfuse flush failed: %s", exc)
