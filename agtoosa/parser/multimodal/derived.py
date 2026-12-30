"""Provenance and content-hash caching for derived content (OCR, transcription) (DEV-274 AC-2).

A derived result is cached under sha256(file bytes) plus adapter, provider, model and
prompt version, so changing any of them re-runs the adapter. Non-local providers are
checked against the semantic gateway's egress rule before any call is made.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, Optional

from agtoosa.semantic.gateway import EgressPermissionError, SemanticProviderConfig

LOCAL_PROVIDERS = {"mock", "local", "offline"}


@dataclass(frozen=True)
class Provenance:
    adapter: str
    provider: str = "local"
    model: str = "default"
    prompt_version: str = "1"

    def as_dict(self) -> Dict[str, str]:
        return asdict(self)

    def label(self) -> str:
        return f"{self.adapter}/{self.provider}/{self.model}/p{self.prompt_version}"


def check_egress(prov: Provenance, config: Optional[SemanticProviderConfig]) -> None:
    """Refuse a cloud provider unless the gateway config explicitly allows egress."""
    if prov.provider.lower() in LOCAL_PROVIDERS:
        return
    if config is None or not config.allow_cloud_egress or config.provider_name != prov.provider:
        raise EgressPermissionError(f"outbound egress to '{prov.provider}' is blocked; enable it in the semantic gateway config")


def cache_key(content: bytes, prov: Provenance) -> str:
    h = hashlib.sha256(content).hexdigest()
    return hashlib.sha256(f"{h}|{prov.adapter}|{prov.provider}|{prov.model}|{prov.prompt_version}".encode()).hexdigest()


class DerivedCache:
    def __init__(self, directory: Path):
        self.directory = directory

    def fetch_derived(self, key: str) -> Optional[Dict[str, Any]]:
        try:
            return json.loads((self.directory / f"{key}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def store_derived(self, key: str, payload: Dict[str, Any]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        tmp = self.directory / f"{key}.json.tmp"
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        tmp.replace(self.directory / f"{key}.json")


# --- DEV-321 Task 2.2: keyframe image sections and assistant captions ----------------------

import secrets as _secrets
import subprocess as _subprocess
import time as _time
from typing import List, Tuple

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.core.security import is_safe_path, redact_secrets

KEYFRAME_INTERVAL_S = 30
CAPTION_PROMPT_VERSION = "1"
CAPTION_PROMPT = ("Describe this image for a codebase knowledge graph in at most 3 sentences: what it shows, "
                  "any diagram components and their relationships, and any visible labels. Do not guess secrets.")
MAX_CAPTION_CHARS = 2000
CAPTION_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp")


def keyframe_times(duration_s: float, interval_s: int = KEYFRAME_INTERVAL_S) -> List[float]:
    """Keyframe timestamps at a fixed interval: 0, interval, 2*interval, ... below duration."""
    if duration_s <= 0 or interval_s <= 0:
        return []
    out, t = [], 0.0
    while t < duration_s:
        out.append(round(t, 1))
        t += interval_s
    return out


def keyframe_args(ffmpeg: str, src: Path, out_dir: Path, interval_s: int = KEYFRAME_INTERVAL_S) -> List[str]:
    """Fixed ffmpeg argument list (no shell): one PNG every ``interval_s`` seconds."""
    return [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
            "-vf", f"fps=1/{int(interval_s)}", str(out_dir / "frame_%05d.png")]


def extract_keyframes(ffmpeg: str, src: Path, out_dir: Path, interval_s: int = KEYFRAME_INTERVAL_S,
                      run=_subprocess.run, timeout_s: int = 600) -> List[Tuple[float, Path]]:
    """Run ffmpeg and return ``(timestamp, frame_path)`` pairs, oldest first."""
    out_dir.mkdir(parents=True, exist_ok=True)
    proc = run(keyframe_args(ffmpeg, src, out_dir, interval_s), shell=False, capture_output=True,
               timeout=timeout_s, check=False)
    if getattr(proc, "returncode", 1) != 0:
        return []
    frames = sorted(out_dir.glob("frame_*.png"))
    return [(float(i * interval_s), f) for i, f in enumerate(frames)]


def keyframe_sections(shown: str, frames: List[Tuple[float, Path]], make_section) -> list:
    """One image section per keyframe, cited by its video timestamp (``#t=``)."""
    return [make_section(f"keyframe:{shown}:{t:.1f}", f"Keyframe {t:.1f}s", f"keyframe image {frame.name}",
                         f"{shown}#t={t:.1f}") for t, frame in frames]


class CaptionStore:
    """MCP caption round-trip: the engine asks, the calling assistant answers (DEV-321 AC-3).

    No model or API key lives in the engine. Captions are redacted, stored with engine
    provenance ``assistant`` and become INFERRED graph nodes, never EXTRACTED.
    """

    def __init__(self, workspace_root: Path, directory: Optional[Path] = None):
        self.workspace_root = Path(workspace_root).resolve()
        self.directory = directory or self.workspace_root / ".agtoosa" / "cache" / "captions"

    def _pending(self) -> Path:
        return self.directory / "pending.json"

    def _load_pending(self) -> Dict[str, Any]:
        try:
            return json.loads(self._pending().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_pending(self, data: Dict[str, Any]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        tmp = self._pending().with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(self._pending())

    def request(self, rel_path: str) -> Dict[str, Any]:
        target = (self.workspace_root / rel_path).resolve()
        if not is_safe_path(target, self.workspace_root) or not target.is_file():
            raise ValueError(f"not a workspace image: {rel_path}")
        if target.suffix.lower() not in CAPTION_IMAGE_EXTENSIONS:
            raise ValueError(f"unsupported image type: {target.suffix}")
        content_hash = hashlib.sha256(target.read_bytes()).hexdigest()
        shown = target.relative_to(self.workspace_root).as_posix()
        request_id = _secrets.token_hex(8)
        pending = self._load_pending()
        pending[request_id] = {"path": shown, "content_hash": content_hash, "created": _time.time()}
        self._save_pending(pending)
        return {"request_id": request_id, "path": shown, "absolute_path": str(target),
                "content_hash": content_hash, "prompt": CAPTION_PROMPT, "prompt_version": CAPTION_PROMPT_VERSION}

    def submit(self, request_id: str, caption: str, model: str = "assistant") -> Dict[str, Any]:
        pending = self._load_pending()
        req = pending.pop(str(request_id), None)
        if req is None:
            raise ValueError(f"unknown or already answered caption request: {request_id}")
        target = self.workspace_root / req["path"]
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != req["content_hash"]:
            self._save_pending(pending)
            raise ValueError("image changed since the caption was requested; request again")
        text = redact_secrets(str(caption or "").strip())[:MAX_CAPTION_CHARS]
        if not text:
            raise ValueError("empty caption")
        prov = Provenance("caption", "assistant", str(model or "assistant")[:80], CAPTION_PROMPT_VERSION)
        record = {"path": req["path"], "content_hash": req["content_hash"], "caption": text,
                  "provenance": prov.as_dict(), "evidence": "inferred",
                  "citation": f"{req['path']}#caption"}
        key = hashlib.sha256(f"{req['content_hash']}|{prov.label()}".encode()).hexdigest()
        DerivedCache(self.directory).store_derived(key, record)
        self._save_pending(pending)
        record["cache_key"] = key
        return record


def caption_graph_records(record: Dict[str, Any]) -> Tuple[List[Node], List[Edge]]:
    """Graph node/edge for a stored caption, tagged INFERRED with ``assistant`` provenance."""
    path = record["path"]
    node_id = f"doc:{path}#caption"
    node = Node(id=node_id, name=f"Caption: {Path(path).name}", node_type=NodeType.DOC, path=path,
                docstring=redact_secrets(record["caption"]),
                metadata={"evidence": "inferred", "engine": record["provenance"],
                          "content_hash": record["content_hash"], "citation": record["citation"]})
    edge = Edge(source_id=f"file:{path}", target_id=node_id, edge_type=EdgeType.REFERENCES,
                provenance="inferred", metadata={"engine": "assistant"})
    return [node], [edge]
