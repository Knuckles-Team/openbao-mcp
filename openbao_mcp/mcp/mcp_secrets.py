"""Typed MCP tools for OpenBao logical and key-value operations (one tool per operation)."""

from typing import Any

from fastmcp import Context, FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from openbao_mcp.auth import get_client
from openbao_mcp.connector_contracts import SecretVersionState, VersionEvent
from openbao_mcp.mcp._guard import CONFIRMATION_REQUIRED
from openbao_mcp.vault_state import (
    approved,
    destroy_digest,
    ensure_unsealed,
    refusal,
    transition,
    version_state,
)

READ_ONLY = {"readOnlyHint": True, "idempotentHint": True}
CHANGES_STATE = {"readOnlyHint": False, "destructiveHint": False}
DESTRUCTIVE = {"readOnlyHint": False, "destructiveHint": True}

_CTX = Field(default=None, description="MCP context")

_NAMESPACE_FIELD = Field(
    default=None,
    description=(
        "Namespace for this call only; empty targets the root namespace. "
        "Defaults to the configured namespace."
    ),
)


def _scoped(client: Any, namespace: str | None) -> Any:
    """The client for one call: the configured default, or a namespace clone.

    A clone carries the override for this call only, so nothing leaks into
    the next call (CONN-OPENBAO-MCP-R001.3). An empty namespace targets the
    root namespace, never the configured default.
    """
    if namespace is None:
        return client
    ns = namespace.strip()
    scoped = client.WithNamespace(ns)
    if not ns:
        scoped.ClearNamespace()
    return scoped


#: The logical actions the secrets surface dispatches. The set stays closed:
#: a metadata-only surface must not grow a value-bearing action by accident.
LOGICAL_ACTIONS = frozenset({"metadata"})


def _dispatch_logical_action(
    client: Any,
    action: str,
    *,
    secret_path: str,
    mount_path: str = "secret",
    namespace: str | None = None,
) -> dict[str, Any]:
    """Route one metadata-only logical action; every other action is refused.

    CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001: the ``metadata`` action
    reuses the KV v2 ``GetMetadata`` method and curates its answer down to
    path, current version, created and updated time plus the policy-to-path
    capability matrix. No value, data or token key survives the curation.
    """
    if action not in LOGICAL_ACTIONS:
        raise ValueError(
            f"unknown logical action {action!r}: the secrets surface "
            "dispatches metadata only"
        )
    scoped = _scoped(client, namespace)
    response = scoped.KVv2(mount_path).GetMetadata(None, secret_path)
    return _metadata_view(scoped, response, secret_path, mount_path)


def _metadata_view(
    client: Any, response: dict[str, Any], secret_path: str, mount_path: str
) -> dict[str, Any]:
    """Curate a GetMetadata answer; the raw response never leaves this file."""
    body = response.get("data") or {}
    versions = body.get("versions") or {}
    current = body.get("current_version")
    if current is None and versions:
        current = max(int(number) for number in versions)
    entry = versions.get(str(current)) or {}
    path = f"{mount_path.strip('/')}/data/{secret_path.lstrip('/')}"
    return {
        "path": path,
        "current_version": current,
        "created": body.get("created_time") or entry.get("created_time"),
        "updated": body.get("updated_time") or entry.get("created_time"),
        "capabilities": _policy_capability_matrix(client, path),
    }


def _policy_capability_matrix(client: Any, path: str) -> dict[str, list[str]]:
    """The token's policy names mapped to the path this operation covered.

    Names only: policy rules (HCL) are never read and no secret value is
    returned. A client that cannot answer the lookup yields an empty matrix.
    """
    try:
        lookup = client.Auth().Token().LookupSelf()
    except Exception:
        return {}
    policies = (lookup.get("data") or {}).get("policies") or []
    return {str(policy): [path] for policy in policies}


def _gone_version(
    client: Any, mount_path: str, secret_path: str, version: int
) -> dict[str, Any] | None:
    """A refusal naming the state when ``version`` is deleted or destroyed, else ``None``."""
    _found, state = version_state(client, mount_path, secret_path, version)
    if state in (SecretVersionState.DELETED, SecretVersionState.DESTROYED):
        return refusal("SECRET_VERSION_GONE", version=version, state=str(state))
    return None


