"""Confirmation guard shared by the destructive typed tools.

The typed refusal codes of the secrets surface live here too: one module
names every refusal the served tools can raise, so the tool-use contract
and the proving tests read the same vocabulary. The generated-secret
generator and the audit record of a secret access live here as well —
one function generates, one record audits, and neither ever holds a
value beyond the write that stores it.
"""

import logging
import secrets
import string
from collections.abc import Iterable, Mapping
from typing import Any

from scion_sdk.exceptions import RefusalError
from scion_sdk.mcp.confirmation import ctx_confirm_destructive

CONFIRMATION_REQUIRED: dict[str, Any] = {
    "error": "confirmation_required",
    "message": "This call is destructive. Pass confirm=true after the person agrees.",
}

#: The mount named by a call is not a mounted KV v2 mount (R001.1, R001.2).
MOUNT_NOT_ALLOWED = "MOUNT_NOT_ALLOWED"
#: A path input (prefix, secret path or cursor) is malformed (R001.1, R001.2).
INVALID_PATH = "INVALID_PATH"
#: The page size of a bounded list is outside the allowed bound (R001.1).
PAGE_TOO_LARGE = "PAGE_TOO_LARGE"
#: The generated secret's path already exists; nothing is overwritten (R001.2).
PATH_EXISTS = "PATH_EXISTS"
#: A generator spec is outside the closed set (R001.2).
GENERATOR_INVALID = "GENERATOR_INVALID"
#: The generated write is not approved (R001.2).
WRITE_NOT_APPROVED = "WRITE_NOT_APPROVED"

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
            GENERATOR_INVALID, "name at least one key with its generator spec"
        )
    specs: list[tuple[str, str, int]] = []
    for key, spec in generators.items():
        if not isinstance(key, str) or not key.strip():
            raise RefusalError(GENERATOR_INVALID, "every key must be a non-empty name")
        if not isinstance(spec, Mapping):
            raise RefusalError(
                GENERATOR_INVALID, f"the spec of {key!r} must be an object"
            )
        length = spec.get("length")
        if (
            not isinstance(length, int)
            or isinstance(length, bool)
            or not _GENERATOR_MIN_LENGTH <= length <= _GENERATOR_MAX_LENGTH
        ):
            raise RefusalError(
                GENERATOR_INVALID,
                f"the length of {key!r} must be an integer from "
                f"{_GENERATOR_MIN_LENGTH} to {_GENERATOR_MAX_LENGTH}",
            )
        charset = spec.get("charset")
        if charset not in GENERATOR_CHARSETS:
            raise RefusalError(
                GENERATOR_INVALID,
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
            WRITE_NOT_APPROVED,
            f"writing a generated secret at {path!r} is not approved: pass "
            "confirm=true after the person agrees",
        )
    return "explicit-confirm" if confirm is True else "mcp-confirmation"
