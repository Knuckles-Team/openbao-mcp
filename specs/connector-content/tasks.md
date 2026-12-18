# CONN-OPENBAO-MCP-CONNECTOR-CONTENT — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

Each task line reads `- [ ] T001 [P] [US1] <ID>-R012.4 description`. Tasks run producer first; a checked task has landed.

- [x] T001 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R001 Default content.
- [x] T002 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R002 A failure is never a success.
- [x] T003 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R003 Client plumbing is not a tool.
- [x] T004 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R004 The pack extends only the core ontology.
- [x] T005 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005 Destructive tools are declared destructive.
- [ ] T006 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.1 Regenerate the client and the served surface from the pinned OpenBao API documentation so the 485 unbound operations are served; bound test `tests/test_surface_contracts.py::test_every_unbound_operation_is_served` (planned).
- [ ] T007 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2 Regenerate the client and the served surface from the pinned OpenBao API documentation so the 36 method-mismatched bindings match the documentation's methods; bound test `tests/test_surface_contracts.py::test_method_mismatches_are_reconciled` (planned).
- [ ] T008 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R007 Name the mount source edge to the repository key node, the ontology property, and bind the tests.
- [ ] T009 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R008 Serve the surface through the package aggregator: keep the declaration module as the re-export, keep the served surface byte-identical and bind the differential test.
- [ ] T010 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R009 OpenBao access administrator agent.
- [ ] T011 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R010 OpenBao operator agent.
- [ ] T012 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R011 OpenBao platform operator agent: the vault is initialized, unsealed, highly available and healthy.
- [ ] T013 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R012 OpenBao secrets steward agent.
- [ ] T014 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R013 The connector declares what it provides to the core.
- [ ] T015 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R014 Every hand-written tool states its effect: read, write or destructive.
- [x] T016 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R015 Vault and secret-version state are typed states with typed refusals.
- [ ] T017 [US1] CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R015.1 A secret version is destroyed only with a bound approval (formal).
