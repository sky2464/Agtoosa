#!/usr/bin/env python3
"""Generate assistant plugin manifests from one source of truth: pyproject.toml (DEV-323).

Writes .claude-plugin/plugin.json, .codex-plugin/plugin.json and gemini-extension.json.
Run with --check to fail when a committed manifest is out of date. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MCP_SERVER = {"command": "agtoosa", "args": ["mcp"]}


def source(root: Path = ROOT) -> dict:
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    urls = project.get("urls", {})
    return {"name": project["name"], "version": project["version"], "description": project["description"],
            "homepage": urls.get("Homepage") or urls.get("Repository") or "https://github.com/sky2464/Agtoosa",
            "license": (project.get("license") or {}).get("text", "MIT") if isinstance(project.get("license"), dict)
            else (project.get("license") or "MIT"),
            "author": (project.get("authors") or [{"name": "Agtoosa"}])[0].get("name", "Agtoosa")}


def manifests(root: Path = ROOT) -> dict[str, dict]:
    s = source(root)
    common = {"name": s["name"], "version": s["version"], "description": s["description"]}
    return {
        ".claude-plugin/plugin.json": {**common, "author": {"name": s["author"]}, "homepage": s["homepage"],
                                       "license": s["license"], "mcpServers": {s["name"]: MCP_SERVER}},
        ".codex-plugin/plugin.json": {**common, "homepage": s["homepage"], "license": s["license"],
                                      "mcp_servers": {s["name"]: MCP_SERVER}},
        "gemini-extension.json": {**common, "contextFileName": "GEMINI.md", "mcpServers": {s["name"]: MCP_SERVER}},
    }


def render(data: dict) -> str:
    return json.dumps(data, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="fail if a committed manifest is stale")
    args = ap.parse_args(argv)
    stale = []
    for rel, data in manifests().items():
        path = ROOT / rel
        text = render(data)
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != text:
                stale.append(rel)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"wrote {rel}")
    if stale:
        print("stale manifests (run scripts/build_manifests.py): " + ", ".join(stale), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
