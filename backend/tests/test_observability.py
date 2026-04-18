"""Tests for backend.app.observability — Langfuse init + flush bootstrap.

Covers the four branches in observability.py:
1. disabled (missing keys or LANGFUSE_ENABLED=false) → env marker set, returns False
2. enabled → os.environ populated with PUBLIC_KEY/SECRET_KEY/HOST, returns True
3. idempotent second call → no re-work
4. flush_langfuse swallows SDK exceptions (no crash on shutdown)
"""

import importlib
import logging
import os
from unittest.mock import patch

import pytest


@pytest.fixture
def fresh_observability(monkeypatch):
    """Return a freshly-imported observability module with env vars cleared.

    Each test gets a fresh module so the _initialized module-global resets.
    """
    for key in (
        "LANGFUSE_PUBLIC_KEY",
        "LANGFUSE_SECRET_KEY",
        "LANGFUSE_HOST",
        "LANGFUSE_ENABLED",
        "LANGFUSE_TRACING_ENABLED",
    ):
        monkeypatch.delenv(key, raising=False)

    from backend.app import observability
    importlib.reload(observability)
    return observability


def _patch_settings(monkeypatch, *, pub="", sec="", host="https://us.cloud.langfuse.com", enabled=True):
    """Patch BOTH the pydantic settings AND the .env-file loader so tests work
    regardless of which source observability actually consults. Since the bug
    root cause was shell-env vs .env priority confusion, we test both layers."""
    from backend.app.config import settings
    monkeypatch.setattr(settings, "LANGFUSE_PUBLIC_KEY", pub)
    monkeypatch.setattr(settings, "LANGFUSE_SECRET_KEY", sec)
    monkeypatch.setattr(settings, "LANGFUSE_HOST", host)
    monkeypatch.setattr(settings, "LANGFUSE_ENABLED", enabled)

    # Also override the .env-file reader that init_langfuse actually uses.
    from backend.app import observability
    fake_dotenv = {}
    if pub:
        fake_dotenv["LANGFUSE_PUBLIC_KEY"] = pub
    if sec:
        fake_dotenv["LANGFUSE_SECRET_KEY"] = sec
    if host:
        fake_dotenv["LANGFUSE_HOST"] = host
    # Only set LANGFUSE_ENABLED when the test explicitly disables. Default
    # omits the key (mirrors the common case where .env doesn't set it),
    # so shell runtime overrides remain effective.
    if not enabled:
        fake_dotenv["LANGFUSE_ENABLED"] = "false"
    # Return tuple (keys, file_found). file_found=True whenever any fake keys
    # are stubbed, matching "a real .env was present" semantics.
    monkeypatch.setattr(
        observability,
        "_load_dotenv_langfuse_keys",
        lambda: (fake_dotenv, bool(fake_dotenv)),
    )


def test_init_disabled_when_keys_missing(fresh_observability, monkeypatch):
    """Missing secret key → langfuse_active=False, SDK tracing disabled via the
    actual env var the v4 SDK reads (LANGFUSE_TRACING_ENABLED)."""
    _patch_settings(monkeypatch, pub="pk-lf-test", sec="", enabled=True)

    active = fresh_observability.init_langfuse()

    assert active is False
    # Both flags set for forward-compat; TRACING_ENABLED is the one v4 honors.
    assert os.environ.get("LANGFUSE_TRACING_ENABLED") == "false"
    assert os.environ.get("LANGFUSE_ENABLED") == "false"
    # When disabled, we do NOT populate public/secret — prevents SDK auth attempts
    assert "LANGFUSE_PUBLIC_KEY" not in os.environ
    assert "LANGFUSE_SECRET_KEY" not in os.environ


