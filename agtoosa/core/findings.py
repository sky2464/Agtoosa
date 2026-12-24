"""Normalized findings, coverage receipts, SARIF 2.1.0 and the exit-code contract (DEV-244, DEV-245).

Exit codes, the same for every command that takes ``--format``:

* 0  complete and clean
* 1  a configured blocker was found (an error, or a warning under ``--strict``)
* 2  required analysis was incomplete (a required item could not be examined); never 0
* 3  tool or input failure (no graph, bad arguments, unreadable input)
"""

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
SARIF_VERSION = "2.1.0"
FINGERPRINT_KEY = "agtoosaFinding/v1"

EXIT_CLEAN, EXIT_BLOCKER, EXIT_INCOMPLETE, EXIT_TOOL_ERROR = 0, 1, 2, 3
EXIT_CODES = {
    EXIT_CLEAN: "complete and clean",
    EXIT_BLOCKER: "a configured blocker was found",
    EXIT_INCOMPLETE: "required analysis was incomplete",
    EXIT_TOOL_ERROR: "tool or input failure",
}
LEVELS = {"error": "error", "warning": "warning", "info": "note", "note": "note"}


@dataclass(frozen=True)
class Finding:
    rule_id: str
    level: str  # error | warning | info
    message: str
    path: str = ""
    line: Optional[int] = None
    help: str = ""

    def fingerprint(self) -> str:
        """Stable across line shifts and counts: rule, path and the message with digits removed."""
        normalized = re.sub(r"\d+", "#", self.message)
        base = f"{self.rule_id}|{self.path}|{normalized}"
        return hashlib.sha256(base.encode("utf-8")).hexdigest()[:32]

    def to_dict(self) -> Dict[str, Any]:
        return {"rule_id": self.rule_id, "level": self.level, "message": self.message, "path": self.path,
                "line": self.line, "fingerprint": self.fingerprint()}


@dataclass(frozen=True)
class Unexamined:
    item: str
    reason: str  # parse_failure | not_indexed | unsupported_language | size_limit | gate_skipped
    required: bool = False


@dataclass
class Receipt:
    """What was asked for, what was actually analyzed, and what was not."""
    requested: int = 0
    analyzed: int = 0
    unexamined: List[Unexamined] = field(default_factory=list)

    @property
    def incomplete(self) -> bool:
        return any(u.required for u in self.unexamined)

    def to_dict(self) -> Dict[str, Any]:
        return {"requested": self.requested, "analyzed": self.analyzed, "incomplete": self.incomplete,
                "unexamined": [{"item": u.item, "reason": u.reason, "required": u.required} for u in self.unexamined]}


@dataclass
class RunResult:
    tool: str
    findings: List[Finding] = field(default_factory=list)
    receipt: Receipt = field(default_factory=Receipt)
    rules: Dict[str, str] = field(default_factory=dict)  # rule id -> short description
    error: str = ""
    strict: bool = False

    @property
    def exit_code(self) -> int:
        if self.error:
            return EXIT_TOOL_ERROR
        blocking = any(f.level == "error" or (self.strict and f.level == "warning") for f in self.findings)
        if blocking:
            return EXIT_BLOCKER
        if self.receipt.incomplete:
            return EXIT_INCOMPLETE
        return EXIT_CLEAN

    def to_dict(self) -> Dict[str, Any]:
        return {"tool": self.tool, "exit_code": self.exit_code, "meaning": EXIT_CODES[self.exit_code],
                "error": self.error or None, "findings": [f.to_dict() for f in self.findings],
                "receipt": self.receipt.to_dict()}


def to_sarif(result: RunResult, version: str = "1.0.0") -> Dict[str, Any]:
    rule_ids = sorted({f.rule_id for f in result.findings} | set(result.rules))
    rules = [{"id": r, "name": r.replace("-", "_"),
              "shortDescription": {"text": result.rules.get(r) or r},
              "helpUri": "https://github.com/sky2464/Agtoosa/blob/main/docs/exit-codes.md"} for r in rule_ids]
    results = []
    for f in result.findings:
        item: Dict[str, Any] = {
            "ruleId": f.rule_id, "ruleIndex": rule_ids.index(f.rule_id),
            "level": LEVELS.get(f.level, "warning"), "message": {"text": f.message},
            "partialFingerprints": {FINGERPRINT_KEY: f.fingerprint()},
        }
        if f.path:
            loc: Dict[str, Any] = {"artifactLocation": {"uri": f.path.replace("\\", "/")}}
            if f.line:
                loc["region"] = {"startLine": int(f.line)}
            item["locations"] = [{"physicalLocation": loc}]
        results.append(item)
    notes = [{"level": "error" if u.required else "note",
              "message": {"text": f"not examined ({u.reason}): {u.item}"},
              "descriptor": {"id": f"AGT-COVERAGE-{u.reason.upper().replace('_', '-')}"}}
             for u in result.receipt.unexamined]
    invocation: Dict[str, Any] = {
        "executionSuccessful": result.exit_code in (EXIT_CLEAN, EXIT_BLOCKER),
        "exitCode": result.exit_code,
        "toolExecutionNotifications": notes,
    }
    if result.error:
        invocation["toolExecutionNotifications"] = notes + [{"level": "error", "message": {"text": result.error}}]
    return {
        "$schema": SARIF_SCHEMA, "version": SARIF_VERSION,
        "runs": [{
            "tool": {"driver": {"name": "agtoosa", "version": version, "informationUri": "https://github.com/sky2464/Agtoosa",
                                "rules": rules}},
            "results": results,
            "invocations": [invocation],
            "properties": {"coverageReceipt": result.receipt.to_dict(), "tool": result.tool},
        }],
    }


