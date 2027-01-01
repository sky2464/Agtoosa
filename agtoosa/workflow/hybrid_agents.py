"""Policy-gated, patch-only agent adapters. Provider configuration is operator-owned."""

import http.client
import json
import math
import os
import re
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from agtoosa.core.security import is_safe_path, is_sensitive_filename, redact_secrets
from agtoosa.workflow.agent_adapters import AgentRequest, AgentResult, _kill_group, estimate_tokens

MAX_BYTES = 256 * 1024
_URLS = {
    "openai": "https://api.openai.com/v1/chat/completions",
    "anthropic": "https://api.anthropic.com/v1/messages",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "local": "http://127.0.0.1:11434/v1/chat/completions",
}
_PATCH = "\nReturn only a plain unified diff (--- a/path, +++ b/path), without Markdown or commentary."


@dataclass(frozen=True)
class Provider:
    name: str
    kind: str
    model: str = ""
    endpoint: str = ""
    credential: str = ""
    argv: tuple[str, ...] = ()


@dataclass(frozen=True)
class PrivacyPolicy:
    mode: str = "offline"
    external_consent: bool = False
    allowed_providers: tuple[str, ...] = ()
    allowed_hosts: tuple[str, ...] = ()


def _clean(text: str, key: str) -> str:
    if key:
        text = text.replace(key, "[REDACTED]")
    text = re.sub(r"(?i)\b(bearer\s+|(?:api[_-]?key|password|secret|token)\s*[:=]\s*)[^\s,;]+",
                  r"\1[REDACTED]", redact_secrets(text))
    return re.sub(r"\b(?:sk-|AIza)[\w-]{12,}", "[REDACTED]", text)


def _post(url: str, headers: dict, payload: dict, timeout: float) -> dict:
    """Direct connections only: no proxy, redirect, retry or credential forwarding."""
    parts = urlsplit(url)
    connection = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    conn = connection(parts.hostname, parts.port, timeout=timeout)
    try:
        conn.request("POST", parts.path, json.dumps(payload), headers)
        with conn.getresponse() as response:
            if response.status == 429:
                raise _RateLimit
            if response.status != 200:
                raise ValueError
            body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError
            return json.loads(body)
    finally:
        conn.close()


class _RateLimit(Exception):
    pass


def _native(p: Provider, url: str, key: str, prompt: str, tokens: int, timeout: float):
    headers = {"Content-Type": "application/json"}
    if p.kind == "gemini":
        headers["x-goog-api-key"] = key
        data = _post(url, headers, {"contents": [{"parts": [{"text": prompt}]}],
                                     "generationConfig": {"maxOutputTokens": tokens}}, timeout)
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(part["text"] for part in parts), data.get("usageMetadata", {}).get("totalTokenCount")
    payload = {"model": p.model, "messages": [{"role": "user", "content": prompt}]}
    if p.kind == "anthropic":
        headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
        data = _post(url, headers, dict(payload, max_tokens=tokens), timeout)
        usage = data.get("usage")
        used = int(usage["input_tokens"]) + int(usage["output_tokens"]) if usage else None
        return "".join(block["text"] for block in data["content"]), used
    if key:
        headers["Authorization"] = "Bearer " + key
    payload["max_completion_tokens" if p.kind == "openai" else "max_tokens"] = tokens
    data = _post(url, headers, payload, timeout)
    return data["choices"][0]["message"]["content"], data.get("usage", {}).get("total_tokens")


def _command(argv, prompt, tokens, timeout):
    """Trusted CLI in a scratch directory, with no inherited API keys or repository cwd."""
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot") if k in os.environ}
    env.update(AGTOOSA_TOKEN_BUDGET=str(tokens), AGTOOSA_TIME_BUDGET_SECONDS=str(timeout))
    with tempfile.TemporaryDirectory() as cwd, tempfile.TemporaryFile() as inp:
        inp.write(prompt.encode())
        inp.seek(0)
        with subprocess.Popen(argv, cwd=cwd, env=env, stdin=inp, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, start_new_session=True) as proc:
            stopped = threading.Event()  # the clock may still read a moment before the deadline, as on Windows

            def stop():
                stopped.set()
                _kill_group(proc)
            timer = threading.Timer(timeout, stop)
            timer.start()
            try:
                body = proc.stdout.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise ValueError
                code = proc.wait(timeout=timeout)
                if stopped.is_set():
                    raise TimeoutError
                if code:
                    raise ValueError
                return body.decode(), None
            finally:
                timer.cancel()
                _kill_group(proc)
                timer.join()


