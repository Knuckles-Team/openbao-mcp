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
    # CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: the destructive effect is the
    # owner-approval gate until ``approval_required`` lands (scion-sdk 0.18.1);
    # the SDK serves this method as ``openbao_read_secret`` and the declaration
    # makes the served tool ask for the confirmation before the call proceeds.
    # The in-tool gate below stays the second layer and the read masked.
    @destructive_operation
    def read_secret(
        self,
        mount: str,
        path: str,
        namespace: str | None = None,
        *,
        confirm: bool = False,
        reveal: bool = False,
    ) -> dict:
        """Read a secret key-value path; the values need the approval of this call.

        CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: the SDK serves this
        method as the ``openbao_read_secret`` tool, so the gate lives in
        the method: a call without ``confirm=true`` sends nothing upstream
        and refuses; an approved read answers with the key names and the
        version, every value masked by the shared redaction, unless the
        call names ``reveal`` (which needs the approval as well). The
        audit record holds the path, the key names and the approver,
        never a value.

        The guard import sits inside the method: the ``mcp`` package
        imports this layer through ``auth``, so a module-level import
        here would close the cycle at package load.
        """
        from openbao_mcp.mcp._guard import (
            require_secret_read_approval,
            serve_secret_read,
        )

        api_path = f"{mount.strip('/')}/data/{path.lstrip('/')}"
        approver = require_secret_read_approval(
            path=api_path, confirm=confirm, reveal=reveal
        )
        response = self.request(
            "GET",
            f"/v1/{mount}/data/{path}",
            headers=_namespace_headers(namespace),
        )
        return serve_secret_read(
            response, path=api_path, reveal=reveal, approver=approver
        )

    def write_secret(self, mount: str, path: str, secret_data: dict) -> dict:
        """Write a secret key-value path."""
        return self.request(
            "POST", f"/v1/{mount}/data/{path}", data={"data": secret_data}
        )

    def delete_secret(self, mount: str, path: str) -> dict:
        """Delete a secret path."""
        return self.request("DELETE", f"/v1/{mount}/data/{path}")

    def list_secrets(
        self, mount: str, path: str = "", namespace: str | None = None
    ) -> dict:
        """List secrets under a path."""
        return self.request(
            "LIST",
            f"/v1/{mount}/metadata/{path}",
            headers=_namespace_headers(namespace),
        )
