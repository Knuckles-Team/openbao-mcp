# CONN-OPENBAO-MCP — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

Each task line reads `- [ ] T001 [P] [US1] <ID>-R012.4 description`. Tasks run producer first; a checked task has landed.

- [x] T001 [US1] CONN-OPENBAO-MCP-R001 Governed transport.
- [ ] T002 [US1] CONN-OPENBAO-MCP-R002 Adopt scion-sdk 0.10.0 import paths. Size: S, 1 PR, 30 minutes.
- [ ] T003 [US2] CONN-OPENBAO-MCP-R001.1 Bounded mint TTL on the governed mint path.
- [ ] T004 [US2] CONN-OPENBAO-MCP-R001.2 Explicit server address or refusal.
- [ ] T005 [US3] CONN-OPENBAO-MCP-R001.3 Default namespace propagation and per-call override.
- [x] T006 [US1] CONN-OPENBAO-MCP-R003 Run on the scion-sdk the connector declares: bind the installed-version test.
