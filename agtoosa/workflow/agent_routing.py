"""Local-first agent selection and shared dispatch budgets (DEV-385).

Construct one router per dispatch, from providers already admitted by the
adapter privacy policy. Only explicitly allowlisted external names can run.
Each attempt (including retries) must reserve before launching and pass its
token and time caps to the adapter. Always finish, even after a failed call.
Prices are conservative integer micro-units per token, not floating dollars.
"""

import math
from dataclasses import dataclass
from threading import Lock
from time import monotonic
from typing import Callable, Iterable


class RoutingError(ValueError):
    """No safe route, invalid configuration or invalid settlement."""


def _count(value: int, minimum: int = 0) -> None:
    if type(value) is not int or value < minimum:
        raise RoutingError(f"expected an integer >= {minimum}")


def _seconds(value: float) -> None:
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise RoutingError("expected finite non-negative seconds")


def _names(values: Iterable[str]) -> tuple[str, ...]:
    if isinstance(values, str):
        raise RoutingError("expected a collection of names")
    names = tuple(values)
    if not all(isinstance(name, str) and name.strip() for name in names):
        raise RoutingError("empty or invalid name")
    return names


@dataclass(frozen=True)
class AgentProfile:
    name: str
    roles: tuple[str, ...] = ("builder",)
    complexity: int = 1
    suitability: int = 0
    history: int = 0
    context_tokens: int = 200_000
    available: bool = True
    cost_per_token: int = 0
    local: bool = True
    identity: str = ""
    max_parallel: int = 1

    def __post_init__(self):
        _names((self.name, self.identity or self.name))
        object.__setattr__(self, "roles", _names(self.roles))
        for value in (self.complexity, self.context_tokens, self.max_parallel):
            _count(value, 1)
        _count(self.cost_per_token)
        if type(self.available) is not bool or type(self.local) is not bool:
            raise RoutingError("available and local must be booleans")
        if type(self.suitability) is not int or type(self.history) is not int:
            raise RoutingError("suitability and history must be integer scores")


@dataclass(frozen=True)
class RouteRequest:
    role: str
    tokens: int
    seconds: float
    complexity: int = 1
    override: str = ""
    author: str = ""
    exclude: tuple[str, ...] = ()

    def __post_init__(self):
        _names((self.role,))
        object.__setattr__(self, "exclude", _names(self.exclude))
        _count(self.tokens, 1)
        _count(self.complexity, 1)
        _seconds(self.seconds)
        if not self.seconds:
            raise RoutingError("positive time required")


@dataclass(frozen=True)
class Limits:
    max_attempts: int
    max_tokens: int
    max_seconds: float
    max_spend: int

    def __post_init__(self):
        for value in (self.max_attempts, self.max_tokens, self.max_spend):
            _count(value)
        _seconds(self.max_seconds)


@dataclass(frozen=True)
class Candidate:
    name: str
    reason: str
    spend: int


@dataclass(frozen=True, eq=False)
class Reservation:
    """Opaque, single-use handle. Equality is by object identity."""
    name: str
    reason: str
    spend: int
    tokens: int
    seconds: float


