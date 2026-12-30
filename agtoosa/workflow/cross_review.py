"""Second-model review: a redacted prompt to hand to another model, and its answer as evidence (DEV-334).

Agtoosa makes no model call. A person or their AI tool sends the prompt and saves the reply to a
file. The reply is stored as untrusted text in ``.agtoosa/evidence/cross-review.jsonl``. It proves
no acceptance criterion and changes no verdict.
"""

import hashlib
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from agtoosa import __version__
from agtoosa.core import evidence as ev
from agtoosa.core import untrusted as ut
from agtoosa.core.security import is_safe_path, is_sensitive_filename, redact_secrets

LEDGER = "cross-review"
MAX_DIFF = 200_000
MAX_FILE = 100_000
MAX_RESULT = 100_000
GIT_SECONDS = 60

ASK = """You are the independent reviewer of a code change that another model or session wrote.
Work read-only: do not edit files, run git commands that change state, or approve anything.
Judge the change below against the acceptance criteria, if any are given. Look for bugs, security
problems, missing tests and criteria that are not met. Say so plainly when you find nothing."""

ANSWER = """Answer in this shape:

Reviewer: <model and tool>
Verdict: no findings | findings
Findings:
- [critical|high|medium|low] <file>:<line> <what is wrong> -> <what to do>
Criteria not met: <ids or none>
Not checked: <what you could not judge from this prompt>"""


class CrossReviewError(ValueError):
    pass


def _git(root: Path, *argv: str) -> str:
    try:
        res = subprocess.run(["git", *argv], cwd=root, capture_output=True, timeout=GIT_SECONDS)
    except (OSError, subprocess.SubprocessError) as exc:
        raise CrossReviewError(f"git did not finish ({type(exc).__name__})") from exc
    if res.returncode != 0:
        raise CrossReviewError("git could not read this change; is this a Git repository with a commit?")
    return res.stdout.decode("utf-8", errors="replace")


def _start_point(root: Path, base_ref: str) -> str:
    if not base_ref:
        return "HEAD"
    if base_ref.startswith("-"):
        raise CrossReviewError(f"'{base_ref}' is not a branch or commit")
    try:
        return _git(root, "merge-base", base_ref, "HEAD").strip()
    except CrossReviewError as exc:
        raise CrossReviewError(f"'{base_ref}' and this branch have no shared commit here; fetch it first") from exc


def _new_file(root: Path, rel: str) -> str:
    path = root / rel
    if path.is_symlink() or not path.is_file() or not is_safe_path(path, root):
        return f"new file {rel} (not shown: not a regular file)\n"
    if path.stat().st_size > MAX_FILE:
        return f"new file {rel} (not shown: larger than {MAX_FILE} bytes)\n"
    raw = path.read_bytes()
    if b"\0" in raw:
        return f"new file {rel} (not shown: binary)\n"
    return f"new file {rel}\n" + "".join(f"+{line}\n" for line in raw.decode("utf-8", errors="replace").splitlines())


def _change(root: Path, base_ref: str) -> Dict[str, Any]:
    """The diff to review plus untracked files. Files with secret-bearing names are left out and named."""
    start = _start_point(root, base_ref)
    tracked = [n for n in _git(root, "diff", "--no-renames", "--relative", "--name-only", "-z", start).split("\0") if n]
    fresh = [n for n in _git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0")
             if n and not n.startswith(".agtoosa/")]
    hidden = sorted(n for n in tracked + fresh if is_sensitive_filename(Path(n)))
    skip = [f":(exclude,literal){n}" for n in tracked if n in hidden]
    text = ""
    if set(tracked) - set(hidden):
        text = _git(root, "diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "--relative", start,
                    "--", ".", *skip)
    text += "".join(_new_file(root, n) for n in fresh if n not in hidden)
    return {"files": sorted(set(tracked + fresh) - set(hidden)), "hidden": hidden, "text": text}


def _criteria(root: Path, story: str) -> List[Dict[str, str]]:
    if not story:
        return []
    try:
        return ev.obligations(root, story)
    except ev.EvidenceError as exc:
        raise CrossReviewError(str(exc)) from exc


def build_prompt(root: Path, base_ref: str = "", story: str = "") -> Dict[str, Any]:
    """The full review prompt. Secrets are redacted before the text is cut to size."""
    criteria = _criteria(root, story)
    change = _change(root, base_ref)
    if not change["files"]:
        raise CrossReviewError("nothing to review: no changed files"
                               + (f" (left out: {', '.join(change['hidden'])})" if change["hidden"] else "")
                               + ("" if base_ref else "; use --diff origin/main for committed work"))
    clean = redact_secrets(change["text"])
    cut = len(clean) > MAX_DIFF
    parts = [ASK]
    if criteria:
        wanted = "\n".join(f"- {c['id']}: {c['text']}" for c in criteria)
        parts.append(f"Acceptance criteria of {story}:\n\n" + ut.quote_for_prompt("criteria", redact_secrets(wanted), 20_000, "the spec"))
    parts.append("The change:\n\n" + ut.quote_for_prompt("diff", clean, MAX_DIFF, "the change under review"))
    if cut:
        parts.append(f"The change is longer than {MAX_DIFF} characters and was cut. Say that your review is partial.")
    if change["hidden"]:
        names = ", ".join(ut.label(n) for n in change["hidden"])
        parts.append(f"Left out because the file names suggest secrets: {names}")
    parts.append(ANSWER)
    prompt = "\n\n".join(parts) + "\n"
    return {"story": story, "files": change["files"], "left_out": change["hidden"], "cut": cut,
            "sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(), "prompt": prompt}


def record_answer(root: Path, file: Path, base_ref: str = "", story: str = "") -> Dict[str, Any]:
    """Store the other model's reply as one evidence row of untrusted, redacted text."""
    _criteria(root, story)
    try:
        with file.open("rb") as fh:
            raw = fh.read(MAX_RESULT + 1)
    except OSError as exc:
        raise CrossReviewError(f"cannot read {file} ({type(exc).__name__})") from exc
    if len(raw) > MAX_RESULT:
        raise CrossReviewError(f"{file} is larger than {MAX_RESULT} bytes; keep only the review itself")
    try:
        text = ut.CONTROL.sub("", redact_secrets(raw.decode("utf-8"))).strip()
    except UnicodeDecodeError as exc:
        raise CrossReviewError(f"{file} is not UTF-8 text") from exc
    if not text:
        raise CrossReviewError(f"{file} is empty")
    try:
        inputs = build_prompt(root, base_ref, story)["sha256"]
    except CrossReviewError:
        inputs = None  # the change may be committed or gone by the time the reply comes back
    entry = {"kind": "review", "story": story, "untrusted": True, "text": text, "engine": __version__,
             "signals": ut.injection_signals(text), "sha256": hashlib.sha256(raw).hexdigest(), "prompt_sha256": inputs,
             "at": ev._now()}
    ev._append(root, LEDGER, entry)
    return {**entry, "ledger": (ev.EVIDENCE_DIR / f"{LEDGER}.jsonl").as_posix()}
