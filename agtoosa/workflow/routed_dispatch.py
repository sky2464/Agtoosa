"""Bind local dispatch configuration to one shared router and isolated attempts (DEV-387)."""

import math
import re
from dataclasses import dataclass, replace

from agtoosa.core.security import redact_secrets
from agtoosa.workflow import agent_routing as ar
from agtoosa.workflow import hybrid_agents as ha
from agtoosa.workflow import run_queue as rq
from agtoosa.workflow.agent_adapters import AgentRequest, AgentResult, estimate_tokens


def _label(value: str) -> str:
    if (not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:@/-]{1,100}", value)
            or redact_secrets(value) != value):
        raise ValueError("invalid agent label")
    return value


@dataclass
class Attempt:
    router: ar.AgentRouter
    ticket: ar.Reservation
    adapter: ha.HybridAdapter
    identity: str

    @property
    def name(self) -> str:
        return self.ticket.name

    def run(self, request: AgentRequest) -> AgentResult:
        used, cooldown = self.ticket.tokens, 0
        try:
            result = self.adapter.run(replace(request, token_budget=self.ticket.tokens,
                                              time_budget_seconds=self.ticket.seconds))
            if type(result.tokens_used) is int and result.tokens_used >= 0:
                used = result.tokens_used
            if result.exit_code and rq.is_limit_error(result.output):
                cooldown = 60
            return replace(result, tokens_used=used)
        finally:
            self.router.finish(self.ticket, tokens_used=used, retry_after=cooldown)


class RoutedDispatch:
    """A dispatch-wide reservation pool, not an adapter that can run without a lane."""

    name = "routing"

    def __init__(self, config: dict, override: str | None):
        if any(k in config for k in ("adapters", "default", "fallback")):
            raise ValueError("legacy adapters and providers cannot be mixed")
        self.policy = ha.PrivacyPolicy(**config.get("privacy", {}))
        for values in (self.policy.allowed_providers, self.policy.allowed_hosts):
            if not isinstance(values, (tuple, list)) or not all(isinstance(s, str) for s in values):
                raise ValueError("invalid allowlist")
        self.providers = {}
        self.profiles = {}
        for name, raw in config["providers"].items():
            data = raw.copy()
            profile = ar.AgentProfile(_label(name), local=data.get("kind") == "local", **data.pop("profile", {}))
            _label(profile.identity or name)
            provider = ha.Provider(name, **data)
            if ha.HybridAdapter(provider, self.policy).eligible():
                self.providers[name] = provider
                self.profiles[name] = profile
        if not self.providers or (override is not None and override not in self.providers):
            raise ValueError("no eligible provider")
        self.override = override or ""
        routing = config.get("routing", {})
        if routing.keys() - {"limits", "attempt_tokens", "attempt_seconds"}:
            raise ValueError("unknown routing option")
        limits = ar.Limits(**routing.get("limits", dict(max_attempts=4, max_tokens=200000,
                                                        max_seconds=1800, max_spend=0)))
        self.tokens = routing.get("attempt_tokens", min(32000, limits.max_tokens))
        self.seconds = routing.get("attempt_seconds", min(300, limits.max_seconds / 2))
        if (type(self.tokens) is not int or self.tokens < 1 or type(self.seconds) not in (float, int)
                or not math.isfinite(self.seconds) or self.seconds <= 0):
            raise ValueError("invalid attempt cap")
        self.router = ar.AgentRouter(self.profiles.values(), limits, allowed_external=self.policy.allowed_providers)

    def reserve(self, unit: dict, prompt: str, tokens: int, seconds: float, excluded: list[str]) -> Attempt:
        if not unit["files"]:
            raise ar.RoutingError("hybrid dispatch requires explicit work package files")
        cap = min(tokens, self.tokens)
        if estimate_tokens(prompt) >= cap:
            raise ar.RoutingError("prompt exceeds attempt token limit")
        request = ar.RouteRequest(_label(unit.get("role") or "builder"), cap, min(seconds, self.seconds),
                                  complexity=2 if unit.get("tier") == "deep" else 1,
                                  override=self.override, exclude=tuple(excluded))
        ticket = self.router.reserve(request)
        adapter = ha.HybridAdapter(self.providers[ticket.name], self.policy, owned_files=unit["files"])
        return Attempt(self.router, ticket, adapter, self.profiles[ticket.name].identity or ticket.name)
