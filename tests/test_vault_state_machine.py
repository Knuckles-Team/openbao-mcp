"""CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R015: vault seal state and secret-version state.

The fake stands at the outbound boundary: it answers the seal-status and KV v2 calls with the
shapes the vault returns, and keeps a real version table so each edge is observed by what the
vault holds afterwards.
"""

from __future__ import annotations

import asyncio
import itertools
from typing import Any

import pytest
from fastmcp import FastMCP

from openbao_mcp.connector_contracts import (
    VAULT_EDGES,
    VERSION_EDGES,
    SecretVersionState,
    VaultEvent,
    VaultState,
    VersionEvent,
)
from openbao_mcp.mcp.mcp_secrets import register_secrets_tools
from openbao_mcp.vault_state import (
    destroy_digest,
    transition,
    vault_state,
    vault_transition,
    version_state,
)

pytestmark = pytest.mark.spec("CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R015")

SEAL_STATUS = {
    VaultState.UNINITIALIZED: {"initialized": False, "sealed": True},
    VaultState.SEALED: {"initialized": True, "sealed": True},
    VaultState.UNSEALED: {"initialized": True, "sealed": False},
}
S = SecretVersionState


class _KV2:
    def __init__(self, store: _Vault) -> None:
        self.store = store
        self.calls = store.calls

    def GetMetadata(self, ctx: Any, path: str) -> dict[str, Any]:
        if not self.store.versions:
            raise Exception("API error: 404")
        versions = {
            str(n): {
                "deletion_time": "t" if s is S.DELETED else "",
                "destroyed": s is S.DESTROYED,
            }
            for n, s in self.store.versions.items()
        }
        return {
            "data": {"current_version": max(self.store.versions), "versions": versions}
        }

    def GetVersion(self, ctx: Any, path: str, version: int) -> dict[str, Any]:
        self.calls.append(("read", version))
        return {"data": {"data": {"value": "x"}}}

    def Delete(self, ctx: Any, path: str) -> dict[str, Any]:
        self.calls.append(("delete", None))
        self.store.versions[max(self.store.versions)] = S.DELETED
        return {"status": "success"}

    def Undelete(self, ctx: Any, path: str, versions: list[int]) -> dict[str, Any]:
        self.calls.append(("undelete", tuple(versions)))
        for n in versions:
            self.store.versions[n] = S.CURRENT
        return {"status": "success"}

    def Destroy(self, ctx: Any, path: str, versions: list[int]) -> dict[str, Any]:
        self.calls.append(("destroy", tuple(versions)))
        for n in versions:
            self.store.versions[n] = S.DESTROYED
        return {"status": "success"}

    def Put(
        self, ctx: Any, path: str, data: dict, cas: int | None = None
    ) -> dict[str, Any]:
        self.calls.append(("put", cas))
        return {"data": {"version": 1}}

    def Patch(self, ctx: Any, path: str, data: dict) -> dict[str, Any]:
        self.calls.append(("patch", None))
        return {"status": "success"}


class _Sys:
    def __init__(self, vault: _Vault) -> None:
        self.vault = vault

    def SealStatus(self) -> dict[str, Any]:
        return SEAL_STATUS[self.vault.state]


class _Vault:
    """A vault client: a seal state and a table of secret versions."""

    def __init__(
        self, state: VaultState = VaultState.UNSEALED, **versions: Any
    ) -> None:
        self.state = state
        self.versions: dict[int, SecretVersionState] = {
            int(k.removeprefix("v")): v for k, v in versions.items()
        }
        self.calls: list[tuple[str, Any]] = []

    def Sys(self) -> _Sys:
        return _Sys(self)

    def KVv2(self, mount: str) -> _KV2:
        return _KV2(self)

    def KVv1(self, mount: str) -> Any:
        outer = self

        class _V1:
            def Put(self, ctx: Any, path: str, data: dict) -> dict:
                outer.calls.append(("kv1_put", None))
                return {}

            def Delete(self, ctx: Any, path: str) -> dict:
                outer.calls.append(("kv1_delete", None))
                return {}

        return _V1()

    def Logical(self) -> Any:
        outer = self

        class _L:
            def Write(self, path: str, data: dict) -> dict:
                outer.calls.append(("write", None))
                return {}

            def WriteBytes(self, path: str, data: bytes) -> dict:
                outer.calls.append(("write_bytes", None))
                return {}

            def Delete(self, path: str) -> dict:
                outer.calls.append(("logical_delete", None))
                return {}

        return _L()


