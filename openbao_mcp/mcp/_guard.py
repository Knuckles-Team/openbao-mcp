"""Confirmation guard shared by the destructive typed tools.

The typed refusal codes of the secrets surface live here too: one class
(:class:`RefusalCode`) names every refusal the served tools can raise, so
the tool-use contract and the proving tests read the same vocabulary. The
generated-secret generator and the audit record of a secret access live
here as well — one function generates, one record audits, and neither ever
holds a value beyond the write that stores it.
"""

import logging
import secrets
import string
from collections.abc import Iterable, Mapping
from enum import StrEnum, auto
from typing import Any

from scion_sdk.exceptions import RefusalError
from scion_sdk.mcp.confirmation import ctx_confirm_destructive
from scion_sdk.mcp.secret_redaction import REDACTED
from scion_sdk.privacy import sanitize_tool_response

CONFIRMATION_REQUIRED: dict[str, Any] = {
    "error": "confirmation_required",
    "message": "This call is destructive. Pass confirm=true after the person agrees.",
}


class RefusalCode(StrEnum):
    """Every refusal code the served tools raise — one vocabulary.

    The wire value of a code is its member name: ``auto()`` would yield the
    lower-case name, so :func:`_generate_next_value_` returns the name
    unchanged and the served wire stays byte-identical to the string codes
    these members replace.
    """

    def _generate_next_value_(name, start, count, last_values):
        return name

    #: The mount named by a call is not a mounted KV v2 mount (R001.1, R001.2).
    MOUNT_NOT_ALLOWED = auto()
    #: A path input (prefix, secret path or cursor) is malformed (R001.1, R001.2).
    INVALID_PATH = auto()
    #: The page size of a bounded list is outside the allowed bound (R001.1).
    PAGE_TOO_LARGE = auto()
    #: The generated secret's path already exists; nothing is overwritten (R001.2).
    PATH_EXISTS = auto()
    #: A generator spec is outside the closed set (R001.2).
    GENERATOR_INVALID = auto()
    #: The generated write is not approved (R001.2).
    WRITE_NOT_APPROVED = auto()
    #: A value-bearing read was called without the approval (R005.1).
    SECRET_READ_NOT_APPROVED = auto()
    #: A reveal was asked without the approval of the call (R005.1).
    SECRET_REVEAL_NOT_APPROVED = auto()


#: The closed character set names a generator spec may name (R001.2).
GENERATOR_CHARSETS: dict[str, str] = {
    "alnum": string.ascii_letters + string.digits,
    "hex": "0123456789abcdef",
    "base64url": string.ascii_letters + string.digits + "-_",
}
_GENERATOR_MIN_LENGTH = 24
_GENERATOR_MAX_LENGTH = 128

_audit = logging.getLogger("openbao_mcp.secret_audit")


def audit_secret_access(
    *,
    event: str,
    path: str,
    key_names: Iterable[str] = (),
    approver: str | None = None,
) -> None:
    """One audit record of a secret access: path, key names, approver.

    The record never carries a secret value (R001.2, R005.1).
    """
    _audit.info(
        "secret_access",
        extra={
            "event": event,
            "secret_path": path,
            "key_names": sorted(str(name) for name in key_names),
            "approver": approver,
        },
    )


def generate_secret_values(
    generators: Mapping[str, Mapping[str, Any]] | None,
) -> dict[str, str]:
    """One generated value per named key, from the operating-system random source.

    CONN-OPENBAO-MCP-DATA-PLATFORM-OPERATIONS-R001.2: the generator lives in
    this one function. Every spec is validated first — ``GENERATOR_INVALID``
    refuses a missing spec, a length outside 24 to 128 or a character set
    outside the closed set — and each value comes from :mod:`secrets`, the
    operating-system random source. The values leave this function only
    through the write that stores them: never returned to a caller, never
    logged, never audited.
    """
    if not generators:
        raise RefusalError(
            RefusalCode.GENERATOR_INVALID,
            "name at least one key with its generator spec",
        )
    specs: list[tuple[str, str, int]] = []
    for key, spec in generators.items():
        if not isinstance(key, str) or not key.strip():
            raise RefusalError(
                RefusalCode.GENERATOR_INVALID, "every key must be a non-empty name"
            )
        if not isinstance(spec, Mapping):
            raise RefusalError(
                RefusalCode.GENERATOR_INVALID, f"the spec of {key!r} must be an object"
            )
        length = spec.get("length")
        if (
            not isinstance(length, int)
            or isinstance(length, bool)
            or not _GENERATOR_MIN_LENGTH <= length <= _GENERATOR_MAX_LENGTH
        ):
            raise RefusalError(
                RefusalCode.GENERATOR_INVALID,
                f"the length of {key!r} must be an integer from "
                f"{_GENERATOR_MIN_LENGTH} to {_GENERATOR_MAX_LENGTH}",
            )
        charset = spec.get("charset")
        if charset not in GENERATOR_CHARSETS:
            raise RefusalError(
                RefusalCode.GENERATOR_INVALID,
                "the charset of "
                f"{key!r} must be one of {', '.join(sorted(GENERATOR_CHARSETS))}",
            )
        specs.append((key, str(charset), length))
    values: dict[str, str] = {}
    for key, charset_name, length in specs:
        alphabet = GENERATOR_CHARSETS[charset_name]
        values[key] = "".join(secrets.choice(alphabet) for _ in range(length))
    return values


