"""Release version numbers: read the forms people type, order them and work out the next one (DEV-343).

Versions are ``major.minor.patch`` with an optional ``alpha``, ``beta`` or ``rc`` stage. ``1.0.0a``, ``1.00alpha``
and ``v1.0.0-alpha`` all read as ``1.0.0-alpha``; ``prod`` or ``stable`` after a number means no stage.
"""

import re
from dataclasses import dataclass, replace
from typing import Optional, Tuple

STAGES = ("alpha", "beta", "rc")
CHANGES = ("fix", "feature", "breaking")
STEPS = ("patch", "minor", "major")
BEFORE_ONE = ("patch", "minor")

_STAGE_WORDS = {"a": "alpha", "alpha": "alpha", "b": "beta", "beta": "beta", "rc": "rc", "c": "rc"}
_FINAL_WORDS = ("prod", "production", "stable", "final", "release", "ga")
_FORM = re.compile(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:[\s._-]*([a-z]+)(?:[\s._-]*(\d+))?)?", re.IGNORECASE)


class VersionError(ValueError):
    pass


@dataclass(frozen=True)
class Version:
    major: int
    minor: int = 0
    patch: int = 0
    stage: str = ""  # empty for a final release
    number: Optional[int] = None

    def __str__(self) -> str:
        core = f"{self.major}.{self.minor}.{self.patch}"
        if not self.stage:
            return core
        return f"{core}-{self.stage}" + ("" if self.number is None else f".{self.number}")

    @property
    def order(self) -> Tuple[int, int, int, int, int]:
        rank = STAGES.index(self.stage) if self.stage else len(STAGES)
        return (self.major, self.minor, self.patch, rank, -1 if self.number is None else self.number)

    @property
    def final(self) -> "Version":
        return replace(self, stage="", number=None)


def read_version(text: str) -> Version:
    """The version a person typed, or VersionError with an example of a valid one."""
    match = _FORM.fullmatch(str(text or "").strip())
    word = (match.group(4) or "").lower() if match else ""
    if not match or (word and word not in _STAGE_WORDS and word not in _FINAL_WORDS) or (word in _FINAL_WORDS and match.group(5)):
        raise VersionError(f"'{text}' is not a version; use a form like 0.1.0, 1.0.0-alpha or 1.0.0-beta.2")
    major, minor, patch = (int(match.group(i) or 0) for i in (1, 2, 3))
    stage = _STAGE_WORDS.get(word, "")
    return Version(major, minor, patch, stage, int(match.group(5)) if stage and match.group(5) else None)


def looks_like_version(text: str) -> bool:
    try:
        read_version(text)
    except VersionError:
        return False
    return True


def step_for(current: Version, change: str, before_one: str) -> str:
    """Which part of the number a change raises. Before 1.0 a breaking change raises the middle number."""
    if change not in CHANGES:
        raise VersionError(f"a change is one of {', '.join(CHANGES)}")
    if change == "fix":
        return "patch"
    if current.major == 0:
        return "minor" if change == "breaking" else before_one
    return "major" if change == "breaking" else "minor"


def raise_step(current: Version, step: str) -> Version:
    """The next final version one step up. A test release (alpha, beta, rc) leads to its own final version or higher."""
    if step not in STEPS:
        raise VersionError(f"a step is one of {', '.join(STEPS)}")
    base = current.final
    if current.stage:  # 1.0.0-beta to a patch step is 1.0.0; the number was already raised for it
        already = "major" if not base.minor and not base.patch else "minor" if not base.patch else "patch"
        if STEPS.index(step) <= STEPS.index(already):
            return base
    if step == "major":
        return Version(base.major + 1)
    if step == "minor":
        return Version(base.major, base.minor + 1)
    return Version(base.major, base.minor, base.patch + 1)


def with_stage(current: Version, target: Version, stage: str) -> Version:
    """``target`` as a test release after ``current``: the next number in the same stage, or the first of a new one."""
    if stage not in STAGES:
        raise VersionError(f"a stage is one of {', '.join(STAGES)}")
    if current.stage and current.final == target.final:
        if STAGES.index(stage) < STAGES.index(current.stage):
            raise VersionError(f"{current} is already past {stage}")
        if stage == current.stage:
            return replace(current, number=(current.number or 0) + 1)
    return replace(target.final, stage=stage, number=1)


def smallest_for(current: Version, change: str, before_one: str) -> Version:
    """The lowest version that may carry this change after ``current``."""
    if current.stage:
        return replace(current, number=(current.number or 0) + 1)
    return raise_step(current, step_for(current, change, before_one))


def can_carry(target: Version, current: Version, change: str, before_one: str) -> bool:
    """True when the step from ``current`` to ``target`` is large enough for the change. A stage never makes it smaller."""
    if target.order <= current.order:
        return False
    if current.stage:
        return True
    return target.final.order >= smallest_for(current, change, before_one).order
