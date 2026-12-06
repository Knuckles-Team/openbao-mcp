"""Regression tests for rotate_secret.py's in-house OpenBao token minting.

Loads ``skills/secret-vault-manager/scripts/rotate_secret.py`` by path (same
pattern as test_rotation_lib.py) and exercises the mint-decision logic
without any live kubectl/cluster/OpenBao access -- ``mint_openbao_token`` is
monkeypatched so no subprocess is ever spawned. This pins:

  - OPENBAO_TOKEN (registered in AUTO_MINTABLE) auto-mints via the in-house
    path instead of refusing.
  - Anything NOT registered (e.g. MATTERMOST_TOKEN, a Keycloak client
    secret) still returns None -- the hard refusal in cmd_execute is
    unchanged for credential types this tool has no verified mint path for.
  - The safe description returned alongside the minted value never contains
    the value itself.
  - mint_openbao_token is invoked with exactly the policy registered for
    that credential (least-privilege: OPENBAO_TOKEN mints agent-apps-rw
    tokens, never anything broader) and a bounded TTL: the default is at
    most 1h and an operator override above the 24h maximum refuses before
    any mint call (CONN-OPENBAO-MCP-R001.1).
  - The mint path goes through the connector's governed client: the skill
    script carries no raw urllib request of its own (CONN-OPENBAO-MCP-R001).
"""

import importlib.util
import json
import secrets
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("CONN-OPENBAO-MCP-R001.1")

_SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "openbao_mcp"
    / "skills"
    / "secret-vault-manager"
    / "scripts"
    / "rotate_secret.py"
)

_spec = importlib.util.spec_from_file_location("rotate_secret", _SCRIPT)
rs = importlib.util.module_from_spec(_spec)
sys.modules["rotate_secret"] = rs
_spec.loader.exec_module(rs)


def test_auto_mintable_registry_is_least_privilege():
    # Only OpenBao's own token type is auto-mintable, and only with the
    # agent-apps-rw policy -- never anything broader (e.g. never "root").
    assert set(rs.AUTO_MINTABLE.keys()) == {"OPENBAO_TOKEN"}
    policy, ttl = rs.AUTO_MINTABLE["OPENBAO_TOKEN"]
    assert policy == "agent-apps-rw"
    assert ttl == rs.MINT_TTL_DEFAULT == "1h"
    assert rs._ttl_seconds(ttl) <= rs._ttl_seconds("1h")


def test_mint_provider_value_returns_none_for_unregistered_credential():
    # Mattermost tokens have no in-house mint path -- must fall back to the
    # existing refusal, never silently invent something.
    assert rs.mint_provider_value("MATTERMOST_TOKEN") is None
    assert rs.mint_provider_value("SOME_OTHER_CLIENT_SECRET") is None


def test_mint_provider_value_auto_mints_openbao_token(monkeypatch):
    calls = []

    def fake_mint(policy, ttl):
        calls.append((policy, ttl))
        return "FAKE-TOKEN-VALUE-NEVER-LOGGED", "acc-123"

    monkeypatch.setattr(rs, "mint_openbao_token", fake_mint)

    result = rs.mint_provider_value("OPENBAO_TOKEN")
    assert result is not None
    new_value, description = result

    assert new_value == "FAKE-TOKEN-VALUE-NEVER-LOGGED"
    assert calls == [("agent-apps-rw", "1h")]

    # The safe description must never leak the minted value itself.
    assert "FAKE-TOKEN-VALUE-NEVER-LOGGED" not in description
    assert "acc-123" in description
    assert "agent-apps-rw" in description