def _apply(lane: Path, patch: str, owned: tuple[str, ...], deadline: float):
    """Ask Git for the actual destinations, never infer them from a model's summary."""
    lane = lane.resolve(strict=True)
    if not (lane / ".git").is_file() or (lane / ".git").is_symlink():
        raise ValueError
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def git(*args, body=None):
        return subprocess.run(["git", *args], cwd=lane, env=env, input=body, capture_output=True,
                              timeout=deadline - time.monotonic(), check=True).stdout

    common = Path(os.fsdecode(git("rev-parse", "--path-format=absolute", "--git-common-dir").strip()))
    gitdir = Path(os.fsdecode(git("rev-parse", "--absolute-git-dir").strip()))
    if gitdir.parent != common / "worktrees" or Path((gitdir / "gitdir").read_text(encoding="utf-8").strip()) != lane / ".git":
        raise ValueError
    # Windows text stdout translates LF to CRLF. Validate and apply the same
    # normalized bytes; a stray carriage return is not a transport newline.
    patch = patch.replace("\r\n", "\n")
    if "\r" in patch:
        raise ValueError
    # Only text hunks: no renames, copies, symlink modes, gitlinks or binary patches.
    if not patch.startswith("--- ") or any(not line.startswith((" ", "+", "-", "@@ ", "\\ "))
                                           for line in patch.rstrip("\n").split("\n")):
        raise ValueError
    body = (patch.rstrip("\n") + "\n").encode()
    records = git("apply", "--numstat", "-z", "-", body=body).split(b"\0")
    for record in records[:-1]:
        _, _, raw = record.split(b"\t", 2)
        name = raw.decode()
        path = Path(name)
        if (not name or name not in owned or path.is_absolute() or path.as_posix() != name
                or any(s.lower() in {"..", ".git", ".agtoosa"} for s in path.parts)
                or is_sensitive_filename(path) or not is_safe_path(lane / path, lane)
                or any((lane / part).is_symlink() for part in (path, *path.parents))):
            raise ValueError
    if len(records) < 2 or records[-1]:
        raise ValueError
    git("apply", "--check", "--whitespace=error", "-", body=body)
    git("apply", "--whitespace=error", "-", body=body)


class HybridAdapter:
    def __init__(self, provider: Provider, policy: PrivacyPolicy = PrivacyPolicy(), *, owned_files=()):
        self.provider, self.policy = provider, policy
        self.name = provider.name
        self.owned_files = tuple(owned_files)

    def _destination(self):
        p, policy = self.provider, self.policy
        if not p.name or policy.mode not in ("offline", "restricted", "external"):
            raise ValueError
        if p.kind != "local" and (policy.mode != "external" or policy.external_consent is not True):
            raise ValueError
        if policy.mode != "offline" and (isinstance(policy.allowed_providers, str)
                                          or p.name not in policy.allowed_providers):
            raise ValueError
        if p.kind == "command":
            if (p.endpoint or p.credential or not isinstance(p.argv, (tuple, list)) or not p.argv
                    or not all(isinstance(a, str) and a for a in p.argv)):
                raise ValueError
            return "", ""
        if not p.model or p.argv or p.kind not in (*_URLS, "custom"):
            raise ValueError
        if p.kind == "gemini" and not re.fullmatch(r"[\w.-]+", p.model):
            raise ValueError
        if p.endpoint and p.kind not in ("local", "custom"):
            raise ValueError
        url = p.endpoint or _URLS[p.kind].format(model=p.model)
        parts = urlsplit(url)
        if (not parts.hostname or not parts.path or parts.username is not None or parts.query
                or parts.fragment or parts.port == 0 or re.search(r"[\s\\]", url)):
            raise ValueError
        if p.kind == "local":
            if parts.scheme not in ("http", "https") or parts.hostname not in ("127.0.0.1", "::1"):
                raise ValueError
        elif (parts.scheme != "https" or isinstance(policy.allowed_hosts, str)
              or parts.netloc not in policy.allowed_hosts):
            raise ValueError
        key = ""
        if p.credential or p.kind not in ("local", "custom"):
            if not re.fullmatch(r"env:[A-Z_][A-Z0-9_]*", p.credential):
                raise ValueError
            key = os.environ[p.credential[4:]]
            if not key or not key.isprintable():
                raise ValueError
        return url, key

    def eligible(self) -> bool:
        try:
            self._destination()
            return True
        except (ValueError, TypeError, KeyError):
            return False

    def run(self, request: AgentRequest) -> AgentResult:
        deadline = time.monotonic() + request.time_budget_seconds
        try:
            url, key = self._destination()
            prompt = _clean(request.prompt, key) + (_PATCH if self.owned_files else "")
            tokens = request.token_budget - estimate_tokens(prompt)
            timeout = deadline - time.monotonic()
            if tokens <= 0 or not math.isfinite(timeout) or timeout <= 0:
                raise ValueError
            if url:
                output, used = _native(self.provider, url, key, prompt, tokens, timeout)
            else:
                output, used = _command(self.provider.argv, prompt, tokens, timeout)
            if not isinstance(output, str) or len(output.encode()) > MAX_BYTES:
                raise ValueError
            if used is None:
                used = estimate_tokens(prompt, output)
            if type(used) is not int or not 0 <= used <= request.token_budget:
                raise ValueError
            if time.monotonic() >= deadline:
                raise TimeoutError
            clean = _clean(output, key)
            if self.owned_files:
                if clean != output:
                    raise ValueError
                _apply(request.worktree, output, self.owned_files, deadline)
                clean = "Patch applied; dispatcher verification required."
            return AgentResult(0, clean[:MAX_BYTES], used)
        except _RateLimit:
            return AgentResult(1, "Provider rate limit reached")
        except (TimeoutError, subprocess.TimeoutExpired):
            return AgentResult(124, "Provider timeout", timed_out=True)
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError,
                http.client.HTTPException, subprocess.SubprocessError):
            if time.monotonic() >= deadline:
                return AgentResult(124, "Provider timeout", timed_out=True)
            return AgentResult(1, "Provider, policy or patch check failed")
