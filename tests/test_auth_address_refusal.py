"""CONN-OPENBAO-MCP-R001.2: get_client refuses without an explicit address.

The connector builds its client only from an explicit server address
(``OPENBAO_URL``, falling back to ``OPENBAO_MCP_BASE_URL``). A missing or
blank address raises before any client is built; the plaintext localhost
fallback never exists.
"""

import pytest

from openbao_mcp.auth import get_client

pytestmark = pytest.mark.spec("CONN-OPENBAO-MCP-R001.2")


def test_get_client_refuses_without_an_explicit_address(monkeypatch):
    # No address in the configuration at all: refusal, never a fallback.
    monkeypatch.delenv("OPENBAO_URL", raising=False)
    monkeypatch.delenv("OPENBAO_MCP_BASE_URL", raising=False)

    with pytest.raises(RuntimeError, match="explicit server address"):
        get_client()


def test_get_client_refuses_a_blank_address(monkeypatch):
    # A whitespace-only address takes the same refusal as an absent one.
    monkeypatch.setenv("OPENBAO_URL", "   ")
    monkeypatch.delenv("OPENBAO_MCP_BASE_URL", raising=False)

    with pytest.raises(RuntimeError, match="explicit server address"):
        get_client()


def test_get_client_builds_from_the_explicit_address(monkeypatch):
    # The first-preference address is blank; the second-preference
    # OPENBAO_MCP_BASE_URL is explicit, so the client is built from it.
    monkeypatch.setenv("OPENBAO_URL", "  ")
    monkeypatch.setenv("OPENBAO_MCP_BASE_URL", "https://bao.example.internal")

    client = get_client()

    assert client is not None
    assert client.base_url == "https://bao.example.internal"