def _tool(name: str):
    mcp = FastMCP("t")
    register_secrets_tools(mcp)
    return asyncio.run(mcp.get_tool(name)).fn


def _call(name: str, vault: _Vault, **arguments: Any) -> Any:
    fn = _tool(name)
    named = fn.__code__.co_varnames[: fn.__code__.co_argcount]
    defaults = {"mount_path": "secret", "namespace": None, "version": None, "cas": None}
    given = {**{k: v for k, v in defaults.items() if k in named}, **arguments}
    return asyncio.run(fn(client=vault, ctx=None, **given))


@pytest.mark.parametrize("state", list(VaultState))
def test_the_vault_state_is_read_from_the_seal_status(state: VaultState) -> None:
    assert vault_state(_Vault(state)) is state


@pytest.mark.parametrize(
    ("edge", "target"), list(VAULT_EDGES.items()), ids=lambda v: str(v)
)
def test_each_vault_edge_moves_as_the_table_says(edge: Any, target: VaultState) -> None:
    assert vault_transition(*edge) is target


def test_every_other_vault_pair_is_illegal() -> None:
    for pair in itertools.product(VaultState, VaultEvent):
        if pair not in VAULT_EDGES:
            with pytest.raises(ValueError, match="VAULT_TRANSITION_ILLEGAL"):
                vault_transition(*pair)


WRITES: dict[str, dict[str, Any]] = {
    "openbao_logical_write": {"path": "p", "data": {}},
    "openbao_logical_write_bytes": {"path": "p", "data_bytes": "x"},
    "openbao_logical_delete": {"path": "p", "confirm": True},
    "openbao_kv2_put": {"secret_path": "a", "data": {"value": "v"}, "cas": None},
    "openbao_kv2_patch": {"secret_path": "a", "new_data": {}},
    "openbao_kv2_delete": {"secret_path": "a", "confirm": True},
    "openbao_kv2_undelete": {"secret_path": "a", "versions": [1]},
    "openbao_kv2_destroy": {"secret_path": "a", "version": 1, "approval": None},
    "openbao_kv1_put": {"secret_path": "a", "data": {}},
    "openbao_kv1_delete": {"secret_path": "a", "confirm": True},
}


@pytest.mark.parametrize("state", [VaultState.SEALED, VaultState.UNINITIALIZED])
@pytest.mark.parametrize("tool", sorted(WRITES))
def test_sealed_vault_refuses_every_write(tool: str, state: VaultState) -> None:
    vault = _Vault(state, v1=S.CURRENT)
    arguments = dict(WRITES[tool])
    if tool == "openbao_kv2_destroy":
        arguments["approval"] = {
            "approved_by": "operator",
            "digest": destroy_digest("secret", "a", 1),
        }
    answer = _call(tool, vault, **arguments)
    code = "VAULT_SEALED" if state is VaultState.SEALED else "VAULT_UNINITIALIZED"
    assert answer["error"] == code and answer["state"] == str(state)
    assert vault.calls == []


@pytest.mark.parametrize(
    ("edge", "target"), list(VERSION_EDGES.items()), ids=lambda v: str(v)
)
def test_each_version_edge_moves_as_the_table_says(edge: Any, target: S) -> None:
    assert transition(*edge) is target


def test_every_other_version_pair_is_refused_with_its_typed_code() -> None:
    for state, event in itertools.product(S, VersionEvent):
        if (state, event) not in VERSION_EDGES:
            answer = transition(state, event)
            assert isinstance(answer, dict)
            assert answer["error"] == "SECRET_VERSION_STATE_ILLEGAL"
            assert answer["state"] == str(state)


def test_a_destroyed_version_is_not_readable_and_has_no_exit() -> None:
    assert not [edge for edge in VERSION_EDGES if edge[0] is S.DESTROYED]
    vault = _Vault(v1=S.DESTROYED)
    answer = _call("openbao_kv2_get", vault, secret_path="a", version=1)
    assert answer == {
        "error": "SECRET_VERSION_GONE",
        "version": 1,
        "state": "destroyed",
    }
    assert vault.calls == []
    for event in VersionEvent:
        assert transition(S.DESTROYED, event)["error"] == "SECRET_VERSION_STATE_ILLEGAL"


