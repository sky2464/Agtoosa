"""Policy-as-code (DEV-237): one repo-local contract for what agents may touch, run, reach and approve.

The contract lives in ``.agtoosa/policy.yml`` (a small YAML subset, no dependency). Spec, build,
review, handoff and the hook guard all ask the same question through :func:`check`. The file is
versioned; :func:`migrate` upgrades older shapes.

Honest claim boundary: the Claude Code PreToolUse hook *enforces* path, tool, command and network
rules. Everything else in the file is *advisory* (rendered into agent instructions) and is listed
by :func:`claim_boundary`.
"""

import fnmatch
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.core import safe_write

CURRENT_VERSION = 1
POLICY_FILE = Path(".agtoosa") / "policy.yml"

DEFAULT_POLICY: Dict[str, Any] = {
    "version": CURRENT_VERSION,
    "paths": {"deny": [".env", ".env.*", "**/*.pem", "**/*.key", "secrets/**"]},
    "tools": {"deny": []},
    "commands": {"deny": []},
    "network": {"allow_hosts": []},
    "secrets": {"block_in_content": True},
    "approvals": {"require_human": ["ship"], "require_signature": False, "refuse_agent": False},
}

ENFORCED = [
    "paths.deny / paths.allow (file writes through the hook)",
    "tools.deny (tool names through the hook)",
    "commands.deny (Bash commands through the hook)",
    "network.allow_hosts (hosts named in Bash commands and fetch tools through the hook)",
    "secrets.block_in_content (writes containing secrets through the hook)",
    "approvals.require_human (deploy, maintenance, checkpoints, overrides and protected memory still need a person on a TTY; enforced by the CLI on every host)",
    "approvals.require_signature (true: build, dispatch, ship and verify need a signed spec approval; enforced by the CLI on every host)",
]
ADVISORY = [
    "any rule on a host without a pre-tool hook (everything except Claude Code today): instructed only",
    "reads: paths rules apply to writes, not reads",
    "network access made inside a script the agent runs (only hosts visible in the command are checked)",
]


class PolicyError(ValueError):
    pass


# --- YAML subset ---------------------------------------------------------------------------

def _scalar(raw: str) -> Any:
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        return [_scalar(p) for p in _split_flow(inner)] if inner else []
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    low = raw.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~", ""):
        return None
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)
    return raw


def _split_flow(inner: str) -> List[str]:
    parts, cur, quote = [], "", ""
    for ch in inner:
        if quote:
            cur += ch
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
            cur += ch
        elif ch == ",":
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    return parts


def _strip_comment(line: str) -> str:
    quote = ""
    for i, ch in enumerate(line):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i]
    return line


def parse_yaml(text: str) -> Dict[str, Any]:
    """Parse maps, block lists and flow lists. Anything else is an error, never silently ignored."""
    lines: List[Tuple[int, str]] = []
    for n, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise PolicyError(f"line {n}: tabs are not allowed for indentation")
        body = _strip_comment(raw).rstrip()
        if body.strip():
            lines.append((len(body) - len(body.lstrip(" ")), body.strip()))

    def block(i: int, indent: int) -> Tuple[Any, int]:
        if i >= len(lines):
            return None, i
        if lines[i][1].startswith("- "):
            out: List[Any] = []
            while i < len(lines) and lines[i][0] == indent and lines[i][1].startswith("- "):
                out.append(_scalar(lines[i][1][2:]))
                i += 1
            return out, i
        out_map: Dict[str, Any] = {}
        while i < len(lines) and lines[i][0] == indent:
            content = lines[i][1]
            if ":" not in content or content.startswith("- "):
                raise PolicyError(f"cannot parse: {content!r}")
            key, _, rest = content.partition(":")
            key = key.strip()
            i += 1
            if rest.strip():
                out_map[key] = _scalar(rest)
            elif i < len(lines) and lines[i][0] > indent:
                out_map[key], i = block(i, lines[i][0])
            elif i < len(lines) and lines[i][0] == indent and lines[i][1].startswith("- "):
                out_map[key], i = block(i, indent)
            else:
                out_map[key] = None
        if i < len(lines) and lines[i][0] > indent:
            raise PolicyError(f"unexpected indentation at {lines[i][1]!r}")
        return out_map, i

    if not lines:
        return {}
    data, end = block(0, lines[0][0])
    if end != len(lines) or not isinstance(data, dict):
        raise PolicyError("policy must be a mapping of keys")
    return data


def dump_yaml(data: Dict[str, Any]) -> str:
    def scalar(v: Any) -> str:
        if isinstance(v, bool):
            return "true" if v else "false"
        if v is None:
            return "null"
        return json.dumps(v) if isinstance(v, str) else str(v)

    def emit(obj: Dict[str, Any], indent: int) -> List[str]:
        pad = " " * indent
        out: List[str] = []
        for k, v in obj.items():
            if isinstance(v, dict):
                out.append(f"{pad}{k}:")
                out.extend(emit(v, indent + 2))
            elif isinstance(v, list):
                out.append(f"{pad}{k}: [{', '.join(scalar(x) for x in v)}]")
            else:
                out.append(f"{pad}{k}: {scalar(v)}")
        return out

    return "\n".join(emit(data, 0)) + "\n"


