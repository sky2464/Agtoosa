"""Story ids: ``DEV-12``, or ``DEV-005a`` when a story was split into lettered parts (DEV-379)."""

import re
from typing import Tuple

_PARTS = re.compile(r"^DEV-(\d+)([a-z]?)$", re.IGNORECASE)


def story_order(story_id: str) -> Tuple[int, str]:
    """Sort key: DEV-005, DEV-005a, DEV-005b, DEV-006. Anything else sorts last."""
    if story_id.startswith("DEV-") and story_id[4:].isdecimal():  # the usual form, without the regex cost
        return int(story_id[4:]), ""
    match = _PARTS.match(story_id)
    return (int(match.group(1)), match.group(2).lower()) if match else (10 ** 9, story_id)


def story_number(story_id: str) -> int:
    """The number without its letter, for choosing the next free one; 0 when it is not a story id."""
    match = _PARTS.match(story_id)
    return int(match.group(1)) if match else 0


def canonical(story_id: str) -> str:
    """``dev-005A`` as ``DEV-005a``."""
    return "DEV-" + story_id[4:].lower()
