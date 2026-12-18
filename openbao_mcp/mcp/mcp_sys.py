"""Typed MCP tools for OpenBao system operations (one tool per operation)."""

from typing import Any

from fastmcp import Context, FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from openbao_mcp.auth import get_client
from openbao_mcp.mcp._guard import CONFIRMATION_REQUIRED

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

    @mcp.tool(tags={"sys"}, annotations=READ_ONLY)
    async def openbao_sys_init_status(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> dict:
        """Report whether the OpenBao server is initialized."""
        return {"initialized": client.Sys().InitStatus()}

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

    @mcp.tool(tags={"sys"}, annotations=READ_ONLY)
    async def openbao_sys_seal_status(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Report the seal state, threshold and progress of the OpenBao server."""
        return client.Sys().SealStatus()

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

    @mcp.tool(tags={"sys"}, annotations=READ_ONLY)
    async def openbao_sys_health(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Read the server health through the system client."""
        return client.Sys().Health()

    @mcp.tool(tags={"sys"}, annotations=READ_ONLY)
    async def openbao_sys_leader(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Read the current cluster leader."""
        return client.Sys().Leader()

    @mcp.tool(tags={"sys"}, annotations=READ_ONLY)
    async def openbao_sys_ha_status(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Read the high-availability node status."""
        return client.Sys().HAStatus()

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

    @mcp.tool(tags={"sys"}, annotations=READ_ONLY)
    async def openbao_sys_raft_autopilot_state(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Read the raft autopilot state: voters, health and failure tolerance."""
        return client.Sys().RaftAutopilotState()

    @mcp.tool(tags={"sys", "kg"}, annotations=READ_ONLY)
    async def openbao_mounts_snapshot(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> dict:
        """List the mounted secrets engines as one record per mount, metadata only.

        Each record carries the mount path, engine type, accessor, description and
        mount options, read from ``sys/mounts`` whatever response shape the server
        gives. No secret value is read. The mount source of the connector reads this
        list.
        """
        return {"mounts": mount_records(client.get_mounts())}

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R007 — the served tool is a
    # metadata-only read: it lists sys/mounts and sys/health metadata and
    # ingests mount records only, never a secret value. R007 owns the
    # mount-metadata read surface this tool reads from.
    @mcp.tool(
        tags={"sys", "kg"},
        annotations={"readOnlyHint": True},
    )
    async def openbao_ingest_mounts(
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> dict:
        """Natively ingest OpenBao secrets-engine METADATA into medulla.

        Lists mounted secrets engines via ``get_mounts`` and pushes them into the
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

        mounts = client.get_mounts()
        try:
            server_info = client.get_health()
        except Exception:  # health is best-effort context
            server_info = None
        data = mounts.get("data") if isinstance(mounts, dict) else None
        listed = len(data) if isinstance(data, dict) else 0
        result = await ingest_mounts(mounts, server_info=server_info)
        return {"listed": listed, "ingested": result}