# --- schema, migration -----------------------------------------------------------------------

def _v0_to_v1(d: Dict[str, Any]) -> Dict[str, Any]:
    """v0 used flat keys: deny_paths, deny_commands, allowed_hosts."""
    out: Dict[str, Any] = {"version": 1}
    if "deny_paths" in d:
        out["paths"] = {"deny": d["deny_paths"]}
    if "deny_commands" in d:
        out["commands"] = {"deny": d["deny_commands"]}
    if "allowed_hosts" in d:
        out["network"] = {"allow_hosts": d["allowed_hosts"]}
    for key in ("tools", "secrets", "approvals"):
        if key in d:
            out[key] = d[key]
    return out


MIGRATIONS = {0: _v0_to_v1}


def migrate(data: Dict[str, Any]) -> Tuple[Dict[str, Any], List[int]]:
    """Upgrade to the current version. Returns (policy, versions migrated from)."""
    version = data.get("version", 0)
    if not isinstance(version, int) or version < 0:
        raise PolicyError("version must be a non-negative integer")
    if version > CURRENT_VERSION:
        raise PolicyError(f"policy version {version} is newer than this AgToosa supports ({CURRENT_VERSION}); upgrade AgToosa")
    steps: List[int] = []
    while version < CURRENT_VERSION:
        data = MIGRATIONS[version](data)
        steps.append(version)
        version = data["version"]
    return data, steps


def _str_list(data: Dict[str, Any], *path: str) -> List[str]:
    node: Any = data
    for key in path:
        node = node.get(key) if isinstance(node, dict) else None
    if node is None:
        return []
    if not isinstance(node, list) or not all(isinstance(x, str) for x in node):
        raise PolicyError(f"{'.'.join(path)} must be a list of strings")
    return node


@dataclass(frozen=True)
class Policy:
    path_allow: List[str] = field(default_factory=list)
    path_deny: List[str] = field(default_factory=list)
    tools_deny: List[str] = field(default_factory=list)
    commands_deny: List[str] = field(default_factory=list)
    allow_hosts: List[str] = field(default_factory=list)
    block_secrets: bool = True
    require_human: List[str] = field(default_factory=list)
    refuse_agent: bool = False
    require_signature: bool = False


def from_dict(data: Dict[str, Any]) -> Policy:
    data, _ = migrate(data)
    unknown = set(data) - {"version", "paths", "tools", "commands", "network", "secrets", "approvals"}
    if unknown:
        raise PolicyError(f"unknown top-level key(s): {', '.join(sorted(unknown))}")
    secrets = data.get("secrets") or {}
    approvals_block = data.get("approvals") if isinstance(data.get("approvals"), dict) else {}
    return Policy(
        path_allow=_str_list(data, "paths", "allow"),
        path_deny=_str_list(data, "paths", "deny"),
        tools_deny=_str_list(data, "tools", "deny"),
        commands_deny=_str_list(data, "commands", "deny"),
        allow_hosts=[h.lower() for h in _str_list(data, "network", "allow_hosts")],
        block_secrets=bool(secrets.get("block_in_content", True)) if isinstance(secrets, dict) else True,
        require_human=_str_list(data, "approvals", "require_human"),
        refuse_agent=bool(approvals_block.get("refuse_agent", False)),
        # Refusing agent-made approvals only means something when an approval is needed at all.
        require_signature=bool(approvals_block.get("require_signature", False) or approvals_block.get("refuse_agent", False)),
    )


def load(root: Path) -> Optional[Policy]:
    """The repo's policy, or None when no policy file exists. Raises PolicyError when invalid."""
    path = root / POLICY_FILE
    if not path.is_file():
        return None
    return from_dict(parse_yaml(path.read_text(encoding="utf-8")))


def _main_checkout(root: Path) -> Optional[Path]:
    """The checkout a linked git worktree belongs to. The policy file is local, so a worktree has no copy."""
    try:
        pointer = (root / ".git").read_text(encoding="utf-8").strip()
    except OSError:
        return None  # a normal checkout (.git is a directory) or no repository
    if not pointer.startswith("gitdir:"):
        return None
    gitdir = (root / pointer[len("gitdir:"):].strip()).resolve()
    return gitdir.parents[2] if gitdir.parent.name == "worktrees" else None


def signature_required(root: Path) -> bool:
    """Whether specs need a signed approval before they are built and shipped (DEV-311). Off by default.

    A worktree also follows its main checkout. A policy that cannot be read keeps the requirement on.
    """
    for folder in (root, _main_checkout(root)):
        try:
            policy = load(folder) if folder else None
        except (PolicyError, OSError, ValueError):
            return True
        if policy is not None and policy.require_signature:
            return True
    return False


