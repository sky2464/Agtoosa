"""The next bounded action for one request, from intent to a reconciled result (DEV-412).

Agtoosa decides what may happen next; the host assistant does the editing and the checking and reports real
results back. Nothing here writes, runs, commits or publishes.
"""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from agtoosa.workflow import autopilot
from agtoosa.workflow import build_loop
from agtoosa.workflow import change_risk
from agtoosa.workflow import ideas
from agtoosa.workflow import plan_advice
from agtoosa.workflow import intent as it
from agtoosa.workflow import next_router
from agtoosa.workflow import request_checkpoint as checkpoint

MAX_ATTEMPTS = 2
# Highest impact first: a wrong scope wastes the most work.
DECISION_ORDER = (("Scope", "What should be included in the first version?"),
                  ("Risks", "What must never go wrong here?"),
                  ("Constraints", "Is there anything it has to stay compatible with or respect?"),
                  ("Excluded", "What should I deliberately leave out?"),
                  ("Proof", "How will you know it works?"))
EXTERNAL = ("commit", "push", "spend", "deploy", "publish", "destructive")


@dataclass(frozen=True)
class Step:
    action: str  # answer, save, ask, interview, plan, authorize, edit, verify, reconcile, done, paused, blocked, wait
    reason: str
    question: str = ""
    needs: str = ""  # the authorization or decision that is missing
    level: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def interview_turn(decisions: Dict[str, str], blockers: Iterable[str] = (), asked: str = "", stalled: bool = False,
                   confirmed: bool = False) -> Step:
    """One question for the most important open decision, or ``plan`` when none is left.

    ``decisions`` holds what the request, the project and every reply have settled. ``asked`` is the decision of
    the last question; ``stalled`` says the reply did not move it. A clear request still gets one scope check:
    ``plan`` needs ``confirmed`` (confirmed earlier, or assumptions accepted) or a reply to an earlier question."""
    open_items = [(f"blocker:{b}", f"I still need a decision on {b}. What should it be?") for b in blockers]
    open_items += [(name, question) for name, question in DECISION_ORDER if not str(decisions.get(name, "")).strip()]
    if not open_items:
        if confirmed or (asked and not stalled):
            return Step("plan", "scope, exclusions, constraints, proof and risks are settled")
        open_items = [("Scope check", f"The scope as I read it is: {str(decisions.get('Scope', '')).strip().rstrip('.?!')}. Is that right?")]
    name, question = open_items[0]
    if stalled and name == asked:
        return Step("paused", f"still undecided: {name.removeprefix('blocker:')}; nothing was written", needs=name)
    return Step("interview", f"{name.removeprefix('blocker:')} is undecided", question=question, needs=name)


def next_step(root: Path, request: str, *, story: str = "", files: Iterable[str] = (), evidence: Optional[Dict[str, Any]] = None,
              needs: Iterable[str] = (), authorized: Iterable[str] = (), decisions: Optional[Dict[str, str]] = None,
              confirmed: bool = False, edited: bool = False, verification: str = "", attempts: int = 0, reconciled: bool = False) -> Step:
    """What the host may do now. ``needs`` names external effects the work would have; ``verification`` is
    ``passed``, ``failed`` or empty when nothing has run."""
    command = request.lstrip().startswith(("/ag", "$ag"))
    if command:  # the words after the command are the request
        request = request.lstrip().partition(" ")[2]
    found = it.classify(request)
    if found.kind == "stop":
        return Step("paused", "you asked to stop; unfinished work is kept")
    if not command and not autopilot.acts_unasked(root):
        return Step("wait", "Autopilot is not on here; type an /ag command")
    if found.kind in ("question", "status", "idea"):
        return Step("answer", "read-only: nothing is changed")
    if found.kind == "save":
        return Step("save", "record it for later; no code changes")
    if command and not request:
        return Step("plan", "follow the command's own instructions")
    if found.uncertain:
        return Step("ask", found.reason, question=found.question)
    wanted = list(needs) + (["publish"] if it.RELEASE in found.effects else [])
    if change_risk.DESTRUCTIVE.search(request):
        wanted.append("destructive")
    missing = [n for n in dict.fromkeys(wanted) if n in EXTERNAL and n not in set(authorized)]
    risk = change_risk.assess(request, files=files, intent_kind=found.kind, **(evidence or {}))
    if found.kind == "plan":
        turn = interview_turn(decisions or {}, confirmed=confirmed)
        return Step(turn.action, turn.reason, turn.question, turn.needs, risk.level)
    if story:
        problem = build_loop.readiness_problem(root, story)
        if problem:
            return Step("blocked", problem, needs="approval", level=risk.level)
    elif risk.level in ("advanced", "critical") or not risk.direct_edit:
        turn = interview_turn(decisions or {}, confirmed=confirmed)
        return Step(turn.action, f"{risk.level} change: plan before editing; {turn.reason}", turn.question, turn.needs, risk.level)
    if missing:
        return Step("authorize", f"this needs your go-ahead: {missing[0]}", needs=missing[0], level=risk.level)
    if it.RELEASE in found.effects:
        return Step("plan", "follow the ship instructions", level=risk.level)
    if not edited:
        return Step("edit", "; ".join(risk.reasons), level=risk.level)
    if verification == "failed":
        if attempts >= MAX_ATTEMPTS:
            return Step("blocked", f"checks failed {attempts} times; the work is kept as it is", needs="person", level=risk.level)
        return Step("edit", "checks failed; fix the cause", level=risk.level)
    if verification != "passed":
        return Step("verify", "run: " + ", ".join(risk.checks), level=risk.level)
    if not reconciled:
        return Step("reconcile", "refresh the graph and record the result", level=risk.level)
    return Step("done", "changed and verified", level=risk.level)


