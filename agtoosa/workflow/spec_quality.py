"""Spec quality gates: clarify, requirements checklist and cross-artifact analysis (DEV-215).

``clarify`` finds ambiguity a reader would have to guess at. ``checklist`` is the pass/fail requirements
checklist. ``analyze`` cross-checks a spec against the Master-Plan and the other specs. Every item is
either *must-fix* (blocks approval) or *should-fix* (advice); nothing here calls a model.
"""

import re
from agtoosa.core import criteria as criterion_reader
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow import spec_model
from agtoosa.workflow import work_packages

VAGUE = ["fast", "quickly", "easy", "easily", "user-friendly", "robust", "scalable", "flexible", "appropriate", "as needed",
         "etc", "and so on", "simple", "intuitive", "seamless", "reasonable", "efficient", "good", "better", "properly"]
MARKER = re.compile(r"\[NEEDS CLARIFICATION[^\]]*\]", re.IGNORECASE)
AC = re.compile(r"^- \*\*(AC-\d+)\*\*:\s*(.+)$", re.MULTILINE)
TASK = re.compile(r"^- \[([ xX])\] \*\*Task ([\d.]+)\*\*:?\s*(.*)$", re.MULTILINE)
VERIFIABLE = re.compile(r"\b(is|are|returns?|exits?|refuses?|rejects?|shows?|lists?|writes?|reads?|records?|fails?|passes|reports?|"
                        r"creates?|contains?|equals?|does not|never|only|must|can|cannot|parses?|blocks?|produces?|"
                        r"restores?|prints?|marks?|runs?|reverts?|resolves?|renders?)\b", re.IGNORECASE)

