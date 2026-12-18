"""What Openbao provides to the core (SCION-CONNECTOR-CONTROL-R075.9).

Declared in typed code; the served ``connector://resources`` is derived from it.
The ``PROFILE`` block is what the README and the connector page are rendered from.
"""

from __future__ import annotations

from scion_sdk.manifest.connector_declaration import (
    CapabilityClaim,
    ConnectorDeclaration,
    DashboardCard,
)
from scion_sdk.manifest.connector_profile import (
    ConnectorProfile,
    ProfileExample,
    ProfilePurpose,
    ProfileSetting,
)

PROFILE = ConnectorProfile(
    sentence=(
        "Read and write secrets in OpenBao, manage tokens, mounts and SSH credentials, "
        "and check the health and seal state of the server."
    ),
    asks=(
        "Read the secret at app/database in my kv mount.",
        "Is the OpenBao server sealed, and who is the cluster leader?",
        "Which secrets engines are mounted, and which tokens expire soon?",
    ),
    example=ProfileExample(
        tool="openbao_get_health",
        arguments={},
        text="Returns the health status of the OpenBao server; nothing is changed.",
    ),
    purposes=(
        ProfilePurpose(
            purpose="Secrets",
            can_do="List, read, write and delete key-value secrets by mount and path.",
            tools=(
                "openbao_list_secrets",
                "openbao_read_secret",
                "openbao_write_secret",
                "openbao_delete_secret",
            ),
        ),
        ProfilePurpose(
            purpose="KV version 2 secrets",
            can_do="Read, replace, patch and soft-delete versioned secrets and read their metadata.",
            tools=("openbao_kv2_*",),
        ),
        ProfilePurpose(
            purpose="KV version 1 secrets",
            can_do="Read, write and permanently delete unversioned secrets.",
            tools=("openbao_kv1_*",),
        ),
        ProfilePurpose(
            purpose="Any API path",
            can_do="Read, list, write, delete and unwrap at any OpenBao API path.",
            tools=("openbao_logical_*",),
        ),
        ProfilePurpose(
            purpose="Login and tokens",
            can_do="Log in, complete multi-factor login, and create, look up, renew and revoke tokens.",
            tools=("openbao_auth_*",),
        ),
        ProfilePurpose(
            purpose="SSH",
            can_do="Issue SSH credentials, sign public keys and verify one-time passwords.",
            tools=("openbao_ssh_*",),
        ),
        ProfilePurpose(
            purpose="Server state",
            can_do="Check health, leader, high availability, raft state, initialisation and seal status; initialise, seal, unseal and join a cluster.",
            tools=("openbao_sys_*", "openbao_get_health"),
        ),
        ProfilePurpose(
            purpose="Mounts",
            can_do="List mounted secrets engines, enable a mount and read the server's API description.",
            tools=(
                "openbao_get_mounts",
                "openbao_mounts_snapshot",
                "openbao_enable_mount",
                "openbao_get_internal_openapi_spec",
            ),
        ),
        ProfilePurpose(
            purpose="Knowledge graph",
            can_do="Load the metadata of the secrets engines (never the secrets) into the knowledge graph.",
            tools=("openbao_ingest_mounts",),
        ),
    ),
    settings=(
        ProfileSetting(
            name="OPENBAO_URL",
            required=True,
            meaning="The address of your OpenBao server.",
            example="https://openbao.example.com:8200",
        ),
        ProfileSetting(
            name="OPENBAO_TOKEN",
            required=True,
            meaning="The token the connector acts with.",
            example="your-openbao-token",
        ),
        ProfileSetting(
            name="OPENBAO_NAMESPACE",
            required=False,
            meaning="The namespace to work in.",
        ),
        ProfileSetting(
            name="OPENBAO_MCP_USERNAME",
            required=False,
            meaning="User name for sign-in instead of a token.",
        ),
        ProfileSetting(
            name="OPENBAO_MCP_PASSWORD",
            required=False,
            meaning="Password for that user.",
        ),
    ),
)

DECLARATION = ConnectorDeclaration(
    title="Openbao",
    capabilities=(
        CapabilityClaim(
            id="secrets.set",
            tool="openbao_kv2_put",
            arguments={"key": "secret_path", "value": "data.value"},
        ),
        CapabilityClaim(
            id="secrets.get",
            tool="openbao_kv2_get",
            arguments={"key": "secret_path"},
        ),
        CapabilityClaim(
            id="secrets.create",
            tool="openbao_kv2_put",
            arguments={"key": "secret_path", "value": "data.value"},
            fixed={"cas": 0},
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
    profile=PROFILE,
)