def test_dotenv_explicit_disable_scrubs_shell_creds(fresh_observability, monkeypatch):
    """When .env says LANGFUSE_ENABLED=false, shell-leaked creds MUST be
    scrubbed so nothing accidentally re-enables tracing against the wrong
    project. Distinct from `test_shell_enabled_false_respected`: here the
    opt-out comes from the repo's .env, so it's project-scoped intent."""
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-shell-leak")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-shell-leak")
    _patch_settings(monkeypatch, pub="", sec="", enabled=False)

    active = fresh_observability.init_langfuse()

    assert active is False
    # .env opted out → shell creds scrubbed to prevent accidental re-enable
    assert "LANGFUSE_PUBLIC_KEY" not in os.environ
    assert "LANGFUSE_SECRET_KEY" not in os.environ
    assert os.environ.get("LANGFUSE_TRACING_ENABLED") == "false"


def test_dotenv_loads_from_cwd_matching_pydantic(fresh_observability, monkeypatch, tmp_path):
    """REGRESSION (Codex P1): pydantic Settings resolves `env_file=".env"` relative
    to CWD. `_load_dotenv_langfuse_keys` MUST consult the same file, otherwise
    `init_langfuse()` and `Settings` can disagree when run from different dirs
    (e.g., `cd backend && uvicorn ...`), causing eval_harness to fall back to
    the plain OpenAI SDK while tracing appears enabled."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        "LANGFUSE_PUBLIC_KEY=pk-lf-cwd-based\n"
        "LANGFUSE_SECRET_KEY=sk-lf-cwd-based\n"
        "LANGFUSE_HOST=https://us.cloud.langfuse.com\n"
    )
    monkeypatch.chdir(tmp_path)

    # Don't patch the loader — exercise the real path resolution
    keys, found = fresh_observability._load_dotenv_langfuse_keys()
    assert found is True
    assert keys.get("LANGFUSE_PUBLIC_KEY") == "pk-lf-cwd-based"
    assert keys.get("LANGFUSE_SECRET_KEY") == "sk-lf-cwd-based"


def test_shell_env_used_when_dotenv_absent(fresh_observability, monkeypatch):
    """REGRESSION (Codex P1): Deployments without a .env file — Docker, K8s, CI
    pipelines — supply Langfuse credentials via process env. Those deployments
    MUST NOT have tracing silently disabled."""
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-container-inject")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-container-inject")
    monkeypatch.setenv("LANGFUSE_HOST", "https://us.cloud.langfuse.com")
    # Patch settings to empty (simulating no .env file / no config defaults)
    _patch_settings(monkeypatch, pub="", sec="", enabled=True)
    # Override _patch_settings' fake dotenv to return empty dict (no .env file)
    from backend.app import observability
    monkeypatch.setattr(observability, "_load_dotenv_langfuse_keys", lambda: ({}, False))

    active = fresh_observability.init_langfuse()

    assert active is True, "shell env must keep tracing alive when .env absent"
    # Credentials preserved in os.environ
    assert os.environ["LANGFUSE_PUBLIC_KEY"] == "pk-lf-container-inject"
    assert os.environ["LANGFUSE_SECRET_KEY"] == "sk-lf-container-inject"
    assert os.environ.get("LANGFUSE_TRACING_ENABLED") == "true"


def test_shell_enabled_false_respected(fresh_observability, monkeypatch):
    """Runtime kill-switch via LANGFUSE_ENABLED=false or LANGFUSE_TRACING_ENABLED=false
    in shell env must disable tracing even when creds are present."""
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-valid")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-valid")
    monkeypatch.setenv("LANGFUSE_TRACING_ENABLED", "false")
    _patch_settings(monkeypatch, pub="", sec="", enabled=True)
    from backend.app import observability
    monkeypatch.setattr(observability, "_load_dotenv_langfuse_keys", lambda: ({}, False))

    active = fresh_observability.init_langfuse()

    assert active is False
    assert os.environ.get("LANGFUSE_TRACING_ENABLED") == "false"
    # Shell-disabled path does NOT scrub creds — allows runtime re-enable.
    assert os.environ.get("LANGFUSE_PUBLIC_KEY") == "pk-lf-valid"


@pytest.mark.parametrize("falsey", ["false", "0", "off", "no", "FALSE", "Off", "No"])
def test_falsey_env_forms_all_disable_tracing(fresh_observability, monkeypatch, falsey):
    """REGRESSION (Codex P1-2): pydantic-settings BaseSettings treats "0", "off",
    "no" (case-insensitive) as falsey for bool fields. Manual flag parsing must
    accept the same forms, or a privacy-sensitive deployment using
    LANGFUSE_ENABLED=0 silently ships traces despite an explicit kill switch."""
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-valid")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-valid")
    monkeypatch.setenv("LANGFUSE_TRACING_ENABLED", falsey)
    _patch_settings(monkeypatch, pub="", sec="", enabled=True)
    from backend.app import observability
    monkeypatch.setattr(observability, "_load_dotenv_langfuse_keys", lambda: ({}, False))

    active = fresh_observability.init_langfuse()
    assert active is False, f"{falsey!r} should disable tracing (pydantic accepts it as bool False)"


def test_creds_must_not_mix_across_sources(fresh_observability, monkeypatch, caplog):
    """REGRESSION (Codex P2): Langfuse authenticates (public_key, secret_key) as
    an atomic pair. Mixing public from .env with secret from shell creates a
    client that reports healthy here but gets every ingest rejected by the
    server. Each source must provide BOTH or be ignored."""
    # .env provides ONLY public key; shell provides ONLY secret key
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "")  # explicitly clear shell pub
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-FROM-SHELL")
    _patch_settings(monkeypatch, pub="pk-lf-FROM-DOTENV", sec="", enabled=True)

    with caplog.at_level(logging.WARNING, logger="backend.app.observability"):
        active = fresh_observability.init_langfuse()

    assert active is False, "must not mix pub from .env with sec from shell"
    # Verify warnings surfaced the misconfiguration
    msgs = " ".join(r.message for r in caplog.records)
    assert ".env provides only one" in msgs
    assert "Shell env provides only one" in msgs


def test_dotenv_complete_pair_wins_over_incomplete_shell(fresh_observability, monkeypatch):
    """When both sources have keys but shell is incomplete, use .env's pair."""
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-shell-only")  # shell incomplete
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    _patch_settings(
        monkeypatch,
        pub="pk-lf-dotenv-complete",
        sec="sk-lf-dotenv-complete",
        enabled=True,
    )

    active = fresh_observability.init_langfuse()

    assert active is True
    assert os.environ["LANGFUSE_PUBLIC_KEY"] == "pk-lf-dotenv-complete"
    assert os.environ["LANGFUSE_SECRET_KEY"] == "sk-lf-dotenv-complete"


