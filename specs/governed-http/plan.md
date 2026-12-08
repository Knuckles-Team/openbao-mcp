# CONN-OPENBAO-MCP — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

This plan states how `openbao-mcp` delivers the rows of `CONN-OPENBAO-MCP`. The live caller is the `openbao-mcp` console script. The owner is the `openbao_mcp` package. The rows reuse the `scion-sdk` helpers and add no second authority. The plan changes no runtime code.

## Technical Context

- **Language/Version**: Python >=3.12
- **Primary Dependencies**: scion-sdk[mcp]>=0.6.4,<0.7.0; fastmcp; further pins in `pyproject.toml` (scion-sdk[mcp]>=0.6.4,<0.7.0)
- **Storage**: N/A, the connector keeps no store of its own
- **Testing**: pytest; each row names the proving test as `path::name`
- **Target Platform**: Linux container and stdio or streamable HTTP MCP clients
- **Project Type**: connector
- **Performance Goals**: N/A, the vendor service sets the latency
- **Constraints**: vendor calls go through the SDK governed client; no connector-local transport
- **Scale/Scope**: 1 active row(s) in this spec

## Constitution Check

- Organization constitution 1.5.0, spec-first change: pass. Every behaviour is a row of this spec with a bound or planned test.
- Repository article R-I, connector scope: pass. The rows stay inside this connector's one external system and reuse the SDK for shared capabilities.

## Project Structure

- `openbao_mcp/api/api_client_base.py` (existing)
- `openbao_mcp/mcp/mcp_secrets.py` (existing)
- `openbao_mcp/api/api_client_full.py` (existing)
- `tests/test_governed_http.py` (existing)

## Phase 0: Research

No unknowns. Every row names its code and test; the caller chain of each row was read from the code.

## Phase 1: Design

### Summary

This plan states how `openbao-mcp` delivers the rows of `CONN-OPENBAO-MCP`. The live caller is the `openbao-mcp` console script. The owner is the `openbao_mcp` package. The rows reuse the `scion-sdk` helpers and add no second authority. The plan changes no runtime code.

### Technical Context

- **Language/Version**: Python >=3.12
- **Primary Dependencies**: scion-sdk[mcp]>=0.6.4,<0.7.0; fastmcp; further pins in `pyproject.toml` (scion-sdk[mcp]>=0.6.4,<0.7.0)
- **Storage**: N/A, the connector keeps no store of its own
- **Testing**: pytest; each row names the proving test as `path::name`
- **Target Platform**: Linux container and stdio or streamable HTTP MCP clients
- **Project Type**: connector
- **Performance Goals**: N/A, the vendor service sets the latency
- **Constraints**: vendor calls go through the SDK governed client; no connector-local transport
- **Scale/Scope**: 1 active row(s) in this spec

### Constitution Check

- Organization constitution 1.5.0, spec-first change: pass. Every behaviour is a row of this spec with a bound or planned test.
- Repository article R-I, connector scope: pass. The rows stay inside this connector's one external system and reuse the SDK for shared capabilities.

### Project Structure

- `openbao_mcp/api/api_client_base.py` (existing)
- `openbao_mcp/mcp/mcp_secrets.py` (existing)
- `openbao_mcp/api/api_client_full.py` (existing)
- `tests/test_governed_http.py` (existing)

### Phase 0: Research

No unknowns. Every row names its code and test; the caller chain of each row was read from the code.

### Phase 1: Design

### Summary

This plan states how `openbao-mcp` delivers the rows of `CONN-OPENBAO-MCP`. The live caller is the `openbao-mcp` console script. The owner is the `openbao_mcp` package. The rows reuse the `scion-sdk` helpers and add no second authority. The plan changes no runtime code.

### Technical Context

- **Language/Version**: Python >=3.12
- **Primary Dependencies**: scion-sdk[mcp]>=0.6.4,<0.7.0; fastmcp; further pins in `pyproject.toml` (scion-sdk[mcp]>=0.6.4,<0.7.0)
- **Storage**: N/A, the connector keeps no store of its own
- **Testing**: pytest; each row names the proving test as `path::name`
- **Target Platform**: Linux container and stdio or streamable HTTP MCP clients
- **Project Type**: connector
- **Performance Goals**: N/A, the vendor service sets the latency
- **Constraints**: vendor calls go through the SDK governed client; no connector-local transport
- **Scale/Scope**: 1 active row(s) in this spec

### Constitution Check

- Organization constitution 1.5.0, spec-first change: pass. Every behaviour is a row of this spec with a bound or planned test.
- Repository article R-I, connector scope: pass. The rows stay inside this connector's one external system and reuse the SDK for shared capabilities.

### Project Structure

- `openbao_mcp/api/api_client_base.py` (existing)
- `openbao_mcp/mcp/mcp_secrets.py` (existing)
- `openbao_mcp/api/api_client_full.py` (existing)
- `tests/test_governed_http.py` (existing)

