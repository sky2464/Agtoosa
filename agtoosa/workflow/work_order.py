"""One work order for the next task, assembled from the existing engines (DEV-289, AC-1).

The work order joins the next step, its linked criteria, the cited context pack with its certified
ratio, the affected tests from the graph, the role and budget, and the exact completion command.
It is data only: it never contains an approval command and never edits files.
"""

import json
from agtoosa.core import criteria as criterion_reader
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import untrusted
from agtoosa.core.context_compiler import ContextCompiler
from agtoosa.graph.store import GraphStore
from agtoosa.workflow import edit_guard, lean_budget, next_router, roles, spec_model

AC_REF = re.compile(r"\bAC-\d+\b")
PATH_REF = re.compile(r"`([\w./-]+\.[\w]+)`")


class WorkOrderError(ValueError):
    pass


def _store_for(root: Path, store: Optional[GraphStore]) -> Optional[GraphStore]:
    if store is not None:
        return store
    from agtoosa.workflow.project_state import open_store
    return open_store(root)


def _linked_criteria(spec: Dict[str, Any], task_text: str) -> List[Dict[str, str]]:
    refs = set(criterion_reader.REFERENCE.findall(task_text or "")) & {ac["id"] for ac in spec["acs"]}
    picked = [ac for ac in spec["acs"] if not refs or ac["id"] in refs]
    return [{"id": ac["id"], "text": untrusted.sanitize(ac["text"], 4000)} for ac in picked]


def _changed_files(spec: Dict[str, Any], task: Optional[Dict[str, Any]], pack_paths: List[str]) -> List[str]:
    paths: List[str] = []
    task_id = task["id"] if task else ""
    for pkg in spec.get("packages", []):
        if not pkg.get("tasks") or task_id in pkg["tasks"]:
            paths.extend(f for f in pkg.get("files", []) if "*" not in f)
    if task:
        paths.extend(PATH_REF.findall(task["text"]))
    paths.extend(pack_paths)
    if not paths and task is None:
        for pkg in spec.get("packages", []):
            paths.extend(f for f in pkg.get("files", []) if "*" not in f)
    # A test file that verifies a symbol is a found test, not a changed source file to verify.
    plain = [p for p in paths if p and not (p.startswith("tests/") or "/tests/" in p)]
    return sorted(dict.fromkeys(plain))


def _context(root: Path, story: str, store: Optional[GraphStore]) -> Dict[str, Any]:
    state: Dict[str, Any] = {"target": story, "pack": None, "tokens": None, "certified_ratio": None,
                             "compiled": False, "paths": []}
    if store is None:
        return state
    compiler = ContextCompiler(store, root)
    pack = compiler.compile_context(story)
    if not pack:
        return state
    report = compiler.last_report or {}
    ratio = report.get("certified_ratio")
    state.update({
        "pack": pack,
        "tokens": lean_budget.tokens(pack),
        "certified_ratio": float(ratio) if report.get("selected_count") and ratio is not None else None,
        "compiled": True,
        "paths": sorted({i["citation"]["path"] for i in compiler.last_items if i.get("citation", {}).get("path")}),
    })
    return state


def _affected_tests(store: Optional[GraphStore], changed: List[str]) -> List[Dict[str, str]]:
    if store is None or not changed:
        return []
    return edit_guard.select_tests(store.get_all_nodes(), store.get_all_edges(), changed)


def _completion_command(story: str, tests: List[Dict[str, str]], spec: Dict[str, Any]) -> str:
    if tests:
        command = "pytest " + " ".join(t["path"] for t in tests)
    elif spec.get("verify"):
        command = spec["verify"][0]
    else:
        command = "pytest -q"
    return f'agtoosa build {story} --done --test "{command}"'


def _estimate(order: Dict[str, Any]) -> int:
    return lean_budget.tokens(json.dumps(order, sort_keys=True))


def _drop(order: Dict[str, Any], section: str, item: str, tokens: Optional[int]) -> None:
    order["budget"]["excluded"].append({
        "section": section,
        "item": item,
        "reason": "over the slice budget",
        "tokens": tokens,
    })