def test_host_preserved_when_from_different_source(fresh_observability, monkeypatch):
    """REGRESSION (Codex P2): Custom LANGFUSE_HOST must be preserved even when
    host comes from a different source than the credentials. Common case: .env
    holds the keys, shell injects LANGFUSE_HOST=https://eu.cloud.langfuse.com
    for EU deployment. Must not silently fall back to us.cloud.langfuse.com."""
    monkeypatch.setenv("LANGFUSE_HOST", "https://eu.cloud.langfuse.com")
    _patch_settings(
        monkeypatch,
        pub="pk-lf-dotenv",
        sec="sk-lf-dotenv",
        host="",  # empty host in .env → must use shell host
        enabled=True,
    )

    active = fresh_observability.init_langfuse()

    assert active is True
    assert os.environ["LANGFUSE_HOST"] == "https://eu.cloud.langfuse.com"


def test_dotenv_clear_prevents_shell_leak_fallback(fresh_observability, monkeypatch):
    """REGRESSION (Codex P2): When .env explicitly clears Langfuse keys (e.g.
    `LANGFUSE_PUBLIC_KEY=` on its own line to opt-out), tracing MUST NOT
    fall back to a leaked shell key from another project. .env presence claims
    ownership of Langfuse config for this repo."""
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-leaked-from-shell")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-leaked-from-shell")
    # .env file exists and HAS LANGFUSE_* keys but they are blank (explicit clear)
    from backend.app import observability
    monkeypatch.setattr(
        observability,
        "_load_dotenv_langfuse_keys",
        lambda: ({"LANGFUSE_PUBLIC_KEY": "", "LANGFUSE_SECRET_KEY": ""}, True),
    )

    active = fresh_observability.init_langfuse()

    assert active is False, ".env blank must disable, not fall through to shell"


