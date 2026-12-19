"""CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001: the metadata operation is metadata-only.

The fake stands at the outbound boundary: it answers the KV v2 metadata
lookup and the token lookup with realistic shapes, and the schema test
asserts what leaves the connector — no value, data or token key at any
depth, and no policy rule (HCL) anywhere.

CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1 extends the file with the
names-and-versions list: the same fake answers the KV v2 list, the mount
table and the per-name metadata lookups, and the tests assert that the
reply carries names and version facts only — never a value.
"""

from __future__ import annotations

from typing import Any

import pytest
from scion_sdk.exceptions import RefusalError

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

SYS_MOUNTS = {
    "secret/": {
        "type": "kv",
        "accessor": "kv-test-accessor",
        "options": {"version": "2"},
    },
    "transit/": {"type": "transit", "accessor": "transit-test-accessor"},
}

LIST_RESPONSE = {
    "data": {
        "keys": ["app/db", "app/web", "notes"],
    }
}

LIST_METADATA = {
    "app/db": {
        "data": {
            "created_time": "2026-01-01T00:00:00Z",
            "current_version": 3,
            "deletion_time": "",
            "versions": {
                "1": {"created_time": "2026-01-01T00:00:00Z", "removal_time": None},
                "2": {"created_time": "2026-01-15T00:00:00Z", "removal_time": None},
                "3": {"created_time": "2026-02-01T00:00:00Z", "removal_time": None},
            },
        }
    },
    "app/web": {
        "data": {
            "created_time": "2026-01-02T00:00:00Z",
            "current_version": 1,
            "deletion_time": "",
            "versions": {
                "1": {"created_time": "2026-01-02T00:00:00Z", "removal_time": None},
            },
        }
    },
    "notes": {
        "data": {
            "created_time": "2026-01-03T00:00:00Z",
            "current_version": 2,
            "deletion_time": "2026-03-01T00:00:00Z",
            "versions": {
                "1": {"created_time": "2026-01-03T00:00:00Z", "removal_time": None},
                "2": {
                    "created_time": "2026-02-01T00:00:00Z",
                    "removal_time": "2026-03-01T00:00:00Z",
                },
            },
        }
    },
}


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
    def __init__(
        self,
        response: dict[str, Any],
        metadata_by_key: dict[str, Any] | None = None,
    ) -> None:
        self._response = response
        self._metadata_by_key = metadata_by_key

    def GetMetadata(self, ctx: Any, secret_path: str) -> dict[str, Any]:
        if self._metadata_by_key is not None:
            return self._metadata_by_key[secret_path]
        return self._response


class FakeLogical:
    def List(self, path: str) -> dict[str, Any]:
        return LIST_RESPONSE


class FakeClient:
    def __init__(self, metadata_by_key: dict[str, Any] | None = None) -> None:
        self._metadata_by_key = metadata_by_key

    def KVv2(self, mount_path: str) -> FakeKVv2:
        return FakeKVv2(METADATA_RESPONSE, self._metadata_by_key)

    def Logical(self) -> FakeLogical:
        return FakeLogical()

    def mount_table(self) -> dict[str, Any]:
        return SYS_MOUNTS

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
    assert mcp_secrets.LOGICAL_ACTIONS == frozenset({"metadata", "list_metadata"})


# spec: CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1
def test_list_metadata_returns_names_and_versions_and_no_value() -> None:
    result = mcp_secrets._dispatch_logical_action(
        FakeClient(LIST_METADATA),
        "list_metadata",
        secret_path="",
        mount_path="secret",
        prefix="app",
        page_size=2,
    )
    assert set(result) == {"names", "next_cursor"}
    names = result["names"]
    assert [entry["name"] for entry in names] == ["app/db", "app/web"]
    assert result["next_cursor"] == "2"
    entry = names[0]
    assert set(entry) == {
        "name",
        "current_version",
        "created",
        "updated",
        "deleted",
    }
    assert entry["current_version"] == 3
    assert entry["created"] == "2026-01-01T00:00:00Z"
    assert entry["updated"] == "2026-02-01T00:00:00Z"
    assert entry["deleted"] is False
    second_page = mcp_secrets._dispatch_logical_action(
        FakeClient(LIST_METADATA),
        "list_metadata",
        secret_path="",
        mount_path="secret",
        prefix="app",
        page_size=10,
        cursor="2",
    )
    assert [entry["name"] for entry in second_page["names"]] == ["notes"]
    assert second_page["next_cursor"] is None
    assert second_page["names"][0]["deleted"] is True
    keys = {key.lower() for key in _keys_at_depth(result)}
    assert not keys & FORBIDDEN_KEYS


# spec: CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1
def test_list_metadata_refuses_bad_mount_path_page_and_cursor() -> None:
    with pytest.raises(RefusalError) as exc_info:
        mcp_secrets._dispatch_logical_action(
            FakeClient(LIST_METADATA),
            "list_metadata",
            secret_path="",
            mount_path="transit",
            prefix="",
            page_size=10,
        )
    assert exc_info.value.reason == "MOUNT_NOT_ALLOWED"
    with pytest.raises(RefusalError) as exc_info:
        mcp_secrets._dispatch_logical_action(
            FakeClient(LIST_METADATA),
            "list_metadata",
            secret_path="",
            mount_path="secret",
            prefix="../etc",
            page_size=10,
        )
    assert exc_info.value.reason == "INVALID_PATH"
    with pytest.raises(RefusalError) as exc_info:
        mcp_secrets._dispatch_logical_action(
            FakeClient(LIST_METADATA),
            "list_metadata",
            secret_path="",
            mount_path="secret",
            prefix="app",
            page_size=101,
        )
    assert exc_info.value.reason == "PAGE_TOO_LARGE"
    with pytest.raises(RefusalError) as exc_info:
        mcp_secrets._dispatch_logical_action(
            FakeClient(LIST_METADATA),
            "list_metadata",
            secret_path="",
            mount_path="secret",
            prefix="app",
            page_size=10,
            cursor="soon",
        )
    assert exc_info.value.reason == "INVALID_PATH"
