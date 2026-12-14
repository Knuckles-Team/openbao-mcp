"""CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R007: a secret mount names the repository it serves through the shared key node."""

from __future__ import annotations

import secrets

import pytest
from link_harness import run_source
from scion_sdk.ingest.live_declaration import load_declaration
from scion_sdk.links import get_contract, key_node_id, normalize_key

pytestmark = pytest.mark.spec("CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R007")

CONTRACT = "secret-repo-reference"
SECRET = secrets.token_hex(16)


def _mount_source():
    declaration = load_declaration("openbao_mcp")
    return next(s for s in declaration.sources if s.source_id == "openbao-mounts")


def _mount(accessor: str, repository_url: object, **options: str) -> dict:
    return {
        "accessor": accessor,
        "type": "kv",
        "description": "application secrets",
        "options": {"version": "2", "repository_url": repository_url, **options},
    }


def test_the_mount_source_declares_a_reference_edge() -> None:
    edges = _mount_source().edges
    assert len(edges) == 1
    assert (edges[0].contract, edges[0].role) == (CONTRACT, "reference")
    assert edges[0].relationship == get_contract(CONTRACT).reference_relationship


def test_mount_edge_mints_the_shared_key_through_the_contract() -> None:
    run = run_source(
        _mount_source(),
        [
            _mount("m1", "https://GitHub.com/Acme/Widgets.git"),
            _mount("m2", "ssh://git@github.com/acme/widgets/"),
        ],
    )
    key = normalize_key(get_contract(CONTRACT), "https://github.com/acme/widgets")
    assert key == "repository:github.com/acme/widgets"
    edges = run.edges("securesRepository")
    assert len(edges) == 2
    assert {str(e.target) for e in edges} == {key_node_id(get_contract(CONTRACT), key)}
    assert run.report.link_refusals == 0


def test_an_unusable_repository_is_refused_for_that_edge_only() -> None:
    run = run_source(
        _mount_source(),
        [
            _mount("good", "https://github.com/acme/widgets"),
            _mount("bad", "not a repository url"),
        ],
    )
    assert run.report.state == "completed"
    assert len(run.edges("securesRepository")) == 1
    assert run.report.link_refusals == 1
    sample = run.report.link_refusal_samples[0]
    assert (sample.record_id, sample.code, sample.contract) == (
        "bad",
        "LINK_KEY_INVALID",
        CONTRACT,
    )


def test_a_missing_repository_emits_no_edge_and_no_refusal() -> None:
    run = run_source(_mount_source(), [_mount("none", ""), _mount("gone", None)])
    assert run.edges("securesRepository") == []
    assert run.report.link_refusals == 0


def test_no_secret_material_reaches_a_record_or_a_refusal_sample() -> None:
    run = run_source(
        _mount_source(),
        [
            _mount(
                "with-credentials",
                f"https://ci-bot:{SECRET}@github.com/acme/widgets.git",
                note=f"token {SECRET}",
            ),
            _mount("refused", f"{SECRET} is not a repository"),
        ],
    )
    assert run.report.link_refusals == 1
    assert [str(e.target) for e in run.edges("securesRepository")] == [
        "linkkey:secret-repo-reference:repository:github.com/acme/widgets"
    ]
    assert SECRET not in run.text()
