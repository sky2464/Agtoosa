"""Checks that every parallel result passes, and the merge of lanes that a person or host built (DEV-340).

The dispatcher and ``agtoosa lane merge`` share the path rules, the clean check environment and the architecture gate
here. A lane is merged in a scratch worktree first. The branch the person has checked out only moves forward to a
commit that was checked as a whole, so a refused lane never touches it.
"""

import fnmatch
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

from agtoosa.core.local_process import command_argv
from agtoosa.core.security import is_sensitive_filename, redact_secrets
from agtoosa.core.untrusted import CREDENTIAL_ENV
from agtoosa.security.maintenance import FRAMEWORK_GLOBS
from agtoosa.workflow import agent_adapters as aa
from agtoosa.workflow import handoff as ho
from agtoosa.workflow import spec_model as sm
from agtoosa.workflow import work_packages as wp
from agtoosa.workflow.hook_guard import PROTECTED_PARTS

# Paths a run may never change: framework files, the plan and specs that record its own result, and gate settings.
PROTECTED_GLOBS = FRAMEWORK_GLOBS + [
    ".agtoosa/**", ".git/**", "docs/specs/**", "docs/plan/**", "docs/Master-Plan.md", "docs/spec-drift.json",
]
GUARDED_FILES = ("dispatch.json", "policy.yml", "policy.yaml", "structure.yml", "evidence.yml", "skills.yml",
                 "maintenance.json")
CHECK_TIMEOUT = 900
TRAILER = "Agtoosa-Lane"

Gate = Callable[..., Tuple[bool, str]]


# ---- shared with the dispatcher -------------------------------------------------------------------

def refused_paths(paths: List[str], owned: List[str], tests_allowed: bool = True) -> List[str]:
    """Why each changed path may not be in a result; empty means all are allowed.

    A dispatched run may also change ``tests/``. A lane may not, so two lanes never edit the same test unnoticed.
    """
    out = []
    for path in paths:
        parts = Path(path).parts
        if any(fnmatch.fnmatch(path, g) for g in PROTECTED_GLOBS) or any(parts[: len(p)] == p for p in PROTECTED_PARTS):
            out.append(f"{path} is protected")
        elif is_sensitive_filename(Path(path)):
            out.append(f"{path} looks like a secret")
        elif owned and not (tests_allowed and path.startswith("tests/")) and not any(wp.owns(p, path) for p in owned):
            out.append(f"{path} is outside the package's files")
    return out


def check_env() -> Dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not CREDENTIAL_ENV.match(k)}
    env.update({"GIT_ALLOW_PROTOCOL": "none", "GIT_TERMINAL_PROMPT": "0"})
    return env


def architecture_gate(worktree: Path, timeout: float,
                      review: Sequence[str] = ("review", "--strict")) -> Tuple[bool, str]:
    """``graph build`` then ``review`` (by default ``review --strict``) with the dispatcher's own code, never the copy under test."""
    home = str(Path(__file__).resolve().parents[2])
    boot = f"import sys; sys.path.insert(0, {home!r}); from agtoosa.cli.main import main; sys.exit(main())"
    output = ""
    for args in (["graph", "build"], list(review)):
        code, out, timed_out = aa.bounded_run([sys.executable, "-I", "-c", boot, *args], worktree, check_env(), timeout)
        output += out
        if code != 0 or timed_out:
            return False, f"architecture gate failed at '{' '.join(args)}'\n{last_lines(out, 30)}"
    return True, last_lines(output, 5)


def last_lines(text: str, lines: int = 15) -> str:
    return redact_secrets("\n".join(text.strip().splitlines()[-lines:]))[-4000:]


def local_settings(root: Path, worktree: Path) -> None:
    """Give a worktree the same gate settings as the main checkout, and nothing a run left behind.

    Files the repository itself tracks under ``.agtoosa/`` stay as committed.
    """
    target = worktree / ".agtoosa"
    if target.is_symlink():
        target.unlink()
    wp._git(worktree, "clean", "-ffdxq", "--", ".agtoosa")
    tracked = set(wp._git(worktree, "ls-files", "--", ".agtoosa").stdout.splitlines())
    if tracked:
        wp._git(worktree, "checkout", "-q", "--", ".agtoosa")
    target.mkdir(exist_ok=True)
    sources = [root / ".agtoosa" / n for n in GUARDED_FILES if n not in ("dispatch.json", "maintenance.json")]
    sources += sorted((root / ".agtoosa" / "overrides").rglob("*"))
    for source in sources:
        rel = source.relative_to(root)
        if source.is_file() and rel.as_posix() not in tracked:
            (worktree / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, worktree / rel)