def _fit_to_budget(order: Dict[str, Any], limit: int) -> Dict[str, Any]:
    """Drop the least critical optional parts until the whole work order fits the slice budget."""
    order["budget"]["excluded"] = []
    order["budget"]["used_tokens"] = 0
    while _estimate(order) > limit:
        context = order["context"]
        if context.get("pack"):
            _drop(order, "context", str(context.get("target") or "pack"), context.get("tokens"))
            context.update(pack=None, tokens=None, certified_ratio=None, compiled=False)
            continue
        if order["tests"]:
            test = order["tests"].pop()
            _drop(order, "tests", test["path"], lean_budget.tokens(json.dumps(test, sort_keys=True)))
            continue
        if order["criteria"]:
            criterion = order["criteria"].pop()
            _drop(order, "criteria", criterion["id"], lean_budget.tokens(json.dumps(criterion, sort_keys=True)))
            continue
        if order.get("task") and len(order["task"].get("text", "")) > 24:
            text = order["task"]["text"]
            cut = text[: max(24, int(len(text) * 0.75))]
            _drop(order, "task", "task text tail", lean_budget.tokens(text) - lean_budget.tokens(cut))
            order["task"]["text"] = cut.rstrip() + "…"
            continue
        raise WorkOrderError(f"the slice budget ({limit} tokens) is too small for a work order")
    order["budget"]["used_tokens"] = _estimate(order)
    while _estimate(order) > limit:
        # Updating used_tokens itself can add a digit; make room for the final count.
        if order["tests"]:
            test = order["tests"].pop()
            _drop(order, "tests", test["path"], lean_budget.tokens(json.dumps(test, sort_keys=True)))
        elif order["criteria"]:
            criterion = order["criteria"].pop()
            _drop(order, "criteria", criterion["id"], lean_budget.tokens(json.dumps(criterion, sort_keys=True)))
        else:
            raise WorkOrderError(f"the slice budget ({limit} tokens) is too small for a work order")
        order["budget"]["used_tokens"] = _estimate(order)
    return order


def build(root: Path, story_id: Optional[str] = None, store: Optional[GraphStore] = None,
          task_id: Optional[str] = None) -> Dict[str, Any]:
    """Assemble the work order for the next open task of the active (or named) story."""
    root = Path(root)
    stories = next_router.load_stories(root)
    sid = story_id
    if not sid:
        decision = next_router.decide(root, store, story_id=story_id)
        if decision.story is None:
            raise WorkOrderError(decision.reason)
        sid = decision.story.id
    story = stories.get(sid)
    if story is None:
        raise WorkOrderError(f"story '{sid}' not found")
    if not story.has_spec:
        raise WorkOrderError(f"{sid} has no spec yet")
    try:
        spec = spec_model.read(root, sid)
    except Exception as exc:
        raise WorkOrderError(f"cannot read the spec for {sid}: {exc}") from exc

    open_tasks = [t for t in spec["tasks"] if not t["done"]]
    if task_id:
        task = next((t for t in spec["tasks"] if t["id"] == task_id), None)
        if task is None:
            raise WorkOrderError(f"{sid} has no task {task_id}")
    else:
        task = open_tasks[0] if open_tasks else (spec["tasks"][-1] if spec["tasks"] else None)

    task_text = task["text"] if task else ""
    task_view = {"id": task["id"], "label": f"Task {task['id']}", "text": untrusted.sanitize(task_text, 4000)} if task else None
    criteria = _linked_criteria(spec, task_text)
    store = _store_for(root, store)
    context = _context(root, sid, store)
    changed = _changed_files(spec, task, context["paths"])
    tests = _affected_tests(store, changed)
    role = roles.route(root, "build")
    limit = lean_budget.budgets(root)["slice"]

    order: Dict[str, Any] = {
        "story": sid,
        "title": untrusted.sanitize(spec.get("title") or story.title, 300),
        "task": task_view,
        "criteria": criteria,
        "context": {k: context[k] for k in ("target", "pack", "tokens", "certified_ratio", "compiled")},
        "tests": tests,
        "role": role,
        "completion_command": _completion_command(sid, tests, spec),
    }
    order["budget"] = {"limit_tokens": limit, "used_tokens": 0, "excluded": []}
    return _fit_to_budget(order, limit)


def render_prompt(order: Dict[str, Any]) -> str:
    """The work order as text for an agent, with repository text fenced as untrusted data."""
    parts = [f"# Work order: {order['story']} {order['title']}"]
    if order.get("task"):
        parts += ["", "## Task", untrusted.quote_for_prompt("task", order["task"]["text"], origin="the story spec")]
    for ac in order.get("criteria", []):
        parts += ["", f"## {ac['id']}", untrusted.quote_for_prompt(ac["id"], ac["text"], origin="the story spec")]
    if order.get("context", {}).get("pack"):
        parts += ["", "## Context pack",
                  untrusted.quote_for_prompt("context", order["context"]["pack"], limit=100000, origin="the repository")]
    parts += ["", "## Completion", untrusted.sanitize(order["completion_command"], 1000)]
    return "\n".join(parts) + "\n"
