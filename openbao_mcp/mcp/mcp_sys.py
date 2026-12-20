"""Typed MCP tools for OpenBao system operations (one tool per operation)."""

from typing import Any

from fastmcp import Context, FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from openbao_mcp.auth import get_client
from openbao_mcp.mcp._guard import CONFIRMATION_REQUIRED
from openbao_mcp.response_models import (
    HAStatusView,
    HealthView,
    InitStatusView,
    LeaderView,
    MountsSnapshotView,
    SealStatusView,
)

READ_ONLY = {"readOnlyHint": True, "idempotentHint": True}
DESTRUCTIVE = {"readOnlyHint": False, "destructiveHint": True}


_MOUNT_FIELDS = ("type", "accessor", "description", "options")


def mount_records(mounts: Any) -> list[dict[str, Any]]:
    """One metadata record per mount of a ``sys/mounts`` response.

    The response keys each mount by its path, either at the top level or under
    ``data``; every value holding a ``type`` is a mount.
    """
    if not isinstance(mounts, dict):
        return []
    data = mounts.get("data") if isinstance(mounts.get("data"), dict) else mounts
    return [
        {"path": path, **{k: config[k] for k in _MOUNT_FIELDS if k in config}}
        for path, config in data.items()
        if isinstance(config, dict) and "type" in config
    ]


