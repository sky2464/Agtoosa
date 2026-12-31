"""Opt-in queue runner. Only trusted operator tooling can attest or publish."""

import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path

from agtoosa.core import evidence
from agtoosa.core.local_process import command_argv
from agtoosa.core.security import redact_secrets
from agtoosa.security import approvals
from agtoosa.workflow import (
    agent_adapters, autonomy, delivery_verdict, dispatch, lane_gate, next_router,
    plan_sync, release_plan, ship_phase, spec_model, work_packages,
)


class Driver:
    """Bind a run to an operator-specified executable outside the checkout."""

    def __init__(self, root, path):
        if not path or not Path(path).is_absolute():
            raise ValueError("Specify an absolute --delivery-driver outside the workspace")
        self.path = Path(path).resolve(strict=True)
        if self.path.is_relative_to(root) or not self.path.is_file() or not os.access(self.path, os.X_OK):
            raise ValueError("Delivery driver must be executable and outside the workspace")
        self.identity = self.digest()

    def digest(self):
        return hashlib.sha256(os.fsencode(self.path) + b"\0" + self.path.read_bytes()).hexdigest()

    def __call__(self, action, cwd, state):
        if self.digest() != self.identity:
            raise ValueError("Delivery driver changed")
        env = lane_gate.check_env()
        if action == "publish":
            env["GIT_ALLOW_PROTOCOL"] = "https:ssh"
        env.pop("PYTHONPATH", None)
        env["PYTHONSAFEPATH"] = "1"
        code, output, timeout = agent_adapters.bounded_run(
            [str(self.path), action], cwd, env, 900, json.dumps(state))
        if code or timeout:
            raise ValueError(f"Delivery driver failed at {action}")
        result = json.loads(output)
        if not isinstance(result, dict):
            raise ValueError("Expected a JSON object from delivery driver")
        return result


def choose(queue, done):
    for item in queue:
        if item.has_spec and set(item.depends_on) <= done:
            return item
    raise ValueError("No eligible story: missing spec, dependency or cycle")


def _git(root, *args):
    return dispatch._must(root, *args).strip()


def _clean(root, revision, branch):
    if (_git(root, "symbolic-ref", "HEAD") != branch or _git(root, "rev-parse", "HEAD") != revision
            or _git(root, "status", "--porcelain")):
        raise ValueError("Branch, revision or working tree changed")


def _require(root, run, story, *actions):
    for action in actions:
        if not autonomy.allowed(root, action, story=story, run=run):
            raise ValueError(f"Run paused, stopped or missing permission: {action}")


def _verify(driver, tree, state):
    evidence = driver("verify", tree, state)
    if not state["builders"]:
        raise ValueError("No verified builder identities")
    for builder in state["builders"]:
        verdict = delivery_verdict.verify_delivery(state["story"], state["revision"], state["criteria"],
                                                   builder, evidence)
        if not verdict.passed:
            raise ValueError("Delivery blocked: " + "; ".join(verdict.reasons))


def _save(root, run, state, stage):
    state["stage"] = stage
    autonomy.save_checkpoint(root, state, run=run)


def _approval(root, tree, state):
    archived = tree / "docs/archive/specs" / state["spec"]
    if not approvals.spec_signature(root, state["story"], archived).check.valid:
        raise ValueError("Signed approval revoked or changed")


