"""The five official packs. Plain markdown skills; no code is installed."""

from typing import Any, Dict


def _skill(name: str, desc: str, rules: list) -> Dict[str, str]:
    body = "\n".join(f"- {r}" for r in rules)
    return {f"{name}/SKILL.md": f"---\nname: {name}\ndescription: {desc}\n---\n\n# {name}\n\n{body}\n"}


def _pack(name: str, summary: str, rules: list) -> Dict[str, Any]:
    return {"name": name, "version": "1.0.0", "kind": "extension", "summary": summary, "files": _skill(name, summary, rules)}


PACKS: Dict[str, Dict[str, Any]] = {
    "api": _pack("api", "Design, version and test HTTP APIs", [
        "Describe every endpoint in a machine-readable contract before implementing it.", "Never break a released response shape; add fields, deprecate, then remove in a major version.",
        "Validate input at the boundary and return one consistent error shape.", "Test status codes, error shapes and pagination, not only the happy path."]),
    "infra": _pack("infra", "Safe infrastructure changes and rollbacks", [
        "Plan before apply; read the plan for deletions.", "Keep secrets out of code and state; use a secret store.", "Every change needs a rollback step written down first.",
        "Tag resources with an owner and a cost centre."]),
    "react": _pack("react", "Component, state and accessibility rules for React", [
        "Keep components small and state as local as possible.", "Every interactive element is reachable and labelled for assistive technology.",
        "Fetch data in one place and handle loading, empty and error states.", "Test behaviour through the rendered output, not implementation details."]),
    "security": _pack("security", "Security review checklist for changes", [
        "Treat every external input as untrusted and validate it.", "Check authentication and authorisation on every new route.", "Never log secrets or personal data.",
        "Pin dependencies and review advisories before upgrading."]),
    "web": _pack("web", "Web delivery basics: performance, SEO and accessibility", [
        "Measure Core Web Vitals before and after a change.", "One h1 per page, descriptive titles and meta descriptions.", "Images have dimensions, alt text and modern formats.",
        "Ship less JavaScript; defer what is not needed to first paint."]),
    "web-stack": {"name": "web-stack", "version": "1.0.0", "kind": "preset", "summary": "Preset: web, api and security together",
                  "includes": ["web", "api", "security"], "files": {"web-stack/README.md": "---\nname: web-stack\ndescription: Preset of web, api and security packs\n---\n\nInstalls web, api and security in this order.\n"}},
}
