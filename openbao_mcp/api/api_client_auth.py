from scion_sdk.mcp.destructive import destructive_operation

from openbao_mcp.api.api_client_base import ApiClientBase


class Api(ApiClientBase):
    # Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is
    # destructive: the lookup answers with the token's id and accessor — a
    # revocable handle — and the call carries a live token, so the read is
    # not provably clean; every secrets-connector rule classifies it as
    # value-bearing and the owner-approval gate runs until scion-sdk 0.18.1.
    # No other row names this surface; R005 owns the destructive declaration.
    # The method mirrors the ported ``TokenAuth.Lookup`` (POST
    # /v1/auth/token/lookup); the declaration is what makes the served tool
    # destructive whatever its name says.
    @destructive_operation
    def token_lookup(self, token: str) -> dict:
        """Look up a token's policies, ttl and metadata."""
        return self.request("POST", "/v1/auth/token/lookup", data={"token": token})