def integrate(root, state, run, driver):
    """Recheck policy and exact heads after slow checks, including on recovery."""
    story, revision, version = state["story"], state["revision"], state["version"]
    tree = root / work_packages.LANES / f"{story.lower()}-story"
    grants = ("integrate", "publish") if version else ("integrate",)
    _require(root, run, story, *grants)
    if state["stage"] == "candidate":
        current = _git(root, "rev-parse", "HEAD")
        if current not in (state["base"], revision):
            raise ValueError("Destination changed")
        _clean(root, current, state["branch"])
        _clean(tree, revision, f"refs/heads/agtoosa/story/{story}")
        _git(tree, "merge-base", "--is-ancestor", state["base"], revision)
        _approval(root, tree, state)
        _verify(driver, tree, state)
        _clean(tree, revision, f"refs/heads/agtoosa/story/{story}")
        _clean(root, current, state["branch"])
        _approval(root, tree, state)
        _require(root, run, story, *grants)
        if current != revision:
            _git(root, "merge", "--ff-only", revision)
        _clean(root, revision, state["branch"])
        _save(root, run, state, "integrated")
    if version and state["stage"] == "integrated":
        _clean(root, revision, state["branch"])
        _verify(driver, root, state)
        _clean(root, revision, state["branch"])
        _approval(root, root, state)
        _require(root, run, story, *grants)
        _save(root, run, state, "publishing")
        receipt = driver("publish", root, state)
        _clean(root, revision, state["branch"])
        if (receipt.get("published") is not True or receipt.get("revision") != revision
                or receipt.get("version") != version):
            raise ValueError("Publication not confirmed; reconcile before another run")
        _save(root, run, state, "released")


def _prove(root, tree, story, criteria, commands, head, run):
    """Record real checks, not the model's summary, against the branch spec."""
    text = evidence._spec_path(tree, story).read_text(encoding="utf-8")
    for criterion in criteria:
        _require(root, run, story, "autonomous")
        argv = command_argv(commands[criterion])
        code, output, timeout = agent_adapters.bounded_run(argv, tree, lane_gate.check_env(), 900)
        entry = dict(criterion=criterion, kind="run", files={}, command=redact_secrets(" ".join(argv)),
                     exit_code=124 if timeout else code, tail=redact_secrets(output)[-400:],
                     spec=evidence.spec_fingerprint(text), at=evidence._now(), revision=head)
        evidence._append(tree, story, entry)
        if code or timeout:
            raise ValueError(f"{story} {criterion} failed the acceptance command")
        _clean(tree, head, f"refs/heads/agtoosa/story/{story}")


def _candidate(root, item, state, run, driver, options):
    story = item.id
    _require(root, run, story, "autonomous")
    if state["until"] == "release":
        _require(root, run, story, "integrate", "publish")
    spec = spec_model.read(root, story)
    path = root / spec["path"]
    if not approvals.spec_signature(root, story, path).check.valid or not spec["acs"]:
        raise ValueError(f"{story} needs signed approval and acceptance criteria")
    config = root / dispatch.CONFIG
    if config.resolve() != config:
        raise ValueError("Do not symlink the dispatch configuration")
    settings = dispatch.load_config(root)
    if not settings.get("providers"):
        raise ValueError("Verified delivery requires local routed provider configuration")
    criteria = [ac["id"] for ac in spec["acs"]]
    tests = settings.get("acceptance_commands", {})
    commands = tests.get(story, {}) if isinstance(tests, dict) else {}
    if len(criteria) == 1 and not commands:
        commands = {criteria[0]: options.get("test_command") or settings.get("test_command")}
    if not isinstance(commands, dict) or not all(isinstance(commands.get(c), str) and command_argv(commands[c])
                                                  for c in criteria):
        raise ValueError(f"Configure acceptance_commands for each criterion of {story}")
    base = _git(root, "rev-parse", "HEAD")
    _clean(root, base, state["branch"])
    result = dispatch.auto(root, story, **options)
    if result["needs_human"] or not result.get("builders"):
        raise ValueError(f"{story} not ready; inspect dispatch evidence and retry within policy")
    _require(root, run, story, "autonomous")
    tree = root / work_packages.LANES / f"{story.lower()}-story"
    head = _git(tree, "rev-parse", "HEAD")
    _clean(tree, head, f"refs/heads/agtoosa/story/{story}")
    _git(tree, "merge-base", "--is-ancestor", base, head)
    _prove(root, tree, story, criteria, commands, head, run)
    blockers = [r["message"] for r in ship_phase.readiness(tree, story) if r["severity"] == "critical"]
    if blockers:
        raise ValueError("; ".join(blockers))
    state.update(story=story, spec=path.name, base=base, revision=head, version="", builders=result["builders"],
                 criteria=criteria)
    _save(root, run, state, "preparing")
    shipped = ship_phase.release(tree, story)
    paths = {spec["path"], shipped["archived_to"], shipped["changelog"]}
    if shipped["sbom"]:
        paths.add(shipped["sbom"])
    if (tree / release_plan.PLAN).is_file():
        paths.add(release_plan.PLAN.as_posix())
    if (tree / "docs/plan/plan.json").is_file():
        plan_sync.sync(tree, "verified-loop")
        paths.add("docs/plan/plan.json")
    if state["until"] == "release":
        version = release_plan.finished_version(tree)
        if version:
            _require(root, run, story, "integrate", "publish")
            state["version"] = version
            paths.update(release_plan.manifests(tree))
            if (tree / "uv.lock").is_file():
                paths.add("uv.lock")
            driver("prepare", tree, state)
            if release_plan.readiness(tree, version):
                raise ValueError("Resolve version readiness warnings before publication")
            release_plan.close_version(tree, version)
    _clean(root, base, state["branch"])
    _require(root, run, story, "autonomous")
    if _git(tree, "rev-parse", "HEAD") != head:
        raise ValueError("Preparation changed HEAD")
    _git(tree, "add", "-A", "--", *sorted(paths))
    staged = set(_git(tree, "diff", "--cached", "--name-only", "--no-renames", "-z").rstrip("\0").split("\0"))
    if not staged <= paths or _git(tree, "diff", "--name-only") or _git(tree, "ls-files", "--others", "--exclude-standard"):
        raise ValueError("Unexpected changes during delivery preparation")
    _git(tree, "commit", "-m", f"chore({story}): record verified delivery candidate")
    state["revision"] = _git(tree, "rev-parse", "HEAD")
    _save(root, run, state, "candidate")