def test_a_deleted_version_is_refused_naming_its_state_and_a_current_one_is_read() -> (
    None
):
    vault = _Vault(v1=S.DELETED, v2=S.CURRENT)
    assert (
        _call("openbao_kv2_get", vault, secret_path="a", version=1)["state"]
        == "deleted"
    )
    assert "data" in _call("openbao_kv2_get", vault, secret_path="a", version=2)


def test_destroy_without_approval_is_refused() -> None:
    vault = _Vault(v1=S.DELETED)
    bare = _call(
        "openbao_kv2_destroy", vault, secret_path="a", version=1, approval=None
    )
    assert bare["error"] == "SECRET_DESTROY_REQUIRES_APPROVAL"
    assert bare["digest"] == destroy_digest("secret", "a", 1)
    other = {"approved_by": "op", "digest": destroy_digest("secret", "a", 2)}
    wrong = _call(
        "openbao_kv2_destroy", vault, secret_path="a", version=1, approval=other
    )
    assert wrong["error"] == "SECRET_DESTROY_REQUIRES_APPROVAL"
    unnamed = {"digest": destroy_digest("secret", "a", 1)}
    assert (
        _call(
            "openbao_kv2_destroy", vault, secret_path="a", version=1, approval=unnamed
        )["error"]
        == "SECRET_DESTROY_REQUIRES_APPROVAL"
    )
    assert vault.calls == [] and vault.versions[1] is S.DELETED


@pytest.mark.parametrize("start", [S.CURRENT, S.DELETED])
def test_destroy_with_a_bound_approval_reaches_destroyed(start: S) -> None:
    vault = _Vault(v1=start)
    approval = {"approved_by": "op", "digest": destroy_digest("secret", "a", 1)}
    _call("openbao_kv2_destroy", vault, secret_path="a", version=1, approval=approval)
    assert vault.versions[1] is S.DESTROYED and vault.calls == [("destroy", (1,))]
    again = _call(
        "openbao_kv2_destroy", vault, secret_path="a", version=1, approval=approval
    )
    assert again["error"] == "SECRET_VERSION_STATE_ILLEGAL"


def test_undelete_only_from_deleted() -> None:
    for state in (S.CURRENT, S.DESTROYED):
        vault = _Vault(v1=state)
        answer = _call("openbao_kv2_undelete", vault, secret_path="a", versions=[1])
        assert answer["error"] == "SECRET_VERSION_STATE_ILLEGAL" and vault.calls == []
    vault = _Vault(v1=S.DELETED)
    _call("openbao_kv2_undelete", vault, secret_path="a", versions=[1])
    assert vault.versions[1] is S.CURRENT
    gone = _call(
        "openbao_kv2_undelete", _Vault(v1=S.CURRENT), secret_path="a", versions=[9]
    )
    assert gone["error"] == "SECRET_VERSION_GONE"


def test_delete_takes_current_to_deleted_and_refuses_a_second_delete() -> None:
    vault = _Vault(v1=S.CURRENT)
    _call("openbao_kv2_delete", vault, secret_path="a", confirm=True)
    assert vault.versions[1] is S.DELETED
    again = _call("openbao_kv2_delete", vault, secret_path="a", confirm=True)
    assert again["error"] == "SECRET_VERSION_STATE_ILLEGAL" and again["version"] == 1


def test_version_state_is_read_from_metadata_and_a_missing_secret_has_none() -> None:
    vault = _Vault(v1=S.DESTROYED, v2=S.DELETED, v3=S.CURRENT)
    assert [version_state(vault, "secret", "a", n)[1] for n in (1, 2, 3)] == [
        S.DESTROYED,
        S.DELETED,
        S.CURRENT,
    ]
    assert version_state(vault, "secret", "a") == (3, S.CURRENT)
    assert version_state(vault, "secret", "a", 9) == (None, None)


def test_the_create_if_absent_write_sends_check_and_set_zero_to_the_store() -> None:
    vault = _Vault()
    _call("openbao_kv2_put", vault, secret_path="a", data={"value": "v"}, cas=0)
    assert vault.calls == [("put", 0)]
