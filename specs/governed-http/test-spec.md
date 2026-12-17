# CONN-OPENBAO-MCP — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Proving test | Expected observation |
|---|---|---|---|
| T-001 | `CONN-OPENBAO-MCP-R001` | `tests/test_governed_http.py::test_requests_go_through_governed_client_with_token` | `tests/test_governed_http.py` must exercise token and basic auth, namespace headers, the `LIST` method, empty bodies, and error statuses through the real client with a mock transport. |
| T-002 | `CONN-OPENBAO-MCP-R001.1` | `tests/test_rotate_secret_mint.py::test_mint_ttl_default_is_short_lived_and_override_above_max_refuses` | The mint TTL defaults to 1h; an override above the 24h maximum refuses the mint; the mint request goes through the governed client and the minted token never appears in output or errors. |
| T-003 | `CONN-OPENBAO-MCP-R001.2` | `tests/test_auth_address_refusal.py::test_get_client_refuses_without_an_explicit_address` | `get_client` refuses a missing or blank server address and never falls back to a plaintext localhost address. |
| T-004 | `CONN-OPENBAO-MCP-R001.3` | `tests/test_namespace_propagation.py::test_configured_namespace_reaches_the_request_headers` | The configured namespace reaches the request headers of every new client; the per-call override wins for that call only; an empty override targets root without leaking; a `403` stays a permission error. |

## Negative and boundary cases

Each proving test above includes the refusal or error case that its row names. A vendor outage or an unauthorised call must return the SDK typed error.

## Quality and release proof

Run `uv run pytest tests` and `pre-commit run --all-files` from the repository root. A planned test is added by the code change that lands the row.

## Adoption of scion-sdk 0.10.0 (`CONN-OPENBAO-MCP-R002`)

| Requirement | Test | Observation |
|---|---|---|
| `CONN-OPENBAO-MCP-R002` | `tests/test_scion_sdk_0_10_imports.py::test_every_scion_sdk_import_resolves_on_the_pinned_release` | Every `scion_sdk` import resolves on the pinned release; a removed path fails the test. |

## Row test entries

- `CONN-OPENBAO-MCP-R003`: `tests/test_scion_sdk_served.py::test_the_installed_scion_sdk_satisfies_every_declared_requirement` — reads every scion-sdk requirement from pyproject.toml, asserts the installed scion-sdk satisfies each, and drives the SDK RefusalError the served refusals ride on.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-OPENBAO-MCP-R003` | n/a: the row reads a manifest and the installed distribution, it takes no input | n/a: the dependency set is fixed by pyproject.toml | n/a: resolution is single-threaded at build time | n/a: an unsatisfied requirement fails the bound test whole | n/a: reading them is a pure read | n/a: no I/O beyond the local files | n/a: the row holds no credential | `CONN-OPENBAO-MCP-R003` (the bound test fails when the installed scion-sdk leaves a declared range) |