### Phase 0: Research

No unknowns. Every row names its code and test; the caller chain of each row was read from the code.

### Phase 1: Design

### Summary

This plan states how `openbao-mcp` delivers the rows of `CONN-OPENBAO-MCP`. The live caller is the `openbao-mcp` console script. The owner is the `openbao_mcp` package. The rows reuse the `scion-sdk` helpers and add no second authority. The plan changes no runtime code.

### Technical Context

- **Language/Version**: Python >=3.12
- **Primary Dependencies**: scion-sdk[mcp]>=0.6.4,<0.7.0; fastmcp; further pins in `pyproject.toml` (scion-sdk[mcp]>=0.6.4,<0.7.0)
- **Storage**: N/A, the connector keeps no store of its own
- **Testing**: pytest; each row names the proving test as `path::name`
- **Target Platform**: Linux container and stdio or streamable HTTP MCP clients
- **Project Type**: connector
- **Performance Goals**: N/A, the vendor service sets the latency
- **Constraints**: vendor calls go through the SDK governed client; no connector-local transport
- **Scale/Scope**: 1 active row(s) in this spec

### Constitution Check

- Organization constitution 1.5.0, spec-first change: pass. Every behaviour is a row of this spec with a bound or planned test.
- Repository article R-I, connector scope: pass. The rows stay inside this connector's one external system and reuse the SDK for shared capabilities.

### Project Structure

- `openbao_mcp/api/api_client_base.py` (existing)
- `openbao_mcp/mcp/mcp_secrets.py` (existing)
- `openbao_mcp/api/api_client_full.py` (existing)
- `tests/test_governed_http.py` (existing)

### Phase 0: Research

No unknowns. Every row names its code and test; the caller chain of each row was read from the code.

### Phase 1: Design

### Summary

This plan states how `openbao-mcp` delivers the rows of `CONN-OPENBAO-MCP`. The live caller is the `openbao-mcp` console script. The owner is the `openbao_mcp` package. The rows reuse the `scion-sdk` helpers and add no second authority. The plan changes no runtime code.

### Technical Context

- **Language/Version**: Python >=3.12
- **Primary Dependencies**: scion-sdk[mcp]>=0.6.4,<0.7.0; fastmcp; further pins in `pyproject.toml` (scion-sdk[mcp]>=0.6.4,<0.7.0)
- **Storage**: N/A, the connector keeps no store of its own
- **Testing**: pytest; each row names the proving test as `path::name`
- **Target Platform**: Linux container and stdio or streamable HTTP MCP clients
- **Project Type**: connector
- **Performance Goals**: N/A, the vendor service sets the latency
- **Constraints**: vendor calls go through the SDK governed client; no connector-local transport
- **Scale/Scope**: 1 active row(s) in this spec

### Constitution Check

- Organization constitution 1.5.0, spec-first change: pass. Every behaviour is a row of this spec with a bound or planned test.
- Repository article R-I, connector scope: pass. The rows stay inside this connector's one external system and reuse the SDK for shared capabilities.

### Project Structure

- `openbao_mcp/api/api_client_base.py` (existing)
- `tests/test_governed_http.py` (existing)

### Phase 0: Research

No unknowns. Every row names its code and test; the caller chain of each row was read from the code.

### Phase 1: Design

### Existing system and reuse

`ApiClientBase` builds one governed client through `scion_sdk.http`. `Client` in `api_client_full.py` mutates its headers for token and namespace changes.

### Architecture

The SDK client owns timeouts, retry, and TLS. The connector owns request building and result shaping. The connector declares no HTTP library dependency of its own.

### Interfaces and data model

Tool names, signatures, and return values are unchanged. `Client.Headers()` returns a case-insensitive header mapping.

### Live integration path

Every tool calls `ApiClientBase.request`, which calls the governed client.

### Quality and release gates

Run `uv run pytest tests` and the repository pre-commit hooks.

### Risks, alternatives, and decisions

The governed client retries idempotent methods on transient statuses. `LIST` and writes are not retried.

### Phase 2: Task approach

`tasks.md` holds one task per row, producer first. Rows that depend on none run in parallel. A task is checked when its `Spec:` trailer is on the default branch.

### Complexity Tracking

None. The constitution check passed.

### Build contract

- `pre-commit run --all-files` runs ruff check, ruff format, the shared `connector-standard`, `spec`, `secrets` and `dependency-readiness` gates at the pinned shared revision.
- `uv run pytest tests` runs the proving tests; the shared complexity, duplication and KISS gates apply their org thresholds and this repository sets no local override.
- A change adds no scanner suppression and no duplicate implementation of an SDK helper.

### Production caller chain


### Cross-repo seams

None. The rows depend only on the published `scion-sdk` package, which the connector imports.