# ---- lanes ----------------------------------------------------------------------------------------

def _branch(story: str, package: str) -> str:
    return f"agtoosa/lane/{wp.lane_name(story, package)}"


def _exists(root: Path, story: str, package: str) -> bool:
    return wp._git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{_branch(story, package)}").returncode == 0


def committed_spec(root: Path, story: str) -> Dict[str, Any]:
    """The story's spec, which must be committed: its commands are run, and lanes start from the last commit."""
    spec = sm.read(root, story)
    if wp._git(root, "ls-files", "--error-unmatch", spec["path"]).returncode \
            or wp._git(root, "status", "--porcelain", "--", spec["path"]).stdout.strip():
        raise wp.LaneError(f"commit {spec['path']} first: lanes start from committed files")
    if not spec["packages"]:
        raise wp.LaneError(f"{story} has no work packages (add a '## Work Packages' section)")
    return spec


def merged_packages(root: Path, story: str) -> List[str]:
    """Packages this branch already has. A lane with commits made after its merge counts as open again."""
    found = wp._git(root, "log", f"--grep=^{TRAILER}: {story}:", f"--format=%(trailers:key={TRAILER},valueonly)").stdout.split()
    names = dict.fromkeys(entry.split(":", 1)[1] for entry in found if entry.startswith(story + ":"))
    return [n for n in names if not _exists(root, story, n)
            or wp._git(root, "merge-base", "--is-ancestor", _branch(story, n), "HEAD").returncode == 0]


def _all_waves(root: Path, packages: List[Dict[str, Any]]) -> Tuple[List[List[str]], List[Dict[str, Any]]]:
    errors = wp.validate(packages)
    if errors:
        raise wp.LaneError("; ".join(errors))
    snapshot = wp.graph_snapshot(root)
    issues = wp.parallel_issues(packages, *snapshot) if snapshot else []
    return wp.waves(packages, issues), issues


def open_wave(root: Path, story: str) -> Dict[str, Any]:
    """Create the lanes of the next unmerged wave, each with a handoff pack beside it."""
    reason = wp.fallback_reason(root)
    if reason:
        return {"fallback": wp.run_sequentially(root, story, reason), "wave": 0, "lanes": [], "issues": []}
    spec = committed_spec(root, story)
    levels, issues = _all_waves(root, spec["packages"])
    done = merged_packages(root, story)
    packages = {p["id"]: p for p in spec["packages"]}
    out: Dict[str, Any] = {"fallback": None, "wave": 0, "of": len(levels), "lanes": [], "issues": issues}
    for number, level in enumerate(levels, 1):
        todo = [i for i in level if i not in done]
        if not todo:
            continue
        out["wave"] = number
        packs = {i: ho.lane_pack(root, spec, packages[i], wp.sensitive_files(root)) for i in todo}
        for i in todo:
            started = time.monotonic()
            path = root / wp.LANES / wp.lane_name(story, i)
            created = not path.exists()
            if created:
                wp.create(root, story, i)
            pack = path.with_name(path.name + ".handoff.md")
            pack.write_text(packs[i], encoding="utf-8")
            why = [x["reason"] for x in issues if i in x["packages"]]
            wp.write_log(root, {"story": story, "package": i, "wave": number, "status": "open", "reason": "; ".join(why),
                                "seconds": round(time.monotonic() - started, 1)})
            out["lanes"].append({"package": i, "path": path.relative_to(root).as_posix(), "created": created,
                                 "pack": pack.relative_to(root).as_posix()})
        break
    return out


