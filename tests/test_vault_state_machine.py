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
    SEAL_EXEMPT,
    VAULT_EDGES,
    VERSION_EDGES,
    SecretVersionState,
    VaultEvent,
    VaultState,
    VersionEvent,
)
from openbao_mcp.mcp.mcp_auth import register_auth_tools
from openbao_mcp.mcp.mcp_secrets import register_secrets_tools
from openbao_mcp.mcp.mcp_ssh import register_ssh_tools
from openbao_mcp.mcp.mcp_sys import register_sys_tools
from openbao_mcp.vault_state import (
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


def _server() -> FastMCP:
    mcp = FastMCP("t")
    for register in (
        register_secrets_tools,
        register_auth_tools,
        register_sys_tools,
        register_ssh_tools,
    ):
        register(mcp)
    return mcp


def _tool(name: str):
    return asyncio.run(_server().get_tool(name)).fn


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
    "openbao_kv2_destroy": {"secret_path": "a", "version": 1},
    "openbao_kv1_put": {"secret_path": "a", "data": {}},
    "openbao_kv1_delete": {"secret_path": "a", "confirm": True},
}


@pytest.mark.parametrize("state", [VaultState.SEALED, VaultState.UNINITIALIZED])
@pytest.mark.parametrize("tool", sorted(WRITES))
def test_sealed_vault_refuses_every_write(tool: str, state: VaultState) -> None:
    vault = _Vault(state, v1=S.CURRENT)
    arguments = dict(WRITES[tool])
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


def test_destroy_is_an_approval_gated_tool_with_no_digest_of_its_own() -> None:
    import openbao_mcp.vault_state as vault_state_module

    tool = asyncio.run(_server().get_tool("openbao_kv2_destroy"))
    assert tool.annotations.destructiveHint is True
    assert "approval_ref" in tool.parameters["properties"]
    assert "approval" not in tool.parameters["properties"]
    assert not hasattr(vault_state_module, "destroy_digest")
    assert not hasattr(vault_state_module, "approved")


def test_the_serving_gate_redeems_a_proof_bound_to_this_destroy_call() -> None:
    """The SDK's gate, not the connector, decides: a proof for another version or caller is refused."""
    from datetime import UTC, datetime, timedelta

    from scion_sdk.mcp.approval import (
        ApprovalProof,
        ApprovalRefused,
        call_digest,
        redeem,
        set_approval_verifier,
    )

    spent: set[str] = set()

    class _Verifier:
        async def verify(self, proof: ApprovalProof) -> bool:
            return True

        async def spend(self, approval_id: str) -> bool:
            if approval_id in spent:
                return False
            spent.add(approval_id)
            return True

    arguments = {"secret_path": "a", "version": 1, "mount_path": "secret"}

    def proof(args: dict[str, Any], caller: str = "owner") -> str:
        return ApprovalProof(
            approval_id=f"id-{len(spent)}-{args['version']}",
            tool="openbao_kv2_destroy",
            digest=call_digest("openbao_kv2_destroy", args),
            caller=caller,
            expires_at=datetime.now(UTC) + timedelta(minutes=5),
            evidence="e",
        ).model_dump_json()

    async def redeem_for(reference: Any, args: dict[str, Any]) -> None:
        await redeem(
            reference,
            tool="openbao_kv2_destroy",
            arguments=args,
            caller="owner",
            now=datetime.now(UTC),
        )

    set_approval_verifier(_Verifier())
    try:
        with pytest.raises(ApprovalRefused) as missing:
            asyncio.run(redeem_for(None, arguments))
        assert missing.value.code == "approval_required"
        other = proof({**arguments, "version": 2})
        with pytest.raises(ApprovalRefused) as unbound:
            asyncio.run(redeem_for(other, arguments))
        assert unbound.value.code == "approval_unbound"
        stranger = proof(arguments, caller="someone-else")
        with pytest.raises(ApprovalRefused) as wrong_caller:
            asyncio.run(redeem_for(stranger, arguments))
        assert wrong_caller.value.code == "approval_unbound"
        good = proof(arguments)
        asyncio.run(redeem_for(good, arguments))
        with pytest.raises(ApprovalRefused) as again:
            asyncio.run(redeem_for(good, arguments))
        assert again.value.code == "approval_spent"
    finally:
        set_approval_verifier(None)


@pytest.mark.parametrize("start", [S.CURRENT, S.DELETED])
def test_destroy_reaches_destroyed_once_the_gate_admitted_it(start: S) -> None:
    vault = _Vault(v1=start)
    _call("openbao_kv2_destroy", vault, secret_path="a", version=1)
    assert vault.versions[1] is S.DESTROYED and vault.calls == [("destroy", (1,))]
    again = _call("openbao_kv2_destroy", vault, secret_path="a", version=1)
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


class _Anything:
    """Stands for a vault client of any shape; every call is recorded and answers an empty dict."""

    def __init__(self, vault: _Vault) -> None:
        self._vault = vault

    def Sys(self) -> _Sys:
        return _Sys(self._vault)

    def __getattr__(self, name: str) -> Any:
        vault = self._vault

        def _record(*args: Any, **kwargs: Any) -> Any:
            vault.calls.append((name, None))
            return _Anything(vault)

        return _record


def _filled(fn: Any) -> dict[str, Any]:
    """Arguments for a served tool: its declared defaults, and a value of the right shape for each required one."""
    import inspect

    values: dict[str, Any] = {}
    for name, parameter in inspect.signature(fn).parameters.items():
        if name in {"client", "ctx"}:
            continue
        default = parameter.default
        default = getattr(default, "default", default)
        if default is not inspect.Parameter.empty and default is not Ellipsis:
            if type(default).__name__ == "PydanticUndefinedType":
                default = None
            else:
                values[name] = default
                continue
        annotation = str(parameter.annotation)
        values[name] = (
            True
            if "bool" in annotation
            else {}
            if "dict" in annotation
            else []
            if "list" in annotation
            else 1
            if "int" in annotation
            else "x"
        )
    if "confirm" in inspect.signature(fn).parameters:
        values["confirm"] = True
    return values


def _changing_tools() -> list[str]:
    tools = asyncio.run(_server().list_tools())
    return sorted(
        t.name for t in tools if not (t.annotations and t.annotations.readOnlyHint)
    )


def test_the_exempt_tools_are_served_tools_that_change_something() -> None:
    assert SEAL_EXEMPT <= set(_changing_tools())


@pytest.mark.parametrize("state", [VaultState.SEALED, VaultState.UNINITIALIZED])
def test_every_changing_tool_of_the_server_is_refused_while_the_vault_is_not_unsealed(
    state: VaultState,
) -> None:
    code = "VAULT_SEALED" if state is VaultState.SEALED else "VAULT_UNINITIALIZED"
    checked = [name for name in _changing_tools() if name not in SEAL_EXEMPT]
    assert len(checked) >= 20
    for name in checked:
        vault = _Vault(state, v1=S.CURRENT)
        fn = _tool(name)
        answer = asyncio.run(fn(client=_Anything(vault), ctx=None, **_filled(fn)))
        assert isinstance(answer, dict) and answer.get("error") == code, name
        assert vault.calls == [], name
