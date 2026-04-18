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


def _candidate_dotenv_paths() -> list[Path]:
    """Return candidate .env paths in priority order.

    Must match pydantic-Settings behavior: pydantic resolves `env_file=".env"`
    relative to the current working directory. `uvicorn app.main:app` run from
    the repo root finds `<repo>/.env`; run from `backend/` finds `backend/.env`.
    We try CWD first (what pydantic sees), then repo root as fallback so both
    documented dev flows work without divergence between `init_langfuse()` and
    `Settings`.
    """
    paths: list[Path] = []
    cwd_env = Path.cwd() / ".env"
    paths.append(cwd_env)
    repo_env = _REPO_ROOT / ".env"
    if repo_env != cwd_env:
        paths.append(repo_env)
    return paths


def _load_dotenv_langfuse_keys() -> tuple[dict[str, str], bool]:
    """Read LANGFUSE_* keys from the project's .env file, bypassing shell env.

    Returns (keys_dict, file_found). Empty values are preserved in keys_dict
    so callers can distinguish "absent" (not in file) from "explicitly blank"
    (in file but empty) — blanking a key in .env should count as intent to
    disable, not silently fall through to a leaked shell key.

    Returns ({}, False) if no .env is found or python-dotenv is unavailable.
    """
    try:
        from dotenv import dotenv_values
    except ImportError:
        return {}, False
    file_found = False
    for path in _candidate_dotenv_paths():
        if not path.exists():
            continue
        file_found = True
        vals = dotenv_values(path)
        # Include all LANGFUSE_* keys (even empty values) so the caller
        # can distinguish absent-from-file vs explicit-clear.
        keys = {k: (v or "") for k, v in vals.items() if k and k.startswith("LANGFUSE_")}
        if keys:
            return keys, True
        # This .env has no LANGFUSE_* keys — continue searching fallback
        # paths (e.g., `backend/.env` holds DB config only, repo-root `.env`
        # holds Langfuse keys).
    return {}, file_found

logger = logging.getLogger(__name__)

_initialized = False
_active = False  # set by init_langfuse(); source of truth for downstream gates

# Values pydantic-settings' BaseSettings treats as falsey for bool fields.
# Kept explicit so observability's manual parsing stays in sync with the
# rest of the app's bool handling — operators using LANGFUSE_ENABLED=0 or
# LANGFUSE_TRACING_ENABLED=off must still disable tracing.
_FALSEY = {"false", "0", "off", "no", "n", "f"}


