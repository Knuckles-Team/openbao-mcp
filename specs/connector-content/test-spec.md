# CONN-OPENBAO-MCP-CONNECTOR-CONTENT — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Proving test | Expected observation |
|---|---|---|---|
| T-001 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R001` | `tests/test_default_content_surfaces.py::test_default_content_surfaces` (planned) | `resources/list` includes `skill://` and `ontology://`; `prompts/list` includes each packaged prompt. |

## Negative and boundary cases

Each proving test above includes the refusal or error case that its row names. A vendor outage or an unauthorised call must return the SDK typed error.

## Quality and release proof

Run `uv run pytest tests` and `pre-commit run --all-files` from the repository root. A planned test is added by the code change that lands the row.
| T-002 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R002` | `tests/test_api_client.py` | Redirect, HTML and 4xx responses raise. |
| T-003 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R003` | `tests/test_api_client.py` | The tool surface has no client plumbing. |
| T-004 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R004` | `tests/test_ontology_extends_core.py::test_pack_declares_no_core_term` | The packaged Turtle redeclares no core class or property. |
| T-005 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005` | `tests/test_destructive_declaration.py::test_destructive_tools_declare_the_destructive_hint` | The four revoke and delete tools carry the destructive hint. |

## Row test entries

- `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.1`: `tests/test_surface_contracts.py::test_every_unbound_operation_is_served` (planned; the regenerating change adds the test): every operation of the measured universe is served by exactly one typed tool with its contract, link and location, and a second generation pass is byte-identical to the committed surface.
- `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2`: `tests/test_surface_contracts.py::test_method_mismatches_are_reconciled` (planned; the regenerating change adds the test): every served binding's `(verb, path)` pair matches the pinned OpenBao documentation for its operation, and a second generation pass is byte-identical to the committed surface.


## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.1` | n/a: the generation validates the pinned documentation before any surface change | n/a: the generation input is the pinned documentation; a missing or unparsable source refuses the generation before any surface changes | n/a: regeneration is a single build-time pass; no runtime state | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.1` (a partially regenerated surface is never committed; the pass is all-or-nothing and the suite must stay green) | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.1` (regeneration is deterministic: same input source, byte-identical output) | n/a: no runtime limit; the generation budget is set by the builder, not the served surface | n/a: the tool surface is the boundary; upstream auth stays with the existing token handling | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.1` (a regeneration against new documentation re-points the pinned source and re-proves the row) |
| `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2` | n/a: the generation validates the pinned documentation before any surface change | n/a: the generation input is the pinned documentation; a missing or unparsable source refuses the generation before any surface changes | n/a: regeneration is a single build-time pass; no runtime state | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2` (a partially regenerated surface is never committed; the pass is all-or-nothing and the suite must stay green) | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2` (regeneration is deterministic: same input source, byte-identical output) | n/a: no runtime limit; the generation budget is set by the builder, not the served surface | n/a: the tool surface is the boundary; upstream auth stays with the existing token handling | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2` (a regeneration against new documentation re-points the pinned source and re-proves the row) |
