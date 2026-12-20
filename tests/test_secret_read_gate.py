"""CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: value-bearing reads are
approval-gated and redacted by default.

The fake stands at the outbound boundary: a mock transport answers the KV
read with realistic shapes and records every request, so the tests prove
what leaves the connector (masked by default, clear only with the second
approval) and prove the refusal sends nothing upstream.
"""

from __future__ import annotations

import asyncio
import json
import logging

import httpx
import pytest
from scion_sdk.exceptions import RefusalError
from scion_sdk.http import client as sdk_http
from scion_sdk.mcp.secret_redaction import REDACTED

from openbao_mcp.api import api_client_base
from openbao_mcp.auth import get_client

READ_RESPONSE = {
    "data": {
        "data": {"password": "s3cret", "username": "user-example"},
        "metadata": {"current_version": 3},
    },
}

ENV = {
    "OPENBAO_URL": "https://bao.example.com",
    "OPENBAO_TOKEN": "t-placeholder",
}


def _configure(monkeypatch, captured, payload=None):
    """Route the governed client through a mock transport and record requests."""
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(
            200, json=payload if payload is not None else READ_RESPONSE
        )

    real = sdk_http.build_http_client
    monkeypatch.setattr(
        api_client_base,
        "build_http_client",
        lambda options, **kwargs: real(options, transport=httpx.MockTransport(handler)),
    )


# spec: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1
def test_a_value_read_refuses_without_approval_and_masks_values_when_approved(
    monkeypatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="openbao_mcp.secret_audit")
    captured: list[httpx.Request] = []
    _configure(monkeypatch, captured)
    client = get_client()

    # Without the approval the read sends nothing upstream and refuses.
    with pytest.raises(RefusalError) as exc_info:
        client.read_secret("secret", "app/db")
    assert exc_info.value.reason == "SECRET_READ_NOT_APPROVED"
    assert captured == []

    # A reveal without the approval refuses too; nothing is sent.
    with pytest.raises(RefusalError) as exc_info:
        client.read_secret("secret", "app/db", reveal=True)
    assert exc_info.value.reason == "SECRET_REVEAL_NOT_APPROVED"
    assert captured == []

    # The approved read goes upstream and answers masked: key names and
    # version, every value the shared redaction marker.
    result = client.read_secret("secret", "app/db", confirm=True)
    assert len(captured) == 1
    assert set(result) == {"path", "version", "keys"}
    assert result["path"] == "secret/data/app/db"
    assert result["version"] == 3
    assert result["keys"] == {"password": REDACTED, "username": REDACTED}
    assert "s3cret" not in json.dumps(result)
    assert "user-example" not in json.dumps(result)

    # The audit record holds the path, the key names and the approver —
    # never a value.
    records = [
        record for record in caplog.records if record.name == "openbao_mcp.secret_audit"
    ]
    assert len(records) == 1
    assert records[0].getMessage() == "secret_access"
    assert records[0].event == "secret_read"
    assert records[0].secret_path == "secret/data/app/db"
    assert records[0].key_names == ["password", "username"]
    assert records[0].approver == "explicit-confirm"
    assert "s3cret" not in caplog.text
    assert "s3cret" not in str(records[0].__dict__)

    # The values come back in clear only with reveal and the approval.
    revealed = client.read_secret("secret", "app/db", confirm=True, reveal=True)
    assert len(captured) == 2
    assert revealed["values"] == {"password": "s3cret", "username": "user-example"}


# spec: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1
def test_registered_value_reads_carry_no_read_only_annotation_and_gate(
    monkeypatch,
) -> None:
    captured: list[httpx.Request] = []
    _configure(monkeypatch, captured)

    from fastmcp import Client, FastMCP
    from fastmcp.exceptions import ToolError

    from openbao_mcp.mcp.mcp_secrets import register_secrets_tools

    mcp = FastMCP("openbao-read-gate-test")
    register_secrets_tools(mcp)

    async def calls():
        # The registered value reads carry no read-only annotation.
        for name in ("openbao_logical_read", "openbao_kv2_get", "openbao_kv1_get"):
            tool = await mcp.get_tool(name)
            assert tool.annotations is not None
            assert tool.annotations.read_only_hint is not True
        async with Client(mcp) as client:
            # A value read without the approval refuses; nothing is sent.
            with pytest.raises(ToolError) as exc_info:
                await client.call_tool("openbao_kv2_get", {"secret_path": "app/db"})
            assert "is not approved" in str(exc_info.value)
            assert captured == []
            # The approved read answers masked.
            masked = await client.call_tool(
                "openbao_kv2_get",
                {"secret_path": "app/db", "confirm": True},
            )
            return masked

    masked = asyncio.run(calls())
    assert len(captured) == 1
    assert masked.data["keys"] == {"password": REDACTED, "username": REDACTED}
    assert "s3cret" not in json.dumps(masked.data)
