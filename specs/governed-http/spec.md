# CONN-OPENBAO-MCP — Governed HTTP transport

## Outcome

The connector must reach the OpenBao API only through the shared governed HTTP client.
The client must keep the connector's TLS profile, token and namespace headers, and result shapes.
The governed mint path must mint only short-lived tokens, and the connector must refuse to build a client without an explicit server address.
The configured namespace must reach the requests of every client the connector builds, and a per-call namespace argument must override it for one request.

## Scope and owner

The `openbao-mcp` repository owns the OpenBao operations and their results.
The shared connector SDK owns the governed HTTP client, retry and rate-limit handling, and TLS profiles (SCION-CENTRALIZED-CAPABILITIES-R001, SCION-CENTRALIZED-CAPABILITIES-R008).
The shared pipelines repository owns quality gates and delivery rendering.

Component: OpenBao API client
Part: conn.security.openbao-mcp — openbao-mcp
References: [Connector SDK](https://github.com/Knuckles-Team/scion-sdk/blob/main/README.md)
Code: ../../openbao_mcp/api/api_client_base.py ../../openbao_mcp/api/api_client_full.py ../../tests/test_governed_http.py

## Non-goals

This specification grants no service access, credential creation, deployment, or approval exception.
The `VAULT_ADDR` and `BAO_ADDR` reads stay, because the target system is OpenBao.

## Why a new spec

Searched `specs/` of `openbao-mcp` with `git grep` for the terms of this spec. No other spec of this repository owns the capability, so this spec owns it.

## User Scenarios & Testing

### User Story 1 - Governed transport (Priority: P1)

The fleet operator and the engine rely on this behaviour of `openbao-mcp`: The connector must send every OpenBao request through the SDK governed HTTP client built from its resolved TLS profile in `openbao_mcp/api/api_client_base.py`. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `openbao-mcp` connector built from the default branch, **When** `tests/test_governed_http.py::test_requests_go_through_governed_client_with_token` runs, **Then** `tests/test_governed_http.py` must exercise token and basic auth, namespace headers, the `LIST` method, empty bodies, and error statuses through the real client with a mock transport.

### User Story 2 - Bounded minting and explicit address (Priority: P1)

The fleet operator relies on this behaviour of `openbao-mcp`: the rotation skill mints only short-lived tokens through the governed client, and the connector refuses to build a client without an explicit server address. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `openbao-mcp` connector built from the default branch, **When** `tests/test_rotate_secret_mint.py::test_mint_ttl_default_is_short_lived_and_override_above_max_refuses` runs, **Then** the mint TTL defaults to 1 hour, an override above 24 hours refuses the mint, and the mint request goes through the governed client.
2. **Given** the `openbao-mcp` connector built from the default branch, **When** `tests/test_auth_address_refusal.py::test_get_client_refuses_without_an_explicit_address` runs, **Then** the connector refuses to build a client without an explicit server address and never falls back to a plaintext localhost address.

### User Story 3 - Namespace propagation (Priority: P1)

The fleet operator relies on this behaviour of `openbao-mcp`: the configured `OPENBAO_NAMESPACE` reaches the request headers of every client the connector builds, and a per-call `namespace` argument overrides it for one request. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `openbao-mcp` connector built from the default branch, **When** `tests/test_namespace_propagation.py::test_configured_namespace_reaches_the_request_headers` runs, **Then** the configured namespace reaches the request headers of every new client, the per-call override wins for that call only, an empty override targets root without leaking, and a `403` stays a permission error.

### Edge Cases

- The vendor service is unreachable or rejects the credential: the connector returns the SDK typed error and never a partial result.
- An argument outside the documented inputs is refused with the SDK typed refusal and causes no effect on the vendor service.
- A mint TTL override above the 24h maximum or a malformed TTL is refused before any cluster call.
- No server address in the configuration is refused before any client is built; a plaintext localhost fallback never exists.
- A per-call empty namespace targets the root namespace for that call only; a namespace the credential may not read stays a permission error.

## Requirements

- **FR-001**: Governed transport. Rows: `CONN-OPENBAO-MCP-R001`.
- **FR-002**: Bounded mint TTL on the governed mint path. Rows: `CONN-OPENBAO-MCP-R001.1`.
- **FR-003**: Explicit server address or refusal. Rows: `CONN-OPENBAO-MCP-R001.2`.
- **FR-004**: Default namespace propagation and per-call override. Rows: `CONN-OPENBAO-MCP-R001.3`.

## Success Criteria

- **SC-001**: `tests/test_governed_http.py` must exercise token and basic auth, namespace headers, the `LIST` method, empty bodies, and error statuses through the real client with a mock transport. Rows: `CONN-OPENBAO-MCP-R001`.
- **SC-002**: `tests/test_rotate_secret_mint.py::test_mint_ttl_default_is_short_lived_and_override_above_max_refuses` proves the mint TTL default, the override maximum and the governed-client mint path. Rows: `CONN-OPENBAO-MCP-R001.1`.
- **SC-003**: `tests/test_auth_address_refusal.py::test_get_client_refuses_without_an_explicit_address` proves the refusal of a missing or blank server address. Rows: `CONN-OPENBAO-MCP-R001.2`.
- **SC-004**: `tests/test_namespace_propagation.py::test_configured_namespace_reaches_the_request_headers` proves the configured namespace reaches every new client's requests, the per-call override wins for one call, an empty override targets root, and a `403` stays a permission error. Rows: `CONN-OPENBAO-MCP-R001.3`.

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
| FR-001 | `CONN-OPENBAO-MCP-R001` | plan.md Production caller chain | T-001 | tests/test_governed_http.py::test_requests_go_through_governed_client_with_token |
| FR-002 | `CONN-OPENBAO-MCP-R001.1` | plan.md Production caller chain | T-002 | tests/test_rotate_secret_mint.py::test_mint_ttl_default_is_short_lived_and_override_above_max_refuses |
| FR-003 | `CONN-OPENBAO-MCP-R001.2` | plan.md Production caller chain | T-003 | tests/test_auth_address_refusal.py::test_get_client_refuses_without_an_explicit_address |
| FR-004 | `CONN-OPENBAO-MCP-R001.3` | plan.md Production caller chain | T-004 | tests/test_namespace_propagation.py::test_configured_namespace_reaches_the_request_headers |
| SC-002 | `CONN-OPENBAO-MCP-R001.1` | plan.md Production caller chain | T-002 | tests/test_rotate_secret_mint.py::test_mint_ttl_default_is_short_lived_and_override_above_max_refuses |
| SC-003 | `CONN-OPENBAO-MCP-R001.2` | plan.md Production caller chain | T-003 | tests/test_auth_address_refusal.py::test_get_client_refuses_without_an_explicit_address |
| SC-004 | `CONN-OPENBAO-MCP-R001.3` | plan.md Production caller chain | T-004 | tests/test_namespace_propagation.py::test_configured_namespace_reaches_the_request_headers |
