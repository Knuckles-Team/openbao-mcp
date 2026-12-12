# CONN-OPENBAO-MCP-CONNECTOR-CONTENT — Quickstart

Governing spec: [spec.md](spec.md).

## Scenario: the served surface accounts for the whole OpenBao universe

Rows: `CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006` to
`CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R006.2`.

```bash
pytest -v tests/test_surface_contracts.py
```

Expected: every test passes (planned: the regenerating change adds
`tests/test_surface_contracts.py`; the scenario is red until then). The
client's `(verb, path)` set covers the measured OpenBao universe,
every operation is served by exactly one typed tool with its contract,
link and location, and a second generation pass is byte-identical to
the committed surface.
