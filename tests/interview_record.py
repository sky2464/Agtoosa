"""Interview answers for tests that approve a full spec (DEV-316)."""

from agtoosa.workflow import spec_authoring as sa

ANSWERS = [("Who needs it?", "People who export reports"), ("What is out of scope?", "PDF files")]


DECISIONS = {"Scope": "a CSV export", "Excluded": "PDF files", "Constraints": "admins only",
             "Proof": "a file is written", "Risks": "large tables"}
INTERVIEW = {"interview": ANSWERS, "decisions": DECISIONS}


def record_answers(root, story, pairs=ANSWERS):
    """Write the answers into a spec that was made without them, as an assistant does after the interview."""
    path = sa.find_spec(root, story)
    text = path.read_text(encoding="utf-8")
    lines = "\n".join(f"- **Q{i}**: {q} — **Answer:** {a}" for i, (q, a) in enumerate(pairs, 1))
    head, tail = text.split("### Asked and answered\n\n", 1)
    text = head + "### Asked and answered\n\n" + lines + tail[tail.index("\n\n"):]
    for name, value in DECISIONS.items():
        text = text.replace(f"- **{name}**:\n", f"- **{name}**: {value}\n", 1)
    path.write_text(text, encoding="utf-8")