### Phase 2: Task approach

`tasks.md` holds one task per row, producer first. Rows that depend on none run in parallel. A task is checked when its `Spec:` trailer is on the default branch.

### Complexity Tracking

None. The constitution check passed.

### Build contract

- `pre-commit run --all-files` runs ruff check, ruff format, the shared `connector-standard`, `spec`, `secrets` and `dependency-readiness` gates at the pinned shared revision.
- `uv run pytest tests` runs the proving tests; the shared complexity, duplication and KISS gates apply their org thresholds and this repository sets no local override.
- A change adds no scanner suppression and no duplicate implementation of an SDK helper.

### Production caller chain

- `CONN-OPENBAO-MCP-R001`: an MCP tool of `openbao_mcp/mcp/mcp_secrets.py` calls `Client` in `openbao_mcp/api/api_client_full.py`, which calls `ApiClientBase.request` (`openbao_mcp/api/api_client_base.py:46`); the session was built by `create_http_client` (`openbao_mcp/api/api_client_base.py:25`).

### Cross-repo seams

None. The rows depend only on the published `scion-sdk` package, which the connector imports.

### Phase 2: Task approach

`tasks.md` holds one task per row, producer first. Rows that depend on none run in parallel. A task is checked when its `Spec:` trailer is on the default branch.

### Complexity Tracking

None. The constitution check passed.

### Build contract

- `pre-commit run --all-files` runs ruff check, ruff format, the shared `connector-standard`, `spec`, `secrets` and `dependency-readiness` gates at the pinned shared revision.
- `uv run pytest tests` runs the proving tests; the shared complexity, duplication and KISS gates apply their org thresholds and this repository sets no local override.
- A change adds no scanner suppression and no duplicate implementation of an SDK helper.

### Production caller chain

- `CONN-OPENBAO-MCP-R001`: an MCP tool of `openbao_mcp/mcp/mcp_secrets.py` calls `Client` in `openbao_mcp/api/api_client_full.py`, which calls `ApiClientBase.request` (`openbao_mcp/api/api_client_base.py:46`); the session was built by `create_http_client` (`openbao_mcp/api/api_client_base.py:25`).

### Cross-repo seams

None. The rows depend only on the published `scion-sdk` package, which the connector imports.

### Phase 2: Task approach

`tasks.md` holds one task per row, producer first. Rows that depend on none run in parallel. A task is checked when its `Spec:` trailer is on the default branch.

### Complexity Tracking

None. The constitution check passed.

### Build contract

- `pre-commit run --all-files` runs ruff check, ruff format, the shared `connector-standard`, `spec`, `secrets` and `dependency-readiness` gates at the pinned shared revision.
- `uv run pytest tests` runs the proving tests; the shared complexity, duplication and KISS gates apply their org thresholds and this repository sets no local override.
- A change adds no scanner suppression and no duplicate implementation of an SDK helper.

### Production caller chain

- `CONN-OPENBAO-MCP-R001`: an MCP tool of `openbao_mcp/mcp/mcp_secrets.py` calls `Client` in `openbao_mcp/api/api_client_full.py`, which calls `ApiClientBase.request` (`openbao_mcp/api/api_client_base.py:46`); the session was built by `create_http_client` (`openbao_mcp/api/api_client_base.py:25`).

### Cross-repo seams

None. The rows depend only on the published `scion-sdk` package, which the connector imports.

### Adoption of scion-sdk 0.10.0 (CONN-OPENBAO-MCP-R002)

- Owner. This repository, the import lines named in `CONN-OPENBAO-MCP-R002`. The paths belong to scion-sdk.
- Cohesion. The import edits, the pin and the lock change together and sit in one change.
- Dependency direction. The connector imports public modules of the SDK units; no import points to a private module.
- Interface depth. The connector uses the public surface only.
- Special cases. None. Every removed path takes the same replacement, with no alias.
- State. None.
- Environment. None. The pin is package metadata, not environment code.

### Bounded mint TTL and explicit address (CONN-OPENBAO-MCP-R001.1, CONN-OPENBAO-MCP-R001.2)

