from scion_sdk.mcp.destructive import destructive_operation

from openbao_mcp.api.api_client_base import ApiClientBase


def _entitled(namespace: str, names: list[str]) -> list[str]:
    """Filter ``names`` to the subset the calling identity's Okta/Keycloak groups
    entitle (CONCEPT:AU-OS.identity.identity-scoped-resource-autoload). Degrades
    to the full list if scion-sdk predates the resolver.
    """
    try:
        from scion_sdk.entitlements import identity_scoped_resources
    except Exception:
        return list(names)
    return list(identity_scoped_resources(namespace, names))


def _mount_paths(data: dict) -> list[str]:
    """Mount paths present in a sys/mounts ``data`` mapping (entries shaped like a mount)."""
    return [k for k, v in data.items() if isinstance(v, dict) and "type" in v]


def _without_denied_mounts(mounts: dict, denied: set[str]) -> dict:
    """Copy of ``mounts`` with every denied mount path removed from both response shapes."""
    filtered = dict(mounts)
    if isinstance(filtered.get("data"), dict):
        filtered["data"] = {
            k: v for k, v in filtered["data"].items() if k not in denied
        }
    for path in denied:
        filtered.pop(path, None)
    return filtered


class Api(ApiClientBase):
    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: enabling a mount changes the server state, the
    # owner-approval gate until scion-sdk 0.18.1. No other row names this
    # write surface; R005 owns the destructive declaration.
    @destructive_operation
    def enable_mount(self, mount: str, mount_type: str) -> dict:
        """Enable a secrets engine mount."""
        return self.request(
            "POST", f"/v1/sys/mounts/{mount}", data={"type": mount_type}
        )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the sys reads moved off the
# served class (CONCEPT:AU-OS R003 keeps only the REST write operations as
# generated tools): ``get_health`` and ``get_mounts`` live on the facade
# ``openbao_mcp.api_client.Api`` (the mount read as the entitlement-scoped
# ``mount_table`` seam) and ``get_internal_openapi_spec`` as the
# ``openapi_specification`` seam; the served tools are hand-registered in
# ``openbao_mcp/mcp/mcp_sys.py`` — the health and list reads carry the closed
# response models of ``openbao_mcp/response_models.py`` and the mount and
# OpenAPI reads are declared destructive, because their free-form answers
# (the mount ``options`` map, the compiled OpenAPI document) are not provably
# clean. The helpers below stay the single home of the entitlement filtering
# the facade seam calls.
