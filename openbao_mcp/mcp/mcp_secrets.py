"""Typed MCP tools for OpenBao logical and key-value operations (one tool per operation)."""

from typing import Any

from fastmcp import Context, FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field
from scion_sdk.exceptions import RefusalError

from openbao_mcp.auth import get_client
from openbao_mcp.mcp._guard import (
    CONFIRMATION_REQUIRED,
    RefusalCode,
    audit_secret_access,
    confirm_generated_write,
    confirm_secret_read,
    generate_secret_values,
    is_kv_data_path,
    serve_secret_read,
)
from openbao_mcp.mcp.mcp_sys import mount_records
from openbao_mcp.response_models import ListMetadataView, ListSecretsView

READ_ONLY = {"readOnlyHint": True, "idempotentHint": True}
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
#: ``list_metadata`` (R001.1) joins it as a second metadata-only action; the
#: write actions stay a separate closed set (see ``WRITE_ACTIONS``).
LOGICAL_ACTIONS = frozenset({"metadata", "list_metadata"})

#: The largest page of names ``list_metadata`` returns (R001.1).
_MAX_PAGE_SIZE = 100
#: The page size ``list_metadata`` returns when the caller names none.
_DEFAULT_PAGE_SIZE = 50


def _clean_prefix(prefix: str) -> str:
    """One path prefix of a KV v2 mount, or ``INVALID_PATH``."""
    cleaned = prefix.strip().strip("/")
    if ".." in cleaned.split("/"):
        raise RefusalError(
            RefusalCode.INVALID_PATH, "the path prefix must not contain '..' segments"
        )
    return cleaned


def _require_kv_v2_mount(client: Any, mount_path: str) -> None:
    """Refuse ``MOUNT_NOT_ALLOWED`` unless the mount is a mounted KV v2 mount.

    The mount table is the authority: the caller names a mount, and only a
    mount that ``sys/mounts`` records as a KV v2 mount may be listed or
    written through the KV v2 actions. The entitlement-scoped read lives on
    the facade client as ``mount_table`` (the served class keeps only the
    write operations).
    """
    mount = mount_path.strip("/")
    if mount:
        for record in mount_records(client.mount_table()):
            if str(record.get("path", "")).strip("/") == mount:
                options = record.get("options") or {}
                if record.get("type") == "kv" and str(options.get("version")) == "2":
                    return
                raise RefusalError(
                    RefusalCode.MOUNT_NOT_ALLOWED,
                    f"the mount {mount!r} is not a KV v2 mount",
                )
    raise RefusalError(
        RefusalCode.MOUNT_NOT_ALLOWED,
        f"the mount {mount!r} is not a mounted KV v2 mount",
    )


def _version_facts(body: dict[str, Any]) -> dict[str, Any]:
    """The version facts of one KV v2 metadata body; never a value."""
    versions = body.get("versions") or {}
    current = body.get("current_version")
    if current is None and versions:
        current = max(int(number) for number in versions)
    entry = versions.get(str(current)) or {}
    return {
        "current_version": current,
        "created": body.get("created_time") or entry.get("created_time"),
        "updated": body.get("updated_time") or entry.get("created_time"),
        "deleted": bool(entry.get("removal_time")) or bool(body.get("deletion_time")),
    }


def _list_metadata_view(
    client: Any, *, mount_path: str, prefix: str, page_size: int, cursor: str
) -> dict[str, Any]:
    """Names and version facts under a prefix; the reply holds no value.

    CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1: the list reuses the
    KV v2 list and metadata calls of R001. The page is bounded by
    ``page_size`` (1 to ``_MAX_PAGE_SIZE``) and a ``cursor`` offset into the
    sorted keys; ``next_cursor`` names the next page while one remains.
    """
    cleaned = _clean_prefix(prefix)
    if (
        not isinstance(page_size, int)
        or isinstance(page_size, bool)
        or not 1 <= page_size <= _MAX_PAGE_SIZE
    ):
        raise RefusalError(
            RefusalCode.PAGE_TOO_LARGE,
            f"page_size must be an integer from 1 to {_MAX_PAGE_SIZE}",
        )
    offset = 0
    if cursor.strip():
        try:
            offset = int(cursor.strip())
        except ValueError:
            raise RefusalError(
                RefusalCode.INVALID_PATH,
                "the cursor must be the offset of an earlier page",
            ) from None
        if offset < 0:
            raise RefusalError(
                RefusalCode.INVALID_PATH, "the cursor must not be negative"
            )
    _require_kv_v2_mount(client, mount_path)
    listed = client.Logical().List(f"{mount_path.strip('/')}/metadata/{cleaned}")
    keys = sorted(
        str(key)
        for key in (listed.get("data") or {}).get("keys") or []
        if not str(key).endswith("/")
    )
    page = keys[offset : offset + page_size]
    names = [
        {
            "name": key,
            **_version_facts(
                client.KVv2(mount_path).GetMetadata(None, key).get("data") or {}
            ),
        }
        for key in page
    ]
    end = offset + page_size
    return {"names": names, "next_cursor": str(end) if end < len(keys) else None}


