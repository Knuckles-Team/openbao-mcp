"""Named closed response models for the served read-only tools.

Every served read-only tool returns one of these fixed-field models, so the
served ``output_schema`` is closed (top-level ``properties``, never
``additionalProperties: true``) and carries no secret-bearing or free-form
field: a read is provably clean, or it is not served read-only at all. Each
model is the verified OpenBao wire shape of the endpoint the tool reads —
seal status (``SealStatusResponse``/``CoreSealStatusResponse``), leader
(``LeaderResponse``), health (``HealthResponse``), HA status (``HAStatusNode``
plus the ``HTTPSysInjector`` top-level duplication), init (``InitStatusResponse``),
the KV v2 metadata LIST (``logical.ListResponse`` keys) and ``sys/mounts`` —
so no model changes a wire value and none drops a field a consumer of the
read needs. Where the wire is free-form beyond the fixed fields (a typed
``options`` map of ``sys/mounts``), the exception is declared in the lane
REPORT; the map is typed (``str`` to ``str``), never ``Any``.
"""

from pydantic import BaseModel, Field


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — the served tool is a true
# read (R005 owns the effect declaration; no spec row names response models,
# so each model cites the row whose requirement the model discharges — the
# lane REPORT records the row-text conflict).
class InitStatusView(BaseModel):
    """The ``/v1/sys/init`` answer: whether the server is initialized."""

    initialized: bool = Field(
        default=False, description="Whether the OpenBao server is initialized."
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. The
# field set is the union of the two seal-status responses the endpoint can
# answer with (``SealStatusResponse`` and ``CoreSealStatusResponse``); every
# field is optional so either shape validates without dropping a value.
class SealStatusView(BaseModel):
    """The ``/v1/sys/seal-status`` answer: seal state, threshold and progress."""

    type: str | None = Field(default=None, description="The seal type in use.")
    initialized: bool | None = Field(
        default=None, description="Whether the server is initialized."
    )
    sealed: bool | None = Field(
        default=None, description="Whether the server is sealed."
    )
    t: int | None = Field(default=None, description="The unseal threshold.")
    n: int | None = Field(default=None, description="The number of unseal shares.")
    progress: int | None = Field(
        default=None, description="Unseal progress, 0.0 to 1.0 scaled as a percent."
    )
    nonce: str | None = Field(default=None, description="The seal nonce.")
    recovery_seal: bool | None = Field(
        default=None, description="Whether the server seals with recovery keys."
    )
    recovery_seal_type: str | None = Field(
        default=None, description="The recovery seal type, when the server reports one."
    )
    version: str | None = Field(
        default=None, description="The server version, when the core seal reports it."
    )
    commit_date: str | None = Field(
        default=None, description="The server commit date, when reported."
    )
    migration: bool | None = Field(
        default=None, description="Whether the server is mid-migration."
    )
    cluster_name: str | None = Field(
        default=None, description="The cluster name, when reported."
    )
    cluster_id: str | None = Field(
        default=None, description="The cluster identifier, when reported."
    )
    storage_type: str | None = Field(
        default=None, description="The storage backend type, when reported."
    )
    warnings: list[str] | None = Field(
        default=None, description="Server warnings, when any are reported."
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. The
# field set is the ``HealthResponse`` wire shape of ``/v1/sys/health``;
# ``cluster_name``/``cluster_id`` are omitted by the server while sealed.
class HealthView(BaseModel):
    """The ``/v1/sys/health`` answer: server health facts."""

    initialized: bool | None = Field(
        default=None, description="Whether the server is initialized."
    )
    sealed: bool | None = Field(
        default=None, description="Whether the server is sealed."
    )
    standby: bool | None = Field(
        default=None, description="Whether this node is a standby."
    )
    replication_performance_mode: str | None = Field(
        default=None, description="The performance replication mode."
    )
    replication_dr_mode: str | None = Field(
        default=None, description="The disaster-recovery replication mode."
    )
    server_time_utc: int | None = Field(
        default=None, description="The server time, seconds since the Unix epoch."
    )
    version: str | None = Field(default=None, description="The server version.")
    cluster_name: str | None = Field(
        default=None, description="The cluster name, when the server reports one."
    )
    cluster_id: str | None = Field(
        default=None, description="The cluster identifier, when the server reports one."
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. The
# field set is the ``LeaderResponse`` wire shape of ``/v1/sys/leader``;
# ``active_time`` is the RFC 3339 string the server writes, the raft indexes
# are integers the server omits while zero.
class LeaderView(BaseModel):
    """The ``/v1/sys/leader`` answer: the current cluster leader."""

    ha_enabled: bool = Field(
        default=False, description="Whether high availability is enabled."
    )
    is_self: bool | None = Field(
        default=None, description="Whether this node is the leader."
    )
    active_time: str | None = Field(
        default=None, description="When this node became active, RFC 3339."
    )
    leader_address: str | None = Field(
        default=None, description="The leader's API address."
    )
    leader_cluster_address: str | None = Field(
        default=None, description="The leader's cluster address."
    )
    raft_committed_index: int | None = Field(
        default=None, description="The raft committed index of this node."
    )
    raft_applied_index: int | None = Field(
        default=None, description="The raft applied index of this node."
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. The
# field set is the ``HAStatusNode`` wire shape; ``last_echo`` is the RFC 3339
# string or null the server writes, ``upgrade_version`` is omitted while empty.
class HANode(BaseModel):
    """One HA member node of the ``/v1/sys/ha-status`` answer."""

    hostname: str | None = Field(default=None, description="The node hostname.")
    api_address: str | None = Field(default=None, description="The node API address.")
    cluster_address: str | None = Field(
        default=None, description="The node cluster address."
    )
    active_node: bool | None = Field(
        default=None, description="Whether the node is the active node."
    )
    last_echo: str | None = Field(
        default=None, description="The last echo time, RFC 3339, or null."
    )
    version: str | None = Field(default=None, description="The node version.")
    upgrade_version: str | None = Field(
        default=None, description="The node upgrade version, when it differs."
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. The
# HA-status data block holds exactly the node list (``handleHAStatus``).
class HAStatusData(BaseModel):
    """The ``data`` block of the HA-status answer: the member nodes."""

    nodes: list[HANode] = Field(
        default_factory=list, description="The HA member nodes."
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. The
# endpoint answers through the logical envelope and the ``HTTPSysInjector``
# duplicates the data keys at the top level, so ``nodes`` appears both under
# ``data`` and at the top level; the model carries both copies unchanged.
class HAStatusView(BaseModel):
    """The ``/v1/sys/ha-status`` answer: the HA member nodes."""

    request_id: str | None = Field(
        default=None, description="The request identifier of the logical envelope."
    )
    lease_id: str | None = Field(
        default=None, description="The lease identifier, empty for this read."
    )
    renewable: bool | None = Field(
        default=None, description="Whether the envelope carries a renewable lease."
    )
    lease_duration: int | None = Field(
        default=None, description="The lease duration in seconds."
    )
    data: HAStatusData = Field(
        default_factory=HAStatusData, description="The logical data block."
    )
    nodes: list[HANode] = Field(
        default_factory=list,
        description="The HA member nodes, duplicated at the top level by the injector.",
    )
    warnings: list[str] | None = Field(
        default=None, description="Server warnings, when any are reported."
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. One
# entry per listed secret name: the name and the version facts the curated
# list answer carries (R001.1); never a value.
class NameRecord(BaseModel):
    """One listed secret name with its version facts."""

    name: str = Field(description="The secret name under the prefix.")
    current_version: int | None = Field(
        default=None, description="The current version of the name."
    )
    created: str | None = Field(default=None, description="When the name was created.")
    updated: str | None = Field(
        default=None, description="When the name was last updated."
    )
    deleted: bool | None = Field(
        default=None, description="Whether the current version is deleted."
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. The
# curated page of R001.1: names and version facts plus the next-page cursor.
class ListMetadataView(BaseModel):
    """The paged answer of the KV v2 metadata list: names and facts only."""

    names: list[NameRecord] = Field(
        default_factory=list, description="One record per listed secret name."
    )
    next_cursor: str | None = Field(
        default=None, description="The offset of the next page, when one remains."
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. One
# record per mount of ``sys/mounts``: the fixed metadata fields the snapshot
# curated (``mount_records``). ``options`` is the typed mount-options map the
# wire carries (``str`` keys, ``str`` values — never ``Any``); the connector
# mount source reads ``options.repository_url`` off it, so it stays.
class MountRecord(BaseModel):
    """One mounted secrets engine: path, type, accessor, description, options."""

    path: str = Field(description="The mount path.")
    type: str | None = Field(default=None, description="The secrets engine type.")
    accessor: str | None = Field(
        default=None, description="The mount accessor identifier."
    )
    description: str | None = Field(
        default=None, description="The mount description, when set."
    )
    options: dict[str, str] = Field(
        default_factory=dict,
        description="The mount options the server records for the mount.",
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. The
# snapshot answer: one record per mount, metadata only. The connector mount
# source syncs this tool and reads ``mounts[].accessor`` and
# ``mounts[].options.repository_url``; it must stay a read.
class MountsSnapshotView(BaseModel):
    """The ``sys/mounts`` snapshot: one metadata record per mount."""

    mounts: list[MountRecord] = Field(
        default_factory=list, description="One record per mounted secrets engine."
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. The
# ``data`` block of a KV v2 metadata LIST: the key names and nothing else
# (the plain ``metadata/`` LIST carries no ``key_info``).
class SecretKeyList(BaseModel):
    """The key names a KV v2 metadata LIST returns under a path."""

    keys: list[str] = Field(
        default_factory=list, description="The key names the server lists."
    )


# Row: CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 — see InitStatusView. The
# closed envelope of the KV v2 metadata LIST: the logical envelope scalars,
# the key-name block and the warnings; a LIST answer carries no value.
class ListSecretsView(BaseModel):
    """The ``openbao_list_secrets`` answer: key names under a path."""

    request_id: str | None = Field(
        default=None, description="The request identifier of the logical envelope."
    )
    lease_id: str | None = Field(
        default=None, description="The lease identifier, empty for this list."
    )
    renewable: bool | None = Field(
        default=None, description="Whether the envelope carries a renewable lease."
    )
    lease_duration: int | None = Field(
        default=None, description="The lease duration in seconds."
    )
    data: SecretKeyList = Field(
        default_factory=SecretKeyList, description="The key-name block of the list."
    )
    warnings: list[str] | None = Field(
        default=None, description="Server warnings, when any are reported."
    )