- Owner: This repository. The mint knobs and the mint helper live in `openbao_mcp/skills/secret-vault-manager/scripts/rotate_secret.py`; the address refusal lives in `get_client` in `openbao_mcp/auth.py`. The governed client stays an SDK capability.
- Cohesion: The TTL default, the override bound and the CLI flag change together in the skill script. The address refusal changes with `get_client` alone. The two rows share no code and stay separate.
- Dependency direction: The pod-side mint helper imports the connector's own `Client` (`openbao_mcp/api/api_client_full.py`), which imports the SDK client builder. No import points toward code that changes with these rows.
- Interface depth: None. No new abstraction: the mint helper reuses `ApiClientBase.request` (`openbao_mcp/api/api_client_base.py:46`) and `get_client` keeps its one public signature; its current call sites are `openbao_mcp/mcp/mcp_auth.py`, `openbao_mcp/mcp/mcp_secrets.py`, `openbao_mcp/mcp/mcp_ssh.py` and `openbao_mcp/mcp/mcp_sys.py`.
- Special cases: A blank or whitespace-only address takes the same refusal as an absent one. A malformed TTL and an override above the maximum take the same refusal. The pod-side helpers refuse a missing `OPENBAO_URL` instead of falling back.
- State: None. The minted-token TTL is one bounded request parameter, not a lifecycle.
- Environment: The operator override is the `--mint-ttl` flag of the `execute` subcommand, starting at `MINT_TTL_DEFAULT = "1h"` and bounded by `MINT_TTL_MAX = "24h"`. The server address is the `OPENBAO_URL` configuration of the connector.

### Namespace propagation (CONN-OPENBAO-MCP-R001.3)

- Owner: This repository. The default application lives in `get_client` (`openbao_mcp/auth.py`); the per-call override lives in `read_secret` and `list_secrets` (`openbao_mcp/api/api_client_secrets.py`) and in the typed secret tools (`openbao_mcp/mcp/mcp_secrets.py`). The namespace header methods stay the ported `Client` capability (`openbao_mcp/api/api_client_full.py`).
- Cohesion: The factory default, the per-call override and the bound test land in one change; the three code edits form one behaviour.
- Dependency direction: The edits reuse the connector's own `Client.SetNamespace` and `Client.WithNamespace` methods and the SDK `setting`; no import points toward code that changes with this row.
- Interface depth: None. No new abstraction: the typed tools apply the override with `Client.WithNamespace` (a clone, so nothing leaks to the next call), the secret operations apply it with the existing `ApiClientBase.request` headers argument, and `get_client` keeps its one public signature.
- Special cases: A blank configured namespace takes no effect and targets root. An empty per-call override targets root for that call only; a whitespace-only override behaves as empty. A server `403` stays a permission error.
- State: None. The namespace is one request parameter, never a cached client selection.
- Environment: The operator default is the `OPENBAO_NAMESPACE` configuration of the connector; the per-call override is the `namespace` argument of the secret read and list operations.

## Phase 2: Task approach

`tasks.md` holds one task per row, producer first. Rows that depend on none run in parallel. A task is checked when its `Spec:` trailer is on the default branch.

## Complexity Tracking

None. The constitution check passed.

## Build contract

- `pre-commit run --all-files` runs ruff check, ruff format, the shared `connector-standard`, `spec`, `secrets` and `dependency-readiness` gates at the pinned shared revision.
- `uv run pytest tests` runs the proving tests; the shared complexity, duplication and KISS gates apply their org thresholds and this repository sets no local override.
- A change adds no scanner suppression and no duplicate implementation of an SDK helper.

## Production caller chain

- `CONN-OPENBAO-MCP-R001`: an MCP tool of `openbao_mcp/mcp/mcp_secrets.py` calls `Client` in `openbao_mcp/api/api_client_full.py`, which calls `ApiClientBase.request` (`openbao_mcp/api/api_client_base.py:46`); the session was built by `create_http_client` (`openbao_mcp/api/api_client_base.py:25`).
- `CONN-OPENBAO-MCP-R001.1`: the `rotate_secret.py execute` CLI calls `mint_provider_value`, which calls `mint_openbao_token`, which execs the mint helper in the openbao-mcp pod; the helper builds `Client` from `OPENBAO_URL` and `OPENBAO_ADMIN_TOKEN` and POSTs `/v1/auth/token/create` through `ApiClientBase.request` (`openbao_mcp/api/api_client_base.py:46`).
- `CONN-OPENBAO-MCP-R001.2`: an MCP tool of `openbao_mcp/mcp/mcp_auth.py`, `openbao_mcp/mcp/mcp_secrets.py`, `openbao_mcp/mcp/mcp_ssh.py` and `openbao_mcp/mcp/mcp_sys.py` depends on `get_client` (`openbao_mcp/auth.py:12`); `get_client` reads `OPENBAO_URL` and `OPENBAO_MCP_BASE_URL` through `scion_sdk.config.setting` and raises before any client is built when no address is set.
- `CONN-OPENBAO-MCP-R001.3`: an MCP tool of `openbao_mcp/mcp/mcp_secrets.py` and the `openbao_read_secret` and `openbao_list_secrets` operation tools of `ToolSurfaceApi` depend on `get_client` (`openbao_mcp/auth.py:12`); `get_client` reads `OPENBAO_NAMESPACE` through `scion_sdk.config.setting` and applies a non-empty value with `Client.SetNamespace` before returning the client.

## Cross-repo seams

None. The rows depend only on the published `scion-sdk` package, which the connector imports.
