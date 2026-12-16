"""Project constitution checked by every spec and plan (DEV-213).

``docs/constitution.md`` lists numbered principles. A principle can carry one machine check, written on
its own line under it as ``check: <kind> <argument>``:

* ``require-section <heading>``   every spec must have a ``## <heading>`` section (matched by words)
* ``require <regex>``             every spec must match the regex
* ``forbid <regex>``              no spec or plan may match the regex
* ``max-tasks <n>``               a spec may not have more than n tasks

A principle without a check is advisory and listed as "not machine-checkable". Level is ``error`` (blocks
approval) or ``warn``. Changes go through ``constitution amend`` so the version and history stay honest.
"""

import datetime
import re
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.core.findings import Finding

PATH = Path("docs") / "constitution.md"
PRINCIPLE = re.compile(r"^- \*\*(P-\d+)\*\*\s*\[(error|warn)\]:\s*(.+)$")
CHECK = re.compile(r"^\s+check:\s*(require-section|require|forbid|max-tasks)\s+(.+?)\s*$")
VERSION = re.compile(r"^>\s*\*\*Version:\*\*\s*(\d+)", re.MULTILINE)
RULE_IDS = {"AGT-CONST": "A spec or plan violates a constitution principle"}

DEFAULT_TEXT = """# Project constitution

> **Version:** 1

Principles every spec and plan must satisfy. Machine checks are optional; a principle without one is advisory.

## Principles

- **P-1** [error]: Every spec states how success is proven.
  check: require-section Goal Contract
- **P-2** [error]: Every spec has testable acceptance criteria.
  check: require \\*\\*AC-\\d+\\*\\*
- **P-3** [warn]: Specs stay small enough to review.
  check: max-tasks 12
- **P-4** [error]: No secrets or credentials in specs.
  check: forbid (?i)(password|api[_-]?key|secret)\\s*[:=]\\s*\\S{8,}

## Amendments

"""


class ConstitutionError(ValueError):
    pass


def init(root: Path) -> Path:
    path = root / PATH
    if path.exists():
        raise ConstitutionError(f"{PATH} already exists; not overwriting")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(DEFAULT_TEXT, encoding="utf-8")
    return path


def load(root: Path) -> Dict[str, Any]:
    path = root / PATH
    if not path.is_file():
        return {"present": False, "version": None, "principles": []}
    lines = path.read_text(encoding="utf-8").split("\n")
    text = "\n".join(lines)
    version = VERSION.search(text)
    principles: List[Dict[str, Any]] = []
    for line in lines:
        m = PRINCIPLE.match(line)
        if m:
            principles.append({"id": m.group(1), "level": m.group(2), "text": m.group(3), "check": None})
            continue
        c = CHECK.match(line)
        if c and principles and principles[-1]["check"] is None:
            kind, arg = c.group(1), c.group(2)
            if kind in ("require", "forbid"):
                try:
                    re.compile(arg)
                except re.error as exc:
                    raise ConstitutionError(f"{principles[-1]['id']}: invalid regex ({exc})") from exc
            if kind == "max-tasks" and not arg.isdigit():
                raise ConstitutionError(f"{principles[-1]['id']}: max-tasks needs a number")
            principles[-1]["check"] = (kind, arg)
    return {"present": True, "version": int(version.group(1)) if version else 1, "principles": principles}


def _artifacts(root: Path, story: str = "") -> Dict[str, str]:
    out: Dict[str, str] = {}
    specs = sorted((root / "docs" / "specs").glob(f"spec-{story or 'DEV'}*.md")) if (root / "docs" / "specs").is_dir() else []
    for p in specs:
        out[p.relative_to(root).as_posix()] = p.read_text(encoding="utf-8")
    plan = root / "docs" / "Master-Plan.md"
    if plan.is_file() and not story:
        out["docs/Master-Plan.md"] = plan.read_text(encoding="utf-8")
    return out


def _words(s: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", s.lower()))


def check_text(principles: List[Dict[str, Any]], rel: str, text: str) -> List[Finding]:
    is_spec = "/specs/" in rel
    out: List[Finding] = []
    for p in principles:
        if not p["check"]:
            continue
        kind, arg = p["check"]
        level = "error" if p["level"] == "error" else "warning"
        bad = ""
        if kind == "forbid" and re.search(arg, text):
            bad = f"matches forbidden pattern {arg}"
        elif is_spec and kind == "require" and not re.search(arg, text):
            bad = f"does not match required pattern {arg}"
        elif is_spec and kind == "require-section":
            heads = [_words(h) for h in re.findall(r"^#{1,6}\s+(?:\d+\.\s*)?(.+)$", text, re.MULTILINE)]
            if _words(arg) not in heads:
                bad = f"has no '{arg}' section"
        elif is_spec and kind == "max-tasks":
            n = len(re.findall(r"^- \[[ xX]\] \*\*Task", text, re.MULTILINE))
            if n > int(arg):
                bad = f"has {n} tasks (limit {arg})"
        if bad:
            out.append(Finding("AGT-CONST", level, f"{p['id']} ({p['text']}): {rel} {bad}", rel, help=f"See {PATH}"))
    return out


def check(root: Path, story: str = "") -> Dict[str, Any]:
    c = load(root)
    findings: List[Finding] = []
    if c["present"]:
        for rel, text in _artifacts(root, story).items():
            findings += check_text(c["principles"], rel, text)
    return {"present": c["present"], "version": c["version"], "principles": c["principles"], "findings": findings,
            "advisory": [p["id"] for p in c["principles"] if not p["check"]]}


def blocking_for(root: Path, story_id: str) -> List[str]:
    """Error-level violations in one spec; used to refuse approval."""
    return [f.message for f in check(root, story_id)["findings"] if f.level == "error"]


def amend(root: Path, note: str) -> Dict[str, Any]:
    note = " ".join(note.split())
    if not note:
        raise ConstitutionError("an amendment note is required")
    path = root / PATH
    if not path.is_file():
        raise ConstitutionError(f"{PATH} does not exist; run 'agtoosa constitution init'")
    text = path.read_text(encoding="utf-8")
    version = (int(VERSION.search(text).group(1)) if VERSION.search(text) else 1) + 1
    text = VERSION.sub(f"> **Version:** {version}", text, count=1) if VERSION.search(text) else text
    text = text.rstrip("\n") + f"\n- {datetime.date.today().isoformat()} v{version}: {note}\n"
    path.write_text(text, encoding="utf-8")
    return {"version": version, "note": note}
