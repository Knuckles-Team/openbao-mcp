"""CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001: the metadata operation is metadata-only.

The fake stands at the outbound boundary: it answers the KV v2 metadata
lookup and the token lookup with realistic shapes, and the schema test
asserts what leaves the connector — no value, data or token key at any
depth, and no policy rule (HCL) anywhere.
"""

from __future__ import annotations

from typing import Any

import pytest

from openbao_mcp.mcp import mcp_secrets

METADATA_RESPONSE = {
    "request_id": "req-1",
    "lease_id": "",
    "renewable": False,
    "lease_duration": 0,
    "data": {
        "created_time": "2026-01-01T00:00:00Z",
        "current_version": 2,
        "custom_metadata": None,
        "deletion_time": "",
        "destroyed": False,
        "max_versions": 0,
        "versions": {
            "1": {"created_time": "2026-01-01T00:00:00Z", "removal_time": None},
            "2": {"created_time": "2026-02-01T00:00:00Z", "removal_time": None},
        },
    },
    "warnings": None,
}

FORBIDDEN_KEYS = {"value", "data", "token"}


class FakeTokenAuth:
    def LookupSelf(self) -> dict[str, Any]:
        return {
            "data": {
                "policies": ["default", "secret-reader"],
                "creation_ttl": 2764800,
            }
        }


class FakeAuth:
    def Token(self) -> FakeTokenAuth:
        return FakeTokenAuth()


class FakeKVv2:
    def __init__(self, response: dict[str, Any]) -> None:
        self._response = response

    def GetMetadata(self, ctx: Any, secret_path: str) -> dict[str, Any]:
        return self._response


class FakeClient:
    def KVv2(self, mount_path: str) -> FakeKVv2:
        return FakeKVv2(METADATA_RESPONSE)

    def Auth(self) -> FakeAuth:
        return FakeAuth()


def _keys_at_depth(node: Any):
    if isinstance(node, dict):
        for key, child in node.items():
            yield str(key)
            yield from _keys_at_depth(child)
    elif isinstance(node, (list, tuple)):
        for child in node:
            yield from _keys_at_depth(child)


@pytest.mark.spec("CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001")
def test_metadata_response_has_no_value_data_or_token_key() -> None:
    result = mcp_secrets._dispatch_logical_action(
        FakeClient(), "metadata", secret_path="app", mount_path="secret"
    )
    assert set(result) == {
        "path",
        "current_version",
        "created",
        "updated",
        "capabilities",
    }
    assert result["path"] == "secret/data/app"
    assert result["current_version"] == 2
    assert result["created"] == "2026-01-01T00:00:00Z"
    assert result["updated"] == "2026-02-01T00:00:00Z"
    assert result["capabilities"] == {
        "default": ["secret/data/app"],
        "secret-reader": ["secret/data/app"],
    }
    keys = {key.lower() for key in _keys_at_depth(result)}
    assert not keys & FORBIDDEN_KEYS


@pytest.mark.spec("CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001")
def test_only_the_metadata_action_dispatches() -> None:
    with pytest.raises(ValueError):
        mcp_secrets._dispatch_logical_action(FakeClient(), "read", secret_path="app")
    assert mcp_secrets.LOGICAL_ACTIONS == frozenset({"metadata"})
