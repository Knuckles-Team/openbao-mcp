"""What OpenBao provides to the core (SCION-CONNECTOR-CONTROL-R075.9).

Declared in typed code; the served ``connector://resources`` is derived from it.
"""

from __future__ import annotations

from scion_sdk.manifest.connector_declaration import (
    CapabilityClaim,
    ConnectorDeclaration,
    DashboardCard,
)

DECLARATION = ConnectorDeclaration(
    title="OpenBao",
    capabilities=(
        CapabilityClaim(
            id="secrets.set",
            tool="openbao_kv2_put",
            arguments={"key": "secret_path", "value": "data.value"},
        ),
        CapabilityClaim(id="secrets", tool="openbao_read_secret"),
    ),
    dashboard=DashboardCard(
        widget_type="openbao",
        name="OpenBao",
        category="Security",
        icon="vault",
        env_prefix="BAO",
    ),
)
