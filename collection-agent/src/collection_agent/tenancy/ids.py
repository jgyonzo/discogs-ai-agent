"""User ids and per-user directories (029, contracts/user-context.md §1).

An id is validated BEFORE any filesystem or network effect. The grammar is
lowercase-only so two ids can never collide on a case-insensitive
filesystem, and it accepts UUIDs. Path containment is checked again after
composition (defense in depth): no id may resolve outside the users root,
whatever the grammar allows in the future.

The grammar and the reserved id are domain constants, not runtime
configuration (025's barcode-length precedent).
"""

from __future__ import annotations

import re
from pathlib import Path

# the implicit local user: built from .env, data at the deployment paths;
# never accepted as an argument
LOCAL_USER_ID = "local"

USER_ID_MAX_LENGTH = 64
_USER_ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,%d}" % (USER_ID_MAX_LENGTH - 1))


class InvalidUserId(ValueError):
    """The id is malformed, reserved, or resolves outside the users root.
    The message never echoes the raw id (it may be hostile input)."""


def validate_user_id(user_id: object) -> str:
    """Return the id unchanged if it is a valid, non-reserved user id."""
    if not isinstance(user_id, str) or _USER_ID_RE.fullmatch(user_id) is None:
        raise InvalidUserId(
            "user id must be 1-64 characters of lowercase letters, digits "
            "and hyphens, starting with a letter or digit"
        )
    if user_id == LOCAL_USER_ID:
        raise InvalidUserId("that user id is reserved")
    return user_id


def user_dir(users_root: Path, user_id: object) -> Path:
    """`<users_root>/<user_id>`, guaranteed to be a direct child of the
    resolved users root. Creates nothing."""
    valid = validate_user_id(user_id)
    root = Path(users_root).resolve()
    candidate = (root / valid).resolve()
    if candidate.parent != root or candidate.name != valid:
        raise InvalidUserId("user id resolves outside the users directory")
    return candidate
