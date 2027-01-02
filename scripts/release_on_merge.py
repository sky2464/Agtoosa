"""Decide whether a commit on main should be tagged as a release (DEV-420).

A release tag is created only when the version in pyproject.toml changed in this commit,
every required CI workflow passed on it, and the tag does not exist yet. Stdlib only.
"""

import json
import os
import re
import subprocess
import sys
from typing import Dict, List, Mapping, Optional

WORKFLOWS = ("pytest.yml", "agtoosa-ci-gate.yml", "agtoosa-verify.yml", "ci.yml")


def version_of(pyproject: str) -> Optional[str]:
    match = re.search(r'^version = "([^"]+)"', pyproject, re.M)
    return match.group(1) if match else None


def decide(version: Optional[str], parent_version: Optional[str], tag_exists: bool,
           ci: Mapping[str, str]) -> Dict[str, str]:
    """Return {"action": "tag" | "skip", "tag": ..., "reason": ...}."""
    if not version:
        return {"action": "skip", "tag": "", "reason": "no version in pyproject.toml"}
    tag = f"v{version}"
    if version == parent_version:
        return {"action": "skip", "tag": tag, "reason": "the version did not change in this commit"}
    if tag_exists:
        return {"action": "skip", "tag": tag, "reason": f"{tag} exists already and is never recreated"}
    waiting = sorted(name for name in WORKFLOWS if ci.get(name) != "success")
    if waiting:
        return {"action": "skip", "tag": tag, "reason": "CI has not passed yet: " + ", ".join(waiting)}
    return {"action": "tag", "tag": tag, "reason": f"{tag} is new and CI passed"}


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout


def _ci(repo: str, sha: str) -> Dict[str, str]:
    results: Dict[str, str] = {}
    for workflow in WORKFLOWS:
        url = f"repos/{repo}/actions/workflows/{workflow}/runs?branch=main&event=push&head_sha={sha}&per_page=100"
        pages = json.loads(subprocess.check_output(["gh", "api", "--paginate", "--slurp", url]))
        runs: List[dict] = [r for page in pages for r in page["workflow_runs"] if r["head_sha"] == sha]
        latest = max(runs, key=lambda r: r["run_number"], default=None)
        results[workflow] = (latest or {}).get("conclusion") or "pending"
    return results


def main() -> int:
    sha = os.environ["HEAD_SHA"]
    version = version_of(_git("show", f"{sha}:pyproject.toml"))
    parent = version_of(_git("show", f"{sha}^:pyproject.toml"))
    tag_exists = bool(_git("ls-remote", "--tags", "origin", f"refs/tags/v{version}").strip()) if version else False
    result = decide(version, parent, tag_exists, _ci(os.environ["GITHUB_REPOSITORY"], sha))
    print(result["reason"], file=sys.stderr)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as handle:
            handle.write(f"tag={result['tag'] if result['action'] == 'tag' else ''}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
