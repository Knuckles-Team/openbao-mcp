"""The refusal vocabulary is one enum whose wire values are the code names.

The served refusals carry their codes as plain wire strings; the
:class:`~openbao_mcp.mcp._guard.RefusalCode` members replace the string
constants without changing one byte of the wire, and this test is the
proof: every member's value is byte-identical to the code-name string it
replaces.
"""

from __future__ import annotations

from openbao_mcp.mcp._guard import RefusalCode

#: The wire strings the served refusals carried as plain constants.
WIRE_VALUES = (
    "MOUNT_NOT_ALLOWED",
    "INVALID_PATH",
    "PAGE_TOO_LARGE",
    "PATH_EXISTS",
    "GENERATOR_INVALID",
    "WRITE_NOT_APPROVED",
    "SECRET_READ_NOT_APPROVED",
    "SECRET_REVEAL_NOT_APPROVED",
)


def test_every_refusal_code_is_byte_identical_to_its_wire_value() -> None:
    assert sorted(member.value for member in RefusalCode) == sorted(WIRE_VALUES)
    for member in RefusalCode:
        assert member.value == member.name
        assert member.value.encode("utf-8") == member.name.encode("utf-8")
