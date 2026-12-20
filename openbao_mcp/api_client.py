from scion_sdk.mcp.destructive import destructive_operation
from scion_sdk.tls.profile import ResolvedTLSProfile

from openbao_mcp.api import api_client_sys
from openbao_mcp.api.api_client_auth import Api as AuthApi
from openbao_mcp.api.api_client_full import Client
from openbao_mcp.api.api_client_secrets import Api as SecretsApi
from openbao_mcp.api.api_client_secrets import _namespace_headers
from openbao_mcp.api.api_client_sys import Api as SysApi


class Api(SecretsApi, SysApi, AuthApi, Client):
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

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — ``list_secrets`` moved
    # off the served class here (R003 keeps only the REST write operations as
    # generated tools); the served read tool ``openbao_list_secrets`` is
    # hand-registered in ``openbao_mcp/mcp/mcp_secrets.py`` and answers with
    # the closed ``ListSecretsView`` — a KV v2 metadata LIST carries key
    # names only, never a value.
    def list_secrets(
        self, mount: str, path: str = "", namespace: str | None = None
    ) -> dict:
        """List secrets under a path."""
        return self.request(
            "LIST",
            f"/v1/{mount}/metadata/{path}",
            headers=_namespace_headers(namespace),
        )

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — ``get_health`` moved
    # off the served class here (R003); the served read tool
    # ``openbao_get_health`` is hand-registered in
    # ``openbao_mcp/mcp/mcp_sys.py`` and answers with the closed
    # ``HealthView`` — health facts only, never a value.
    def get_health(self) -> dict:
        """Get OpenBao engine health status."""
        return self.request("GET", "/v1/sys/health")

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the entitlement-scoped
    # mount read moved off the served class here as the ``mount_table`` seam
    # (R003; the name keeps it out of the served surface's method matching).
    # The served tools are hand-registered in ``openbao_mcp/mcp/mcp_sys.py``:
    # ``openbao_get_mounts`` is declared destructive — the mount ``options``
    # map is free-form and not provably clean — and ``openbao_mounts_snapshot``
    # stays a read answering the closed ``MountsSnapshotView``. The helpers
    # stay the single home of the filtering; they are called through the
    # module so the identity-scoping tests keep their monkeypatch target.
    def mount_table(self) -> dict:
        """Get mounted secret engines, scoped to the caller's identity entitlements."""
        mounts = self.request("GET", "/v1/sys/mounts")
        if not isinstance(mounts, dict):
            return mounts
        data = mounts.get("data") if isinstance(mounts.get("data"), dict) else mounts
        if not isinstance(data, dict):
            return mounts
        mount_paths = api_client_sys._mount_paths(data)
        denied = set(mount_paths) - set(api_client_sys._entitled("mount", mount_paths))
        if not denied:
            return mounts
        return api_client_sys._without_denied_mounts(mounts, denied)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the compiled OpenAPI
    # document read moved off the served class here (R003); the served tool
    # ``openbao_get_internal_openapi_spec`` is hand-registered in
    # ``openbao_mcp/mcp/mcp_sys.py`` and declared destructive — the document
    # is free-form and not provably clean.
    def openapi_specification(self) -> dict:
        """Fetch dynamically compiled OpenAPI schema spec."""
        return self.request("GET", "/v1/sys/internal/specs/openapi")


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

    The reads are deliberately absent too: scion-sdk 0.17.1 serves a
    GET-derived tool read-only with a free-form answer whatever the method
    returns, so every served read is hand-registered — ``openbao_get_health``
    and ``openbao_list_secrets`` answer the closed models of
    ``openbao_mcp/response_models.py``, and ``openbao_get_mounts`` and
    ``openbao_get_internal_openapi_spec`` are declared destructive because
    their free-form answers are not provably clean. The generated surface is
    exactly the three write operations.
    """
