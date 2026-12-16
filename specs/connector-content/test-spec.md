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
| T-006 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R009` | `tests/test_repo_video_source.py::test_the_video_source_shape_is_valid` |
| T-007 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R009` | `tests/test_repo_video_source.py::test_the_video_source_stays_inside_the_sentence_ceiling` |
| T-008 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R009` | `tests/test_repo_video_source.py::test_the_video_source_names_its_grounding` |
| T-009 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R009` | `tests/test_repo_video_source.py::test_the_video_source_holds_no_private_content` |
| T-010 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R010` | `tests/test_repo_video_source.py::test_the_scene_content_digest_matches_the_sources` |
| T-011 | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R010` | `tests/test_repo_video_source.py::test_the_readme_links_the_video_by_release_asset_url` |

## Row test entries

- `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R009`: `tests/test_repo_video_source.py::test_the_video_source_shape_is_valid` (with the ceiling, grounding and privacy tests beside it): the committed source validates against its shape, stays inside the sentence ceiling, names the document each sentence echoes, and holds no private content.
- `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R010`: `tests/test_repo_video_source.py::test_the_scene_content_digest_matches_the_sources` (with the release-asset embed test beside it): the recorded scene content digest matches the committed scene sources, and the README links the video by release asset URL.

- `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.1`: `tests/test_surface_contracts.py::test_every_unbound_operation_is_served` (planned; the regenerating change adds the test): every operation of the measured universe is served by exactly one typed tool with its contract, link and location, and a second generation pass is byte-identical to the committed surface.
- `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2`: `tests/test_surface_contracts.py::test_method_mismatches_are_reconciled` (planned; the regenerating change adds the test): every served binding's `(verb, path)` pair matches the pinned OpenBao documentation for its operation, and a second generation pass is byte-identical to the committed surface.
- `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R007`: `tests/test_secret_repo_link.py::test_mount_edge_mints_the_shared_key_through_the_contract` — a mount recording a mixed-case clone URL and one recording an ssh URL both link to the one key node `repository:github.com/acme/widgets`; `test_the_real_sys_mounts_response_feeds_the_source` runs a recorded `sys/mounts` response through the snapshot into the source, `test_the_served_resource_reads_the_snapshot_tool_and_carries_the_edge` reads the served declaration, `test_an_unusable_repository_is_refused_for_that_edge_only` shows the per-edge refusal and `test_no_secret_material_reaches_a_record_or_a_refusal_sample` shows that a credential in the URL and a secret value in another option reach no emitted record and no refusal sample.
- `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R008`: `tests/test_surface_aggregator.py::test_the_served_surface_is_byte_identical` (planned): the served surface reads byte-identical through the declaration module alone and through the aggregator's reachable modules.



## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.1` | n/a: the generation validates the pinned documentation before any surface change | n/a: the generation input is the pinned documentation; a missing or unparsable source refuses the generation before any surface changes | n/a: regeneration is a single build-time pass; no runtime state | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.1` (a partially regenerated surface is never committed; the pass is all-or-nothing and the suite must stay green) | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.1` (regeneration is deterministic: same input source, byte-identical output) | n/a: no runtime limit; the generation budget is set by the builder, not the served surface | n/a: the tool surface is the boundary; upstream auth stays with the existing token handling | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.1` (a regeneration against new documentation re-points the pinned source and re-proves the row) |
| `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2` | n/a: the generation validates the pinned documentation before any surface change | n/a: the generation input is the pinned documentation; a missing or unparsable source refuses the generation before any surface changes | n/a: regeneration is a single build-time pass; no runtime state | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2` (a partially regenerated surface is never committed; the pass is all-or-nothing and the suite must stay green) | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2` (regeneration is deterministic: same input source, byte-identical output) | n/a: no runtime limit; the generation budget is set by the builder, not the served surface | n/a: the tool surface is the boundary; upstream auth stays with the existing token handling | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2` (a regeneration against new documentation re-points the pinned source and re-proves the row) |
| `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R007` | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R007` (the key function refuses a value that is no repository URL with `LINK_KEY_INVALID`; only that edge is refused) | n/a: the row reads fields of records the source already returned | n/a: each record is mapped on its own; no shared state | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R007` (the other mounts of the batch keep their edges) | n/a: the key node id is a pure function of the key, so a replay mints the same node | n/a: the SDK source runner bounds pages and records | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R007` (the key holds the repository only, never a credential or a secret value) | n/a: the row adds an edge; removing it removes the edge on the next sync |
| `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R008` | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R008` (a malformed aggregator re-export refuses at the reader, naming the module and the line). | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R008` (the reader follows the aggregator's in-package imports; without the reachable modules it reads nothing rather than a partial surface). | n/a: the audit reads the package offline and holds no shared state. | n/a: the audit reads every reachable module in one run and reports all gaps at once. | n/a: the read is deterministic over the package content. | n/a: the read sets no limit and walks the package only. | n/a: the audit reads the package and holds no credentials. | n/a: the re-export is a module shape inside the package; a rollback restores the single-module declaration file. |
| `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R009` | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R009` (an empty sentence or a broken palette color refuses, named by the bound test) | n/a: the bound test reads no external service | n/a: one test process reads the files | n/a: validation refuses before any upload | n/a: the suite reruns identically | n/a: the suite bounds the run | n/a: the test reads the checkout only | n/a: no state persists between releases |
| `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R010` | `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R010` (a stale digest refuses before any upload) | n/a: the README holds a plain release URL | n/a: one release cuts per version | n/a: a missing asset fails the release procedure | n/a: cutting the release is idempotent | n/a: the release procedure bounds the run | n/a: only the owner cuts a release | n/a: a removed release fails the embed check |
