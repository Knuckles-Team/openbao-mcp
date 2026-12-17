# CONN-OPENBAO-MCP-CONNECTOR-CONTENT — The connector serves its packaged content

Owner: openbao-mcp. Cross-repo IDs: `SCION-CONNECTOR-CONTROL-R071`, `SCION-CONNECTOR-CONTROL-R073`.

## Purpose and user stories

The `openbao-mcp` server serves its packaged skills, prompts and ontology to any client, with no wiring of its own.

## Delivery mapping

Component: openbao-mcp connector
Part: conn.security.openbao-mcp — openbao-mcp

Code: ../../openbao_mcp/__init__.py

## Why a new spec

Searched `specs/` of `openbao-mcp` with `git grep` for the terms of this spec. No other spec of this repository owns the capability, so this spec owns it.

## User Scenarios & Testing

### User Story 1 - Default content (Priority: P1)

The fleet operator and the engine rely on this behaviour of `openbao-mcp`: `pyproject.toml` declares `openbao-mcp` as the single `scion_sdk.connector` entry point. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `openbao-mcp` connector built from the default branch, **When** `tests/test_default_content_surfaces.py::test_default_content_surfaces` runs, **Then** `resources/list` includes `skill://` and `ontology://`; `prompts/list` includes each packaged prompt.

### Edge Cases

- The vendor service is unreachable or rejects the credential: the connector returns the SDK typed error and never a partial result.
- An argument outside the documented inputs is refused with the SDK typed refusal and causes no effect on the vendor service.

## Requirements

- **FR-001**: Default content. Rows: `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R001`.
- **FR-002**: The packaged ontology extends only the core ontology and redeclares no core term (`CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R004`).
- **FR-003**: The revoke and delete tools are declared destructive (`CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005`).
- **FR-004**: OpenBao access administrator agent. Rows: `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R009`.
- **FR-005**: OpenBao operator agent. Rows: `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R010`.
- **FR-006**: OpenBao platform operator agent: the vault is initialized, unsealed, highly available and healthy. Rows: `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R011`.
- **FR-007**: OpenBao secrets steward agent. Rows: `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R012`.

## Success Criteria

- **SC-001**: `resources/list` includes `skill://` and `ontology://`; `prompts/list` includes each packaged prompt. Rows: `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R001`.
- **SC-002**: The prompt `openbao-mcp-access-administrator` is named by exactly one row that states its outcome, tools, changes, approvals and refusals. Rows: `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R009`.
- **SC-003**: The prompt `openbao-mcp-operator` is named by exactly one row that states its outcome, tools, changes, approvals and refusals. Rows: `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R010`.
- **SC-004**: The prompt `openbao-mcp-platform-operator` is named by exactly one row that states its outcome, tools, changes, approvals and refusals. Rows: `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R011`.
- **SC-005**: The prompt `openbao-mcp-secrets-steward` is named by exactly one row that states its outcome, tools, changes, approvals and refusals. Rows: `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R012`.

## Cross-connector use cases

The OpenBao secret mount records join with the classes other fleet connectors serve through the shared repository key node of the secret-repo-reference link contract. Each competency question joins this connector's classes with the classes served by at least two other fleet connectors.

### CQ-1 Which secret mounts serve a repository whose pull requests github-agent serves and whose firing alerts lgtm-mcp raises?

- Join keys: the repository key `repository:{host}/{owner}/{name}` minted by the contract's normalizer from each connector's own repository field
- OWL: SecretMount securesRepository core:securesRepository, a sub-property over the shared key node; github-agent Repository carries the key as anchor, lgtm-mcp Alert as reference
- SHACL: every SecretMount edge targets exactly one key node whose key matches the repository pattern; no key carries a credential or a secret value
- UQL: SELECT ?m ?r WHERE { ?m a ?c ; core:securesRepository ?r . ?r core:hasLinkKey ?k }

### CQ-2 Which repositories have secrets in both an OpenBao mount and a vaultwarden-mcp card item, and which github-agent check runs ran against them?

- Join keys: the repository key shared by SecretMount, VaultwardenCardItem and the github-agent repository records
- OWL: SecretMount securesRepository and VaultwardenCardItem securesRepository reach the same key node; github-agent CheckRun is an anchor of that key
- SHACL: a SecretMount holds at most one securesRepository edge per distinct repository URL it records
- UQL: SELECT ?r ?m ?i WHERE { ?m core:securesRepository ?r . ?i core:securesRepository ?r }

### CQ-3 Which mount engine types back the repositories that lgtm-mcp alerts concern and github-agent pull requests change?

- Join keys: the repository key, joined to the mount engine type
- OWL: SecretMount engineType over the securesRepository key; Alert and PullRequest reach the same key node
- SHACL: engineType is one string drawn from the mount type; the key node carries the contract and the key only
- UQL: SELECT ?r ?t WHERE { ?m core:securesRepository ?r ; ?engineType ?t }

## Assumptions

- The `openbao-mcp` package keeps the entry point and module layout named in the rows.
- The shared SDK supplies the transport, authentication, retry and certification helpers the rows reuse.

## Traceability

| Label | Rows | Design section | Test ID | Evidence |
|---|---|---|---|---|
| FR-001 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R001` | plan.md Production caller chain | T-001 | tests/test_default_content_surfaces.py::test_default_content_surfaces |
| FR-002 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R004` | plan.md Production caller chain | T-004 | tests/test_ontology_extends_core.py::test_pack_declares_no_core_term |
| FR-003 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005` | plan.md Production caller chain | T-005 | tests/test_destructive_declaration.py::test_destructive_tools_declare_the_destructive_hint |
| FR-004 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R009` | [plan.md](plan.md) | T-006 | [test-spec.md](test-spec.md) |
| FR-005 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R010` | [plan.md](plan.md) | T-007 | [test-spec.md](test-spec.md) |
| FR-006 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R011` | [plan.md](plan.md) | T-008 | [test-spec.md](test-spec.md) |
| FR-007 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R012` | [plan.md](plan.md) | T-009 | [test-spec.md](test-spec.md) |
