"""Security validation at every stage with a compliance report (DEV-208).

Stages and what each checks (everything is derived from local files and the dependency cache):

* spec   no forged approvals, and signed ones where the policy requires them
* build  structure guardrails (DEV-207) and secrets in tracked source
* review the policy file parses and no protected state is tracked in git
* ship   dependency advisories from the cache/registries (DEV-206)

A stage whose input is missing (no specs, no structure config, no dependency data) is **skipped**, and
the report says so; a skipped stage is never reported as passing.
"""

import fnmatch
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core.findings import Finding, RunResult, Unexamined
from agtoosa.core.security import SECRET_PATTERNS
from agtoosa.security import policy as pol
from agtoosa.workflow import deps as dp
from agtoosa.workflow import structure_rules as sr
from agtoosa.workflow import verify as vf

STAGES = ("spec", "build", "review", "ship")
RULES = {
    "AGT-SEC-SECRET": "A source file contains what looks like a credential",
    "AGT-SEC-TRACKED-STATE": "Protected AgToosa state is tracked in git",
    "AGT-SEC-POLICY": "Policy file is invalid",
    **sr.RULE_IDS, **{"AGT-DEPS-VULN": "Dependency has a known advisory"},
}
ALLOW_MARK = "agtoosa: allow-secret"
TEXT_SUFFIXES = {".py", ".js", ".ts", ".json", ".yml", ".yaml", ".toml", ".env", ".sh", ".go", ".rs", ".java", ".rb", ".cfg", ".ini"}


def _git_files(root: Path) -> Optional[List[str]]:
    try:
        out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return [f for f in out.split("\n") if f]


IGNORE_FILE = Path(".agtoosa") / "secret-scan-ignore"


def _ignored(root: Path) -> List[str]:
    path = root / IGNORE_FILE
    if not path.is_file():
        return []
    return [ln.strip() for ln in path.read_text(encoding="utf-8").split("\n") if ln.strip() and not ln.strip().startswith("#")]


def scan_secrets(root: Path, files: List[str]) -> List[Finding]:
    out = []
    ignore = _ignored(root)
    for rel in files:
        if any(fnmatch.fnmatch(rel, pat) for pat in ignore):
            continue
        path = root / rel
        if path.suffix not in TEXT_SUFFIXES and path.name != ".env" or not path.is_file():
            continue
        try:
            lines = path.read_text(encoding="utf-8").split("\n")
        except (OSError, UnicodeDecodeError):
            continue
        for n, line in enumerate(lines, 1):
            if ALLOW_MARK in line:
                continue
            if any(pattern.search(line) for pattern, _ in SECRET_PATTERNS):
                out.append(Finding("AGT-SEC-SECRET", "error", f"possible credential in {rel}", rel, n,
                                   f"Remove it and rotate the secret; add '# {ALLOW_MARK}' only for a known test value"))
    return out


def run_stages(root: Path, stages: Optional[List[str]] = None, offline: bool = True, strict: bool = False) -> Dict[str, Any]:
    wanted = [s for s in STAGES if not stages or s in stages]
    result = RunResult("compliance", rules=dict(RULES), strict=strict)
    report: Dict[str, Dict[str, Any]] = {}
    files = _git_files(root)

    def stage(name: str, findings: List[Finding], skipped: str = "") -> None:
        result.findings += findings
        status = "skipped" if skipped else ("fail" if any(f.level == "error" for f in findings) else
                                            "warn" if findings else "pass")
        report[name] = {"status": status, "findings": len(findings), "note": skipped}
        if skipped:
            result.receipt.unexamined.append(Unexamined(f"stage {name}: {skipped}", "gate_skipped", True))

    if "spec" in wanted:
        specs = vf._specs(root)
        found = vf.gate_drift(root) if specs else []
        stage("spec", found, "" if specs else "no specs to check")
    if "build" in wanted:
        s = sr.run(root)
        secrets = scan_secrets(root, files) if files is not None else []
        note = "" if files is not None else "not a git repository, so source files were not scanned for secrets"
        if not s["configured"] and files is None:
            stage("build", [], "no structure rules and no git repository")
        else:
            stage("build", s["findings"] + secrets, "")
            if _ignored(root):
                report["build"]["note"] = f"secret scan skips paths listed in {IGNORE_FILE}"
            if files is None:
                result.receipt.unexamined.append(Unexamined("secret scan: " + note, "gate_skipped", True))
    if "review" in wanted:
        found = []
        try:
            pol.load(root)
        except pol.PolicyError as exc:
            found.append(Finding("AGT-SEC-POLICY", "error", f"policy file is invalid: {exc}", ".agtoosa/policy.yml"))
        for rel in files or []:
            if rel.startswith((".agtoosa/approvals/", ".agtoosa/deps-cache")) or rel.endswith("approval.key"):
                if rel.startswith(".agtoosa/approvals/"):
                    continue  # approvals are meant to be committed
                found.append(Finding("AGT-SEC-TRACKED-STATE", "warning", f"{rel} is tracked in git", rel,
                                     help="git rm --cached it and add it to .gitignore"))
        stage("review", found)
    if "ship" in wanted:
        d = dp.check(root, offline=offline)
        if not d["dependencies"]:
            stage("ship", [], "no dependency manifests found")
        else:
            stage("ship", d["findings"])
            for u in d["unexamined"]:
                result.receipt.unexamined.append(Unexamined(f"{u['item']}: {u['reason']}", "gate_skipped", True))
    result.receipt.requested = len(wanted)
    result.receipt.analyzed = len(wanted) - sum(1 for r in report.values() if r["status"] == "skipped")
    return {"result": result, "stages": report}


def markdown(report: Dict[str, Any]) -> str:
    result: RunResult = report["result"]
    lines = ["# Compliance report", "", "| Stage | Status | Findings | Note |", "|---|---|---|---|"]
    for name, r in report["stages"].items():
        lines.append(f"| {name} | {r['status']} | {r['findings']} | {r['note']} |")
    lines += ["", "Skipped stages were **not** checked; they are not passes.", ""]
    lines += [f"- **{f.level}** `{f.rule_id}` {f.path}{':' + str(f.line) if f.line else ''}: {f.message}" for f in result.findings]
    return "\n".join(lines) + "\n"