def is_langfuse_active() -> bool:
    """Return whether Langfuse tracing is enabled in this process.

    Downstream code (eval_harness, llm/client) MUST gate on this, not on
    `settings.langfuse_active`, so their view stays consistent with whatever
    init_langfuse() decided — including the shell-env-only deployment path
    where the .env-authoritative settings object may disagree with the
    resolved runtime credentials.
    """
    return _active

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
    global _initialized, _active
    if _initialized:
        return _active

    # Precedence: .env file > shell env.
    # - `.env` wins when present (fixes traces-landing-in-wrong-project from a
    #   stray sibling-project `export LANGFUSE_PUBLIC_KEY=...` in the shell).
    # - Shell env is still respected when `.env` lacks credentials, so container
    #   / Kubernetes / CI deployments that inject creds via process env keep
    #   working. Never silently drop them.
    dotenv_keys, _ = _load_dotenv_langfuse_keys()
    dotenv_pub = dotenv_keys.get("LANGFUSE_PUBLIC_KEY", "").strip()
    dotenv_sec = dotenv_keys.get("LANGFUSE_SECRET_KEY", "").strip()
    dotenv_host = dotenv_keys.get("LANGFUSE_HOST", "").strip()
    dotenv_enabled_raw = dotenv_keys.get("LANGFUSE_ENABLED", "").strip().lower()
    # Credential ownership: only the cred keys count. If .env sets only
    # LANGFUSE_HOST or LANGFUSE_ENABLED (a valid split config: repo pins
    # the destination, runtime injects creds), shell creds should still
    # apply. Owning config means .env MENTIONED either cred key — present
    # with a value (use it) or blank (explicit opt-out).
    dotenv_owns_creds = "LANGFUSE_PUBLIC_KEY" in dotenv_keys or "LANGFUSE_SECRET_KEY" in dotenv_keys

    shell_pub = os.environ.get("LANGFUSE_PUBLIC_KEY", "").strip()
    shell_sec = os.environ.get("LANGFUSE_SECRET_KEY", "").strip()
    shell_host = os.environ.get("LANGFUSE_HOST", "").strip()
    shell_enabled_raw = os.environ.get("LANGFUSE_ENABLED", "").strip().lower()
    shell_tracing_raw = os.environ.get("LANGFUSE_TRACING_ENABLED", "").strip().lower()

    # Warn loudly on a credential conflict — this was the root cause of a
    # 2-hour misdiagnosis: stray shell key silently overrode .env.
    if dotenv_pub and shell_pub and shell_pub != dotenv_pub:
        logger.warning(
            "Shell LANGFUSE_PUBLIC_KEY (%s...) differs from .env (%s...). "
            ".env wins. Unset shell env vars if this is unexpected.",
            shell_pub[:20], dotenv_pub[:20],
        )

    # Resolve effective creds: treat (public_key, secret_key) as ATOMIC per
    # source. Langfuse authenticates them as a pair, so mixing public from
    # .env with secret from shell produces a client that looks healthy here
    # but every ingest request gets rejected. Only accept a source that
    # provides BOTH keys.
    dotenv_pair = (dotenv_pub, dotenv_sec) if (dotenv_pub and dotenv_sec) else None
    shell_pair = (shell_pub, shell_sec) if (shell_pub and shell_sec) else None

    if dotenv_pair:
        pub, sec = dotenv_pair
    elif shell_pair and not dotenv_owns_creds:
        # Shell creds only used when .env isn't authoritative for this project.
        # Prevents shell leaks from re-enabling tracing when .env intentionally
        # cleared its Langfuse keys.
        pub, sec = shell_pair
    else:
        pub, sec = "", ""

    # Host: prefer shell over .env. Host is a deployment concern (regional
    # routing, self-hosted cluster) that operators routinely override via
    # runtime env, while .env typically holds the developer default from
    # `.env.example`. .env still wins over the built-in default.
    host = shell_host or dotenv_host or "https://us.cloud.langfuse.com"

    # Warn when a source provides only half the pair — usually a
    # misconfiguration worth surfacing.
    if (dotenv_pub and not dotenv_sec) or (dotenv_sec and not dotenv_pub):
        logger.warning(
            ".env provides only one of LANGFUSE_PUBLIC_KEY/LANGFUSE_SECRET_KEY — "
            "both required."
        )
    if (shell_pub and not shell_sec) or (shell_sec and not shell_pub):
        logger.warning(
            "Shell env provides only one of LANGFUSE_PUBLIC_KEY/LANGFUSE_SECRET_KEY — "
            "both required."
        )

    # Resolve enabled flag — 3-tier priority:
    # 1. .env explicitly falsey → disabled (repo-level opt-out, strongest)
    # 2. shell explicitly falsey (LANGFUSE_ENABLED or LANGFUSE_TRACING_ENABLED)
    #    → disabled (runtime kill-switch for incident response)
    # 3. default → enabled (matches SDK behavior)
    #
    # Tradeoff: a leaked shell `LANGFUSE_TRACING_ENABLED=false` from another
    # project COULD silently disable this one. That's the cost of preserving
    # the runtime kill-switch, which matters more operationally (privacy
    # incident, debug session) than theoretical leak protection. The primary
    # leak we guard against — credential leaks routing traces to wrong
    # project — is still fully mitigated by dotenv-first atomic pair
    # resolution above.
    if dotenv_enabled_raw in _FALSEY:
        enabled = False
    elif shell_enabled_raw in _FALSEY or shell_tracing_raw in _FALSEY:
        enabled = False
    else:
        enabled = True

    is_active = enabled and bool(pub and sec)

    if not is_active:
        # SDK reads LANGFUSE_TRACING_ENABLED (v3+). Set both for forward-compat.
        os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
        os.environ["LANGFUSE_ENABLED"] = "false"
        # Only scrub creds if .env explicitly opted out; if the user set them
        # in the shell but disabled via flag, leave the keys so re-enabling at
        # runtime (e.g., a debug endpoint) doesn't require restarting with env.
        if dotenv_enabled_raw in _FALSEY or not (pub and sec):
            for k in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
                os.environ.pop(k, None)
        logger.info(
            "Langfuse disabled (no creds%s)",
            ", LANGFUSE_ENABLED=false" if not enabled else "",
        )
        _initialized = True
        _active = False
        return False

    # Write resolved values to os.environ so the Langfuse SDK sees them.
    os.environ["LANGFUSE_PUBLIC_KEY"] = pub
    os.environ["LANGFUSE_SECRET_KEY"] = sec
    os.environ["LANGFUSE_HOST"] = host
    os.environ["LANGFUSE_TRACING_ENABLED"] = "true"
    # Track for logging which source was used, so operators can tell at a glance.
    cred_source = ".env" if dotenv_pair else "shell-env"

    # Install the mask by constructing the global Langfuse client with it.
    # All subsequent `get_client()` calls and `langfuse.openai` tracing will
    # use this singleton's mask. Safe to do at module load — network I/O is
    # deferred until the first span.
    try:
        from langfuse import Langfuse

        Langfuse(mask=_langfuse_mask)
        logger.info(
            "Langfuse enabled → host=%s pub=%s... source=%s (PII mask installed)",
            host, pub[:20], cred_source,
        )
    except ImportError as exc:
        logger.warning("Langfuse SDK not installed — tracing inert: %s", exc)
        os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
        _initialized = True
        _active = False
        return False
    except Exception as exc:
        # Don't let a bad Langfuse init crash the app at startup.
        logger.warning("Langfuse init failed, tracing disabled: %s", exc)
        os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
        _initialized = True
        _active = False
        return False

    _initialized = True
    _active = True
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
