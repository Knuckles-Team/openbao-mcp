"""The connector declares only what it serves (CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R013)."""

from __future__ import annotations

import anyio
import pytest
from fastmcp import Client
from scion_sdk.connector._serve import build_server
from scion_sdk.manifest.connector_declaration import declaration_problems

from openbao_mcp.connector_declaration import DECLARATION

pytestmark = pytest.mark.spec("CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R013")


def test_the_declaration_names_only_what_the_connector_serves() -> None:
    async def served() -> dict[str, list[str]]:
        _, mcp = build_server("openbao_mcp", command_args=["--transport", "stdio"])
        async with Client(mcp) as client:
            tools = await client.list_tools()
        return {t.name: sorted(t.input_schema.get("properties", {})) for t in tools}

    assert declaration_problems(DECLARATION, anyio.run(served)) == ()


def test_the_core_can_read_and_write_a_secret_through_the_declared_capabilities() -> (
    None
):
    claims = {claim.id: claim for claim in DECLARATION.capabilities}
    assert claims["secrets.get"].tool == "openbao_kv2_get"
    assert claims["secrets.get"].arguments == {"key": "secret_path"}
    assert claims["secrets.set"].tool == "openbao_kv2_put"
    assert claims["secrets.set"].arguments == {
        "key": "secret_path",
        "value": "data.value",
    }


def test_the_core_can_create_a_secret_only_when_it_is_absent() -> None:
    """``secrets.create`` is the put with check-and-set zero: the store refuses an existing key."""
    claim = {c.id: c for c in DECLARATION.capabilities}["secrets.create"]
    assert claim.tool == "openbao_kv2_put"
    assert claim.fixed == {"cas": 0}
    assert claim.arguments == {"key": "secret_path", "value": "data.value"}
