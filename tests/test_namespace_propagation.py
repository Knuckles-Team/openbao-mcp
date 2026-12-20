"""CONN-OPENBAO-MCP-R001.3: namespace propagation to new secret clients.

The configured OPENBAO_NAMESPACE reaches the request headers of every
client ``get_client`` builds; a per-call ``namespace`` argument overrides
that default for one request only; an empty override targets the root
namespace; the selection is never cached across calls.
"""

import asyncio

import httpx
import pytest
from scion_sdk.http import client as sdk_http

from openbao_mcp.api import api_client_base
from openbao_mcp.auth import get_client

pytestmark = pytest.mark.spec("CONN-OPENBAO-MCP-R001.3")

BASE_ENV = {
    "OPENBAO_URL": "https://bao.example.com",
    "OPENBAO_TOKEN": "t-placeholder",
}


def _install(monkeypatch, handler):
    """Route every governed client built in this test through a mock transport."""
    real = sdk_http.build_http_client

    def build(options, **kwargs):
        return real(options, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(api_client_base, "build_http_client", build)


def _configure(monkeypatch, captured, namespace, *, status=200, payload=None):
    """Set the connector environment and capture the requests a handler sees."""

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(
            status,
            json=payload
            if payload is not None
            else {"data": {"data": {"value": "s3cret"}, "keys": []}},
        )

    for key, value in BASE_ENV.items():
        monkeypatch.setenv(key, value)
    if namespace is None:
        monkeypatch.delenv("OPENBAO_NAMESPACE", raising=False)
    else:
        monkeypatch.setenv("OPENBAO_NAMESPACE", namespace)
    _install(monkeypatch, handler)


def test_configured_namespace_reaches_the_request_headers(monkeypatch):
    """The default namespace reaches the governed request, not just the client."""
    captured = []
    _configure(monkeypatch, captured, "team-a")

    client = get_client()
    client.read_secret("secret", "app/db", confirm=True)
    client.list_secrets("secret", "app")

    for request in captured:
        assert request.headers["x-vault-namespace"] == "team-a"
        assert request.headers["x-bao-namespace"] == "team-a"


def test_every_new_client_inherits_the_configured_namespace(monkeypatch):
    """Each client get_client builds carries the default; none caches another's."""
    captured = []
    _configure(monkeypatch, captured, "team-a")

    get_client().read_secret("secret", "app/db", confirm=True)
    get_client().list_secrets("secret", "app")

    for request in captured:
        assert request.headers["x-vault-namespace"] == "team-a"


def test_without_a_configured_namespace_the_root_is_targeted(monkeypatch):
    """No OPENBAO_NAMESPACE means no namespace headers: the root namespace."""
    captured = []
    _configure(monkeypatch, captured, None)

    get_client().read_secret("secret", "app/db", confirm=True)

    assert "x-vault-namespace" not in captured[0].headers
    assert "x-bao-namespace" not in captured[0].headers


def test_per_call_namespace_override_wins_and_does_not_leak(monkeypatch):
    """The override scopes one request; the next call returns to the default."""
    captured = []
    _configure(monkeypatch, captured, "team-a")
    client = get_client()

    client.read_secret("secret", "app/db", namespace="team-b", confirm=True)
    assert captured[0].headers["x-vault-namespace"] == "team-b"
    assert captured[0].headers["x-bao-namespace"] == "team-b"

    client.read_secret("secret", "app/db", confirm=True)
    assert captured[1].headers["x-vault-namespace"] == "team-a"


def test_empty_override_targets_root_without_leaking(monkeypatch):
    """An empty override reaches the root namespace and is not remembered."""
    captured = []
    _configure(monkeypatch, captured, "team-a")
    client = get_client()

    client.read_secret("secret", "app/db", namespace="", confirm=True)
    assert not captured[0].headers.get("x-vault-namespace")
    assert not captured[0].headers.get("x-bao-namespace")

    client.read_secret("secret", "app/db", confirm=True)
    assert captured[1].headers["x-vault-namespace"] == "team-a"


def test_list_secrets_honors_the_per_call_namespace(monkeypatch):
    """The list operation carries the override on its LIST request."""
    captured = []
    _configure(monkeypatch, captured, "team-a")
    client = get_client()

    client.list_secrets("secret", "app", namespace="team-b")

    assert captured[0].method == "LIST"
    assert captured[0].headers["x-vault-namespace"] == "team-b"


def test_unauthorized_namespace_stays_a_permission_error(monkeypatch):
    """A namespace the credential may not read stays an API permission error."""
    captured = []
    _configure(
        monkeypatch,
        captured,
        "team-a",
        status=403,
        payload={"errors": ["permission denied"]},
    )
    client = get_client()

    with pytest.raises(Exception, match="API error: 403"):
        client.read_secret("secret", "app/db", namespace="forbidden", confirm=True)


def test_secret_tools_expose_the_namespace_override(monkeypatch):
    """The typed secret tools carry the override through to the request."""
    from fastmcp import Client, FastMCP

    from openbao_mcp.mcp.mcp_secrets import register_secrets_tools

    captured = []
    _configure(monkeypatch, captured, "team-a")

    mcp = FastMCP("openbao-namespace-test")
    register_secrets_tools(mcp)

    async def calls():
        async with Client(mcp) as client:
            await client.call_tool(
                "openbao_kv2_get",
                {"secret_path": "app/db", "namespace": "team-b", "confirm": True},
            )
            await client.call_tool(
                "openbao_kv2_get", {"secret_path": "app/db", "confirm": True}
            )
            await client.call_tool(
                "openbao_logical_list",
                {"path": "secret/metadata/app", "namespace": ""},
            )

    asyncio.run(calls())

    assert captured[0].headers["x-vault-namespace"] == "team-b"
    assert captured[1].headers["x-vault-namespace"] == "team-a"
    assert not captured[2].headers.get("x-vault-namespace")
