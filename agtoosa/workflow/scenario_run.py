"""Run the scenario corpus against a workspace and keep a report (DEV-336).

A corpus names checks from ``CHECKS``. It cannot carry a command, so running one from another project executes nothing it
chose. The checks read the workspace; ``idle-route`` works on a small project in a temporary folder.
"""

import datetime
import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from agtoosa import __version__
from agtoosa.core import schema_check
from agtoosa.core.security import is_safe_path
from agtoosa.workflow import adapters, devtools, next_router, project_state, start, workflow_skills

REPORT = Path(".agtoosa") / "scenarios" / "run.json"
PHASES = ("SPEC", "BUILD", "REVIEW", "FIX", "SHIP", "GRAPH", "IDLE")
PASSED, FAILED, SKIPPED = "passed", "failed", "skipped"
Result = Tuple[str, str]


class ScenarioError(ValueError):
    pass


def _has_markers(text: str, check: Dict[str, Any], where: str) -> Result:
    missing = [m for m in check.get("markers", []) if m not in text]
    return (FAILED, f"{where} lacks: {', '.join(missing)}") if missing else (PASSED, f"{where} is as expected")


def _state_line(root: Path, check: Dict[str, Any], platform: str) -> Result:
    line = start.state_line(project_state.snapshot(root))
    if line.split(":")[0].split(" ")[0] not in PHASES:
        return FAILED, "the state line does not start with a lifecycle phase"
    return _has_markers(line, check, "the state line")


def _idle_route(root: Path, check: Dict[str, Any], platform: str) -> Result:
    with tempfile.TemporaryDirectory(prefix="agtoosa-scenario-") as tmp:
        specs = Path(tmp) / "docs" / "specs"
        specs.mkdir(parents=True)
        (specs / "spec-DEV-001-shipped.md").write_text(
            "# DEV-001: Shipped\n\n> **Status:** Done\n\n## 2. Acceptance Criteria\n\n- **AC-1**: works\n\n"
            "## 3. Tasks\n\n- [x] **Task 1**: done\n", encoding="utf-8")
        decision = next_router.decide(Path(tmp)).to_dict()
    if decision["phase"] != "idle":
        return FAILED, f"a project with nothing open is in phase {decision['phase']}"
    return _has_markers(str(decision["skill"]), check, "the step after a ship")


def _next_command(root: Path, check: Dict[str, Any], platform: str) -> Result:
    decision = next_router.decide(root, project_state.open_store(root)).to_dict()
    if not decision["reason"] or not (decision["command"] or decision["skill"]):
        return FAILED, f"phase {decision['phase']} names no step"
    return _has_markers(" ".join([decision["skill"] or "", *(decision["command"] or [])]), check, "the next step")


def _skill_says(root: Path, check: Dict[str, Any], platform: str) -> Result:
    skill = next((w for w in workflow_skills.WORKFLOWS if w.name == check.get("skill")), None)
    if skill is None:
        return FAILED, "no such workflow skill"
    return _has_markers(skill.render(), check, f"the {skill.name} skill")


def _rules_installed(root: Path, check: Dict[str, Any], platform: str) -> Result:
    spec = adapters.PLATFORMS.get(platform)
    if spec is None:
        return FAILED, "unknown platform"
    path = root / spec["file"]
    if not path.is_file():
        return SKIPPED, f"{spec['file']} is not installed"
    state = devtools.parity(root)["files"].get(spec["file"])
    if state is None:  # CLAUDE.md that imports AGENTS.md
        return SKIPPED, f"{spec['file']} takes its rules from AGENTS.md"
    if state["state"] != "same":
        return FAILED, f"{spec['file']}: rules block: {state['state']}; run `agtoosa adapters install`"
    return _has_markers(path.read_text(encoding="utf-8", errors="replace"), check, spec["file"])


def _file_contains(root: Path, check: Dict[str, Any], platform: str) -> Result:
    path = root / check.get("path", "")
    if not check.get("path") or not is_safe_path(path, root):
        return FAILED, "the path is missing or outside the workspace"
    if not path.is_file():
        return FAILED, "the file does not exist"
    if path.stat().st_size > schema_check.MAX_BYTES:
        return FAILED, "the file is too large"
    return _has_markers(path.read_text(encoding="utf-8", errors="replace"), check, "the file")


CHECKS: Dict[str, Callable[[Path, Dict[str, Any], str], Result]] = {
    "state-line": _state_line, "idle-route": _idle_route, "next-command": _next_command, "skill-says": _skill_says,
    "rules-installed": _rules_installed, "file-contains": _file_contains,
}
PER_PLATFORM = {"rules-installed"}


def load_corpus(path: Optional[Path] = None) -> Tuple[Dict[str, Any], str]:
    path = path or schema_check.CORPUS_PATH
    try:
        corpus = schema_check.read_artifact(path)
        schema_check.require_contract("scenario-corpus", corpus)
    except (schema_check.ArtifactError, schema_check.SchemaError) as exc:
        raise ScenarioError(f"{path.name}: {exc}") from None
    return corpus, hashlib.sha256(json.dumps(corpus, sort_keys=True).encode()).hexdigest()


def run_corpus(root: Path, corpus: Dict[str, Any], digest: str) -> Dict[str, Any]:
    results: List[Dict[str, str]] = []
    for scenario in corpus["scenarios"]:
        for check in scenario["checks"]:
            per_platform = check["check"] in PER_PLATFORM
            for platform in scenario.get("platforms", []) if per_platform else [""]:
                status, detail = CHECKS[check["check"]](root, check, platform)
                row = {"scenario": scenario["id"], "check": check["id"], "status": status, "detail": detail}
                results.append({**row, "platform": platform} if platform else row)
    states = {r["status"] for r in results}
    return {"version": 1, "agtoosa_version": __version__, "corpus_sha256": digest, "passed": FAILED not in states and PASSED in states,
            "run_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "results": results}


def save_run(root: Path, report: Dict[str, Any]) -> Path:
    schema_check.require_contract("scenario-run", report)
    path = root / REPORT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def verify_run(root: Path, corpus: Dict[str, Any], digest: str) -> Dict[str, Any]:
    """Run the corpus again and compare with the saved report. Writes nothing."""
    path = root / REPORT
    if not path.is_file():
        raise ScenarioError("no saved run; run `agtoosa scenario run` first")
    try:
        saved = schema_check.read_artifact(path)
        schema_check.require_contract("scenario-run", saved)
    except (schema_check.ArtifactError, schema_check.SchemaError) as exc:
        raise ScenarioError(f"{REPORT.as_posix()}: {exc}") from None
    now = run_corpus(root, corpus, digest)
    problems = []
    if saved["corpus_sha256"] != digest:
        problems.append("the saved run used a different corpus")
    if saved["agtoosa_version"] != __version__:
        problems.append(f"the saved run used Agtoosa {saved['agtoosa_version']}")

    def outcome(report: Dict[str, Any]) -> Dict[Tuple[str, str, str], str]:
        return {(r["scenario"], r["check"], r.get("platform", "")): r["status"] for r in report["results"]}

    before, after = outcome(saved), outcome(now)
    problems += [f"{' '.join(filter(None, key))}: saved as {before.get(key, 'not run')}, now {after.get(key, 'not run')}"
                 for key in sorted(set(before) | set(after)) if before.get(key) != after.get(key)]
    if saved["passed"] != now["passed"]:
        problems.append("the saved verdict does not match its results")
    if not now["passed"]:
        problems.append("the scenarios do not pass")
    return {"ok": not problems, "problems": problems, "run": now}