def validate_sarif(doc: Dict[str, Any]) -> List[str]:
    """Structural check of the SARIF 2.1.0 properties AgToosa emits. Returns problems (empty = ok).

    This is not the full JSON Schema; it checks every required property of the objects we write.
    """
    problems: List[str] = []

    def need(cond: bool, msg: str) -> None:
        if not cond:
            problems.append(msg)

    need(doc.get("version") == SARIF_VERSION, "version must be 2.1.0")
    runs = doc.get("runs")
    need(isinstance(runs, list) and runs, "runs must be a non-empty array")
    for run in runs or []:
        driver = (run.get("tool") or {}).get("driver") or {}
        need(bool(driver.get("name")), "tool.driver.name is required")
        rules = driver.get("rules") or []
        ids = [r.get("id") for r in rules]
        need(all(ids), "every rule needs an id")
        need(len(ids) == len(set(ids)), "rule ids must be unique")
        for res in run.get("results") or []:
            need(isinstance((res.get("message") or {}).get("text"), str), "result.message.text is required")
            need(res.get("level") in ("none", "note", "warning", "error"), f"bad level {res.get('level')!r}")
            idx = res.get("ruleIndex")
            need(idx is None or (0 <= idx < len(rules) and ids[idx] == res.get("ruleId")), "ruleIndex must match ruleId")
            for loc in res.get("locations") or []:
                phys = loc.get("physicalLocation") or {}
                need(bool((phys.get("artifactLocation") or {}).get("uri")), "artifactLocation.uri is required")
                region = phys.get("region")
                need(region is None or region.get("startLine", 0) >= 1, "region.startLine must be >= 1")
        for inv in run.get("invocations") or []:
            need(isinstance(inv.get("executionSuccessful"), bool), "invocation.executionSuccessful is required")
    return problems


def to_markdown(result: RunResult) -> str:
    out = [f"## AgToosa {result.tool}", "",
           f"**Exit {result.exit_code}**: {EXIT_CODES[result.exit_code]}", ""]
    if result.error:
        out += [f"> ❌ {result.error}", ""]
    out += ["| Level | Rule | Where | Message |", "|---|---|---|---|"]
    for f in result.findings:
        where = f"{f.path}:{f.line}" if f.path and f.line else f.path
        out.append(f"| {f.level} | {f.rule_id} | {where} | {f.message.replace('|', '/')} |")
    if not result.findings:
        out.append("| - | - | - | no findings |")
    r = result.receipt
    out += ["", f"**Coverage receipt:** requested {r.requested}, analyzed {r.analyzed}, "
                f"not examined {len(r.unexamined)}" + (" (**incomplete**)" if r.incomplete else "")]
    for u in r.unexamined[:20]:
        out.append(f"- {'required' if u.required else 'optional'} · {u.reason}: `{u.item}`")
    if len(r.unexamined) > 20:
        out.append(f"- ... and {len(r.unexamined) - 20} more")
    return "\n".join(out)


def render(result: RunResult, fmt: str) -> str:
    if fmt == "sarif":
        return json.dumps(to_sarif(result), indent=2)
    if fmt == "json":
        return json.dumps(result.to_dict(), indent=2)
    if fmt == "markdown":
        return to_markdown(result)
    raise ValueError(f"unknown format '{fmt}'")


# --- adapters from existing reports ------------------------------------------------------------

REVIEW_RULES = {
    "CYCLE": "Circular dependency", "LAYER_VIOLATION": "Layer boundary violation",
    "BLAST_RADIUS": "Large blast radius", "UNLINKED_CODE": "Code not linked to a story",
    "MISSING_DOC": "Missing documentation", "BOUNDARY_LEAK": "Boundary leak",
    "STALE_GRAPH": "Knowledge graph does not match the code", "PARSE_FAILURE": "File could not be parsed",
    "CHECK_FAILED": "A check could not run",
    "SPEC_DRIFT": "Code without an approved spec or an approved criterion without proof",
    "STALE_GRAPH": "Knowledge graph does not match the code", "PARSE_FAILURE": "File could not be parsed",
    "CHECK_FAILED": "A check could not run",
}
_SEVERITY = {"ERROR": "error", "WARNING": "warning", "INFO": "info"}


def _path_of(symbol_or_path: str) -> str:
    return symbol_or_path.split("::")[0] if "/" in symbol_or_path or symbol_or_path.endswith(".py") else ""


def from_review(report: Any, tool: str = "review", strict: bool = False) -> RunResult:
    findings = [Finding(f"AGT-{f.category}", _SEVERITY.get(f.severity, "warning"), f.message, _path_of(f.symbol_or_path))
                for f in report.findings]
    return RunResult(tool, findings, rules={f"AGT-{k}": v for k, v in REVIEW_RULES.items()}, strict=strict)


def from_guard(report: Any, strict: bool = False) -> RunResult:
    findings = [Finding(f"AGT-{f.category}", _SEVERITY.get(f.severity, "warning"), f.message,
                        _path_of(getattr(f, "symbol_or_path", "") or ""), help=getattr(f, "remediation", "") or "")
                for f in report.findings]
    return RunResult("guard", findings, rules={f"AGT-{k}": v for k, v in REVIEW_RULES.items()}, strict=strict)


def from_dead_code(report: Any, strict: bool = False) -> RunResult:
    level = {"high": "warning", "medium": "warning", "low": "info"}
    findings = [Finding("AGT-DEAD-CODE", level.get(z.confidence, "info"),
                        f"{z.node_type} '{z.name}' looks unused ({z.confidence} confidence): {z.reason}", z.path, z.start_line)
                for z in report.zombies]
    return RunResult("dead-code", findings, rules={"AGT-DEAD-CODE": "Symbol appears unreachable"}, strict=strict)
