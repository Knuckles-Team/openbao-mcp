from scion_sdk.mcp.destructive import destructive_operation
from scion_sdk.tls.profile import ResolvedTLSProfile

from openbao_mcp.api.api_client_full import Client
from openbao_mcp.api.api_client_secrets import Api as SecretsApi
from openbao_mcp.api.api_client_secrets import _namespace_headers
from openbao_mcp.api.api_client_sys import Api as SysApi


class Api(SecretsApi, SysApi, Client):
    def __init__(
        self,
        config_or_base_url="http://localhost:8200",
        token=None,
        username=None,
        password=None,
        tls_profile: ResolvedTLSProfile | None = None,
        base_url=None,
    ):
        super().__init__(
            config_or_base_url=config_or_base_url,
            token=token,
            username=username,
            password=password,
            tls_profile=tls_profile,
            base_url=base_url,
        )

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1
    # The value-bearing read stays a client method with the SDK declaration
    # and the in-method gate, but it is NOT served from this layer: scion-sdk
    # 0.17.1 serves a GET-derived tool read-only whatever the declaration
    # says, so ``openbao_read_secret`` is hand-registered in
    # ``openbao_mcp/mcp/mcp_secrets.py`` with the inline destructive
    # annotation. This class keeps the method for direct callers (the gate
    # and the masked-by-default read are unchanged); the served tool carries
    # the same gate as its second layer.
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

        CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: the gate lives in the
        method: a call without ``confirm=true`` sends nothing upstream and
        refuses; an approved read answers with the key names and the version,
        every value masked by the shared redaction, unless the call names
        ``reveal`` (which needs the approval as well). The audit record holds
        the path, the key names and the approver, never a value.

        The guard import sits inside the method: the ``mcp`` package imports
        this layer through ``auth``, so a module-level import here would close
        the cycle at package load.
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


class ToolSurfaceApi(SecretsApi, SysApi):
    """The REST operations served as per-operation tools.

    ``Api`` also carries the ported Go client (``Token``, ``SetToken``,
    ``SetAddress``, ``RawRequest``...). Those are client plumbing, not OpenBao
    operations: serving them handed any caller the connector's live token and
    let it repoint the shared client. Only REST operations are tools.

    ``read_secret`` is deliberately absent: scion-sdk 0.17.1 would serve its
    GET-derived tool read-only, so ``openbao_read_secret`` is hand-registered
    in ``openbao_mcp/mcp/mcp_secrets.py`` with the destructive annotation
    (CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1).
    """
