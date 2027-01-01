"""Progress display for long index runs (DEV-347).

The indexer reports facts (step, files done, share of the bytes done); this module decides what a
person sees. At a terminal one line is redrawn in place. Anywhere else (an agent, CI, a pipe) a plain
line is added every ``PLAIN_EVERY`` seconds, so a short run adds nothing to a log. All of it goes to
stderr: stdout keeps only the result.
"""

import os
import re
import shutil
import sys
import threading
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from agtoosa.core.security import redact_secrets

STEPS = (
    ("scan", "Finding files"),
    ("check", "Checking for changes"),
    ("parse", "Reading files"),
    ("save", "Saving"),
    ("link", "Linking calls"),
    ("records", "Finishing up"),
)
UNITS = {"scan": "files", "check": "files", "parse": "files", "link": "calls"}
DRAW_EVERY = 0.2
PLAIN_EVERY = 10.0
BAR_WIDTH = 10
# An estimate needs some measured pace behind it, or it jumps around.
ESTIMATE_AFTER_SECONDS = 3.0
ESTIMATE_AFTER_SHARE = 0.1


def spoken_time(seconds: float) -> str:
    whole = max(0, int(round(seconds)))
    if whole < 60:
        return f"{whole}s"
    minutes, rest = divmod(whole, 60)
    if minutes < 60:
        return f"{minutes}m {rest:02d}s"
    return f"{minutes // 60}h {minutes % 60:02d}m"


def seconds_left(share: Optional[float], step_seconds: float) -> Optional[float]:
    """Time left in the current step at the pace measured so far, or None while that is a guess."""
    if share is None or share >= 1 or share < ESTIMATE_AFTER_SHARE or step_seconds < ESTIMATE_AFTER_SECONDS:
        return None
    return step_seconds * (1 - share) / share


class IndexProgress:
    """Context manager whose ``report`` is passed to the indexer as ``progress``.

    Drawing happens on a timer thread, so the elapsed time keeps moving during a step that has nothing
    to count. A display problem never stops the indexing.
    """

    def __init__(self, stream: Any = None, clock: Callable[[], float] = time.monotonic, enabled: bool = True):
        self.stream = stream if stream is not None else sys.stderr
        self.clock = clock
        self.enabled = enabled
        self.live = self._is_terminal() and os.environ.get("TERM") != "dumb"
        self.started = clock()
        self._state: Optional[Tuple[str, int, int, Optional[float], float]] = None
        self._last_plain = self.started
        self._drawn = 0
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def _is_terminal(self) -> bool:
        try:
            return bool(self.stream.isatty())
        except (AttributeError, ValueError):
            return False

    def __enter__(self) -> "IndexProgress":
        return self

    def __exit__(self, *_exc: Any) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        if self._drawn:
            self._emit("\r" + " " * self._drawn + "\r")
            self._drawn = 0

    @property
    def elapsed(self) -> float:
        return self.clock() - self.started

    def report(self, step: str, done: int = 0, total: int = 0, share: Optional[float] = None) -> None:
        """Called by the indexer. ``share`` is the part of the work done, when it is known better than done/total."""
        if not self.enabled:
            return
        state = self._state
        since = state[4] if state and state[0] == step else self.clock()
        if share is None and total:
            share = done / total
        self._state = (step, done, total, share, since)
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="agtoosa-progress", daemon=True)
            self._thread.start()

    def _run(self) -> None:
        self.refresh()
        while not self._stop.wait(DRAW_EVERY):
            self.refresh()

    def refresh(self) -> None:
        """Show the current state if it is time to."""
        if self._state is None:
            return
        if self.live:
            width = shutil.get_terminal_size((80, 24)).columns - 1
            line = self.live_line()[:max(width, 1)]
            self._emit("\r" + line + " " * (self._drawn - len(line)))
            self._drawn = len(line)
        elif self.clock() - self._last_plain >= PLAIN_EVERY:
            self._last_plain = self.clock()
            self._emit(self.plain_line() + "\n")

    def _parts(self) -> Tuple[int, str, str, Optional[float], str]:
        step, done, total, share, since = self._state  # type: ignore[misc]
        number = [key for key, _label in STEPS].index(step) + 1
        unit = UNITS.get(step, "")
        count = f"{done:,} of {total:,} {unit}" if total else (f"{done:,} {unit}" if done else "")
        left = seconds_left(share, self.clock() - since)
        times = spoken_time(self.elapsed)
        if left is not None:
            times += f", about {spoken_time(left)} left in step"
        return number, STEPS[number - 1][1], count, share, times

    def live_line(self) -> str:
        number, label, count, share, times = self._parts()
        text = f"[{number}/{len(STEPS)}] {label}"
        if share is not None:
            filled = int(min(share, 1.0) * BAR_WIDTH)
            text += f" [{'#' * filled}{'-' * (BAR_WIDTH - filled)}] {int(min(share, 1.0) * 100)}%"
        # Time before the count: a narrow window cuts the end of the line.
        return text + f"  {times}" + (f"  ({count})" if count else "")

    def plain_line(self) -> str:
        number, label, count, _share, times = self._parts()
        return f"   step {number} of {len(STEPS)}: {label}" + (f", {count}" if count else "") + f", running for {times}"

    def _emit(self, text: str) -> None:
        try:
            self.stream.write(text)
            self.stream.flush()
        except (OSError, ValueError):
            self.enabled = False
            self._stop.set()


# A finished request, said in plain words (DEV-414). Every state stays distinct: only "passed" and "reused" are good news.
STATE_WORDS = {"passed": "passed", "reused": "already passed on the same code", "skipped": "skipped, not checked",
               "failed": "failed", "pending": "still pending", "stale": "out of date", "queued": "queued, not published yet"}
_CONTROL = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|[\x00-\x08\x0b-\x1f\x7f]")
_PRIVATE = ("prompt", "request", "input", "env")


def _say(value: Any) -> str:
    return redact_secrets(_CONTROL.sub("", " ".join(str(value or "").split())))


def outcome(events: Iterable[Dict[str, Any]], detail: bool = False) -> str:
    """Up to three short parts: what changed, what was checked, and what is still needed.

    ``events`` are ``{"kind": "changed"|"check"|"release"|"decision", "name", "state", "reason", "command"}``.
    A blocker is always shown; reasons and commands only with ``detail``. Private inputs are never shown."""
    changed: List[str] = []
    checks: List[str] = []
    needed: List[str] = []
    more: List[str] = []
    for event in events:
        kind, name, state = event.get("kind"), _say(event.get("name")), str(event.get("state") or "")
        if kind == "changed" and name and name not in changed:
            changed.append(name)
        elif kind == "check":
            word = STATE_WORDS.get(state, "unknown")
            line = f"{name} {word}"
            if line not in checks:
                checks.append(line)
            if state == "failed":
                needed.append(f"{name} failed: fix it or tell me to leave it")
        elif kind == "release":
            checks.append(f"{name} {STATE_WORDS.get(state, 'unknown')}")
        elif kind == "decision":
            needed.append(name)
        if detail:
            kept = {k: v for k, v in event.items() if k in ("reason", "command") and v and k not in _PRIVATE}
            more += [f"  {name}: {k} {_say(v)}" for k, v in kept.items()]
    lines = []
    if changed:
        lines.append("Changed: " + ", ".join(changed) + ".")
    if checks:
        lines.append("Checked: " + "; ".join(checks) + ".")
    if needed:
        lines.append("Needs you: " + "; ".join(dict.fromkeys(needed)) + ".")
    return "\n".join(lines + (["Details:"] + more if more else [])) or "Nothing changed."
