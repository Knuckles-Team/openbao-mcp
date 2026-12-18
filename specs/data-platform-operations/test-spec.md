# CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Proving test | Expected observation |
|---|---|---|---|
| T-001 | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001` | `tests/test_metadata_only_operation.py::test_metadata_response_has_no_value_data_or_token_key` (planned) | response schema test asserts no value, data or token key at any depth. |
| T-R001.1 | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1` | `tests/test_metadata_only_operation.py::test_list_metadata_returns_names_and_versions_and_no_value` (planned) | List secret names and versions without values. |
| T-R001.2 | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2` | `tests/test_put_generated.py::test_existing_path_is_refused_and_the_reply_and_logs_hold_no_value` (planned) | Write a generated secret to a new path only. |

## Negative and boundary cases

Each proving test above includes the refusal or error case that its row names. A vendor outage or an unauthorised call must return the SDK typed error.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1` | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1` (a typed refusal names the field) | n/a: an unreachable vault returns the SDK typed upstream error and nothing is written | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1` | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1` | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1` | n/a: the SDK request timeout bounds the call | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.1` | n/a: additive action; a rollback removes it and leaves every secret untouched |
| `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2` | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2` (a typed refusal names the field) | n/a: an unreachable vault returns the SDK typed upstream error and nothing is written | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2` | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2` | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2` | n/a: the SDK request timeout bounds the call | `CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2` | n/a: additive action; a rollback removes it and leaves every secret untouched |

## Quality and release proof

Run `uv run pytest tests` and `pre-commit run --all-files` from the repository root. A planned test is added by the code change that lands the row.
