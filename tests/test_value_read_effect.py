"""Every served tool declares its effect against an explicit table.

CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005: every served tool that writes or
returns a secret value is served destructive — the owner-approval gate until
``approval_required`` lands (scion-sdk 0.18.1) — and only true reads stay
read. The table below names every served tool with its effect. A tool the
server serves that the table does not name, a tool the table names that the
server no longer serves, or a served annotation that disagrees with the table
fails this test.

Where the operation lives on an Api method, the method carries the SDK
declaration (:func:`scion_sdk.mcp.destructive.is_declared_destructive`) and
the declaration drives the served annotation; the hand-registered tools carry
the destructive annotation inline (the shape R005 reads), and
``openbao_read_secret`` is hand-registered because scion-sdk 0.17.1 serves a
GET-derived tool read-only whatever the method declares
(CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1).
"""

from __future__ import annotations

import asyncio

from scion_sdk.mcp.destructive import is_declared_destructive

from openbao_mcp.api_client import Api

#: name -> effect: every served tool of the connector, one effect each.
#: ``destructive`` writes or returns a secret value (the owner-approval gate
#: until scion-sdk 0.18.1); ``read`` is a true read that returns no secret.
EFFECTS: dict[str, str] = {
    # Auth: the login and token tools mint, return or extend credentials.
    "openbao_auth_login": "destructive",
    "openbao_auth_mfa_login": "destructive",
    "openbao_auth_mfa_validate": "destructive",
    "openbao_auth_token_create": "destructive",
    "openbao_auth_token_renew": "destructive",
    "openbao_auth_token_revoke": "destructive",
    # Auth metadata: the lookup answers with the token's policies and ttl,
    # never the token value (the caller supplied it).
    "openbao_auth_token_lookup": "read",
    # Secrets writes: a write replaces or creates stored data.
    "openbao_logical_write": "destructive",
    "openbao_logical_write_bytes": "destructive",
    "openbao_logical_unwrap": "destructive",
    "openbao_kv2_put": "destructive",
    "openbao_kv2_put_generated": "destructive",
    "openbao_kv2_patch": "destructive",
    "openbao_kv1_put": "destructive",
    "openbao_write_secret": "destructive",
    # Secrets value-bearing reads: gated, masked by default (R005.1).
    "openbao_logical_read": "destructive",
    "openbao_kv2_get": "destructive",
    "openbao_kv1_get": "destructive",
    "openbao_read_secret": "destructive",
    # Secrets deletes.
    "openbao_logical_delete": "destructive",
    "openbao_kv2_delete": "destructive",
    "openbao_kv1_delete": "destructive",
    "openbao_delete_secret": "destructive",
    # Secrets metadata reads: names, versions and facts only (R001, R001.1).
    "openbao_logical_list": "read",
    "openbao_kv2_metadata": "read",
    "openbao_kv2_list_metadata": "read",
    "openbao_list_secrets": "read",
    # System: init, unseal, seal, raft join and mount enabling change the
    # server state; init and unseal carry key material.
    "openbao_sys_init": "destructive",
    "openbao_sys_seal": "destructive",
    "openbao_sys_unseal": "destructive",
    "openbao_sys_raft_join": "destructive",
    "openbao_enable_mount": "destructive",
    # System status reads: health, leader, seal and autopilot facts only.
    "openbao_sys_init_status": "read",
    "openbao_sys_seal_status": "read",
    "openbao_sys_health": "read",
    "openbao_sys_leader": "read",
    "openbao_sys_ha_status": "read",
    "openbao_sys_raft_autopilot_state": "read",
    # SSH: the role issues a credential and the CA signs a key.
    "openbao_ssh_credential": "destructive",
    "openbao_ssh_sign_key": "destructive",
    "openbao_ssh_verify": "read",
    # Mount metadata reads: the snapshot and the KG ingest carry mount
    # metadata only, never a secret value (R007).
    "openbao_mounts_snapshot": "read",
    "openbao_ingest_mounts": "read",
    # Generated metadata reads: health, mounts and the OpenAPI spec.
    "openbao_get_health": "read",
    "openbao_get_mounts": "read",
    "openbao_get_internal_openapi_spec": "read",
}

#: The destructive tools whose operation lives on an Api method: the method
#: carries the SDK declaration and the declaration drives the served
#: annotation. The hand-registered tools carry the annotation inline.
API_METHODS = {
    "openbao_read_secret": "read_secret",
    "openbao_write_secret": "write_secret",
    "openbao_delete_secret": "delete_secret",
    "openbao_enable_mount": "enable_mount",
}


def _served_tools():
    from scion_sdk.connector import build_server

    _, mcp = build_server(
        "openbao_mcp", command_args=["--transport", "stdio", "--auth-type", "none"]
    )

    async def listing():
        return {tool.name: tool for tool in await mcp.list_tools()}

    return asyncio.run(listing())


# spec: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005
def test_every_served_tool_declares_its_effect() -> None:
    tools = _served_tools()
    assert set(tools) == set(EFFECTS), (
        "the served surface and the effect table disagree: unlisted served "
        f"tools {sorted(set(tools) - set(EFFECTS))}, unserved table tools "
        f"{sorted(set(EFFECTS) - set(tools))}"
    )
    for name in sorted(EFFECTS):
        annotations = tools[name].annotations
        assert annotations is not None, f"{name} carries no effect annotations"
        if EFFECTS[name] == "destructive":
            assert annotations.destructive_hint is True, (
                f"{name} writes or returns a secret value and must be served "
                "destructive (destructive_hint is "
                f"{annotations.destructive_hint})"
            )
            assert annotations.read_only_hint is not True, (
                f"{name} must not carry a read-only hint"
            )
        else:
            assert annotations.read_only_hint is True, (
                f"{name} is a true read and must be served read-only "
                f"(read_only_hint is {annotations.read_only_hint})"
            )
    for tool, method in sorted(API_METHODS.items()):
        assert hasattr(Api, method), f"{tool}: Api.{method} is gone"
        assert is_declared_destructive(getattr(Api, method)), (
            f"{tool}: Api.{method} carries no @destructive_operation "
            "declaration, so the served annotation is not declaration-driven"
        )
