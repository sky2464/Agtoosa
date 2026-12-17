"""Engineering skill library and stack detection that selects matching skills (DEV-211, DEV-209). Offline, markdown only."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.core import safe_write

SKILLS_DIR = Path(".agtoosa") / "skills"
NAME = re.compile(r"^[a-z][a-z0-9-]{1,40}$")


class SkillError(ValueError):
    pass


def _s(desc: str, rules: List[str]) -> Dict[str, Any]:
    return {"description": desc, "rules": rules}


LIBRARY: Dict[str, Dict[str, Any]] = {
    "tdd": _s("Write the failing test first, then the smallest change that passes", ["Write one failing test that names the behaviour.", "Make it pass with the least code.", "Refactor only while green.", "Run the whole suite before you finish."]),
    "code-review": _s("Review a change for correctness, risk and clarity", ["Read the tests first; do they prove the claim?", "Look for unhandled errors, edge cases and security issues.", "Prefer small comments with a concrete fix.", "Approve only what you would be happy to maintain."]),
    "debugging": _s("Find root causes with a disciplined loop", ["Reproduce first; write the reproduction down.", "Change one thing at a time and record what you learned.", "Fix the cause, then add a test that fails without the fix.", "Never fix a symptom by silencing the check."]),
    "refactoring": _s("Change structure without changing behaviour", ["Have tests that pin the current behaviour.", "Take small steps and commit often.", "Rename and move separately from logic changes.", "Stop when the design is clear enough."]),
    "api-design": _s("Design stable, consistent interfaces", ["Name things for the caller, not the implementation.", "Never break a released shape; deprecate first.", "One error format everywhere.", "Document every public item with an example."]),
    "security-review": _s("Check a change for common security problems", ["Treat all input as untrusted.", "Check authentication and authorisation on every new path.", "Keep secrets out of code, logs and tests.", "Review new dependencies and their advisories."]),
    "git-workflow": _s("Keep history clear and changes reviewable", ["One logical change per commit with a message that says why.", "Keep branches short-lived.", "Never rewrite shared history.", "Link the commit to the story it serves."]),
    "performance": _s("Measure before and after optimising", ["Define the metric and the budget first.", "Profile; do not guess.", "Change one thing and measure again.", "Keep a regression test or benchmark for what you fixed."]),
    "documentation": _s("Write docs that people can act on", ["Lead with what the reader wants to do.", "Show a runnable example.", "Keep docs next to the code they describe.", "Delete what is no longer true."]),
    "testing": _s("Choose the right level of test", ["Unit tests for logic, integration tests for seams, few end-to-end tests.", "Test behaviour, not implementation.", "Keep tests fast and independent.", "A flaky test is a bug; fix or remove it, do not retry it."]),
    "python": _s("Python project conventions", ["Type-hint public functions.", "Keep dependencies pinned and minimal.", "Use pathlib and context managers.", "Run the linter and tests before committing."]),
    "node": _s("Node.js project conventions", ["Commit exactly one lockfile.", "Pin the Node version in the repository.", "Prefer small modules with explicit exports.", "Run tests and the linter in CI."]),
    "react": _s("React component and accessibility rules", ["Keep state local and components small.", "Every interactive element is labelled and keyboard reachable.", "Handle loading, empty and error states.", "Test through the rendered output."]),
    "typescript": _s("TypeScript strictness", ["Enable strict mode.", "Avoid any; narrow with types and guards.", "Share types between client and server where possible.", "Fail the build on type errors."]),
    "go": _s("Go project conventions", ["Return errors; wrap them with context.", "Keep interfaces small and at the consumer.", "Run go vet and the race detector in CI.", "Keep go.sum committed."]),
    "rust": _s("Rust project conventions", ["Prefer Result over panics.", "Run clippy and fmt in CI.", "Keep Cargo.lock for binaries.", "Document unsafe blocks with their invariants."]),
    "java": _s("Java project conventions", ["Prefer immutable value types.", "Close resources with try-with-resources.", "Keep one build tool per module.", "Run static analysis in CI."]),
    "docker": _s("Container image hygiene", ["Pin base image versions.", "Run as a non-root user.", "Keep images small and layers cached.", "Never bake secrets into an image."]),
    "terraform": _s("Infrastructure as code safety", ["Plan before apply and read deletions.", "Keep state remote and locked.", "Never commit secrets or state.", "Write the rollback step first."]),
    "django": _s("Django conventions", ["Fat models, thin views.", "Every migration is reviewed and reversible.", "Use the ORM safely; never string-build SQL.", "Keep settings per environment."]),
    "fastapi": _s("FastAPI conventions", ["Declare request and response models.", "Use dependency injection for shared resources.", "Return typed errors.", "Test with the test client."]),
}
BASE = ["tdd", "code-review", "debugging", "git-workflow", "testing"]


def render(name: str) -> str:
    s = LIBRARY[name]
    return f"---\nname: {name}\ndescription: {s['description']}\n---\n\n# {name}\n\n" + "\n".join(f"- {r}" for r in s["rules"]) + "\n"


def _read(root: Path, rel: str) -> str:
    try:
        return (root / rel).read_text(encoding="utf-8", errors="replace").lower()
    except OSError:
        return ""


def detect_stacks(root: Path) -> List[str]:
    found = set()
    py = "".join(_read(root, f) for f in ("pyproject.toml", "requirements.txt", "setup.py", "Pipfile"))
    if any((root / f).is_file() for f in ("pyproject.toml", "requirements.txt", "setup.py", "Pipfile")):
        found.add("python")
    for fw in ("django", "fastapi"):
        if re.search(rf"\b{fw}\b", py):
            found.add(fw)
    if (root / "package.json").is_file():
        found.add("node")
        try:
            pkg = json.loads((root / "package.json").read_text(encoding="utf-8", errors="replace"))
        except ValueError:
            pkg = {}
        deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
        if "react" in deps:
            found.add("react")
        if "typescript" in deps or (root / "tsconfig.json").is_file():
            found.add("typescript")
    for stack, files in (("go", ("go.mod",)), ("rust", ("Cargo.toml",)), ("java", ("pom.xml", "build.gradle", "build.gradle.kts")), ("docker", ("Dockerfile",))):
        if any((root / f).is_file() for f in files):
            found.add(stack)
    if any(root.glob("*.tf")):
        found.add("terraform")
    return sorted(found)


def select(root: Path) -> List[str]:
    return sorted(set(BASE) | set(detect_stacks(root)))


def install(root: Path, names: List[str]) -> List[str]:
    written = []
    for n in names:
        if n not in LIBRARY or not NAME.match(n):
            raise SkillError(f"unknown skill '{n}'")
        safe_write.write(root / SKILLS_DIR / n / "SKILL.md", render(n), root=root, label=f"skill {n}")
        written.append(f"{SKILLS_DIR.as_posix()}/{n}/SKILL.md")
    return written


def installed(root: Path) -> List[str]:
    base = root / SKILLS_DIR
    return sorted(p.parent.name for p in base.glob("*/SKILL.md")) if base.is_dir() else []
