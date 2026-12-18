# CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS — Operations the data-platform vocabulary needs

Owner: openbao-mcp. Cross-repo IDs: `MEDULLA-DATAPLAT-VOCAB-R009`.

## Purpose and user stories

The medulla data-platform vocabulary answers competency questions from connector facts. One question needs an operation this connector lacks. This spec owns that operation.

## Why a new spec

The existing specs in `specs/` cover packaged content and identity, not tool operations. None owns a new connector operation.

## Scope and interfaces

Owned: the one operation named in the row, touching `openbao_mcp/mcp/mcp_secrets.py`. Non-goal: anything in the medulla vocabulary itself.

## Open questions

- None.

## Delivery mapping

Component: openbao-mcp connector
Part: conn.security.openbao-mcp — openbao-mcp

Code: ../../openbao_mcp/__init__.py

## User Scenarios & Testing

### User Story 1 - Metadata-only operation (Priority: P1)

The fleet operator and the engine rely on this behaviour of `openbao-mcp`: Returns KV v2 metadata (path, current version, created and updated time) and a policy-to-path capability matrix, with no values and no HCL. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `openbao-mcp` connector built from the default branch, **When** `tests/test_metadata_only_operation.py::test_metadata_response_has_no_value_data_or_token_key` runs, **Then** response schema test asserts no value, data or token key at any depth.
2. **Given** the `openbao-mcp` connector built from the default branch, **When** `tests/test_metadata_only_operation.py::test_list_metadata_returns_names_and_versions_and_no_value` runs, **Then** the behaviour of row `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1` holds: list secret names and versions without values.
3. **Given** the `openbao-mcp` connector built from the default branch, **When** `tests/test_put_generated.py::test_existing_path_is_refused_and_the_reply_and_logs_hold_no_value` runs, **Then** the behaviour of row `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2` holds: write a generated secret to a new path only.

### Edge Cases

- The vendor service is unreachable or rejects the credential: the connector returns the SDK typed error and never a partial result.
- An argument outside the documented inputs is refused with the SDK typed refusal and causes no effect on the vendor service.
- If `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1` is not met, its proving test fails: list secret names and versions without values.
- If `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2` is not met, its proving test fails: write a generated secret to a new path only.

## Requirements

- **FR-001**: Metadata-only operation. Rows: `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001`.
- **FR-002**: List secret names and versions without values. Rows: `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1`.
- **FR-003**: Write a generated secret to a new path only. Rows: `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2`.

## Success Criteria

- **SC-001**: response schema test asserts no value, data or token key at any depth. Rows: `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001`.

## Cross-connector use cases

The operations of this spec serve the medulla data-platform vocabulary (`MEDULLA-DATAPLAT-VOCAB-R009`) with control-plane facts: KV v2 metadata of secret paths, a policy-to-path capability matrix, and the create-only facts of a generated write. Each fact joins with the classes other fleet connectors serve through the shared repository key node of the `secret-repo-reference` link contract and the mount, policy and server edges of the `openbao` ontology. Each competency question joins this connector's classes with the classes served by at least two other fleet connectors.

### CQ-1 Which secret paths does the vocabulary track, and which repositories do their mounts secure — the same repositories github-agent pull requests change and lgtm-mcp alerts concern?

- Join keys: the repository key node `repository:{host}/{owner}/{name}` minted by the `secret-repo-reference` normalizer from each connector's own repository field; the KV path and current version are the operation's own facts
- OWL: `:securesRepository` (subPropertyOf core:securesRepository, domain `:SecretMount`) reaches the key node; `:mountedOn` links the mount to `:VaultServer` (subClassOf core:Server)
- SHACL: the metadata fact carries path, current version, created and updated time only — no value, data or token key at any depth; the key node never carries a credential or a secret value
- UQL: SELECT ?p ?r WHERE { ?m a :SecretMount ; :mountPath ?p ; :securesRepository ?r }

### CQ-2 Which ACL policies govern the mounts behind the vocabulary's capability matrix, and which github-agent check runs ran against the repositories those mounts secure?

- Join keys: the policy name and the mount path of each matrix row, joined to the shared repository key node
- OWL: `:governedByPolicy` links `:SecretMount` and `:AuthMount` to their `core:Policy` node; `:securesRepository` reaches the same key node github-agent anchors
- SHACL: every capability-matrix row names exactly one policy and one path pattern; no row carries a value, and each matrix edge targets exactly one policy node
- UQL: SELECT ?pol ?p ?r WHERE { ?m :governedByPolicy ?pol ; :mountPath ?p ; :securesRepository ?r }

### CQ-3 On which OpenBao servers does the vocabulary's mount inventory sit, and which vaultwarden-mcp card items hold credentials for the same repositories?

- Join keys: the VaultServer cluster name and the mount path; the shared repository key node
- OWL: `:mountedOn` links `:SecretMount` to `:VaultServer`; the vaultwarden-mcp card item carries the same repository key through core:securesRepository
- SHACL: server facts carry seal, initialization and HA status only; a mount and a card item reach at most the key nodes whose repository URLs match theirs
- UQL: SELECT ?srv ?p ?i WHERE { ?m :mountedOn ?srv ; :mountPath ?p ; :securesRepository ?r . ?i core:securesRepository ?r }

## Assumptions

- The `openbao-mcp` package keeps the entry point and module layout named in the rows.
- The shared SDK supplies the transport, authentication, retry and certification helpers the rows reuse.

## Traceability

| Label | Rows | Design section | Test ID | Evidence |
|---|---|---|---|---|
| FR-001 | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001` | plan.md Production caller chain | T-001 | tests/test_metadata_only_operation.py::test_metadata_response_has_no_value_data_or_token_key |
