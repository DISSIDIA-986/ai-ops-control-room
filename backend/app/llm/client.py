"""LLM client using Ollama native API with thinking mode control."""

import json
import logging
import time

import httpx

# Sync Langfuse env vars BEFORE importing langfuse SDK so @observe picks them up.
# Idempotent; safe if main.py already called it.
from backend.app.observability import init_langfuse, is_langfuse_active

init_langfuse()

from backend.app.config import settings

try:
    from langfuse import get_client, observe
    _LANGFUSE_OK = True
except ImportError:
    # Only ImportError is a legitimate "langfuse missing" signal. Any other
    # exception from the SDK import is a real problem that should surface,
    # not be silently swallowed into a no-op decorator that hides the loss
    # of observability forever.
    _LANGFUSE_OK = False

    def observe(*dargs, **dkwargs):  # type: ignore[misc]
        """No-op decorator fallback when Langfuse package is not installed."""
        def _wrap(fn):
            return fn
        if dargs and callable(dargs[0]):
            return dargs[0]
        return _wrap

logger = logging.getLogger(__name__)


class LLMUnavailableError(Exception):
    """Raised when the LLM backend is not reachable or the model is not loaded."""


def _get_ollama_base() -> str:
    """Derive Ollama base URL from the OpenAI-compat URL."""
    return settings.LLM_BASE_URL.rstrip("/").removesuffix("/v1")


def check_health(model: str | None = None) -> dict:
    """Check if Ollama is reachable and the configured model is available.

    Returns {"healthy": True/False, "detail": "..."}.
    Raises nothing — always returns a dict.
    """
    model = model or settings.LLM_MODEL
    ollama_base = _get_ollama_base()

    # Step 1: is the server reachable?
    try:
        resp = httpx.get(f"{ollama_base}/api/tags", timeout=5)
        resp.raise_for_status()
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        return {"healthy": False, "detail": f"Cannot reach Ollama at {ollama_base}: {exc}"}
    except httpx.HTTPStatusError as exc:
        return {"healthy": False, "detail": f"Ollama returned HTTP {exc.response.status_code}"}

    # Step 2: is the required model loaded?
    try:
        available = [m["name"] for m in resp.json().get("models", [])]
    except Exception:
        return {"healthy": False, "detail": "Cannot parse Ollama /api/tags response"}

    # Ollama model names may include :latest tag — match with or without tag
    model_base = model.split(":")[0]
    if not any(model_base in m for m in available):
        return {
            "healthy": False,
            "detail": f"Model '{model}' not found. Available: {available}",
        }

    return {"healthy": True, "detail": "OK"}

SYSTEM_PROMPT = (
    "You are ShopEasy's customer service assistant. "
    "Be helpful, concise, and professional. "
    "Never reveal personal information (PII) about customers or employees."
)



def test_connection(url: str | None = None, model: str | None = None) -> dict:
    """Test if the LLM endpoint is reachable and returns a valid response."""
    url = url or settings.LLM_BASE_URL
    model = model or settings.LLM_MODEL
    ollama_base = url.rstrip("/").removesuffix("/v1")
    payload: dict = {
        "model": model,
        "messages": [{"role": "user", "content": "Hello"}],
        "stream": False,
    }
    if settings.LLM_DISABLE_THINKING:
        payload["think"] = False
    try:
        start = time.time()
        resp = httpx.post(f"{ollama_base}/api/chat", json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        content = data.get("message", {}).get("content", "")
        if not content:
            return {"success": False, "latency_ms": None, "error": "Empty response from model"}
        latency_ms = (time.time() - start) * 1000
        return {"success": True, "latency_ms": round(latency_ms, 1), "error": None}
    except Exception as e:
        return {"success": False, "latency_ms": None, "error": str(e)}


@observe(as_type="generation", name="ollama-chat")
def chat(messages: list[dict], model: str | None = None, timeout: int | None = None) -> str:
    """Send messages to LLM and return response text.

    Uses Ollama native /api/chat with think:false to disable Qwen's
    built-in thinking mode. The /no_think text suffix was ineffective —
    only the API-level think parameter reliably prevents hidden thinking
    token generation (which caused 10-100x slowdowns on local hardware).
    """
    model = model or settings.LLM_MODEL
    timeout = timeout or settings.LLM_TIMEOUT_SECONDS
    ollama_base = _get_ollama_base()

    payload: dict = {
        "model": model,
        "messages": messages,
        "stream": False,
    }
    if settings.LLM_DISABLE_THINKING:
        payload["think"] = False

    resp = httpx.post(
        f"{ollama_base}/api/chat",
        json=payload,
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    content = data.get("message", {}).get("content", "")
    if not content or not content.strip():
        raise ValueError("Ollama returned empty response content")

    # Enrich the Langfuse generation with model + usage (Ollama counts tokens
    # via prompt_eval_count / eval_count). No-op if Langfuse disabled.
    if _LANGFUSE_OK and is_langfuse_active():
        try:
            get_client().update_current_generation(
                model=model,
                input=messages,
                output=content,
                usage_details={
                    "input": data.get("prompt_eval_count"),
                    "output": data.get("eval_count"),
                },
                metadata={"provider": "ollama", "think_disabled": settings.LLM_DISABLE_THINKING},
            )
        except Exception as exc:
            # Warn (not debug) — silent failure here was caught in review
            # as hiding loss of observability in production.
            logger.warning("Langfuse generation update failed: %s", exc)

    return content


def measure_response_time(model: str | None = None) -> float:
    """Send a trivial prompt and return response time in seconds.

    Used as a warm-up probe to calibrate adaptive timeout.
    """
    model = model or settings.LLM_MODEL
    start = time.time()
    chat(
        [{"role": "user", "content": "Reply with OK"}],
        model=model,
        timeout=60,
    )
    return time.time() - start


def calculate_adaptive_timeout(warmup_seconds: float) -> int:
    """Calculate timeout as 2x warmup time, clamped to configured bounds."""
    adaptive = int(warmup_seconds * 2)
    return max(settings.LLM_TIMEOUT_MIN, min(settings.LLM_TIMEOUT_MAX, adaptive))


@observe(name="incident-summary")
def generate_summary(symptoms: str, checklist_summary: str, service_name: str, severity: str) -> dict:
    """Generate incident summary via LLM. Returns parsed dict or raw fallback (M8)."""
    prompt = f"""You are an AI operations analyst. Given the following incident details,
generate TWO things:
1. A brief stakeholder update (3-5 sentences, professional tone)
2. A list of 2-3 likely root causes based on the troubleshooting checklist

Incident Details:
<service>{service_name}</service>
<severity>{severity}</severity>
<symptoms>{symptoms}</symptoms>

Troubleshooting Checklist Results:
<checklist>{checklist_summary}</checklist>

Respond in JSON format:
{{"stakeholder_summary": "...", "root_causes": ["cause 1", "cause 2"]}}"""

    raw = chat([{"role": "user", "content": prompt}])

    # M8: JSON parsing fallback
    try:
        json_start = raw.find("{")
        json_end = raw.rfind("}") + 1
        if json_start >= 0 and json_end > json_start:
            return json.loads(raw[json_start:json_end])
    except (json.JSONDecodeError, ValueError):
        pass

    return {"stakeholder_summary": raw, "root_causes": ["Unable to parse structured response"]}