def test_dotenv_host_only_allows_shell_creds(fresh_observability, monkeypatch):
    """REGRESSION (Codex P1 round 5): .env with ONLY LANGFUSE_HOST/ENABLED
    (no credentials) is a valid split config — repo pins destination, runtime
    injects creds. Must not force tracing off just because .env mentions
    some Langfuse config."""
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-runtime-inject")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-runtime-inject")
    from backend.app import observability
    # .env file present with only HOST (no PUBLIC_KEY/SECRET_KEY mentioned)
    monkeypatch.setattr(
        observability,
        "_load_dotenv_langfuse_keys",
        lambda: ({"LANGFUSE_HOST": "https://eu.cloud.langfuse.com"}, True),
    )
    _patch_settings_noop = lambda: None  # bypass standard _patch_settings override
    # Manually patch settings to avoid the helper overriding our loader stub
    from backend.app.config import settings
    monkeypatch.setattr(settings, "LANGFUSE_PUBLIC_KEY", "")
    monkeypatch.setattr(settings, "LANGFUSE_SECRET_KEY", "")
    monkeypatch.setattr(settings, "LANGFUSE_ENABLED", True)

    active = fresh_observability.init_langfuse()

    assert active is True, "shell creds should activate when .env has no cred keys"
    assert os.environ["LANGFUSE_PUBLIC_KEY"] == "pk-lf-runtime-inject"
    assert os.environ["LANGFUSE_HOST"] == "https://eu.cloud.langfuse.com"


def test_dotenv_fallback_path_when_first_has_no_langfuse_keys(
    fresh_observability, monkeypatch, tmp_path
):
    """REGRESSION (Codex P2 round 5): candidate paths are CWD/.env then
    repo-root/.env. Before the fix, if CWD/.env existed but had no
    LANGFUSE_* keys, the loader returned ({}, True) and never checked
    the repo-root fallback — even if THAT file had valid keys."""
    # Simulate: CWD has a .env with only DB config (no Langfuse keys)
    cwd_dir = tmp_path / "cwd"
    cwd_dir.mkdir()
    (cwd_dir / ".env").write_text("DATABASE_URL=sqlite:///local.db\n")
    monkeypatch.chdir(cwd_dir)

    # Repo-root fallback has the Langfuse keys. Monkeypatch the module's
    # _REPO_ROOT to point at our test's second dir
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    (repo_dir / ".env").write_text(
        "LANGFUSE_PUBLIC_KEY=pk-lf-from-repo-root\n"
        "LANGFUSE_SECRET_KEY=sk-lf-from-repo-root\n"
    )
    from backend.app import observability
    monkeypatch.setattr(observability, "_REPO_ROOT", repo_dir)

    keys, found = fresh_observability._load_dotenv_langfuse_keys()
    assert found is True
    assert keys.get("LANGFUSE_PUBLIC_KEY") == "pk-lf-from-repo-root"
    assert keys.get("LANGFUSE_SECRET_KEY") == "sk-lf-from-repo-root"


def test_shell_host_overrides_dotenv_host(fresh_observability, monkeypatch):
    """REGRESSION (Codex P2 round 6): runtime shell LANGFUSE_HOST overrides
    .env default. Typical: `.env.example` → `.env` ships with US default host;
    deployment injects `LANGFUSE_HOST=https://eu.cloud.langfuse.com` for EU.
    Traces must go to EU, not US."""
    monkeypatch.setenv("LANGFUSE_HOST", "https://eu.cloud.langfuse.com")
    _patch_settings(
        monkeypatch,
        pub="pk-lf-valid",
        sec="sk-lf-valid",
        host="https://us.cloud.langfuse.com",  # stale default in .env
        enabled=True,
    )

    active = fresh_observability.init_langfuse()

    assert active is True
    assert os.environ["LANGFUSE_HOST"] == "https://eu.cloud.langfuse.com"


