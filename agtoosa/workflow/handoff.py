"""Handoff capsules and the result import gate (DEV-235), and handoff notes for stopped agent runs (DEV-296).

A note is built only from what the dispatcher recorded about a run. It is redacted, bounded, and always handed to
the next agent fenced as untrusted data, because it quotes check output and file names that a run controlled.
"""

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import safe_write, schema_check
from agtoosa.core.security import redact_secrets
from agtoosa.core.untrusted import sanitize
from agtoosa.security import policy as pol
from agtoosa.workflow import spec_model as sm
from agtoosa.workflow import work_packages as wp

DIR = Path(".agtoosa") / "handoffs"
PROTECTED = (".agtoosa/", ".git/")

RUNS = Path(".agtoosa") / "runs"
JOURNAL = Path(".agtoosa") / "runs.jsonl"
NOTE_LIMIT = 8000
MAX_NOTE_FILES = 50
_RUN_ID = re.compile(r"DEV-\d+[a-z]?-[A-Za-z0-9._-]+")


class HandoffError(ValueError):
    pass


def _id(capsule: Dict[str, Any]) -> str:
    body = {k: v for k, v in capsule.items() if k != "capsule_id"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]


def _refuse_unsafe(root: Path, owned: List[str]) -> None:
    """Owned paths must be inside the repository and allowed by the policy."""
    for pat in owned:
        if pat.startswith(PROTECTED) or pat.startswith("/") or ".." in Path(pat).parts:
            raise HandoffError(f"'{pat}' cannot be handed off (protected or outside the repository)")
    policy = pol.load(root)
    if policy is not None:
        for pat in owned:
            if "*" not in pat and not pol.check(policy, "path", pat, root).allow:
                raise HandoffError(f"policy does not allow work on {pat}")


def _execution_sha(spec: Dict[str, Any]) -> str:
    """Bind the execution contract, not administrative status or markdown formatting."""
    return _digest({key: spec[key] for key in ("acs", "tasks", "packages", "verify")})[:16]


def build(root: Path, story: str, files: Optional[List[str]] = None, max_files: int = 50, max_minutes: int = 60) -> Dict[str, Any]:
    spec = sm.read(root, story)
    owned = list(files or [])
    if not owned:
        owned = sorted({f for p in spec["packages"] for f in p["files"]})
    if not owned:
        raise HandoffError("no owned files: pass --files or add work packages to the spec")
    _refuse_unsafe(root, owned)
    capsule: Dict[str, Any] = {
        "version": 1, "story": story, "title": spec["title"], "spec_sha": _execution_sha(spec),
        "acceptance": spec["acs"], "tasks": [t for t in spec["tasks"] if not t["done"]], "owned_files": owned,
        "budget": {"max_files": max_files, "max_minutes": max_minutes}, "verify": spec["verify"] or ["agtoosa verify"]}
    capsule["capsule_id"] = _id(capsule)
    if safe_write.has_secret(json.dumps(capsule)):
        raise HandoffError("the capsule would contain something that looks like a credential; remove it from the spec first")
    schema_check.require_contract("capsule", capsule)
    return capsule


def lane_pack(root: Path, spec: Dict[str, Any], package: Dict[str, Any], left_out: List[str]) -> str:
    """What the agent of one lane needs to know (DEV-340). Only text from the spec, with secrets redacted."""
    _refuse_unsafe(root, package["files"])
    wanted = package.get("tasks") or []
    tasks = [f"- Task {t['id']}: {t['text']}" for t in spec["tasks"] if t["id"] in wanted]
    lines = [f"# {spec['story']} {package['id']}: {package['title']}", "",
             f"- Role: {package.get('role') or 'builder'}", f"- Tier: {package.get('tier') or 'standard'}",
             "", "## Do", *(tasks or [f"- {package['title']}"]),
             "", "## Acceptance criteria", *[f"- {a['id']}: {a['text']}" for a in spec["acs"]],
             "", "## Change only", *[f"- `{f}`" for f in package["files"]],
             "", "## Verification", *[f"- `{c}`" for c in package.get("verification") or spec["verify"]],
             "", "## Rules", "- Work only in this lane and commit your work on its branch. Do not push or merge.",
             "- Do not change specs, the Master-Plan or `docs/plan/`. A lane that does is refused.",
             "- Uncommitted or untracked files also get the lane refused."]
    if left_out:
        lines.append(f"- Left out of this lane on purpose: {', '.join(left_out[:10])}. Do not add them.")
    return redact_secrets("\n".join(lines) + "\n")


