"""CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R015: the state sets are in the pack's ontology."""

from __future__ import annotations

from pathlib import Path

import pyoxigraph as ox
import pytest

from openbao_mcp.connector_contracts import SecretVersionState, VaultState

pytestmark = pytest.mark.spec("CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R015")

PACK = Path(__file__).resolve().parents[1] / "openbao_mcp/ontology/openbao.ttl"
BASE = "https://knuckles-team.github.io/ontology/connector/openbao#"
CORE = "https://knuckles-team.github.io/ontology/core#"


def _forms(parent: str) -> set[str]:
    store = ox.Store()
    store.load(path=str(PACK), format=ox.RdfFormat.TURTLE)
    rows = store.query(
        f"SELECT ?f WHERE {{ ?c <http://www.w3.org/2000/01/rdf-schema#subClassOf> <{BASE}{parent}> ;"
        f" <{CORE}storedForm> ?f }}"
    )
    return {str(row["f"].value) for row in rows}


def test_each_state_set_is_a_class_with_one_subclass_per_member() -> None:
    assert _forms("VaultState") == {state.value for state in VaultState}
    assert _forms("SecretVersionState") == {s.value for s in SecretVersionState}