def register_sys_tools(mcp: FastMCP):
    """Register the OpenBao sys tools."""

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is a
    # true read: it answers the closed ``InitStatusView`` (fixed fields, no
    # secret or free-form field), so the served ``output_schema`` is closed
    # and the read is provably clean. R005 owns the effect declaration; no
    # spec row names response models, so the model cites the row whose
    # requirement it discharges (lane REPORT row-text-conflict note).
    @mcp.tool(tags={"sys"}, annotations=READ_ONLY)
    async def openbao_sys_init_status(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> InitStatusView:
        """Report whether the OpenBao server is initialized."""
        return InitStatusView(initialized=client.Sys().InitStatus())

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: initializing a server returns its root token and unseal
    # shards, the owner-approval gate until scion-sdk 0.18.1. No other row
    # names this surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"sys"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_sys_init(
        opts: dict[str, Any] = Field(
            description="Init request, e.g. secret_shares and secret_threshold."
        ),
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Initialize a new OpenBao server and return its root token and unseal shards."""
        return client.Sys().Init(opts)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is a
    # true read: it answers the closed ``SealStatusView`` (fixed fields, no
    # secret or free-form field) — seal state, threshold and progress, never
    # a key shard — so the read is provably clean. See the init-status note
    # on the row citation.
    @mcp.tool(tags={"sys"}, annotations=READ_ONLY)
    async def openbao_sys_seal_status(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> SealStatusView:
        """Report the seal state, threshold and progress of the OpenBao server."""
        return SealStatusView.model_validate(client.Sys().SealStatus())

    @mcp.tool(tags={"sys"}, annotations=DESTRUCTIVE)
    async def openbao_sys_seal(
        confirm: bool = Field(
            default=False, description="Must be true; set only after the person agrees."
        ),
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Seal the OpenBao server. Every secret read fails until it is unsealed."""
        if not confirm:
            return CONFIRMATION_REQUIRED
        return client.Sys().Seal()

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: unsealing writes server state from key shards, the
    # owner-approval gate until scion-sdk 0.18.1. No other row names this
    # surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"sys"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_sys_unseal(
        shard: str = Field(description="One unseal key shard."),
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Submit one unseal key shard and return the resulting seal status."""
        return client.Sys().Unseal(shard)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is a
    # true read: it answers the closed ``HealthView`` (fixed fields, no
    # secret or free-form field) — health facts, never a value. See the
    # init-status note on the row citation.
    @mcp.tool(tags={"sys"}, annotations=READ_ONLY)
    async def openbao_sys_health(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> HealthView:
        """Read the server health through the system client."""
        return HealthView.model_validate(client.Sys().Health())

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is a
    # true read and hand-registered, not generated: scion-sdk 0.17.1 serves
    # a GET-derived tool read-only with a free-form answer whatever the
    # method returns, so ``get_health`` moved off the served class to the
    # facade and this tool answers the closed ``HealthView``. R003 keeps the
    # generated surface write-only; see the init-status note on the row
    # citation.
    @mcp.tool(
        tags={"sys"},
        annotations=READ_ONLY,
    )
    async def openbao_get_health(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> HealthView:
        """Get OpenBao engine health status."""
        return HealthView.model_validate(client.get_health())

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is a
    # true read: it answers the closed ``LeaderView`` (fixed fields, no
    # secret or free-form field) — leader and raft index facts, never a
    # value. See the init-status note on the row citation.
    @mcp.tool(tags={"sys"}, annotations=READ_ONLY)
    async def openbao_sys_leader(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> LeaderView:
        """Read the current cluster leader."""
        return LeaderView.model_validate(client.Sys().Leader())

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is a
    # true read: it answers the closed ``HAStatusView`` (fixed fields, no
    # secret or free-form field) — the HA member nodes, never a value. See
    # the init-status note on the row citation.
    @mcp.tool(tags={"sys"}, annotations=READ_ONLY)
    async def openbao_sys_ha_status(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> HAStatusView:
        """Read the high-availability node status."""
        return HAStatusView.model_validate(client.Sys().HAStatus())

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: joining a raft cluster changes the server state and the
    # join carries cluster CA or unseal settings, the owner-approval gate
    # until scion-sdk 0.18.1. No other row names this surface; R005 owns
    # the destructive declaration.
    @mcp.tool(
        tags={"sys"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_sys_raft_join(
        opts: dict[str, Any] = Field(
            description="Join request: leader_api_addr and the leader CA or unseal settings."
        ),
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Join this node to a raft cluster."""
        return client.Sys().RaftJoin(opts)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the autopilot state answer is a framework envelope whose
    # keys the server decodes through mapstructure (the OpenAPI docs for the
    # endpoint 404), so the shape is not provably clean and the read cannot
    # carry a closed model without changing wire values; every
    # secrets-connector rule classifies it destructive and the
    # owner-approval gate runs until scion-sdk 0.18.1. No other row names
    # this surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"sys"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_sys_raft_autopilot_state(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Read the raft autopilot state: voters, health and failure tolerance."""
        return client.Sys().RaftAutopilotState()

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is a
    # true read: it answers the closed ``MountsSnapshotView`` (fixed fields,
    # no secret field; the mount ``options`` map is typed ``str`` to ``str``,
    # never ``Any``, and the connector mount source reads it — the lane
    # REPORT declares the typed-map exception). It must stay a read: the
    # SourceSyncRunner refuses a non-read-only source tool. R007 owns the
    # mount-metadata read surface; see the init-status note on the row
    # citation for the model itself.
    @mcp.tool(tags={"sys", "kg"}, annotations=READ_ONLY)
    async def openbao_mounts_snapshot(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> MountsSnapshotView:
        """List the mounted secrets engines as one record per mount, metadata only.

        Each record carries the mount path, engine type, accessor, description and
        mount options, read from ``sys/mounts`` whatever response shape the server
        gives. No secret value is read. The mount source of the connector reads this
        list.
        """
        return MountsSnapshotView.model_validate(
            {"mounts": mount_records(client.mount_table())}
        )

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the ingest writes into medulla (the knowledge graph), so
    # it is not a read of OpenBao alone; every secrets-connector rule
    # classifies it destructive and the owner-approval gate runs until
    # scion-sdk 0.18.1. No other row names this surface; R005 owns the
    # destructive declaration, and ``kg_ingest.ingest_mounts`` carries it.
    # The tool still reads mount METADATA only (R007 owns that read surface):
    # mount paths, engine types, accessors and server health, never a value.
    @mcp.tool(
        tags={"sys", "kg"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_ingest_mounts(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> dict:
        """Natively ingest OpenBao secrets-engine METADATA into medulla.

        Lists mounted secrets engines via ``mount_table`` and pushes them into the
        knowledge graph as typed ``:SecretMount`` nodes (plus a ``:VaultServer`` node
        from ``get_health`` and their ``:mountedOn`` links) via the fast engine client.

        SECURITY: METADATA ONLY — mount paths, engine types, accessors and server
        health. Secret VALUES are never read or ingested. Best-effort: returns
        ``{"ingested": None}`` when no engine is reachable.
        CONCEPT:AU-KG.ingest.enterprise-source-extractor.
        """
        if ctx:
            await ctx.info("Ingesting OpenBao mount metadata into the KG...")
        from openbao_mcp.kg_ingest import ingest_mounts

        mounts = client.mount_table()
        try:
            server_info = client.get_health()
        except Exception:  # health is best-effort context
            server_info = None
        data = mounts.get("data") if isinstance(mounts, dict) else None
        listed = len(data) if isinstance(data, dict) else 0
        result = await ingest_mounts(mounts, server_info=server_info)
        return {"listed": listed, "ingested": result}

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the mount table answers with the free-form ``options`` map
    # of every mount, so a closed model would change or drop wire fields the
    # consumers of the read need; the read is not provably clean and every
    # secrets-connector rule classifies it destructive, the owner-approval
    # gate until scion-sdk 0.18.1. The tool is hand-registered, not generated
    # from the served class (R003 keeps that surface write-only): scion-sdk
    # 0.17.1 serves a GET-derived tool read-only whatever the method declares.
    # The def name keeps the served tool name out of the method matching; the
    # entitlement-scoped read lives on the facade as ``mount_table``.
    @mcp.tool(
        tags={"sys"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
        name="openbao_get_mounts",
    )
    async def openbao_surface_mounts(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Get mounted secret engines, scoped to the caller's identity entitlements."""
        return client.mount_table()

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the compiled OpenAPI document is free-form by nature, so
    # no fixed-field model can carry it without dropping document fields;
    # the read is not provably clean and every secrets-connector rule
    # classifies it destructive, the owner-approval gate until scion-sdk
    # 0.18.1. Hand-registered for the same reason as ``openbao_get_mounts``;
    # the document read lives on the facade as ``openapi_specification``.
    @mcp.tool(
        tags={"sys"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
        name="openbao_get_internal_openapi_spec",
    )
    async def openbao_surface_openapi_spec(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Fetch dynamically compiled OpenAPI schema spec."""
        return client.openapi_specification()