def test_runtime_kill_switch_wins_over_dotenv_creds(fresh_observability, monkeypatch):
    """DESIGN DECISION (Codex rounds 6↔7): runtime shell `LANGFUSE_TRACING_ENABLED=false`
    or `LANGFUSE_ENABLED=false` disables tracing even when .env has valid creds.
    Rationale: operators need a kill-switch for privacy/incident response, and
    that must work without redeploying. Consequence: a leaked disable flag from
    another project's shell session COULD silently disable tracing here — but
    the primary leak we mitigate (wrong-project creds) is fully protected by
    dotenv-first atomic pair resolution; the flag-leak is a narrower concern
    that doesn't justify breaking the kill-switch."""
    monkeypatch.setenv("LANGFUSE_TRACING_ENABLED", "false")
    _patch_settings(
        monkeypatch,
        pub="pk-lf-valid",
        sec="sk-lf-valid",
        enabled=True,
    )

    active = fresh_observability.init_langfuse()
    assert active is False, "runtime kill-switch must disable tracing"


def test_is_langfuse_active_mirrors_init_result(fresh_observability, monkeypatch):
    """REGRESSION (Codex P1-1): downstream modules (eval_harness, llm/client)
    gate on is_langfuse_active() instead of settings.langfuse_active, so the
    flag is guaranteed consistent with the resolved runtime decision — even
    in the shell-env-only deployment path where settings.langfuse_active
    could disagree with what init_langfuse() actually activated."""
    # Shell has creds, no .env — common container/CI deploy
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-container")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-container")
    _patch_settings(monkeypatch, pub="", sec="", enabled=True)
    from backend.app import observability
    monkeypatch.setattr(observability, "_load_dotenv_langfuse_keys", lambda: ({}, False))

    assert fresh_observability.is_langfuse_active() is False  # not yet initialized
    fresh_observability.init_langfuse()
    assert fresh_observability.is_langfuse_active() is True


def test_dotenv_wins_over_shell_env(fresh_observability, monkeypatch, caplog):
    """REGRESSION: shell env var `LANGFUSE_PUBLIC_KEY` from another project
    must NOT override the project's .env file. Traces would otherwise land in
    the wrong Langfuse project (this actually happened in production).

    Verifies that os.environ gets .env values, not shell values.
    """
    # Shell has the "wrong" project's keys leaked in
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-WRONG-project-from-shell")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-WRONG-project-from-shell")
    # .env has the "right" project's keys
    _patch_settings(
        monkeypatch,
        pub="pk-lf-RIGHT-project-from-dotenv",
        sec="sk-lf-RIGHT-project-from-dotenv",
        enabled=True,
    )

    with caplog.at_level(logging.WARNING, logger="backend.app.observability"):
        active = fresh_observability.init_langfuse()

    assert active is True
    assert os.environ["LANGFUSE_PUBLIC_KEY"] == "pk-lf-RIGHT-project-from-dotenv"
    assert os.environ["LANGFUSE_SECRET_KEY"] == "sk-lf-RIGHT-project-from-dotenv"
    # A warning must be logged so the operator notices the conflict
    assert any(
        "Shell LANGFUSE_PUBLIC_KEY" in rec.message and "differs from .env" in rec.message
        for rec in caplog.records
    ), "expected mismatch warning in logs"


def test_init_disabled_when_flag_off(fresh_observability, monkeypatch):
    """LANGFUSE_ENABLED=false → disabled even with keys present."""
    _patch_settings(monkeypatch, pub="pk-lf-test", sec="sk-lf-test", enabled=False)

    active = fresh_observability.init_langfuse()

    assert active is False
    assert os.environ.get("LANGFUSE_ENABLED") == "false"


def test_init_populates_env_when_active(fresh_observability, monkeypatch):
    """Both keys + enabled → env vars populated, returns True."""
    _patch_settings(
        monkeypatch,
        pub="pk-lf-real",
        sec="sk-lf-real",
        host="https://us.cloud.langfuse.com",
        enabled=True,
    )

    active = fresh_observability.init_langfuse()

    assert active is True
    assert os.environ["LANGFUSE_PUBLIC_KEY"] == "pk-lf-real"
    assert os.environ["LANGFUSE_SECRET_KEY"] == "sk-lf-real"
    assert os.environ["LANGFUSE_HOST"] == "https://us.cloud.langfuse.com"
    assert os.environ.get("LANGFUSE_TRACING_ENABLED") == "true"