@contextmanager
def _exclusive(root):
    # The dispatch lock protects a single build, not verification or publication.
    directory = dispatch._git_dir(root)
    lock = directory / "agtoosa-delivery.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("Delivery lock held; check for an interrupted run") from None
    try:
        yield
    finally:
        lock.rmdir()


def run_queue(root, until, path, *, run="default", limit=10, **options):
    root = Path(root).resolve()
    if until not in ("release", "backlog-empty") or not 1 <= limit <= 100:
        raise ValueError("Specify a delivery target and a limit from 1 to 100")
    driver = Driver(root, path)
    with _exclusive(root):
        binding = dict(branch=_git(root, "symbolic-ref", "HEAD"), until=until, driver=driver.identity)
        state = autonomy.load_checkpoint(root, run=run) or dict(binding, stage="start")
        if any(state.get(k) != v for k, v in binding.items()):
            raise ValueError("Checkpoint target, branch or driver changed; use a new run ID")
        if state["stage"] not in {"start", "candidate", "integrated", "released"}:
            raise ValueError("Interrupted preparation or publication; reconcile manually before continuing")
        count = 0
        while True:
            if state["stage"] == "released":
                _clean(root, state["revision"], state["branch"])
                return {"status": "released", "version": state["version"], "revision": state["revision"]}
            if state["stage"] == "candidate" or (state["stage"] == "integrated" and state["version"]):
                integrate(root, state, run, driver)
                count += 1
                continue
            _clean(root, state.get("revision") or _git(root, "rev-parse", "HEAD"), state["branch"])
            stories = next_router.load_stories(root)
            queue = next_router.backlog(stories)
            records = release_plan.stories(root)
            if until == "release":
                planned = release_plan.planned(root)
                if not planned or release_plan.finished_version(root):
                    raise ValueError("No open release to build; reconcile existing release work before dispatch")
                queue = [s for s in queue if records.get(s.id, {}).get("target") == planned[0]]
            if not queue:
                unarchived = any(not v["archived"] and v["done"] and v["target"] in release_plan.planned(root)
                                 for v in records.values())
                if until == "release" or unarchived or next_router.finished_in_queue(stories):
                    raise ValueError("No eligible work; release or unarchived work needs attention")
                return {"status": "backlog-empty", "integrated": count}
            if count >= limit:
                return {"status": "limit reached", "integrated": count}
            done = {k for k, v in records.items() if v["done"]}
            item = choose(queue, done)
            _candidate(root, item, state, run, driver, options)