def _unsafe_name(name: str) -> bool:
    """True unless ``name`` is a plain relative path. Ownership patterns compare text, so ``..`` could leave a folder (DEV-361)."""
    parts = name.split("/")
    return ("\\" in name or bool(re.match(r"[A-Za-z]:", name)) or any(p in ("", ".", "..") for p in parts))


def check(capsule: Dict[str, Any], envelope: Dict[str, Any]) -> Dict[str, Any]:
    problems: List[Dict[str, str]] = []
    if capsule.get("capsule_id") != _id(capsule):
        problems.append({"kind": "tampered", "detail": "the capsule does not match its id", "blocking": "yes"})
    if envelope.get("capsule_id") != capsule.get("capsule_id"):
        problems.append({"kind": "wrong-capsule", "detail": "the result was produced for a different capsule", "blocking": "yes"})
    changed = [c for c in envelope.get("changed_files", []) if isinstance(c, str)]
    for f in changed:
        if _unsafe_name(f):
            problems.append({"kind": "unsafe-path", "detail": f"{f} is not a plain path to a project file", "blocking": "yes"})
        elif f.lower().startswith(PROTECTED) or not any(wp.owns(p, f) for p in capsule["owned_files"]):
            problems.append({"kind": "out-of-scope", "detail": f"{f} is outside the owned files", "blocking": "yes"})
    if len(changed) > capsule["budget"]["max_files"]:
        problems.append({"kind": "scope-creep", "detail": f"{len(changed)} files changed; the budget is {capsule['budget']['max_files']}", "blocking": "yes"})
    proofs = {e.get("ac"): e.get("proof") for e in envelope.get("evidence", []) if isinstance(e, dict)}
    for ac in capsule["acceptance"]:
        if not proofs.get(ac["id"]):
            problems.append({"kind": "missing-evidence", "detail": f"{ac['id']} has no evidence", "blocking": "yes"})
    ran = {c.get("cmd"): c.get("exit_code") for c in envelope.get("commands", []) if isinstance(c, dict)}
    for cmd in capsule["verify"]:
        if cmd not in ran:
            problems.append({"kind": "verify-not-run", "detail": f"`{cmd}` was not run", "blocking": "yes"})
        elif ran[cmd] != 0:
            problems.append({"kind": "verify-failed", "detail": f"`{cmd}` exited {ran[cmd]}", "blocking": "yes"})
    if safe_write.has_secret(json.dumps(envelope)):
        problems.append({"kind": "secret", "detail": "the result contains something that looks like a credential", "blocking": "yes"})
    return {"ok": not problems, "problems": problems}


def accept(root: Path, capsule: Dict[str, Any], envelope: Dict[str, Any], result_sha256: str = "") -> Path:
    res = check(capsule, envelope)
    if not res["ok"]:
        raise HandoffError("not accepted: " + "; ".join(p["detail"] for p in res["problems"][:3]))
    record = {"capsule_id": capsule["capsule_id"], "story": capsule["story"], "changed_files": sorted(envelope.get("changed_files", []))}
    if result_sha256:
        if result_sha256 != _digest(envelope):
            raise HandoffError("the result does not match its receipt")
        record["result_sha256"] = result_sha256
        record["storage"] = "content-addressed"
    schema_check.require_contract("capsule-accepted", record)
    path = root / DIR / f"{capsule['story']}.accepted.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if result_sha256:
        # Each revision has its own file, so a failed receipt update leaves the old pair valid.
        saved = _result_path(path, record)
        if saved.exists():
            if _digest(_read_checked(saved, "capsule-return")) != result_sha256:
                raise HandoffError("an existing result no longer matches its digest")
        else:
            _publish(saved, envelope)
    _publish(path, record)
    return path


