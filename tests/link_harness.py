"""Run one declared source through the SDK source runner against in-memory fakes.

The session serves fixed records, the ingest records every submitted change set,
and the checkpoints live in a dict, so a test sees the entities, the relationships
and the link-refusal report a real run would produce.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import anyio
from scion_sdk.ingest.model import ContractSource
from scion_sdk.ingest.source_sync import (
    SourceCheckpointState,
    SourceSyncReport,
    SourceSyncRunner,
)
from scion_sdk.manifest.sources import IngestSourceSpec


class _Session:
    def __init__(self, records: Any) -> None:
        self._records = records

    async def call_tool(self, name: str, arguments: Any) -> Any:
        return self._records

    async def tool_is_read_only(self, name: str) -> bool:
        return True


class _Ingest:
    def __init__(self) -> None:
        self.entities: list[Any] = []
        self.relationships: list[Any] = []

    async def submit(self, binding: Any, changes: Any) -> Any:
        self.entities.extend(changes.entities)
        self.relationships.extend(changes.relationships)
        return SimpleNamespace(
            affected_count=len(changes.entities),
            relationship_count=len(changes.relationships),
            batch_digest="test-batch",
        )


class _Checkpoints:
    def __init__(self) -> None:
        self._state: dict[str, tuple[SourceCheckpointState, int]] = {}

    async def load(self, connector: str, source_id: str) -> Any:
        return self._state.get(
            source_id,
            (SourceCheckpointState(connector=connector, source_id=source_id), 0),
        )

    async def store(self, state: SourceCheckpointState, version: int) -> int:
        self._state[state.source_id] = (state, version + 1)
        return version + 1


class Run:
    """The outcome of one source run."""

    def __init__(self, report: SourceSyncReport, ingest: _Ingest) -> None:
        self.report = report
        self.entities = ingest.entities
        self.relationships = ingest.relationships

    def edges(self, relationship: str) -> list[Any]:
        """The relationships of one type."""
        return [r for r in self.relationships if r.relationship == relationship]

    def text(self) -> str:
        """Everything the run emitted or reported, as one string."""
        return json.dumps(
            {
                "entities": [repr(e) for e in self.entities],
                "relationships": [repr(r) for r in self.relationships],
                "report": self.report.model_dump(mode="json"),
            },
            default=str,
        )


def _wrapped(spec: IngestSourceSpec, records: list[dict[str, Any]]) -> Any:
    """``records`` nested under the source's declared ``records_path``."""
    result: Any = records
    for part in reversed([p for p in spec.records_path.split(".") if p]):
        result = {part: result}
    return result


def run_source(spec: IngestSourceSpec, records: list[dict[str, Any]]) -> Run:
    """Sync ``spec`` once over ``records`` and return what it emitted."""
    ingest = _Ingest()
    runner = SourceSyncRunner(
        connector="test-connector",
        server="test-server",
        session=_Session(_wrapped(spec, records)),
        ingest=ingest,
        checkpoints=_Checkpoints(),
        contract=ContractSource(digest="test-digest"),
    )

    async def go() -> SourceSyncReport:
        return await runner.sync(spec, mode="full")

    return Run(anyio.run(go), ingest)


def served_sources(package: str) -> dict[str, IngestSourceSpec]:
    """The sources a client reads from the served ``connector://resources`` document."""
    from fastmcp import Client
    from scion_sdk.connector import build_server
    from scion_sdk.ingest.live_declaration import RESOURCES_URI
    from scion_sdk.manifest.sources import IngestSourceDeclaration

    mcp = build_server(package, command_args=[])[1]

    async def read() -> str:
        async with Client(mcp) as client:
            contents = await client.read_resource(RESOURCES_URI)
        return contents[0].text

    document = IngestSourceDeclaration.model_validate_json(anyio.run(read))
    return {s.source_id: s for s in document.sources}