def _review_result(root: Path, story: str, package: Dict[str, Any], commands: List[str], tree: Path,
                   timeout: float, gate: Gate) -> str:
    """Judge one lane and, when it passes, move the checked-out branch to it. Returns why it was refused."""
    name = wp.lane_name(story, package["id"])
    lane, branch = root / wp.LANES / name, _branch(story, package["id"])
    if lane.is_dir():
        if wp._git(lane, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != branch:
            return f"its worktree is not on {branch}"
        if wp._git(lane, "status", "--porcelain").stdout.strip():
            return f"{lane.relative_to(root).as_posix()} has uncommitted changes"
    head = wp._git(root, "rev-parse", "HEAD").stdout.strip()
    tip = wp._git(root, "rev-parse", f"refs/heads/{branch}").stdout.strip()
    base = wp._git(root, "merge-base", head, tip).stdout.strip()
    listed = wp._git(root, "diff", "--raw", "--no-abbrev", "--no-renames", "-z", base, tip)
    if not base or listed.returncode != 0:
        return "its changes could not be read"
    fields = listed.stdout.split("\0")
    changes = list(zip(fields[1::2], fields[::2]))
    if not changes:
        return "it has no committed changes"
    refused = refused_paths([path for path, _ in changes], package["files"], tests_allowed=False)
    refused += [f"{path} is a symbolic link" for path, info in changes if info.split()[1] == "120000"]
    if refused:
        return "; ".join(refused[:5])
    if not commands:
        return "it has no verification command; add one to its row or a '## Verify' section to the spec"

    if tree.exists():
        wp._git(root, "worktree", "remove", "--force", str(tree))
        shutil.rmtree(tree, ignore_errors=True)
    wp._git(root, "worktree", "prune")
    added = wp._git(root, "worktree", "add", "--detach", str(tree), head)
    if added.returncode != 0:
        return "no worktree to check it in: " + last_lines(added.stderr, 1)
    try:
        merged = wp._git(tree, "merge", "--no-ff", "-m", f"merge lane {name}", "-m", f"{TRAILER}: {story}:{package['id']}", tip)
        if merged.returncode != 0:
            return "it could not be merged with the work before it: " + last_lines(merged.stdout + merged.stderr, 3)
        candidate = wp._git(tree, "rev-parse", "HEAD").stdout.strip()
        local_settings(root, tree)
        # The gate goes first, so that nothing the tests write can reach it.
        passed, detail = gate(tree, timeout, ("ci", "review", "--strict", "--base-ref", head))
        if not passed:
            return detail
        for command in commands:
            code, output, timed_out = aa.bounded_run(command_argv(command), tree, check_env(), timeout)
            if code != 0 or timed_out:
                state = f"ran longer than {timeout:g} s" if timed_out else f"failed (exit {code})"
                return f"verification `{redact_secrets(command)}` {state}\n{last_lines(output)}"
        moved = wp._git(root, "merge", "--ff-only", candidate)
        return "" if moved.returncode == 0 else "the main tree could not move to it: " + last_lines(moved.stderr, 3)
    finally:
        wp._git(root, "worktree", "remove", "--force", str(tree))


def _drop_lane(root: Path, story: str, package: str) -> None:
    path = root / wp.LANES / wp.lane_name(story, package)
    wp._git(root, "worktree", "remove", "--force", str(path))
    wp._git(root, "branch", "-D", _branch(story, package))
    path.with_name(path.name + ".handoff.md").unlink(missing_ok=True)


def merge(root: Path, story: str, cleanup: bool = False, timeout: float = CHECK_TIMEOUT,
          gate: Gate = architecture_gate) -> Dict[str, List[str]]:
    """Merge the lanes that pass, wave by wave, into the checked-out branch. A refusal stops the waves after it."""
    if wp.uncommitted(root):
        raise wp.LaneError("the working tree has uncommitted changes; commit or stash first")
    spec = committed_spec(root, story)
    levels, _ = _all_waves(root, spec["packages"])
    packages = {p["id"]: p for p in spec["packages"]}
    before = merged_packages(root, story)
    merged: List[str] = []
    refused: List[str] = []
    tree = root / wp.LANES / f"{story.lower()}-merge"
    for number, level in enumerate(levels, 1):
        todo = [i for i in level if i not in before]
        missing = [i for i in todo if not _exists(root, story, i)]
        for i in todo:
            if i in missing:
                continue
            started = time.monotonic()
            reason = _review_result(root, story, packages[i], packages[i].get("verification") or spec["verify"], tree, timeout, gate)
            wp.write_log(root, {"story": story, "package": i, "wave": number, "lane": wp.lane_name(story, i), "action": "merge",
                                "status": "refused" if reason else "merged", "reason": redact_secrets(reason).split("\n")[0][:300],
                                "seconds": round(time.monotonic() - started, 1)})
            if reason:
                refused.append(f"{i} was refused and its lane kept: {reason}")
                continue
            merged.append(i)
        if refused:
            raise wp.LaneError("; ".join(refused) + f"\nMerged so far: {', '.join(before + merged) or 'nothing'}")
        if missing:
            if not merged:
                raise wp.LaneError(f"no lane for {', '.join(missing)}; run `agtoosa lane create {story}` first")
            break
    if cleanup:
        for i in before + merged:
            _drop_lane(root, story, i)
    landed = before + merged
    return {"merged": merged, "waiting": [p["id"] for p in spec["packages"] if p["id"] not in landed]}
