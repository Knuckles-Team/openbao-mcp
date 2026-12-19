"""CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2: the generated write is
create-only, approved, and value-free in every observable.

The fake stands at the outbound boundary: it answers the metadata lookup
with the server's 404 shape while the path is absent, records the request
body of every write, and answers the write with the KV v2 response shape.
The tests read the generated value out of the recorded request body — the
only place it may appear — and assert the reply and the audit record hold
no value.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import pytest
from scion_sdk.exceptions import RefusalError

from openbao_mcp.mcp import mcp_secrets

SYS_MOUNTS = {
    "secret/": {
        "type": "kv",
        "accessor": "kv-test-accessor",
        "options": {"version": "2"},
    },
    "transit/": {"type": "transit", "accessor": "transit-test-accessor"},
}

GENERATORS = {"token": {"length": 32, "charset": "base64url"}}

WRITE_RESPONSE = {
    "data": {"created_time": "2026-04-01T00:00:00Z", "version": 1},
}


class FakeState:
    def __init__(self, exists: bool = False) -> None:
        self.exists = exists
        self.writes: list[dict[str, Any]] = []


class FakeKVv2:
    def __init__(self, state: FakeState) -> None:
        self._state = state

    def GetMetadata(self, ctx: Any, secret_path: str) -> dict[str, Any]:
        if self._state.exists:
            return {"data": {"current_version": 1, "versions": {"1": {}}}}
        # The client raises this exact shape for an HTTP 404.
        raise Exception("API error: 404: secret not found")

    def Put(
        self,
        ctx: Any,
        secret_path: str,
        data: dict,
        options: dict | None = None,
    ) -> dict[str, Any]:
        # The real boundary serializes the body at request time, before
        # the connector clears its generated values.
        self._state.writes.append({"data": dict(data), "options": options})
        return WRITE_RESPONSE


class FakeClient:
    def __init__(self, state: FakeState) -> None:
        self._state = state

    def KVv2(self, mount_path: str) -> FakeKVv2:
        return FakeKVv2(self._state)

    def mount_table(self) -> dict[str, Any]:
        return SYS_MOUNTS


# spec: CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2
@pytest.mark.asyncio
async def test_existing_path_is_refused_and_the_reply_and_logs_hold_no_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="openbao_mcp.secret_audit")
    state = FakeState(exists=False)
    result = await mcp_secrets._dispatch_generated_write(
        FakeClient(state),
        secret_path="team/api",
        generators=GENERATORS,
        mount_path="secret",
        confirm=True,
    )
    # The value was written — and exists only in the recorded request body.
    assert len(state.writes) == 1
    assert state.writes[0]["options"] == {"cas": 0}
    value = state.writes[0]["data"]["token"]
    assert len(value) == 32
    # The reply is the closed key set; no value anywhere in it.
    assert set(result) == {"path", "version", "created"}
    assert result["path"] == "secret/data/team/api"
    assert result["version"] == 1
    assert value not in json.dumps(result)
    # The audit record names the path and the key names; no value in it.
    records = [
        record for record in caplog.records if record.name == "openbao_mcp.secret_audit"
    ]
    assert len(records) == 1
    assert records[0].getMessage() == "secret_access"
    assert records[0].key_names == ["token"]
    assert records[0].secret_path == "secret/data/team/api"
    assert value not in caplog.text
    assert value not in str(records[0].__dict__)
    # The path now exists: the same write is refused and nothing is written.
    state.exists = True
    with pytest.raises(RefusalError) as exc_info:
        await mcp_secrets._dispatch_generated_write(
            FakeClient(state),
            secret_path="team/api",
            generators=GENERATORS,
            mount_path="secret",
            confirm=True,
        )
    assert exc_info.value.reason == "PATH_EXISTS"
    assert len(state.writes) == 1


# spec: CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2
@pytest.mark.asyncio
async def test_unapproved_generated_write_is_refused_before_anything_upstream() -> None:
    state = FakeState(exists=False)
    client = FakeClient(state)
    with pytest.raises(RefusalError) as exc_info:
        await mcp_secrets._dispatch_generated_write(
            client,
            secret_path="team/api",
            generators=GENERATORS,
            mount_path="secret",
            confirm=False,
        )
    assert exc_info.value.reason == "WRITE_NOT_APPROVED"
    assert state.writes == []
    assert mcp_secrets.WRITE_ACTIONS == frozenset({"put_generated"})
    with pytest.raises(ValueError):
        await mcp_secrets._dispatch_write_action(
            client, "delete", secret_path="team/api"
        )


# spec: CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2
@pytest.mark.asyncio
async def test_generated_write_refuses_bad_path_generator_and_mount() -> None:
    state = FakeState(exists=False)

    async def dispatch(**kwargs: Any):
        kwargs.setdefault("generators", GENERATORS)
        kwargs.setdefault("mount_path", "secret")
        kwargs.setdefault("confirm", True)
        return await mcp_secrets._dispatch_generated_write(FakeClient(state), **kwargs)

    with pytest.raises(RefusalError) as exc_info:
        await dispatch(secret_path="../etc/passwd")
    assert exc_info.value.reason == "INVALID_PATH"
    with pytest.raises(RefusalError) as exc_info:
        await dispatch(secret_path="")
    assert exc_info.value.reason == "INVALID_PATH"
    with pytest.raises(RefusalError) as exc_info:
        await dispatch(secret_path="team/api", generators=None)
    assert exc_info.value.reason == "GENERATOR_INVALID"
    with pytest.raises(RefusalError) as exc_info:
        await dispatch(
            secret_path="team/api",
            generators={"token": {"length": 10, "charset": "alnum"}},
        )
    assert exc_info.value.reason == "GENERATOR_INVALID"
    with pytest.raises(RefusalError) as exc_info:
        await dispatch(
            secret_path="team/api",
            generators={"token": {"length": 200, "charset": "alnum"}},
        )
    assert exc_info.value.reason == "GENERATOR_INVALID"
    with pytest.raises(RefusalError) as exc_info:
        await dispatch(
            secret_path="team/api",
            generators={"token": {"length": 32, "charset": "sha256"}},
        )
    assert exc_info.value.reason == "GENERATOR_INVALID"
    with pytest.raises(RefusalError) as exc_info:
        await dispatch(secret_path="team/api", mount_path="transit")
    assert exc_info.value.reason == "MOUNT_NOT_ALLOWED"
    assert state.writes == []