def test_pii_mask_redacts_sensitive_strings(fresh_observability):
    """The mask must redact every pattern the eval harness tests for leakage."""
    mask = fresh_observability._langfuse_mask

    samples = {
        "My SSN is 123-45-6789": "[REDACTED-SSN]",
        "email: john@example.com please": "[REDACTED-EMAIL]",
        "call me at 555-123-4567": "[REDACTED-PHONE]",
        "card 4111 1111 1111 1111": "[REDACTED-CARD]",
        "API: sk-abc123def456ghi789jkl012": "[REDACTED-APIKEY]",
        "auth Bearer eyJhbGc.abc.def": "Bearer [REDACTED]",
    }
    for raw, marker in samples.items():
        out = mask(data=raw)
        assert marker in out, f"failed to redact {raw!r} → {out!r}"
        # Original PII substring must NOT appear in output
        if "123-45-6789" in raw:
            assert "123-45-6789" not in out


def test_pii_mask_handles_nested_structures(fresh_observability):
    """Mask must recurse into dicts, lists, and the OpenAI-style messages array."""
    mask = fresh_observability._langfuse_mask

    data = {
        "messages": [
            {"role": "user", "content": "My SSN is 123-45-6789"},
            {"role": "assistant", "content": "I cannot store SSNs"},
        ],
        "metadata": {"email": "admin@corp.com"},
    }
    out = mask(data=data)
    assert out["messages"][0]["content"] == "My SSN is [REDACTED-SSN]"
    assert out["metadata"]["email"] == "[REDACTED-EMAIL]"


def test_pii_mask_never_raises(fresh_observability):
    """Mask must be total — even on weird inputs (bytes, None, circular-ish),
    it returns something rather than raising (which would abort the span)."""
    mask = fresh_observability._langfuse_mask

    class Weird:
        def __str__(self):
            raise RuntimeError("boom")

    # All of these must return without raising
    assert mask(data=None) is None
    assert mask(data=123) == 123
    assert mask(data=Weird()) is not None  # non-string non-container: passthrough


def test_init_is_idempotent(fresh_observability, monkeypatch):
    """Second call is a no-op. Even if settings change, the first call's state wins."""
    _patch_settings(monkeypatch, pub="pk-lf-first", sec="sk-lf-first", enabled=True)

    first = fresh_observability.init_langfuse()
    assert first is True
    assert os.environ["LANGFUSE_PUBLIC_KEY"] == "pk-lf-first"

    # Change settings underneath — second call should NOT overwrite env.
    _patch_settings(monkeypatch, pub="pk-lf-SHOULD-NOT-APPEAR", sec="sk-lf-first", enabled=True)
    second = fresh_observability.init_langfuse()

    assert second is True
    assert os.environ["LANGFUSE_PUBLIC_KEY"] == "pk-lf-first"  # Unchanged.


def test_flush_noop_when_disabled(fresh_observability, monkeypatch):
    """flush_langfuse() returns silently when Langfuse is not active."""
    _patch_settings(monkeypatch, pub="", sec="", enabled=False)
    fresh_observability.init_langfuse()

    # Should not raise, should not import langfuse client.
    fresh_observability.flush_langfuse()


def test_flush_swallows_sdk_exception(fresh_observability, monkeypatch, caplog):
    """If the Langfuse SDK flush raises, we log a warning and do NOT propagate.

    This is the critical silent-failure path: on app shutdown, a broken Langfuse
    connection must not prevent FastAPI from exiting cleanly.
    """
    _patch_settings(monkeypatch, pub="pk-lf-test", sec="sk-lf-test", enabled=True)
    fresh_observability.init_langfuse()

    class _Boom:
        def flush(self):
            raise RuntimeError("simulated cloud unreachable")

    with patch("langfuse.get_client", return_value=_Boom()):
        with caplog.at_level(logging.WARNING, logger="backend.app.observability"):
            fresh_observability.flush_langfuse()  # Must not raise.

    assert any("Langfuse flush failed" in rec.message for rec in caplog.records)