class AgentRouter:
    def __init__(self, profiles: Iterable[AgentProfile], limits: Limits, *,
                 allowed_external: Iterable[str] = (), clock: Callable[[], float] = monotonic):
        self._profiles = {}
        for profile in profiles:
            if profile.name in self._profiles:
                raise RoutingError("duplicate agent name")
            self._profiles[profile.name] = profile
        self._allowed = frozenset(_names(allowed_external))
        self._limits = limits
        self._clock = clock
        self._lock = Lock()
        self._started = clock()
        self._active: dict[Reservation, float] = {}
        self._cooldown: dict[str, float] = {}
        self._attempts = self._tokens = self._spend = 0
        self._seconds = 0.0
        self._overrun = False

    def _eligible(self, profile: AgentProfile, req: RouteRequest, now: float) -> str:
        if not profile.local and profile.name not in self._allowed:
            return "privacy"
        if req.role not in profile.roles and "*" not in profile.roles:
            return "role"
        identity = profile.identity or profile.name
        if req.role.strip().casefold() in ("review", "reviewer"):
            author = self._profiles.get(req.author)
            writer = (author.identity if author else "") or req.author
            if not writer.strip() or writer.strip().casefold() == identity.strip().casefold():
                return "independent review required"
        if profile.name in req.exclude or not profile.available:
            return "unavailable"
        if profile.complexity < req.complexity:
            return "complexity"
        if profile.context_tokens < req.tokens:
            return "context"
        if self._cooldown.get(identity, now) > now:
            return "rate limited"
        if sum(r.name == profile.name for r in self._active) >= profile.max_parallel:
            return "at capacity"
        if self._spend + profile.cost_per_token * req.tokens > self._limits.max_spend:
            return "spend limit"
        return ""

    def _rank(self, req: RouteRequest, now: float) -> tuple[Candidate, ...]:
        limits = self._limits
        if self._overrun:
            raise RoutingError("previous attempt exceeded reservation")
        if self._attempts >= limits.max_attempts:
            raise RoutingError("attempt limit")
        if self._tokens + req.tokens > limits.max_tokens:
            raise RoutingError("token limit")
        if max(now - self._started, self._seconds) + req.seconds > limits.max_seconds:
            raise RoutingError("time limit")
        ranked = []
        rejected = []
        for p in self._profiles.values():
            if req.override and p.name != req.override:
                continue
            reason = self._eligible(p, req, now)
            if reason:
                rejected.append(f"{p.name}: {reason}")
                continue
            busy = sum(r.name == p.name for r in self._active)
            spend = req.tokens * p.cost_per_token
            # Prefer local specialists, then the closest sufficient capability.
            key = (not p.local, req.role not in p.roles, p.complexity - req.complexity,
                   -p.suitability, -p.history, busy, spend, -p.context_tokens, p.name)
            why = (f"{'override' if req.override else 'automatic'}: "
                   f"{'local' if p.local else 'external'}, role={req.role}, "
                   f"complexity={p.complexity}, suitability={p.suitability}, history={p.history}, "
                   f"busy={busy}/{p.max_parallel}, spend={spend}, context={p.context_tokens}")
            ranked.append((key, Candidate(p.name, why, spend)))
        if not ranked:
            raise RoutingError("no eligible agent: " + ("; ".join(rejected) or "unknown agent"))
        return tuple(candidate for _, candidate in sorted(ranked))

    def rank(self, request: RouteRequest) -> tuple[Candidate, ...]:
        """Preview without charging. Only reserve grants permission to run."""
        with self._lock:
            return self._rank(request, self._clock())

    def reserve(self, request: RouteRequest) -> Reservation:
        with self._lock:
            now = self._clock()
            best = self._rank(request, now)[0]
            ticket = Reservation(best.name, best.reason, best.spend, request.tokens, request.seconds)
            self._attempts += 1
            self._tokens += ticket.tokens
            self._spend += ticket.spend
            self._seconds += ticket.seconds
            self._active[ticket] = now
            return ticket

    def finish(self, reservation: Reservation, *, tokens_used: int | None = None,
               retry_after: float = 0) -> None:
        """Refund only known unused capacity. Never refund an attempt."""
        with self._lock:
            if reservation not in self._active:
                raise RoutingError("unknown or completed reservation")
            _seconds(retry_after)
            used = reservation.tokens if tokens_used is None else tokens_used
            _count(used)
            now = self._clock()
            elapsed = now - self._active.pop(reservation)
            p = self._profiles[reservation.name]
            identity = p.identity or p.name
            self._cooldown[identity] = max(now + retry_after, self._cooldown.get(identity, now))
            self._tokens += used - reservation.tokens
            self._spend += (used - reservation.tokens) * p.cost_per_token
            self._seconds += elapsed - reservation.seconds
            if used > reservation.tokens or elapsed > reservation.seconds:
                self._overrun = True
                raise RoutingError("attempt exceeded reservation")
