"""Confirmation guard shared by the destructive typed tools.

The typed refusal codes of the secrets surface live here too: one module
names every refusal the served tools can raise, so the tool-use contract
and the proving tests read the same vocabulary.
"""

from typing import Any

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