def _dispatch_logical_action(
    client: Any,
    action: str,
    *,
    secret_path: str,
    mount_path: str = "secret",
    namespace: str | None = None,
    prefix: str = "",
    page_size: int = _DEFAULT_PAGE_SIZE,
    cursor: str = "",
) -> dict[str, Any]:
    """Route one metadata-only logical action; every other action is refused.

    CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001: the ``metadata`` action
    reuses the KV v2 ``GetMetadata`` method and curates its answer down to
    path, current version, created and updated time plus the policy-to-path
    capability matrix. No value, data or token key survives the curation.

    CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1: the ``list_metadata``
    action reuses the KV v2 list and metadata calls and answers with names
    and version facts only — never a value, a data key or a token.
    """
    if action not in LOGICAL_ACTIONS:
        raise ValueError(
            f"unknown logical action {action!r}: the secrets surface "
            "dispatches metadata-only actions"
        )
    scoped = _scoped(client, namespace)
    if action == "list_metadata":
        return _list_metadata_view(
            scoped,
            mount_path=mount_path,
            prefix=prefix,
            page_size=page_size,
            cursor=cursor,
        )
    response = scoped.KVv2(mount_path).GetMetadata(None, secret_path)
    return _metadata_view(scoped, response, secret_path, mount_path)


#: The write actions the secrets surface dispatches. The set stays closed
#: and separate from ``LOGICAL_ACTIONS``: a metadata-only surface never
#: grows a write by accident, and a write never carries an action meant
#: for the read-only actions. ``put_generated`` (R001.2) is the only one.
WRITE_ACTIONS = frozenset({"put_generated"})


async def _dispatch_generated_write(
    client: Any,
    *,
    secret_path: str,
    generators: dict[str, dict[str, Any]],
    mount_path: str = "secret",
    confirm: bool = False,
    namespace: str | None = None,
    ctx: Any = None,
) -> dict[str, Any]:
    """Write generated values at a new path only; a value never comes back.

    CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2: the order is fixed —
    the approval first (``WRITE_NOT_APPROVED`` before anything upstream),
    then the local path and generator validation, then the mount check,
    then an existence check whose ``404`` is the only sign of absence
    (metadata of a deleted version counts as present), then the write
    through check-and-set (``cas`` 0, so the server refuses an existing
    secret). The reply is the closed key set path, version and created
    time; the audit record holds the path and the key names, never a
    value, and the generated values are cleared once stored.
    """
    approver = await confirm_generated_write(ctx, path=secret_path, confirm=confirm)
    cleaned = _clean_prefix(secret_path)
    if not cleaned:
        raise RefusalError(RefusalCode.INVALID_PATH, "the secret path must name a key")
    values = generate_secret_values(generators)
    key_names = sorted(values)
    scoped = _scoped(client, namespace)
    _require_kv_v2_mount(scoped, mount_path)
    try:
        scoped.KVv2(mount_path).GetMetadata(None, cleaned)
    except Exception as exc:
        # Only the 404 of the metadata lookup means the path is absent;
        # every other failure re-raises and the write never happens.
        if "API error: 404" not in str(exc):
            raise
    else:
        raise RefusalError(
            RefusalCode.PATH_EXISTS,
            f"{cleaned!r} already exists in the mount; the generated write "
            "creates a new path only and never overwrites",
        )
    written = scoped.KVv2(mount_path).Put(None, cleaned, values, options={"cas": 0})
    audit_secret_access(
        event="put_generated",
        path=f"{mount_path.strip('/')}/data/{cleaned}",
        key_names=key_names,
        approver=approver,
    )
    values.clear()
    body = (written.get("data") or {}) if isinstance(written, dict) else {}
    return {
        "path": f"{mount_path.strip('/')}/data/{cleaned}",
        "version": body.get("version") or body.get("created_version") or 1,
        "created": body.get("created_time"),
    }