def add_denial(root: Path, section: str, value: str) -> bool:
    """Append ``value`` to ``<section>.deny``, keeping every existing rule. False when it was already there."""
    if section not in ("paths", "commands"):
        raise PolicyError("only paths and commands can be denied this way")
    value = value.strip()
    if not value or "\n" in value:
        raise PolicyError("the pattern must be one non-empty line")
    path = root / POLICY_FILE
    old = path.read_text(encoding="utf-8") if path.is_file() else default_text()
    data, _ = migrate(parse_yaml(old))
    from_dict(data)
    block = data.get(section) or {}
    denied = list(block.get("deny") or [])
    if value in denied and path.is_file():
        return False
    data[section] = {**block, "deny": denied if value in denied else denied + [value]}
    lines = old.split("\n")
    first = next((i for i, ln in enumerate(lines) if ln.strip() and not ln.lstrip().startswith("#")), 0)
    text = "".join(ln + "\n" for ln in lines[:first]) + dump_yaml(data)
    if parse_yaml(text) != data:
        raise PolicyError(f"this pattern cannot be written safely; add it to {POLICY_FILE.as_posix()} by hand")
    safe_write.write(path, text, root=root, label="policy")
    return value not in denied or not old


def default_text() -> str:
    return "# AgToosa policy: see docs/policy.md for what is enforced and what is advisory.\n" + dump_yaml(DEFAULT_POLICY)


# --- evaluation --------------------------------------------------------------------------------

@dataclass(frozen=True)
class Verdict:
    allow: bool
    reason: str = ""
    rule: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"allow": self.allow, "reason": self.reason, "rule": self.rule}


ALLOWED = Verdict(True)
URL_HOST = re.compile(r"\b[a-z][a-z0-9+.-]*://(?:[^/\s:@]+@)?([A-Za-z0-9.-]+)", re.IGNORECASE)


def _glob(rel: str, pattern: str) -> bool:
    pattern = pattern.rstrip("/")
    candidates = [rel] + [rel.split("/", i)[-1] for i in range(1, rel.count("/") + 1)]
    if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(rel.rsplit("/", 1)[-1], pattern):
        return True
    if pattern.endswith("/**") and (rel + "/").startswith(pattern[:-2]):
        return True
    if pattern.startswith("**/") and any(fnmatch.fnmatch(c, pattern[3:]) for c in candidates):
        return True
    return False


def _host_ok(host: str, allowed: List[str]) -> bool:
    host = host.lower()
    return any(host == a or host.endswith("." + a) or (a.startswith("*.") and host.endswith(a[1:])) for a in allowed)


def check(policy: Policy, kind: str, value: str, root: Optional[Path] = None) -> Verdict:
    """Evaluate one planned action. ``kind`` is path, command, tool, network or content."""
    if kind == "path":
        rel = value.replace("\\", "/")
        if root is not None:
            try:
                candidate = Path(value) if Path(value).is_absolute() else root / value
                rel = str(candidate.resolve(strict=False).relative_to(root.resolve())).replace("\\", "/")
            except ValueError:
                return Verdict(False, "path_outside_workspace", "paths")
        while rel.startswith("./"):
            rel = rel[2:]
        for pat in policy.path_deny:
            if _glob(rel, pat):
                return Verdict(False, "policy_path_denied", f"paths.deny:{pat}")
        if policy.path_allow and not any(_glob(rel, pat) for pat in policy.path_allow):
            return Verdict(False, "policy_path_not_allowed", "paths.allow")
        return ALLOWED
    if kind == "tool":
        for pat in policy.tools_deny:
            if fnmatch.fnmatch(value, pat):
                return Verdict(False, "policy_tool_denied", f"tools.deny:{pat}")
        return ALLOWED
    if kind == "command":
        cmd = " ".join(value.split())
        for pat in policy.commands_deny:
            if fnmatch.fnmatch(cmd, pat) or fnmatch.fnmatch(cmd, f"*{pat}*" if not pat.endswith("*") else pat):
                return Verdict(False, "policy_command_denied", f"commands.deny:{pat}")
        if policy.allow_hosts:
            for host in URL_HOST.findall(cmd):
                if not _host_ok(host, policy.allow_hosts):
                    return Verdict(False, "policy_network_denied", f"network.allow_hosts:{host}")
        return ALLOWED
    if kind == "network":
        host = (URL_HOST.findall(value) or [value])[0]
        if policy.allow_hosts and not _host_ok(host, policy.allow_hosts):
            return Verdict(False, "policy_network_denied", f"network.allow_hosts:{host}")
        return ALLOWED
    raise PolicyError(f"unknown action kind '{kind}' (expected path, command, tool or network)")


def claim_boundary() -> Dict[str, List[str]]:
    return {"enforced": list(ENFORCED), "advisory": list(ADVISORY)}
