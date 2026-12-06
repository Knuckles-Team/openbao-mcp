"""CONCEPT:BO-OS.identity.bao Identity credentials loader and session manager."""

import logging

from scion_sdk.config import setting

from openbao_mcp.api_client import Api

logger = logging.getLogger(__name__)


def get_client() -> Api:
    """Get authenticated client for openbao_mcp.

    Refuses to build a client without an explicit server address
    (CONN-OPENBAO-MCP-R001.2): no plaintext localhost fallback exists.
    """
    base_url = (setting("OPENBAO_URL", "") or "").strip() or (
        setting("OPENBAO_MCP_BASE_URL", "") or ""
    ).strip()
    if not base_url:
        raise RuntimeError(
            "OPENBAO_URL (or OPENBAO_MCP_BASE_URL) is not set: refusing to "
            "build a client without an explicit server address"
        )
    token = setting("OPENBAO_TOKEN", "")
    username = setting("OPENBAO_MCP_USERNAME", "")
    password = setting("OPENBAO_MCP_PASSWORD", "")

    return Api(
        base_url=base_url,
        token=token,
        username=username,
        password=password,
    )
