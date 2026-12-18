"""CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: every value-bearing read
declares the gated (destructive) effect; the metadata reads stay read.

The enumeration reads the served surface. The registered reads carry the
destructive annotation inline (the row's Shape: the surface audit reads
it), so the door classifies them as the gated class. The generated read
operation tool declares itself with the SDK declaration, which makes its
served tool ask for the confirmation before the call proceeds; on
scion-sdk 0.17 the declaration is the owner-approval gate until
``approval_required`` lands.
"""

from __future__ import annotations

import asyncio

from scion_sdk.mcp.destructive import is_declared_destructive

from openbao_mcp.api_client import ToolSurfaceApi

#: The served reads that can return secret values (R005.1): the three
#: registered reads and the generated read operation tool.
VALUE_BEARING_READS = frozenset(
    {
        "openbao_logical_read",
        "openbao_kv2_get",
        "openbao_kv1_get",
        "openbao_read_secret",
    }
)

#: The generated read operation tool: it declares the effect with the SDK
#: declaration on its client method, not with a registration annotation.
GENERATED_READ = "openbao_read_secret"

#: The served reads that answer with names and version facts only
#: (R001, R001.1): they need no approval and stay read.
LIST_METADATA_READS = frozenset(
    {
        "openbao_logical_list",
        "openbao_kv2_metadata",
        "openbao_kv2_list_metadata",
        "openbao_list_secrets",
    }
)


def _served_tools():
    from scion_sdk.connector import build_server

    _, mcp = build_server(
        "openbao_mcp", command_args=["--transport", "stdio", "--auth-type", "none"]
    )

    async def listing():
        return {tool.name: tool for tool in await mcp.list_tools()}

    return asyncio.run(listing())


# spec: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1
def test_value_bearing_reads_declare_the_gated_effect() -> None:
    tools = _served_tools()
    assert VALUE_BEARING_READS <= set(tools), "a value-bearing read is no longer served"
    for name in sorted(VALUE_BEARING_READS - {GENERATED_READ}):
        annotations = tools[name].annotations
        assert annotations is not None
        assert annotations.destructive_hint is True
        assert annotations.read_only_hint is not True
    # The generated read declares the effect with the SDK declaration: the
    # served tool asks for the confirmation before the call proceeds.
    assert is_declared_destructive(ToolSurfaceApi.read_secret)
    for name in sorted(LIST_METADATA_READS):
        assert name in tools, "a list-metadata read is no longer served"
        annotations = tools[name].annotations
        assert annotations is not None
        assert annotations.read_only_hint is True
