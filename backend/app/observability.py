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
from pathlib import Path
from typing import Any

from backend.app.config import settings

# Resolve project root relative to this file: backend/app/observability.py → repo root.
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_DOTENV_PATH = _REPO_ROOT / ".env"


def _load_dotenv_langfuse_keys() -> dict[str, str]:
    """Read LANGFUSE_* keys from the project's .env file, bypassing shell env.

    Critical for multi-project Langfuse setups: pydantic-settings default
    priority is shell env > .env file, so a stray `export LANGFUSE_PUBLIC_KEY`
    from another project (sourcing a sibling repo's .env into the shell)
    silently overrides this project's credentials, and traces end up in the
    wrong project. This function reads the .env file directly and returns
    only the LANGFUSE_* values so we can use them as the source of truth.

    Returns empty dict if .env doesn't exist or python-dotenv is unavailable.
    """
    if not _DOTENV_PATH.exists():
        return {}
    try:
        from dotenv import dotenv_values
    except ImportError:
        return {}
    vals = dotenv_values(_DOTENV_PATH)
    return {k: v for k, v in vals.items() if k and k.startswith("LANGFUSE_") and v}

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

    # Read the project's .env directly. This bypasses pydantic-settings'
    # shell-env > dotenv priority so a stray `export LANGFUSE_PUBLIC_KEY=...`
    # from another project can't silently redirect our traces.
    dotenv_keys = _load_dotenv_langfuse_keys()
    dotenv_pub = dotenv_keys.get("LANGFUSE_PUBLIC_KEY", "").strip()
    dotenv_sec = dotenv_keys.get("LANGFUSE_SECRET_KEY", "").strip()
    dotenv_host = dotenv_keys.get("LANGFUSE_HOST", "").strip() or "https://us.cloud.langfuse.com"
    dotenv_enabled = dotenv_keys.get("LANGFUSE_ENABLED", "true").strip().lower() != "false"

    has_dotenv_creds = bool(dotenv_pub and dotenv_sec)
    is_active = dotenv_enabled and has_dotenv_creds

    # Warn loudly if shell env conflicts with .env. Silent mismatch was the
    # root cause of traces landing in the wrong project for ~2 hours.
    shell_pub = os.environ.get("LANGFUSE_PUBLIC_KEY", "")
    if has_dotenv_creds and shell_pub and shell_pub != dotenv_pub:
        logger.warning(
            "Shell LANGFUSE_PUBLIC_KEY (%s...) differs from .env (%s...). "
            ".env wins. Unset shell env vars if this is unexpected.",
            shell_pub[:20], dotenv_pub[:20],
        )

    if not is_active:
        # SDK reads LANGFUSE_TRACING_ENABLED (v3+). Set both for forward-compat.
        os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
        os.environ["LANGFUSE_ENABLED"] = "false"
        for k in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
            os.environ.pop(k, None)
        logger.info("Langfuse disabled (missing keys or LANGFUSE_ENABLED=false)")
        _initialized = True
        return False

    # .env is the source of truth. Overwrite os.environ so the Langfuse SDK
    # (which reads from os.environ) sees the correct project's credentials.
    os.environ["LANGFUSE_PUBLIC_KEY"] = dotenv_pub
    os.environ["LANGFUSE_SECRET_KEY"] = dotenv_sec
    os.environ["LANGFUSE_HOST"] = dotenv_host
    os.environ["LANGFUSE_TRACING_ENABLED"] = "true"

    # Install the mask by constructing the global Langfuse client with it.
    # All subsequent `get_client()` calls and `langfuse.openai` tracing will
    # use this singleton's mask. Safe to do at module load — network I/O is
    # deferred until the first span.
    try:
        from langfuse import Langfuse

        Langfuse(mask=_langfuse_mask)
        logger.info(
            "Langfuse enabled → host=%s project-pub=%s... (PII mask installed)",
            dotenv_host, dotenv_pub[:20],
        )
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
    if not _initialized or os.environ.get("LANGFUSE_TRACING_ENABLED", "").lower() == "false":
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
