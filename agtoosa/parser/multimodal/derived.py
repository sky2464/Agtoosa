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