INTERVIEW_REQUIRED = re.compile(r"^> \*\*Interview:\*\* (required|decisions)\s*$", re.MULTILINE)
INTERVIEW_SECTION = re.compile(r"^## Interview[ \t]*\n(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)
ANSWERED = re.compile(r"^- \*\*(Q\d+)\*\*: \S.*?\*\*Answer:\*\*[ \t]*\S", re.MULTILINE)
ACCEPTED = re.compile(r"^- \*\*Assumptions accepted by the person:\*\*[ \t]*\S", re.MULTILINE)


def _text(root: Path, story: str) -> str:
    return sa.find_spec(root, story).read_text(encoding="utf-8")


def clarify(root: Path, story: str) -> List[Dict[str, str]]:
    text = _text(root, story)
    items: List[Dict[str, str]] = []
    for m in MARKER.finditer(text):
        items.append({"severity": "must-fix", "where": "spec", "issue": f"open question: {m.group(0)}",
                      "ask": "Answer it in the spec and delete the marker"})
    for ac_id, body in criterion_reader.pairs(text):
        hits = [w for w in VAGUE if re.search(rf"\b{re.escape(w)}\b", body, re.IGNORECASE)]
        if hits:
            items.append({"severity": "should-fix", "where": ac_id, "issue": f"vague wording: {', '.join(hits)}",
                          "ask": f"What number, state or output makes '{hits[0]}' true or false?"})
        if not VERIFIABLE.search(body):
            items.append({"severity": "should-fix", "where": ac_id, "issue": "no observable behaviour in the criterion",
                          "ask": "What would a tester see or measure?"})
    return items


def checklist(root: Path, story: str) -> List[Dict[str, Any]]:
    text = _text(root, story)
    acs, tasks = criterion_reader.pairs(text), TASK.findall(text)
    goal = re.search(r"- (?:\*\*)?Outcome:(?:\*\*)?\s*(\S.*)", text)
    proof = re.search(r"- (?:\*\*)?Success proof:(?:\*\*)?\s*(\S.*)", text)
    checks = [
        ("Goal contract states an outcome", bool(goal), "must-fix"),
        ("Goal contract states how success is proven", bool(proof), "must-fix"),
        ("At least one acceptance criterion", bool(acs), "must-fix"),
        ("Acceptance criteria are numbered without duplicates", not criterion_reader.parse(text)[1], "must-fix"),
        ("At least one task", bool(tasks), "must-fix"),
        ("No unfilled placeholders", not sa.PLACEHOLDER.search(text), "must-fix"),
        ("No open clarification markers", not MARKER.search(text), "must-fix"),
        ("Each criterion is observable", all(VERIFIABLE.search(b) for _, b in acs) if acs else False, "should-fix"),
        ("No vague wording in criteria", not any(re.search(rf"\b{re.escape(w)}\b", b, re.I) for _, b in acs for w in VAGUE), "should-fix"),
        ("Tasks are thin (12 or fewer)", len(tasks) <= 12, "should-fix"),
    ]
    return [{"item": name, "pass": ok, "severity": sev} for name, ok, sev in checks]


def analyze(root: Path, story: str) -> List[Dict[str, str]]:
    text = _text(root, story)
    path = sa.find_spec(root, story)
    out: List[Dict[str, str]] = []
    plan = root / "docs" / "Master-Plan.md"
    plan_text = plan.read_text(encoding="utf-8") if plan.is_file() else ""
    from agtoosa.workflow import release_plan
    rows = release_plan.BLOCK.sub("", plan_text)  # the Releases table names stories without linking their specs
    row = next((ln for ln in rows.split("\n") if ln.startswith("|") and re.search(rf"\b{re.escape(story)}\b", ln)), "")
    delivered = bool(re.search(r"\*\*Status:\*\*\s*(?:✅|Done|Shipped)", text))
    if plan_text and not row and not delivered:
        out.append({"severity": "should-fix", "issue": f"{story} has no row in docs/Master-Plan.md", "fix": "Add the row or mark it delivered"})
    elif row and path.name not in row and "tracker only" not in row:
        out.append({"severity": "should-fix", "issue": f"the Master-Plan row for {story} does not link {path.name}", "fix": "Fix the Spec cell"})
    acs = [a for a, _ in criterion_reader.pairs(text)]
    for issue in criterion_reader.parse(text)[1]:
        if issue.startswith("duplicate criterion "):
            issue = f"{issue.split()[2]} is defined more than once"
        out.append({"severity": "must-fix", "issue": issue, "fix": "Check the criteria and their IDs"})
    for ref in sorted(set(re.findall(r"\bAC-\d+\b", "\n".join(t[2] for t in TASK.findall(text)))) - set(acs)):
        out.append({"severity": "must-fix", "issue": f"a task references {ref}, which does not exist", "fix": "Fix the reference"})
    others = {m.group(1) for p in (root / "docs" / "specs").glob("spec-DEV-*.md") if (m := re.search(r"(DEV-\d+[a-z]?)", p.name))}
    plan_ids = set(re.findall(r"DEV-\d+[a-z]?", plan_text))
    for dep in sorted(set(re.findall(r"\bDEV-\d+[a-z]?\b", text)) - {story} - others - plan_ids):
        out.append({"severity": "should-fix", "issue": f"mentions {dep}, which is in no spec or plan", "fix": "Check the id"})
    out += [{"severity": g["severity"], "issue": g["issue"], "fix": g["fix"]} for g in threat_model(text)]
    status = re.search(r"\*\*Status:\*\*\s*([^\n]*)", text)
    if status and "done" in status.group(1).lower() and any(t[0] == " " for t in TASK.findall(text)):
        out.append({"severity": "must-fix", "issue": "status is Done but tasks are still unticked", "fix": "Tick the tasks or reopen the story"})
    return out


BOUNDARY = re.compile(r"\b(endpoints?|https?|api|webhooks?|network|uploads?|database|auth(?:entication|orization)?|login|tokens?|subprocess|"
                      r"shell|third[- ]party|external service|sockets?|user input|credentials?)\b", re.IGNORECASE)
STRIDE = {"spoofing": "Spoofing", "tampering": "Tampering", "repudiation": "Repudiation", "information disclosure": "Information disclosure",
          "denial of service": "Denial of service", "elevation of privilege": "Elevation of privilege"}


def threat_model(text: str) -> List[Dict[str, str]]:
    """STRIDE and observability gaps for a spec that touches a trust boundary. Specs that touch none are not flagged."""
    body = re.split(r"(?m)^## 4\.? Dependencies|^## Amendments|^## Approval", text)[0]
    body = re.sub(r"https?://\S+", " ", body)
    hits = sorted({m.group(1).lower() for m in BOUNDARY.finditer(body)})
    if not hits:
        return []
    out: List[Dict[str, str]] = []
    section = re.search(r"(?ims)^#{2,4}\s+[^\n]*(?:threat model|stride)[^\n]*\n(.*?)(?=^#{1,4}\s|\Z)", text)
    rows = [r for r in (section.group(1).split("\n") if section else []) if r.startswith("|") and not re.match(r"^\|[\s:|-]+\|$", r)][1:]
    filled = [r for r in rows if any(c.strip() and c.strip() not in ("-", "—", "TBD", "TODO") for c in r.strip("|").split("|")[1:])]
    boundary = f"touches {', '.join(hits[:4])}"
    if not section:
        out.append({"severity": "should-fix", "issue": f"spec {boundary} but has no STRIDE threat-model section",
                    "fix": "Add '## Threat model (STRIDE)' with a table: boundary | threat | mitigation"})
    elif not filled:
        out.append({"severity": "should-fix", "issue": f"spec {boundary} but its STRIDE table is empty", "fix": "Fill in a row per boundary"})
    else:
        have = " ".join(section.group(1).lower().split())
        missing = [label for key, label in STRIDE.items() if key not in have]
        if missing:
            out.append({"severity": "should-fix", "issue": f"STRIDE table does not cover: {', '.join(missing)}",
                        "fix": "Add a row or write 'not applicable: <why>' for each category"})
    if not re.search(r"\b(log(s|ging)?|trac(e|es|ing)|metrics?|observab\w+|audit)\b", body, re.IGNORECASE):
        out.append({"severity": "should-fix", "issue": f"spec {boundary} but says nothing about logging, tracing or metrics",
                    "fix": "State what is logged (structured, without secrets or PII) and what is traced"})
    return out


DECISIONS = ("Scope", "Excluded", "Constraints", "Proof", "Risks")
NOTHING = {"", "-", "—", "tbd", "todo", "unknown", "nothing recorded yet."}
CLEARED = NOTHING | {"none", "none.", "resolved"}


def _decision(body: str, name: str) -> str:
    found = re.search(rf"^- \*\*{name}\*\*:[ \t]*(.*)$", body, re.MULTILINE)
    return found.group(1).strip() if found else ""


def open_blockers(text: str) -> List[str]:
    """Decisions the interview record still holds open (`- **Open**: ...`)."""
    section = INTERVIEW_SECTION.search(text)
    return [v.strip() for v in re.findall(r"^- \*\*Open\*\*:[ \t]*(.*)$", section.group(1) if section else "", re.MULTILINE)
            if v.strip().lower() not in CLEARED]


def interview_gaps(text: str) -> List[str]:
    """What still stops a full spec from being built (DEV-316, DEV-412). Specs without the header line are exempt.

    Readiness is decision coverage, not a number of answers: scope, exclusions, constraints, proof and risks are
    recorded, nothing is left open, and the person either answered a scope check or accepted the assumptions.
    A record written before 0.1.7 (`required`) also passes with its two answers or accepted assumptions.
    This proves that decisions were recorded, not that the questions were good."""
    header = INTERVIEW_REQUIRED.search(text)
    if not header:
        return []
    section = INTERVIEW_SECTION.search(text)
    body = section.group(1) if section else ""
    held = open_blockers(text)
    if held:
        return [f"interview: still open: {'; '.join(held)}; answer it, then mark the `- **Open**:` line resolved"]
    confirmed = bool(ACCEPTED.search(body)) or len(set(ANSWERED.findall(body)))
    missing = [name for name in DECISIONS if _decision(body, name).lower() in NOTHING]
    if confirmed and not missing:
        return []
    if header.group(1) == "required" and (bool(ACCEPTED.search(body)) or len(set(ANSWERED.findall(body))) >= 2):
        return []
    if header.group(1) == "required":
        return [f"interview: {len(set(ANSWERED.findall(body)))} of 2 answers recorded; add `- **Q1**: question — **Answer:** answer` lines "
                "under `## Interview`, or the person's words after `- **Assumptions accepted by the person:**`"]
    need = [f"`- **{name}**: ...`" for name in missing]
    if not confirmed:
        need.append("the person's answer `- **Q1**: question — **Answer:** answer` or `- **Assumptions accepted by the person:**`")
    return [f"interview: record under `## Interview`: {', '.join(need)}"]


def must_fix(root: Path, story: str) -> List[str]:
    """Gaps that block approval: failed must-fix checklist items, open clarifications, duplicate ids."""
    found = [f"checklist: {c['item']}" for c in checklist(root, story) if not c["pass"] and c["severity"] == "must-fix"]
    found += [f"clarify: {i['issue']}" for i in clarify(root, story) if i["severity"] == "must-fix"]
    found += [f"analyze: {i['issue']}" for i in analyze(root, story) if i["severity"] == "must-fix"]
    found += interview_gaps(_text(root, story))
    packages = spec_model.read(root, story)["packages"]
    found += [f"work packages: {e} (see `agtoosa plan check-parallel {story}`)" for e in work_packages.validate(packages)]
    return list(dict.fromkeys(found))
