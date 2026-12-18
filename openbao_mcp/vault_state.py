"""The vault and secret-version states, projected and guarded (CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R015).

The connector owns no lifecycle. It reads two closed sets the vault owns: the seal state of the
server and the state of one KV v2 secret version. A tool that changes anything is refused with the
state named while the vault is not unsealed, a version operation is checked against the version
machine, and destroying a version needs an approval bound to its path and version. ``transition``
decides every version edge; the tables are in ``connector_contracts``.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from openbao_mcp.connector_contracts import (
    VAULT_EDGES,
    VERSION_EDGES,
    SecretVersionState,
    VaultEvent,
    VaultState,
    VersionEvent,
)

__all__ = [
    "destroy_digest",
    "ensure_unsealed",
    "refusal",
    "transition",
    "vault_state",
    "vault_transition",
    "version_state",
]

#: The refusal each non-unsealed state raises.
_VAULT_REFUSALS = {
    VaultState.SEALED: "VAULT_SEALED",
    VaultState.UNINITIALIZED: "VAULT_UNINITIALIZED",
}


def refusal(code: str, **detail: Any) -> dict[str, Any]:
    """A typed refusal in the connector's own answer shape."""
    return {"error": code, **detail}


def vault_state(client: Any) -> VaultState:
    """The seal state, read from the vault's seal-status answer and never inferred."""
    status = client.Sys().SealStatus()
    body = status.get("data", status) if isinstance(status, Mapping) else {}
    if not body.get("initialized", True):
        return VaultState.UNINITIALIZED
    return VaultState.SEALED if body.get("sealed", False) else VaultState.UNSEALED


def vault_transition(state: VaultState, event: VaultEvent) -> VaultState:
    """The vault's own edge, for the projection to name; a pair that is not an edge raises."""
    target = VAULT_EDGES.get((state, event))
    if target is None:
        raise ValueError(f"VAULT_TRANSITION_ILLEGAL: {state} --{event}-->")
    return target


def ensure_unsealed(client: Any) -> dict[str, Any] | None:
    """A refusal naming the state when the vault is not unsealed, else ``None``."""
    state = vault_state(client)
    if state is VaultState.UNSEALED:
        return None
    return refusal(
        _VAULT_REFUSALS[state],
        state=str(state),
        message=f"the vault is {state}; nothing is changed",
    )


def _state_of(entry: Mapping[str, Any]) -> SecretVersionState:
    """One version's state from its metadata entry."""
    if entry.get("destroyed"):
        return SecretVersionState.DESTROYED
    if entry.get("deletion_time"):
        return SecretVersionState.DELETED
    return SecretVersionState.CURRENT


def version_state(
    client: Any, mount_path: str, secret_path: str, version: int | None = None
) -> tuple[int | None, SecretVersionState | None]:
    """``(version, state)`` of ``version`` (default: the current one), read from metadata.

    ``(None, None)`` when the secret has no metadata, which is a secret that never existed.
    """
    meta = client.KVv2(mount_path).GetMetadata(None, secret_path)
    body = (meta.get("data") if isinstance(meta, Mapping) else None) or {}
    versions = body.get("versions") or {}
    number = version if version is not None else body.get("current_version")
    if number is None and versions:
        number = max(int(n) for n in versions)
    entry = versions.get(str(number))
    if entry is None or number is None:
        return (None, None)
    return (int(number), _state_of(entry))


def transition(
    state: SecretVersionState, event: VersionEvent
) -> SecretVersionState | dict[str, Any]:
    """The one function that decides every version edge; an illegal pair is a typed refusal."""
    target = VERSION_EDGES.get((state, event))
    if target is None:
        return refusal(
            "SECRET_VERSION_STATE_ILLEGAL",
            state=str(state),
            event=str(event),
            message=f"a {state} version cannot take {event}",
        )
    return target


def destroy_digest(mount_path: str, secret_path: str, version: int) -> str:
    """The digest an approval of a destroy is bound to: the mount, the path and the version."""
    canonical = json.dumps(
        {
            "mount": mount_path.strip("/"),
            "path": secret_path.lstrip("/"),
            "version": version,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def approved(approval: Mapping[str, Any] | None, digest: str) -> bool:
    """Whether the approval names its approver and carries this destroy's digest."""
    return bool(
        approval and approval.get("approved_by") and approval.get("digest") == digest
    )
