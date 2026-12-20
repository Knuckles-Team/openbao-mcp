"""Typed MCP tools for OpenBao SSH operations (one tool per operation)."""

from typing import Any

from fastmcp import Context, FastMCP
from fastmcp.dependencies import Depends
from pydantic import Field

from openbao_mcp.auth import get_client


def register_ssh_tools(mcp: FastMCP):
    """Register the OpenBao SSH tools."""

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the role issues a one-time password or key credential,
    # the owner-approval gate until scion-sdk 0.18.1. No other row names
    # this surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"ssh"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_ssh_credential(
        role: str = Field(description="SSH role to issue a credential for."),
        data: dict[str, Any] = Field(
            default_factory=dict, description="Request fields such as ip and username."
        ),
        mount_point: str = Field(
            default="ssh", description="SSH secrets engine mount."
        ),
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Issue a one-time password or key credential from an SSH role."""
        return client.SSHWithMountPoint(mount_point).Credential(role, data)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the CA signs the key and returns a certificate, the
    # owner-approval gate until scion-sdk 0.18.1. No other row names this
    # surface; R005 owns the destructive declaration.
    @mcp.tool(
        tags={"ssh"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_ssh_sign_key(
        role: str = Field(description="SSH CA role that signs the key."),
        data: dict[str, Any] = Field(
            description="Request fields: public_key, valid_principals, ttl."
        ),
        mount_point: str = Field(
            default="ssh", description="SSH secrets engine mount."
        ),
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Sign a public SSH key with the CA of a role and return the certificate."""
        return client.SSHWithMountPoint(mount_point).SignKey(role, data)

    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: verifying a one-time password can consume it (the OTP is
    # single use on the verify endpoint) and the answer shape is the SSH
    # role's, so the read is not provably clean; every secrets-connector
    # rule classifies it destructive and the owner-approval gate runs until
    # scion-sdk 0.18.1. No other row names this surface; R005 owns the
    # destructive declaration.
    @mcp.tool(
        tags={"ssh"},
        annotations={"readOnlyHint": False, "destructiveHint": True},
    )
    async def openbao_ssh_verify(
        otp: str = Field(description="The one-time password to verify."),
        mount_point: str = Field(
            default="ssh", description="SSH secrets engine mount."
        ),
        client=Depends(get_client),
        ctx: Context | None = Field(default=None, description="MCP context"),
    ) -> Any:
        """Verify an SSH one-time password and return the role and user it belongs to."""
        return client.SSHHelperWithMountPoint(mount_point).Verify(otp)
