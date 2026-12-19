"""Every served tool declares its effect against an explicit table.

CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005: every served tool that writes or
returns a secret value is served destructive — the owner-approval gate until
``approval_required`` lands (scion-sdk 0.18.1) — and only true reads stay
read. A read stays read only when it is provably clean: it answers a named
closed response model (fixed fields, no secret-bearing or free-form field,
a served ``output_schema`` with ``properties`` and never
``additionalProperties: true``); every read that is not provably clean is
declared destructive. The tables below name every served tool with its
effect, and every read with its response model. A tool the server serves
that the table does not name, a tool the table names that the server no
longer serves, or a served annotation that disagrees with the table fails
this test.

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
#: until scion-sdk 0.18.1); ``read`` is a true read that returns no secret
#: and answers a named closed response model (READ_MODELS).
EFFECTS: dict[str, str] = {
    # Auth: the login and token tools mint, return or extend credentials.
    "openbao_auth_login": "destructive",
    "openbao_auth_mfa_login": "destructive",
    "openbao_auth_mfa_validate": "destructive",
    "openbao_auth_token_create": "destructive",
    "openbao_auth_token_renew": "destructive",
    "openbao_auth_token_revoke": "destructive",
    # Auth metadata: the lookup answers with the token's id and accessor — a
    # revocable handle — and the call carries a live token, so it is not
    # provably clean and is served destructive (R005).
    "openbao_auth_token_lookup": "destructive",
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
    # Secrets metadata: the generic LIST and the KV v2 metadata answer carry
    # backend-specific or free-form shapes (key_info, the policy matrix), so
    # they are not provably clean and are served destructive (R005). The
    # curated KV v2 name list is the exception: it answers the closed
    # ListMetadataView and stays a read (R001.1).
    "openbao_logical_list": "destructive",
    "openbao_kv2_metadata": "destructive",
    "openbao_kv2_list_metadata": "read",
    "openbao_list_secrets": "read",
    # System: init, unseal, seal, raft join and mount enabling change the
    # server state; init and unseal carry key material.
    "openbao_sys_init": "destructive",
    "openbao_sys_seal": "destructive",
    "openbao_sys_unseal": "destructive",
    "openbao_sys_raft_join": "destructive",
    "openbao_enable_mount": "destructive",
    # System status reads: health, leader, seal and autopilot facts only —
    # the autopilot state answer is a framework envelope whose keys the
    # server decodes through mapstructure, so it is not provably clean and
    # is served destructive (R005); the rest answer closed models.
    "openbao_sys_init_status": "read",
    "openbao_sys_seal_status": "read",
    "openbao_sys_health": "read",
    "openbao_sys_leader": "read",
    "openbao_sys_ha_status": "read",
    "openbao_sys_raft_autopilot_state": "destructive",
    # SSH: the role issues a credential and the CA signs a key; verifying a
    # one-time password can consume it, so it is served destructive (R005).
    "openbao_ssh_credential": "destructive",
    "openbao_ssh_sign_key": "destructive",
    "openbao_ssh_verify": "destructive",
    # Mount metadata: the snapshot carries the typed mount-options map the
    # connector mount source reads and stays a closed read (R007); the KG
    # ingest writes into medulla and is served destructive (R005).
    "openbao_mounts_snapshot": "read",
    "openbao_ingest_mounts": "destructive",
    # The generated reads moved to hand-registered tools: health and the
    # secret list answer closed models and stay reads; the mount table and
    # the compiled OpenAPI document are free-form and served destructive
    # (R005).
    "openbao_get_health": "read",
    "openbao_get_mounts": "destructive",
    "openbao_get_internal_openapi_spec": "destructive",
}

#: The destructive tools whose operation lives on an Api method: the method
#: carries the SDK declaration and the declaration drives the served
#: annotation. The hand-registered tools carry the annotation inline.
API_METHODS = {
    "openbao_read_secret": "read_secret",
    "openbao_write_secret": "write_secret",
    "openbao_delete_secret": "delete_secret",
    "openbao_enable_mount": "enable_mount",
    "openbao_auth_token_lookup": "token_lookup",
}

#: name -> the named response model of every served read: the fixed-field
#: class in ``openbao_mcp.response_models`` whose fields are the tool's
#: answer, asserted field for field below. A read without a model, or a
#: model whose served schema is not closed, fails this test.
READ_MODELS: dict[str, str] = {
    "openbao_sys_init_status": "InitStatusView",
    "openbao_sys_seal_status": "SealStatusView",
    "openbao_sys_health": "HealthView",
    "openbao_sys_leader": "LeaderView",
    "openbao_sys_ha_status": "HAStatusView",
    "openbao_kv2_list_metadata": "ListMetadataView",
    "openbao_list_secrets": "ListSecretsView",
    "openbao_mounts_snapshot": "MountsSnapshotView",
    "openbao_get_health": "HealthView",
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
    # The KG ingest carries the SDK declaration too: the served tool wraps
    # the ingest operation, which is not an Api method.
    from openbao_mcp import kg_ingest

    assert is_declared_destructive(kg_ingest.ingest_mounts), (
        "openbao_ingest_mounts: kg_ingest.ingest_mounts carries no "
        "@destructive_operation declaration"
    )


# spec: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005
def test_every_served_read_answers_its_named_closed_model() -> None:
    from pydantic import BaseModel

    from openbao_mcp import response_models

    tools = _served_tools()
    reads = {name for name, effect in EFFECTS.items() if effect == "read"}
    assert reads == set(READ_MODELS), (
        "the read table and the response-model table disagree: reads without "
        f"a model {sorted(reads - set(READ_MODELS))}, models without a read "
        f"{sorted(set(READ_MODELS) - reads)}"
    )
    for name, model_name in sorted(READ_MODELS.items()):
        model = getattr(response_models, model_name, None)
        assert model is not None, f"{name}: response model {model_name} is gone"
        assert issubclass(model, BaseModel), (
            f"{name}: {model_name} is not a pydantic model"
        )
        schema = tools[name].output_schema or {}
        assert schema.get("properties"), (
            f"{name}: the served output_schema has no properties, so the "
            "read does not answer its named model"
        )
        assert schema.get("additionalProperties") is not True, (
            f"{name}: the served output_schema allows additional properties, "
            "so the read does not answer a closed model"
        )
        served_fields = set(schema["properties"])
        assert served_fields == set(model.model_fields), (
            f"{name}: the served output_schema fields "
            f"{sorted(served_fields)} disagree with {model_name} "
            f"{sorted(model.model_fields)}"
        )