# ---- the capsule commands (DEV-336) ----------------------------------------------------------------

_CAPSULE_ID = re.compile(r"[0-9a-f]{16}")


def _digest(doc: Any) -> str:
    return hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()


def _result_path(receipt: Path, record: Dict[str, Any]) -> Path:
    suffix = f"-{record['result_sha256']}" if record.get("storage") else ""
    return receipt.with_name(f"{record['story']}-{record['capsule_id']}{suffix}.return.json")


def _publish(path: Path, doc: Dict[str, Any]) -> None:
    """Write in the destination directory and publish only the complete document."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        staged = Path(tmp.name)
    try:
        with staged.open("w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=2, sort_keys=True)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def _read_checked(path: Path, contract: str) -> Dict[str, Any]:
    try:
        doc = schema_check.read_artifact(path)
        schema_check.require_contract(contract, doc)
    except (schema_check.ArtifactError, schema_check.SchemaError) as exc:
        raise HandoffError(f"{path.name}: {exc}") from None
    return doc


def capsule_path(root: Path, story: str, capsule_id: str) -> Path:
    return root / DIR / f"{story}-{capsule_id}.json"


def pack(root: Path, capsule: Dict[str, Any]) -> Path:
    """Save the capsule where ``return`` and ``verify`` look for it."""
    schema_check.require_contract("capsule", capsule)
    path = capsule_path(root, capsule["story"], capsule["capsule_id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(capsule, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _open_capsule(root: Path, story: str, capsule_id: str) -> Dict[str, Any]:
    """The saved capsule, refused when its content no longer gives the id it was saved under."""
    path = capsule_path(root, story, capsule_id)
    if not path.is_file():
        raise HandoffError(f"no capsule {capsule_id} for {story}; pack it first with `agtoosa capsule pack {story}`")
    capsule = _read_checked(path, "capsule")
    if capsule["story"] != story or capsule["capsule_id"] != capsule_id or _id(capsule) != capsule_id:
        raise HandoffError(f"{path.name} was changed after it was packed")
    return capsule


def take_back(root: Path, story: str, result_file: Path) -> Dict[str, Any]:
    """Accept a returned result: same gate as ``import run``, then keep the result with its hash. Nothing is written on a refusal."""
    result = _read_checked(result_file, "capsule-return")
    capsule_id = result["capsule_id"]
    if not _CAPSULE_ID.fullmatch(capsule_id):
        raise HandoffError(f"{result_file.name}: the capsule id is not valid")
    capsule = _open_capsule(root, story, capsule_id)
    found = check(capsule, result)
    spec = sm.read(root, story)
    # Legacy capsules bound the entire file. Accept those only on an exact match.
    if (capsule["spec_sha"] != _execution_sha(spec)
            and capsule["spec_sha"] != hashlib.sha256((root / spec["path"]).read_bytes()).hexdigest()[:16]):
        found["ok"] = False
        found["problems"].append({"kind": "spec-changed", "detail": "requirements changed; pack again", "blocking": "yes"})
    if not found["ok"]:
        return {**found, "capsule_id": capsule_id, "record": None}
    record = accept(root, capsule, result, _digest(result))
    return {**found, "capsule_id": capsule_id, "record": record.relative_to(root).as_posix()}


def verify_saved(root: Path, story: str) -> Dict[str, Any]:
    """Recompute the hash of every saved capsule of a story and of its accepted result."""
    problems: List[Dict[str, str]] = []
    verified: List[str] = []
    names = re.compile(rf"{re.escape(story)}-([0-9a-f]{{16}})\.json")
    for path in sorted((root / DIR).glob(f"{story}-*.json")):
        match = names.fullmatch(path.name)
        if not match:
            continue
        try:
            _open_capsule(root, story, match.group(1))
            verified.append(path.name)
        except HandoffError as exc:
            problems.append({"kind": "tampered", "detail": str(exc)})
    if not verified and not problems:
        raise HandoffError(f"no capsule for {story}; pack one with `agtoosa capsule pack {story}`")
    accepted = root / DIR / f"{story}.accepted.json"
    if accepted.is_file():
        try:
            record = _read_checked(accepted, "capsule-accepted")
            if record["story"] != story or ("storage" in record and "result_sha256" not in record):
                raise HandoffError("inconsistent capsule acceptance record")
            if "result_sha256" in record:  # `import run` keeps no result to compare with
                saved = _result_path(accepted, record)
                result = _read_checked(saved, "capsule-return")
                if _digest(result) != record["result_sha256"]:
                    raise HandoffError(f"{saved.name} was changed after it was accepted")
                again = check(_open_capsule(root, story, record["capsule_id"]), result)
                if not again["ok"] or sorted(result["changed_files"]) != record["changed_files"]:
                    raise HandoffError(f"{accepted.name} does not match the accepted result")
                verified.append(saved.name)
        except HandoffError as exc:
            problems.append({"kind": "tampered", "detail": str(exc)})
    return {"ok": not problems, "verified": verified, "problems": problems}


# ---- notes for stopped runs (DEV-296) --------------------------------------------------------------

def _items(values: List[str], cap: int, empty: str) -> str:
    """A bulleted list of one-line entries that says when it had to leave some out."""
    lines: List[str] = []
    used = 0
    for i, value in enumerate(values):
        line = "- " + sanitize(redact_secrets(value), 300)
        if i == MAX_NOTE_FILES or used + len(line) > cap:
            lines.append(f"- … and {len(values) - i} more")
            break
        lines.append(line)
        used += len(line) + 1
    return "\n".join(lines) or f"- {empty}"


def run_note(story: str, unit: Dict[str, Any], run_id: str, stopped: str, acceptance: List[Dict[str, str]],
             unproven: List[str], files: List[str], checks: str, next_action: str, saved: List[str]) -> str:
    """The note for a run that did not pass. Each section is bounded, so the next action is never cut off."""
    checks = redact_secrets(checks).strip()[-2500:]
    sections = [
        f"# {story} {unit['id']}: {sanitize(redact_secrets(str(unit.get('title', ''))), 200)}",
        f"Run {run_id}",
        "## Why it stopped\n" + (redact_secrets(stopped).strip()[:800] or "not recorded"),
        "## Next action\n" + _items([next_action], 600, "none"),
        "## Acceptance criteria\n" + _items([f"{a['id']}: {a['text']}" for a in acceptance], 1200, "not recorded"),
        "## Unproven\n" + _items(unproven, 800, "nothing recorded"),
        "## Changed files\n" + _items(files, 1000, "none"),
        "## Check output\n" + (checks or "No check ran."),
        "## Saved work\n" + _items(saved, 400, "none"),
    ]
    return "\n\n".join(sections)[:NOTE_LIMIT] + "\n"


def save_note(root: Path, run_id: str, text: str) -> Path:
    """Write ``.agtoosa/runs/<run-id>.handoff.md`` and return its path relative to the workspace."""
    rel = RUNS / f"{run_id}.handoff.md"
    (root / RUNS).mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(redact_secrets(text), encoding="utf-8")
    return rel


def latest_note(root: Path, story: str, unit_id: str) -> str:
    """The note of the unit's most recent recorded run; empty when that run passed or left none.

    The path is derived from the run id, so a record cannot point the reader at another file.
    """
    try:
        lines = (root / JOURNAL).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    for line in reversed(lines):
        try:
            record = json.loads(line)
            if story not in record["stories"] or record["unit"] != unit_id:
                continue
            run_id = str(record["id"])
        except (ValueError, KeyError, TypeError):
            continue
        path = root / RUNS / f"{run_id}.handoff.md"
        if not record.get("handoff") or not _RUN_ID.fullmatch(run_id) or path.is_symlink():
            return ""
        try:
            return redact_secrets(path.read_text(encoding="utf-8", errors="replace"))[:NOTE_LIMIT]
        except OSError:
            return ""
    return ""