def register_secrets_tools(mcp: FastMCP):
    """Register the OpenBao logical and KV tools."""

    @mcp.tool(tags={"logical"}, annotations=READ_ONLY)
    async def openbao_logical_read(
        path: str = Field(description="Full API path, for example secret/data/app."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Read any OpenBao API path through the logical client."""
        return client.Logical().Read(path)

    @mcp.tool(tags={"logical"}, annotations=CHANGES_STATE)
    async def openbao_logical_write(
        path: str = Field(description="Full API path to write."),
        data: dict[str, Any] = Field(description="Request body."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Write a JSON body to any OpenBao API path."""
        if (sealed := ensure_unsealed(client)) is not None:
            return sealed
        return client.Logical().Write(path, data)

    @mcp.tool(tags={"logical"}, annotations=CHANGES_STATE)
    async def openbao_logical_write_bytes(
        path: str = Field(description="Full API path to write."),
        data_bytes: str = Field(description="Raw request body, UTF-8 text."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Write a raw byte body to an OpenBao API path."""
        if (sealed := ensure_unsealed(client)) is not None:
            return sealed
        return client.Logical().WriteBytes(path, data_bytes.encode("utf-8"))

    @mcp.tool(
        tags={"logical"}, annotations={"readOnlyHint": False, "destructiveHint": True}
    )
    async def openbao_logical_delete(
        path: str = Field(description="Full API path to delete."),
        confirm: bool = Field(
            default=False, description="Must be true; set only after the person agrees."
        ),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Delete an OpenBao API path."""
        if not confirm:
            return CONFIRMATION_REQUIRED
        if (sealed := ensure_unsealed(client)) is not None:
            return sealed
        return client.Logical().Delete(path)

    @mcp.tool(tags={"logical"}, annotations=READ_ONLY)
    async def openbao_logical_list(
        path: str = Field(description="Full API path whose children are listed."),
        namespace: str | None = _NAMESPACE_FIELD,
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """List the child keys under an OpenBao API path."""
        return _scoped(client, namespace).Logical().List(path)

    @mcp.tool(tags={"logical"}, annotations=CHANGES_STATE)
    async def openbao_logical_unwrap(
        token: str = Field(description="The single-use wrapping token."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Unwrap a response-wrapping token and return the wrapped secret once."""
        return client.Logical().Unwrap(token)

    @mcp.tool(tags={"kv"}, annotations=READ_ONLY)
    async def openbao_kv2_get(
        secret_path: str = Field(description="Secret path inside the mount."),
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        namespace: str | None = _NAMESPACE_FIELD,
        version: int | None = Field(
            default=None,
            description="A version to read; a deleted or destroyed one is refused naming its state.",
        ),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Read the latest version of a KV v2 secret, or one named version."""
        scoped = _scoped(client, namespace)
        if version is not None:
            gone = _gone_version(scoped, mount_path, secret_path, version)
            if gone is not None:
                return gone
            return scoped.KVv2(mount_path).GetVersion(None, secret_path, version)
        return scoped.KVv2(mount_path).Get(None, secret_path)

    @mcp.tool(tags={"kv"}, annotations=CHANGES_STATE)
    async def openbao_kv2_put(
        secret_path: str = Field(description="Secret path inside the mount."),
        data: dict[str, Any] = Field(description="The full secret data to store."),
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        cas: int | None = Field(
            default=None,
            description=(
                "Check-and-set: the store accepts the write only when this is the "
                "current version; 0 writes only a secret that does not exist yet."
            ),
        ),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Write a new version of a KV v2 secret, replacing its data."""
        if (sealed := ensure_unsealed(client)) is not None:
            return sealed
        return client.KVv2(mount_path).Put(None, secret_path, data, cas)

    @mcp.tool(tags={"kv"}, annotations=CHANGES_STATE)
    async def openbao_kv2_patch(
        secret_path: str = Field(description="Secret path inside the mount."),
        new_data: dict[str, Any] = Field(description="Keys to merge into the secret."),
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Merge keys into a KV v2 secret and write a new version; other keys stay."""
        if (sealed := ensure_unsealed(client)) is not None:
            return sealed
        return client.KVv2(mount_path).Patch(None, secret_path, new_data)

    @mcp.tool(tags={"kv"}, annotations={"readOnlyHint": False, "destructiveHint": True})
    async def openbao_kv2_delete(
        secret_path: str = Field(description="Secret path inside the mount."),
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        confirm: bool = Field(
            default=False, description="Must be true; set only after the person agrees."
        ),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Soft-delete the latest version of a KV v2 secret."""
        if not confirm:
            return CONFIRMATION_REQUIRED
        if (sealed := ensure_unsealed(client)) is not None:
            return sealed
        number, state = version_state(client, mount_path, secret_path)
        if state is not None:
            moved = transition(state, VersionEvent.DELETE)
            if isinstance(moved, dict):
                return {**moved, "version": number}
        return client.KVv2(mount_path).Delete(None, secret_path)

    @mcp.tool(tags={"kv"}, annotations={"readOnlyHint": False, "destructiveHint": True})
    async def openbao_kv2_undelete(
        secret_path: str = Field(description="Secret path inside the mount."),
        versions: list[int] = Field(description="The deleted versions to restore."),
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Restore soft-deleted versions of a KV v2 secret; legal only from deleted."""
        if (sealed := ensure_unsealed(client)) is not None:
            return sealed
        for number in versions:
            _found, state = version_state(client, mount_path, secret_path, number)
            if state is None:
                return refusal("SECRET_VERSION_GONE", version=number, state="absent")
            moved = transition(state, VersionEvent.UNDELETE)
            if isinstance(moved, dict):
                return {**moved, "version": number}
        return client.KVv2(mount_path).Undelete(None, secret_path, versions)

    @mcp.tool(tags={"kv"}, annotations={"readOnlyHint": False, "destructiveHint": True})
    async def openbao_kv2_destroy(
        secret_path: str = Field(description="Secret path inside the mount."),
        version: int = Field(
            description="The one version to destroy; this cannot be undone."
        ),
        approval: dict[str, Any] | None = Field(
            default=None,
            description=(
                "The approval: approved_by and the digest of this mount, path and "
                "version; without it nothing is destroyed."
            ),
        ),
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Destroy one version of a KV v2 secret for good; needs an approval bound to it."""
        digest = destroy_digest(mount_path, secret_path, version)
        if not approved(approval, digest):
            return refusal(
                "SECRET_DESTROY_REQUIRES_APPROVAL",
                digest=digest,
                message="destroying a version is irreversible and needs an approval of this digest",
            )
        if (sealed := ensure_unsealed(client)) is not None:
            return sealed
        _found, state = version_state(client, mount_path, secret_path, version)
        if state is None:
            return refusal("SECRET_VERSION_GONE", version=version, state="absent")
        moved = transition(state, VersionEvent.DESTROY)
        if isinstance(moved, dict):
            return {**moved, "version": version}
        return client.KVv2(mount_path).Destroy(None, secret_path, [version])

    @mcp.tool(tags={"kv"}, annotations=READ_ONLY)
    async def openbao_kv2_metadata(
        secret_path: str = Field(description="Secret path inside the mount."),
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        namespace: str | None = _NAMESPACE_FIELD,
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Read KV v2 metadata only: version, times and the policy matrix; never a value."""
        return _dispatch_logical_action(
            client,
            "metadata",
            secret_path=secret_path,
            mount_path=mount_path,
            namespace=namespace,
        )

    @mcp.tool(tags={"kv"}, annotations=READ_ONLY)
    async def openbao_kv1_get(
        secret_path: str = Field(description="Secret path inside the mount."),
        mount_path: str = Field(default="secret", description="KV v1 mount."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Read a KV v1 secret."""
        return client.KVv1(mount_path).Get(None, secret_path)

    @mcp.tool(tags={"kv"}, annotations=CHANGES_STATE)
    async def openbao_kv1_put(
        secret_path: str = Field(description="Secret path inside the mount."),
        data: dict[str, Any] = Field(description="The secret data to store."),
        mount_path: str = Field(default="secret", description="KV v1 mount."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Write a KV v1 secret, replacing its data."""
        if (sealed := ensure_unsealed(client)) is not None:
            return sealed
        return client.KVv1(mount_path).Put(None, secret_path, data)

    @mcp.tool(tags={"kv"}, annotations={"readOnlyHint": False, "destructiveHint": True})
    async def openbao_kv1_delete(
        secret_path: str = Field(description="Secret path inside the mount."),
        mount_path: str = Field(default="secret", description="KV v1 mount."),
        confirm: bool = Field(
            default=False, description="Must be true; set only after the person agrees."
        ),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Delete a KV v1 secret permanently."""
        if not confirm:
            return CONFIRMATION_REQUIRED
        if (sealed := ensure_unsealed(client)) is not None:
            return sealed
        return client.KVv1(mount_path).Delete(None, secret_path)