async def confirm_generated_write(ctx: Any, *, path: str, confirm: bool) -> str:
    """The approval of one generated write; refuses ``WRITE_NOT_APPROVED``.

    The approval is the SDK confirmation: an explicit ``confirm=true`` on
    this call, or the live MCP confirmation the caller answers. A call
    without it sends nothing upstream. Returns the approver channel for the
    audit record.
    """
    approved = await ctx_confirm_destructive(
        ctx, f"write a generated secret at {path}", explicit_confirm=confirm
    )
    if approved is not True:
        raise RefusalError(
            RefusalCode.WRITE_NOT_APPROVED,
            f"writing a generated secret at {path!r} is not approved: pass "
            "confirm=true after the person agrees",
        )
    return "explicit-confirm" if confirm is True else "mcp-confirmation"


def is_kv_data_path(path: str) -> bool:
    """True when the path is a KV data path — a path that returns secret values.

    CONN-OPENBAO-MCP-CONNECTOR-CONTENT-R005.1: one function serves the
    registration gate and the generated read tools. A ``/v1/`` prefix is
    stripped; the ``sys`` and ``auth`` trees never hold KV values; a
    ``data`` segment marks a KV data path.
    """
    cleaned = str(path).strip()
    if cleaned.startswith("/v1/"):
        cleaned = cleaned[len("/v1/") :]
    cleaned = cleaned.strip("/")
    if not cleaned:
        return False
    segments = cleaned.split("/")
    if segments[0] in ("sys", "auth"):
        return False
    return "data" in segments


def _read_facts(response: Any) -> tuple[Any, dict[str, Any]]:
    """The (version, values) of one KV read response, KV v1 or v2 shape.

    KV v2 answers ``{"data": {"data": values, "metadata": {...}}}``; KV v1
    answers ``{"data": values}``. A response without a data body holds no
    values.
    """
    body = response.get("data") if isinstance(response, dict) else None
    if not isinstance(body, dict):
        return None, {}
    inner = body.get("data")
    if isinstance(inner, dict):
        metadata = body.get("metadata") or {}
        return metadata.get("current_version"), inner
    return None, body


def masked_secret_view(
    path: str, version: Any, values: dict[str, Any]
) -> dict[str, Any]:
    """The approved-read view: key names and version, every value masked.

    Every value is replaced by the SDK shared-redaction marker, and the
    view passes through the fleet sanitizer so no other shape survives.
    """
    keys = {str(name): REDACTED for name in values}
    return sanitize_tool_response({"path": path, "version": version, "keys": keys})


def revealed_secret_view(
    path: str, version: Any, values: dict[str, Any]
) -> dict[str, Any]:
    """The clear view, served only when the call named ``reveal`` and carried
    the approval of this call."""
    return {"path": path, "version": version, "values": dict(values)}


async def confirm_secret_read(
    ctx: Any, *, path: str, confirm: bool, reveal: bool
) -> str:
    """The approval of one value-bearing read; refuses the two ``SECRET_*`` codes.

    The approval is the SDK confirmation: an explicit ``confirm=true`` on
    this call, or the live MCP confirmation the caller answers. A call
    without it sends nothing upstream and refuses. A reveal needs the
    approval as well; a reveal asked without it refuses before anything is
    sent. Returns the approver channel for the audit record.
    """
    if reveal is True and confirm is not True:
        raise RefusalError(
            RefusalCode.SECRET_REVEAL_NOT_APPROVED,
            f"reading {path!r} in clear needs reveal and the approval of this "
            "call: pass confirm=true after the person agrees",
        )
    approved = await ctx_confirm_destructive(
        ctx, f"read the secret values at {path}", explicit_confirm=confirm
    )
    if approved is not True:
        raise RefusalError(
            RefusalCode.SECRET_READ_NOT_APPROVED,
            f"reading the secret values at {path!r} is not approved: pass "
            "confirm=true after the person agrees",
        )
    return "explicit-confirm" if confirm is True else "mcp-confirmation"


def require_secret_read_approval(*, path: str, confirm: bool, reveal: bool) -> str:
    """The same gate for the generated read method, which carries no MCP context.

    Only the explicit ``confirm=true`` of this very call approves it; the
    call without it sends nothing upstream and refuses. A reveal asked
    without the approval refuses. Returns the approver channel.
    """
    if reveal is True and confirm is not True:
        raise RefusalError(
            RefusalCode.SECRET_REVEAL_NOT_APPROVED,
            f"reading {path!r} in clear needs reveal and the approval of this "
            "call: pass confirm=true after the person agrees",
        )
    if confirm is not True:
        raise RefusalError(
            RefusalCode.SECRET_READ_NOT_APPROVED,
            f"reading the secret values at {path!r} is not approved: pass "
            "confirm=true after the person agrees",
        )
    return "explicit-confirm"


def serve_secret_read(
    response: Any, *, path: str, reveal: bool, approver: str
) -> dict[str, Any]:
    """Audit one approved read and return its served view.

    The audit record holds the path, the key names and the approver,
    never a value; the view masks every value unless ``reveal`` is true.
    """
    version, values = _read_facts(response)
    audit_secret_access(
        event="secret_read", path=path, key_names=values, approver=approver
    )
    if reveal is True:
        return revealed_secret_view(path, version, values)
    return masked_secret_view(path, version, values)