def test_mint_ttl_default_is_short_lived_and_override_above_max_refuses(monkeypatch):
    # CONN-OPENBAO-MCP-R001.1: the default TTL is at most one hour, and an
    # operator override is accepted only up to the 24h maximum.
    assert rs.MINT_TTL_DEFAULT == "1h"
    assert rs.MINT_TTL_MAX == "24h"
    policy, ttl = rs.AUTO_MINTABLE["OPENBAO_TOKEN"]
    assert rs._ttl_seconds(ttl) <= rs._ttl_seconds("1h")

    seen = []

    def fake_mint(pol, t):
        seen.append((pol, t))
        return "s.fixture-value", "acc-1"

    monkeypatch.setattr(rs, "mint_openbao_token", fake_mint)

    # No override: the bounded default is used. An override up to the
    # maximum is accepted.
    rs.mint_provider_value("OPENBAO_TOKEN")
    rs.mint_provider_value("OPENBAO_TOKEN", "24h")
    rs.mint_provider_value("OPENBAO_TOKEN", "30m")
    assert seen == [
        ("agent-apps-rw", "1h"),
        ("agent-apps-rw", "24h"),
        ("agent-apps-rw", "30m"),
    ]

    # An override above the maximum -- including the old 768h default --
    # refuses before any mint call.
    for bad in ("25h", "48h", "768h"):
        with pytest.raises(ValueError, match="at most 24h"):
            rs.mint_provider_value("OPENBAO_TOKEN", bad)
    # A malformed or non-positive TTL refuses too.
    for bad in ("abc", "1d", "1.5h", "24h01s", "0s", "-1h"):
        with pytest.raises(ValueError):
            rs.mint_provider_value("OPENBAO_TOKEN", bad)
    assert len(seen) == 3  # no mint happened for any refused value


def test_mint_path_goes_through_the_governed_client_without_raw_urllib():
    # CONN-OPENBAO-MCP-R001: every OpenBao request of the skill script goes
    # through the governed client; the script carries no raw urllib request.
    source = _SCRIPT.read_text()
    assert "urllib" not in source
    for helper in (rs._KV_HELPER, rs._MINT_HELPER):
        assert "from openbao_mcp.api.api_client_full import Client" in helper
        assert "Client(base_url" in helper
    assert '"/v1/auth/token/create"' in rs._MINT_HELPER


def test_minted_token_value_never_appears_in_output_or_errors(monkeypatch, capsys):
    # A credential-shaped token is built at run time -- no fixture constant
    # ever holds a secret value (secret-bearing data discipline).
    minted = "s." + secrets.token_hex(16)
    admin = "hvc." + secrets.token_hex(16)

    seen_inputs = []

    class FakeCompletedProcess:
        stdout = json.dumps({"client_token": minted, "accessor": "acc-1"}) + "\n"

    def fake_run(cmd, **kwargs):
        seen_inputs.append(" ".join(str(part) for part in cmd))
        seen_inputs.append(str(kwargs.get("input", "")))
        return FakeCompletedProcess()

    monkeypatch.setattr(rs.subprocess, "run", fake_run)

    token, description = rs.mint_provider_value("OPENBAO_TOKEN")
    captured = capsys.readouterr()

    assert token == minted
    for secret in (minted, admin):
        # The safe description, the process output and the kubectl command
        # line or stdin never carry a credential value.
        assert secret not in description
        assert secret not in captured.out
        assert secret not in captured.err
        assert all(secret not in part for part in seen_inputs)

    # The error path never echoes a credential either.
    class FakeErrorProcess:
        stdout = '{"error": "token/create failed: Exception: API error: 403: denied"}\n'

    monkeypatch.setattr(rs.subprocess, "run", lambda *a, **k: FakeErrorProcess())
    with pytest.raises(RuntimeError) as excinfo:
        rs.mint_provider_value("OPENBAO_TOKEN")
    assert minted not in str(excinfo.value)
    assert admin not in str(excinfo.value)


def test_mint_openbao_token_raises_on_helper_error(monkeypatch):
    class FakeCompletedProcess:
        stdout = '{"error": "OPENBAO_ADMIN_TOKEN not set on this pod"}\n'

    def fake_run(*args, **kwargs):
        return FakeCompletedProcess()

    monkeypatch.setattr(rs.subprocess, "run", fake_run)

    with pytest.raises(RuntimeError, match="OPENBAO_ADMIN_TOKEN not set"):
        rs.mint_openbao_token("agent-apps-rw", "1h")


def test_mint_openbao_token_returns_token_and_accessor_on_success(monkeypatch):
    class FakeCompletedProcess:
        stdout = '{"client_token": "s.abcdefghijklmnop", "accessor": "acc-999"}\n'

    def fake_run(*args, **kwargs):
        return FakeCompletedProcess()

    monkeypatch.setattr(rs.subprocess, "run", fake_run)

    token, accessor = rs.mint_openbao_token("agent-apps-rw", "1h")
    assert token == "s.abcdefghijklmnop"
    assert accessor == "acc-999"
