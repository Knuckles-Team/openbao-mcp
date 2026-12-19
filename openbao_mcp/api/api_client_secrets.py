from scion_sdk.mcp.destructive import destructive_operation

from openbao_mcp.api.api_client_base import ApiClientBase


def _namespace_headers(namespace: str | None) -> dict[str, str] | None:
    """The per-request namespace headers of one secret operation (R001.3).

    ``None`` keeps the client's configured default namespace; a value
    overrides it for this request only, and an empty value targets the root
    namespace. The headers never touch the client, so nothing leaks into
    the next call.
    """
    if namespace is None:
        return None
    ns = namespace.strip()
    return {"X-Vault-Namespace": ns, "X-Bao-Namespace": ns}


class Api(ApiClientBase):
    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the owner-approval gate until scion-sdk 0.18.1. No other
    # row names this write surface; R005 owns the destructive declaration.
    @destructive_operation
    def write_secret(self, mount: str, path: str, secret_data: dict) -> dict:
        """Write a secret key-value path."""
        return self.request(
            "POST", f"/v1/{mount}/data/{path}", data={"data": secret_data}
        )

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the owner-approval gate until scion-sdk 0.18.1. No other
    # row names this delete surface; R005 owns the destructive declaration.
    @destructive_operation
    def delete_secret(self, mount: str, path: str) -> dict:
        """Delete a secret path."""
        return self.request("DELETE", f"/v1/{mount}/data/{path}")


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — ``list_secrets`` moved off
# the served class to the facade ``openbao_mcp.api_client.Api`` (R003 keeps
# only the REST write operations as generated tools); the served read tool
# ``openbao_list_secrets`` is hand-registered in
# ``openbao_mcp/mcp/mcp_secrets.py`` and answers with the closed
# ``ListSecretsView`` of ``openbao_mcp/response_models.py`` — a KV v2
# metadata LIST carries key names only, never a value.
