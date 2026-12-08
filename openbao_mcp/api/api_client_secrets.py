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
    def read_secret(self, mount: str, path: str, namespace: str | None = None) -> dict:
        """Read a secret key-value path."""
        return self.request(
            "GET",
            f"/v1/{mount}/data/{path}",
            headers=_namespace_headers(namespace),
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
