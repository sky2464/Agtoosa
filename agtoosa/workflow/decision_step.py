"""Decision-focused next step: one decision, at most two options, one recommendation (DEV-219)."""

import re
from pathlib import Path
from typing import Any, Dict, Optional

from agtoosa.workflow import next_router as nr
from agtoosa.workflow import spec_quality as sq

MARKER_TEXT = re.compile(r"open question: (.+)")


def next_decision(root: Path, story_id: Optional[str] = None) -> Dict[str, Any]:
    stories = nr.load_stories(root)
    ids = [story_id] if story_id else [s.id for s in nr.backlog(stories)]
    for sid in ids:
        story = stories.get(sid)
        if story is None or not story.has_spec:
            continue
        open_q = [i for i in sq.clarify(root, sid) if i["severity"] == "must-fix"]
        if open_q:
            m = MARKER_TEXT.search(open_q[0]["issue"])
            q = (m.group(1) if m else open_q[0]["issue"]).strip()[:200]
            return {"story": sid, "kind": "question", "question": q,
                    "options": [{"label": "Answer it now", "consequence": "Edit the spec, delete the marker, then continue to build."},
                                {"label": "Proceed on a stated assumption", "consequence": "Write the assumption into the spec and mark it for review."}],
                    "recommended": 0, "why": "An unanswered question in a spec is the cheapest thing to fix before code exists."}
    d = nr.decide(root)
    if d.phase == "idle" or d.story is None:
        return {"story": None, "kind": "none", "question": "Nothing to decide right now.", "options": [], "recommended": None, "why": d.reason}
    options = [{"label": f"Do the {d.phase} step", "consequence": d.reason}]
    if d.command:
        options[0]["consequence"] += " Run: agtoosa " + " ".join(d.command)
    options.append({"label": "Pick another story", "consequence": "Run `agtoosa next --story DEV-n` for a different one."})
    return {"story": d.story.id, "kind": "step", "question": f"Next for {d.story.id}: {d.phase}?", "options": options, "recommended": 0, "why": d.reason}