def _dispatch_write_action(
    client: Any,
    action: str,
    **kwargs: Any,
) -> Any:
    """Route one write action; every action outside ``WRITE_ACTIONS`` is refused."""
    if action not in WRITE_ACTIONS:
        raise ValueError(
            f"unknown write action {action!r}: the secrets surface "
            "dispatches only the generated write"
        )
    return _dispatch_generated_write(client, **kwargs)


def _metadata_view(
    client: Any, response: dict[str, Any], secret_path: str, mount_path: str
) -> dict[str, Any]:
    """Curate a GetMetadata answer; the raw response never leaves this file."""
    body = response.get("data") or {}
    facts = _version_facts(body)
    path = f"{mount_path.strip('/')}/data/{secret_path.lstrip('/')}"
    return {
        "path": path,
        "current_version": facts["current_version"],
        "created": facts["created"],
        "updated": facts["updated"],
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


def register_secrets_tools(mcp: FastMCP):
    """Register the OpenBao logical and KV tools."""

    # CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: the destructive effect is the
    # owner-approval gate until ``approval_required`` lands (scion-sdk 0.18.1);
    # the in-tool confirmation stays the second layer and the read masked.
    @mcp.tool(
        tags={"logical"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_logical_read(
        path: str = Field(description="Full API path, for example secret/data/app."),
        confirm: bool = Field(
            default=False,
            description=(
                "Set true only after the person agrees to read the secret "
                "values; the read is refused without it."
            ),
        ),
        reveal: bool = Field(
            default=False,
            description=(
                "Return the values in clear; the call must also carry the "
                "approval (confirm=true)."
            ),
        ),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Read any OpenBao API path; a value read needs the approval of this call.

        CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: the read is gated
        unconditionally — it can reach a KV data path the path test cannot
        recognise — and an approved read of a KV data path answers with the
        key names and the version, every value masked by the shared
        redaction, unless the call names ``reveal``. The annotation is
        written inline: this read carries no read-only hint.
        """
        approver = await confirm_secret_read(
            ctx, path=path, confirm=confirm, reveal=reveal
        )
        response = client.Logical().Read(path)
        if not is_kv_data_path(path):
            return response
        return serve_secret_read(response, path=path, reveal=reveal, approver=approver)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the owner-approval gate until scion-sdk 0.18.1. No other
    # row names this write surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"logical"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_logical_write(
        path: str = Field(description="Full API path to write."),
        data: dict[str, Any] = Field(description="Request body."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Write a JSON body to any OpenBao API path."""
        return client.Logical().Write(path, data)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the owner-approval gate until scion-sdk 0.18.1. No other
    # row names this write surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"logical"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_logical_write_bytes(
        path: str = Field(description="Full API path to write."),
        data_bytes: str = Field(description="Raw request body, UTF-8 text."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Write a raw byte body to an OpenBao API path."""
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
        return client.Logical().Delete(path)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: it lists the children of an arbitrary API path, so the
    # answer shape is backend-specific (a LIST can carry ``key_info`` and
    # whatever the backend puts in the data block) and no fixed-field model
    # can carry it without dropping or changing wire fields; the read is not
    # provably clean and every secrets-connector rule classifies it
    # destructive, the owner-approval gate until scion-sdk 0.18.1. No other
    # row names this surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"logical"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_logical_list(
        path: str = Field(description="Full API path whose children are listed."),
        namespace: str | None = _NAMESPACE_FIELD,
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """List the child keys under an OpenBao API path."""
        return _scoped(client, namespace).Logical().List(path)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: unwrap returns a secret value once, the owner-approval
    # gate until scion-sdk 0.18.1. No other row names this surface; R005
    # owns the destructive declaration.
    @mcp.tool(
        tags={"logical"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_logical_unwrap(
        token: str = Field(description="The single-use wrapping token."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Unwrap a response-wrapping token and return the wrapped secret once."""
        return client.Logical().Unwrap(token)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is a
    # true read and hand-registered, not generated: scion-sdk 0.17.1 serves
    # a GET-derived tool read-only with a free-form answer whatever the
    # method returns, so ``list_secrets`` moved off the served class to the
    # facade and this tool answers the closed ``ListSecretsView`` — a KV v2
    # metadata LIST carries key names only, never a value. R003 keeps the
    # generated surface write-only; see the init-status note in
    # ``openbao_mcp/mcp/mcp_sys.py`` on the row citation.
    @mcp.tool(
        tags={"logical"},
        annotations=READ_ONLY,
    )
    async def openbao_list_secrets(
        mount: str = Field(description="Mount that holds the secrets."),
        path: str = Field(
            default="",
            description="Path prefix under the mount to list; empty lists the mount root.",
        ),
        namespace: str | None = _NAMESPACE_FIELD,
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> ListSecretsView:
        """List secrets under a path."""
        return ListSecretsView.model_validate(
            client.list_secrets(mount, path, namespace)
        )

    # CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: the destructive effect is the
    # owner-approval gate until ``approval_required`` lands (scion-sdk 0.18.1);
    # the in-tool confirmation stays the second layer and the read masked.
    # CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: the destructive effect is the
    # owner-approval gate until ``approval_required`` lands (scion-sdk 0.18.1);
    # the in-tool confirmation stays the second layer and the read masked.
    @mcp.tool(
        tags={"kv"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_kv2_get(
        secret_path: str = Field(description="Secret path inside the mount."),
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        confirm: bool = Field(
            default=False,
            description=(
                "Set true only after the person agrees to read the secret "
                "values; the read is refused without it."
            ),
        ),
        reveal: bool = Field(
            default=False,
            description=(
                "Return the values in clear; the call must also carry the "
                "approval (confirm=true)."
            ),
        ),
        namespace: str | None = _NAMESPACE_FIELD,
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Read the latest version of a KV v2 secret; values need the approval.

        CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: the read is gated — a
        call without the approval sends nothing upstream — and an approved
        read answers with the key names and the version, every value masked
        by the shared redaction, unless the call names ``reveal``.
        """
        path = f"{mount_path.strip('/')}/data/{secret_path.lstrip('/')}"
        approver = await confirm_secret_read(
            ctx, path=path, confirm=confirm, reveal=reveal
        )
        response = _scoped(client, namespace).KVv2(mount_path).Get(None, secret_path)
        return serve_secret_read(response, path=path, reveal=reveal, approver=approver)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the owner-approval gate until scion-sdk 0.18.1. No other
    # row names this write surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"kv"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_kv2_put(
        secret_path: str = Field(description="Secret path inside the mount."),
        data: dict[str, Any] = Field(description="The full secret data to store."),
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Write a new version of a KV v2 secret, replacing its data."""
        return client.KVv2(mount_path).Put(None, secret_path, data)

    # Row: CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2 — the served
    # tool is destructive: the generated write surface this row owns, the
    # owner-approval gate until scion-sdk 0.18.1.
    @mcp.tool(
        tags={"kv"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_kv2_put_generated(
        secret_path: str = Field(
            description="New secret path inside the mount; an existing path is refused."
        ),
        generators: dict[str, dict[str, Any]] = Field(
            description=(
                'One generator spec per key: {"length": 24-128, "charset": '
                '"alnum" | "hex" | "base64url"}. Values are generated from the '
                "operating-system random source and never returned or logged."
            )
        ),
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        confirm: bool = Field(
            default=False,
            description=(
                "Set true only after the person agrees to write the generated "
                "secret; the write is refused without it."
            ),
        ),
        namespace: str | None = _NAMESPACE_FIELD,
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Generate a secret at a new path only; never overwrite, never return a value.

        CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2: the values are
        generated from the operating-system random source, written with
        check-and-set (``cas`` 0, so the server refuses an existing secret),
        and the reply carries the path, the version and the created time
        only. The audit record holds the path and the key names, never a
        value.
        """
        return await _dispatch_write_action(
            client,
            "put_generated",
            secret_path=secret_path,
            generators=generators,
            mount_path=mount_path,
            confirm=confirm,
            namespace=namespace,
            ctx=ctx,
        )

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the owner-approval gate until scion-sdk 0.18.1. No other
    # row names this write surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"kv"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_kv2_patch(
        secret_path: str = Field(description="Secret path inside the mount."),
        new_data: dict[str, Any] = Field(description="Keys to merge into the secret."),
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Merge keys into a KV v2 secret and write a new version; other keys stay."""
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
        return client.KVv2(mount_path).Delete(None, secret_path)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: its curated answer carries the free-form policy-to-path
    # ``capabilities`` matrix (policy names are caller-site data, the map is
    # not a fixed field set) and the custom metadata of the version, so a
    # closed model would drop fields the consumers of the read need; the
    # read is not provably clean and every secrets-connector rule classifies
    # it destructive, the owner-approval gate until scion-sdk 0.18.1. No
    # other row names this surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"kv"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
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

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is a
    # true read: it answers the closed ``ListMetadataView`` (fixed fields —
    # the curated names, version facts and cursor of R001.1, no secret or
    # free-form field), so the read is provably clean. See the init-status
    # note in ``openbao_mcp/mcp/mcp_sys.py`` on the row citation.
    @mcp.tool(tags={"kv"}, annotations=READ_ONLY)
    async def openbao_kv2_list_metadata(
        mount_path: str = Field(default="secret", description="KV v2 mount."),
        prefix: str = Field(
            default="",
            description="Path prefix whose secret names are listed; empty lists the mount root.",
        ),
        page_size: int = Field(
            default=_DEFAULT_PAGE_SIZE,
            description=f"Names per page, from 1 to {_MAX_PAGE_SIZE}.",
        ),
        cursor: str = Field(
            default="",
            description="Offset of the page to return; empty starts at the first page.",
        ),
        namespace: str | None = _NAMESPACE_FIELD,
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> ListMetadataView:
        """List secret names and version facts under a prefix; never a value.

        CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1: one entry per name
        carries the current version, created and updated time and whether the
        version is deleted. A metadata read needs no approval.
        """
        answer = _dispatch_logical_action(
            client,
            "list_metadata",
            secret_path="",
            mount_path=mount_path,
            namespace=namespace,
            prefix=prefix,
            page_size=page_size,
            cursor=cursor,
        )
        return ListMetadataView.model_validate(answer)

    # CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: the destructive effect is the
    # owner-approval gate until ``approval_required`` lands (scion-sdk 0.18.1);
    # the in-tool confirmation stays the second layer and the read masked.
    @mcp.tool(
        tags={"kv"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_kv1_get(
        secret_path: str = Field(description="Secret path inside the mount."),
        mount_path: str = Field(default="secret", description="KV v1 mount."),
        confirm: bool = Field(
            default=False,
            description=(
                "Set true only after the person agrees to read the secret "
                "values; the read is refused without it."
            ),
        ),
        reveal: bool = Field(
            default=False,
            description=(
                "Return the values in clear; the call must also carry the "
                "approval (confirm=true)."
            ),
        ),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Read a KV v1 secret; values need the approval of this call.

        CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: the read is gated — a
        call without the approval sends nothing upstream — and an approved
        read answers with the key names, every value masked by the shared
        redaction, unless the call names ``reveal``.
        """
        path = f"{mount_path.strip('/')}/{secret_path.lstrip('/')}"
        approver = await confirm_secret_read(
            ctx, path=path, confirm=confirm, reveal=reveal
        )
        response = client.KVv1(mount_path).Get(None, secret_path)
        return serve_secret_read(response, path=path, reveal=reveal, approver=approver)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the owner-approval gate until scion-sdk 0.18.1. No other
    # row names this write surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"kv"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_kv1_put(
        secret_path: str = Field(description="Secret path inside the mount."),
        data: dict[str, Any] = Field(description="The secret data to store."),
        mount_path: str = Field(default="secret", description="KV v1 mount."),
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Write a KV v1 secret, replacing its data."""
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
        return client.KVv1(mount_path).Delete(None, secret_path)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1 — a value-bearing read:
    # destructive is the owner-approval gate until scion-sdk 0.18.1. The tool
    # is hand-registered, not generated from a client method: scion-sdk
    # 0.17.1 serves a GET-derived tool read-only whatever the method declares.
    @mcp.tool(
        tags={"kv"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_read_secret(
        mount: str = Field(description="Mount that holds the secret."),
        path: str = Field(description="Secret path inside the mount."),
        confirm: bool = Field(
            default=False,
            description=(
                "Set true only after the person agrees to read the secret "
                "values; the read is refused without it."
            ),
        ),
        reveal: bool = Field(
            default=False,
            description=(
                "Return the values in clear; the call must also carry the "
                "approval (confirm=true)."
            ),
        ),
        namespace: str | None = _NAMESPACE_FIELD,
        client=Depends(get_client),
        ctx: Context | None = _CTX,
    ) -> Any:
        """Read a secret key-value path; the values need the approval of this call.

        CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: the read is gated — a
        call without the approval sends nothing upstream and refuses — and an
        approved read answers with the key names and the version, every value
        masked by the shared redaction, unless the call names ``reveal``. The
        audit record holds the path, the key names and the approver, never a
        value.
        """
        api_path = f"{mount.strip('/')}/data/{path.lstrip('/')}"
        approver = await confirm_secret_read(
            ctx, path=api_path, confirm=confirm, reveal=reveal
        )
        response = _scoped(client, namespace).Logical().Read(f"{mount}/data/{path}")
        return serve_secret_read(
            response, path=api_path, reveal=reveal, approver=approver
        )