def shipment_status(tag: str, remote: Optional[Dict[str, Any]]) -> str:
    """``queued``, ``failed``, ``published``, ``distribution pending`` or ``unknown``, only from evidence for this tag.

    ``remote`` is what the host read just now: ``{"tag", "run", "release": {"tagName", "isDraft", "publishedAt"},
    "distribution_done"}``. Reading a status never starts or changes a shipment."""
    if not remote or remote.get("tag") != tag:
        return "unknown"
    release = remote.get("release") or {}
    if release.get("tagName") == tag and release.get("isDraft") is False and release.get("publishedAt"):
        return "published" if remote.get("distribution_done") else "distribution pending"
    run = remote.get("run")
    if run in ("failure", "cancelled", "timed_out"):
        return "failed"
    return "queued" if run in ("queued", "in_progress", "waiting", "pending") else "unknown"


def resume(root: Path, request: str = "continue", authorized: Iterable[str] = ()) -> Step:
    """Where to pick up. ``status`` only reads; ``continue`` checks the saved step against the live folder first."""
    found = it.classify(request)
    saved, problem = checkpoint.load(root)
    if found.kind == "stop":
        return Step("paused", "you asked to stop; unfinished work is kept")
    if found.kind != "resume":
        where = f"{saved['task'] or 'a small change'}, next: {saved['next']}" if saved else problem
        return Step("answer", f"read-only: {where}")
    if saved is None:
        if problem != "no checkpoint":
            return Step("ask", problem, question="I cannot trust the saved step. Which work should I continue?")
        stories = next_router.load_stories(root)
        open_ids = [s.id for s in next_router.backlog(stories) if s.has_spec and s.open_tasks]
        if len(open_ids) == 1:
            return Step("edit", f"continue {open_ids[0]}")
        return Step("ask", "several stories are open" if open_ids else "nothing is open",
                    question=f"Which should I continue: {', '.join(open_ids[:3])}?" if open_ids else "What should we work on?")
    live = checkpoint.state_of(root)
    if live["branch"] != saved["branch"]:
        return Step("blocked", f"the saved work is on branch {saved['branch']}, this is {live['branch']}", needs="branch")
    unsure = [f"{o['kind']} {o['key']}" for o in saved["operations"] if o["state"] == "unknown"]
    if unsure:
        return Step("blocked", f"it is not known whether {unsure[0]} happened; check it before anything is repeated",
                    needs="remote state")
    if live["commit"] != saved["commit"] or live["inputs"] != saved["inputs"]:
        return Step("verify", "files changed since the last check, so it is checked again")
    if saved["next"] == "ship":
        if "publish" not in set(authorized):
            return Step("authorize", "publishing needs your go-ahead again", needs="publish")
        return Step("plan", "follow the ship instructions")
    return Step(saved["next"], f"continue {saved['task'] or 'the change'}")


def save_idea(root: Path, request: str) -> Step:
    """Keep a save-for-later request as a proposed idea; no code, story or version changes (DEV-417)."""
    found = it.classify(request)
    if it.BACKLOG not in found.effects:
        return Step("answer", "nothing was saved: that was not a clear request to keep it")
    kept = ideas.capture(root, request)
    return Step("done", f"{'saved' if kept['created'] else 'already saved'} for later as {kept['id']}")


def prerequisite_step(wanted: str, confirmed: Dict[str, Any], **known: Any) -> Step:
    """Say what has to come first, in plain words, or that ``wanted`` can start now (DEV-417)."""
    advice = plan_advice.next_unblocked(wanted, confirmed, **known)
    if advice["decision"]:
        return Step("ask", "the order needs your decision", question=advice["decision"])
    return Step("plan" if advice["blocked"] else "edit", advice["because"], needs=advice["next"])
