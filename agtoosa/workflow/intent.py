"""What an ordinary request asks for, and what it allows (DEV-409).

A pure function of the text: no model, no files, no network. It only ever narrows: anything it cannot read as
a clear instruction stays read-only. The host assistant still does the understanding; this is the floor that
stops a question, a quoted command or a negated one from turning into an edit or a release.
"""

import re
from dataclasses import asdict, dataclass
from typing import Any, Dict, Tuple

READ, BACKLOG, PLAN, EDIT, RELEASE = "read", "write_backlog", "write_plan", "edit", "release"
MAX_CHARS = 2000

EDIT_VERBS = (r"add|fix|change|make|remove|update|rename|create|build|implement|improve|refactor|replace|delete|move|"
              r"support|optimi[sz]e|speed up|turn|hide|show|write|set up|migrate|upgrade|install|connect|let(?= \w+ )")
LEAD = r"^(?:(?:ok|okay|now|also|then|so|and|great|yes|please|kindly)[,.!]?\s+)*(?:(?:can|could|would|will) you\s+(?:please\s+)?|" \
       r"let'?s\s+|let us\s+|i (?:want|need|would like)(?: you)? to\s+|i'?d like(?: you)? to\s+|go ahead and\s+|just\s+)?(?:please\s+)?"
QUOTED = re.compile(r"\"[^\"]*\"|“[^”]*”|`[^`]*`|(?<![a-z])'[^']*'(?![a-z])", re.IGNORECASE)
STOP = re.compile(r"^(?:please\s+)?(?:stop|cancel|abort|halt|pause|wait|hold on|never ?mind)(?:[.!,]|$|\s+(?:it|that|this|"
                  r"everything|now|work|building|the (?:work|build|release))\b|\s+\w+ing\b)")
NEGATED = re.compile(r"\b(?:do not|don'?t|never|no need to|not yet|without (?:changing|building|editing))\b")
SAVE = re.compile(r"\b(?:save|note|record|capture|park|remember|add|put|keep)\b.*\b(?:for later|later|backlog|roadmap|idea list|"
                  r"ideas|master ?plan|someday)\b")
MUSING = re.compile(r"\b(?:maybe|someday|i wonder|what if|brainstorm\w*|just (?:thinking|an idea)|thinking about|not sure (?:if|whether))\b|"
                    r"^(?:let'?s\s+)?(?:discuss|talk about|brainstorm)\b|^(?:could|should|might) we\b")
PLANNING = re.compile(LEAD + r"(?:plan|design|spec|write (?:a |the )?spec|draft (?:a |the )?(?:spec|plan))\b")
STATUS = re.compile(r"\b(?:status|progress|what'?s left|what is left|what'?s next|what next|where (?:are we|was i)|what were we|"
                    r"did it (?:publish|release|ship|deploy)|is it (?:published|released|deployed|live))\b")
RESUME = re.compile(r"^(?:ok\s+|please\s+)?(?:continue|resume|keep going|carry on|go on|pick up)\b")
QUESTION = re.compile(r"^(?:how|what|why|when|where|who|which|is|are|am|was|were|do|does|did|can|could|should|would|will|has|have|"
                      r"explain|tell me|show me how|walk me through)\b")
REQUEST_QUESTION = re.compile(r"^(?:can|could|would|will) you\s+(?:please\s+)?(?:" + EDIT_VERBS + r")\b")
SHIP = re.compile(LEAD + r"(?:release|ship|publish|deploy)(?:\s+(?:it|this|everything|all|now|the (?:new )?(?:version|release)|"
                  r"this (?:version|release)|(?:version\s+)?v?\d+\.\d+(?:\.\d+)?))?(?:\s+now|\s+please)?[.!]*$")
EDIT_REQUEST = re.compile(LEAD + r"(?:" + EDIT_VERBS + r")\b")
BROKEN = re.compile(r"\b(?:doesn'?t work|does not work|is broken|isn'?t working|not working|crash(?:es|ing)?|throws an error|fails? to)\b")
VAGUE_TARGET = re.compile(LEAD + r"(?:" + EDIT_VERBS + r")\s+(?:it|this|that|them|things?|stuff)?\s*(?:better|faster|nicer|good)?[.!]*$")


@dataclass(frozen=True)
class Intent:
    kind: str  # edit, idea, save, plan, question, status, resume, ship, stop, unclear
    target: str
    effects: Tuple[str, ...]
    reason: str
    uncertain: bool = False
    question: str = ""  # the one clarification to ask, when uncertain

    def to_dict(self) -> Dict[str, Any]:
        return {**asdict(self), "effects": list(self.effects)}


def _target(text: str) -> str:
    rest = re.sub(LEAD + r"(?:(?:" + EDIT_VERBS + r"|save|plan|design|spec|release|ship|publish|deploy)\b)?\s*", "", text, count=1)
    return rest.strip(" .!?")[:120]


def classify(text: str) -> Intent:
    """The narrowest reading of ``text`` that the words support."""
    raw = " ".join(str(text or "").split())[:MAX_CHARS]
    low = " ".join(QUOTED.sub(" ", raw.replace("’", "'")).lower().split())
    target = _target(low)

    def result(kind: str, effects: Tuple[str, ...], reason: str, question: str = "") -> Intent:
        return Intent(kind, target, effects, reason, bool(question), question)

    if not low:
        return result("unclear", (READ,), "nothing outside quotation marks" if raw else "empty request",
                      "What would you like me to do?")
    if STOP.search(low):
        return result("stop", (READ,), "explicit stop")
    if SAVE.search(low) and not QUESTION.search(low) and not NEGATED.search(low.split(" for later")[0].split(",")[0]):
        return result("save", (READ, BACKLOG), "asked to keep it for later")
    if NEGATED.search(low):
        return result("idea", (READ,), "the request rules an action out")
    if STATUS.search(low):
        return result("status", (READ,), "asks where things stand")
    if MUSING.search(low):
        return result("idea", (READ,), "thinking aloud, not asking for a change")
    asks = bool(QUESTION.search(low)) or low.endswith("?")
    if asks and not REQUEST_QUESTION.search(low):
        return result("question", (READ,), "a question")
    if PLANNING.search(low):
        return result("plan", (READ, PLAN), "asked for a plan")
    if SHIP.search(low):
        return result("ship", (READ, RELEASE), "direct instruction to release")
    if RESUME.search(low):
        return result("resume", (READ, EDIT), "continue the current work")
    if VAGUE_TARGET.search(low):
        return result("unclear", (READ,), "the target is not named", "What should I change, and what should it do instead?")
    if EDIT_REQUEST.search(low) or BROKEN.search(low):
        return result("edit", (READ, EDIT), "direct request to change the project")
    return result("unclear", (READ,), "no clear instruction", "Do you want me to change something, or to explain it?")
