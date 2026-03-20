"""LLM client using OpenAI SDK (compatible with Ollama /v1 endpoint)."""

import json
import logging
import time

import httpx
from openai import OpenAI

from backend.app.config import settings

logger = logging.getLogger(__name__)


class LLMUnavailableError(Exception):
    """Raised when the LLM backend is not reachable or the model is not loaded."""


def check_health(model: str | None = None) -> dict:
    """Check if Ollama is reachable and the configured model is available.

    Returns {"healthy": True/False, "detail": "..."}.
    Raises nothing — always returns a dict.
    """
    model = model or settings.LLM_MODEL
    # Derive Ollama base from the OpenAI-compat URL (strip /v1 suffix)
    ollama_base = settings.LLM_BASE_URL.rstrip("/").removesuffix("/v1")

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


def get_llm_client() -> OpenAI:
    return OpenAI(base_url=settings.LLM_BASE_URL, api_key=settings.LLM_API_KEY)


def test_connection(url: str | None = None, model: str | None = None) -> dict:
    """Test if the LLM endpoint is reachable."""
    url = url or settings.LLM_BASE_URL
    model = model or settings.LLM_MODEL
    try:
        client = OpenAI(base_url=url, api_key=settings.LLM_API_KEY)
        start = time.time()
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Hello"}],
            max_tokens=10,
        )
        latency_ms = (time.time() - start) * 1000
        return {"success": True, "latency_ms": round(latency_ms, 1), "error": None}
    except Exception as e:
        return {"success": False, "latency_ms": None, "error": str(e)}


def _append_no_think(messages: list[dict]) -> list[dict]:
    """Append /no_think to the last user message to disable Qwen thinking mode.

    Controlled by settings.LLM_DISABLE_THINKING — set to False if using
    a non-Qwen model where /no_think would appear as literal prompt text.
    """
    if not settings.LLM_DISABLE_THINKING:
        return messages
    messages = [m.copy() for m in messages]
    for m in reversed(messages):
        if m.get("role") == "user":
            content = m["content"]
            if "/no_think" not in content:
                m["content"] = content + " /no_think"
            break
    return messages


def chat(messages: list[dict], model: str | None = None, timeout: int | None = None) -> str:
    """Send messages to LLM and return response text.

    Automatically appends /no_think to disable Qwen thinking mode,
    which prevents excessive response times on constrained hardware.
    """
    model = model or settings.LLM_MODEL
    timeout = timeout or settings.LLM_TIMEOUT_SECONDS
    client = get_llm_client()
    messages = _append_no_think(messages)
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        timeout=timeout,
    )
    return response.choices[0].message.content or ""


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


def generate_summary(symptoms: str, checklist_summary: str, service_name: str, severity: str) -> dict:
    """Generate incident summary via LLM. Returns parsed dict or raw fallback (M8)."""
    prompt = f"""You are an AI operations analyst. Given the following incident details,
generate TWO things:
1. A brief stakeholder update (3-5 sentences, professional tone)
2. A list of 2-3 likely root causes based on the troubleshooting checklist

Incident Details:
- Service: {service_name}
- Severity: {severity}
- Symptoms: {symptoms}

Troubleshooting Checklist Results:
{checklist_summary}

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
