"""Dispatch policy without live providers or wall-clock sleeps."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest

from agtoosa.workflow.agent_routing import (
    AgentProfile, AgentRouter, Limits, RouteRequest, RoutingError,
)


BASE = AgentProfile("base", complexity=2, context_tokens=100, cost_per_token=2)
JOB = RouteRequest("builder", 10, 5, complexity=2)
LIMITS = Limits(10, 100, 100, 200)


# DEV-385 AC-1
def test_rank_explains_automatic_and_overridden_choices():
    profiles = [
        replace(BASE, name="general", roles=("*",)),
        replace(BASE, name="oversized", complexity=3),
        replace(BASE, name="suitable", suitability=2),
        replace(BASE, name="reliable", history=1),
        replace(BASE, name="large", context_tokens=101),
        replace(BASE, name="cheap", cost_per_token=1),
        replace(BASE, name="busy", available=False),
        BASE,
    ]
    router = AgentRouter(profiles, LIMITS)
    assert [c.name for c in router.rank(JOB)] == [
        "suitable", "reliable", "cheap", "large", "base", "oversized", "general",
    ]
    assert "suitability=2" in router.rank(JOB)[0].reason
    ticket = router.reserve(replace(JOB, override="general"))
    assert ticket.name == "general" and "override" in ticket.reason
    assert ticket.spend == 20 and "spend=20" in ticket.reason
    with pytest.raises(RoutingError, match="unknown"):
        router.reserve(replace(JOB, override="missing"))


# DEV-385 AC-1
@pytest.mark.parametrize("changes,reason", [
    ({"available": False}, "unavailable"), ({"roles": ("tester",)}, "role"),
    ({"complexity": 1}, "complexity"), ({"context_tokens": 9}, "context"),
])
def test_override_cannot_force_unqualified_agent(changes, reason):
    router = AgentRouter([replace(BASE, **changes), replace(BASE, name="other")], LIMITS)
    with pytest.raises(RoutingError, match=reason):
        router.reserve(replace(JOB, override="base"))
    assert router.reserve(JOB).name == "other"


# DEV-385 AC-1
def test_reviewer_requires_known_author_and_distinct_identity():
    author = replace(BASE, identity="team-a")
    alias = replace(author, name="alias", roles=("reviewer",))
    other = replace(alias, name="other", identity="team-b")
    router = AgentRouter([author, alias, other], LIMITS)
    review = replace(JOB, role="reviewer")
    with pytest.raises(RoutingError, match="independent"):
        router.reserve(review)
    with pytest.raises(RoutingError, match="independent"):
        router.reserve(replace(review, author="base", override="alias"))
    assert router.reserve(replace(review, author="team-a")).name == "other"


# DEV-385 AC-2
def test_privacy_on_override_and_fallback():
    remote = replace(BASE, name="cloud", local=False, suitability=100)
    router = AgentRouter([remote, BASE], LIMITS)
    with pytest.raises(RoutingError, match="privacy"):
        router.reserve(replace(JOB, override="cloud"))
    with pytest.raises(RoutingError, match="privacy"):
        router.reserve(replace(JOB, exclude=("base",)))
    router = AgentRouter([remote, BASE], LIMITS, allowed_external=("cloud",))
    assert router.reserve(JOB).name == "base"
    assert router.reserve(JOB).name == "cloud"


# DEV-385 AC-2
def test_cooldown_fallback_and_retry_share_attempts():
    clock = [0]
    profiles = [BASE, replace(BASE, name="second")]
    router = AgentRouter(profiles, replace(LIMITS, max_attempts=3), clock=lambda: clock[0])
    first = router.reserve(JOB)
    router.finish(first, tokens_used=0, retry_after=4)
    with pytest.raises(RoutingError, match="rate limited"):
        router.reserve(replace(JOB, override="base"))
    second = router.reserve(JOB)
    assert second.name == "second"
    router.finish(second)
    clock[0] = 4
    assert router.reserve(JOB).name == first.name == "base"
    with pytest.raises(RoutingError, match="attempt"):
        router.reserve(JOB)


# DEV-385 AC-2
@pytest.mark.parametrize("limit,reason", [
    ({"max_tokens": 10}, "token"), ({"max_spend": 20}, "spend"),
    ({"max_seconds": 5}, "time"), ({"max_attempts": 1}, "attempt"),
])
def test_concurrent_reservations_cannot_double_spend(limit, reason):
    router = AgentRouter([replace(BASE, max_parallel=10)], replace(LIMITS, **limit), clock=lambda: 0)

    def run(_):
        try:
            return router.reserve(JOB).name
        except RoutingError as exc:
            assert reason in str(exc)
            return "blocked"

    with ThreadPoolExecutor(max_workers=8) as workers:
        assert list(workers.map(run, range(8))).count("base") == 1


# DEV-385 AC-2
def test_settlement_releases_known_unused_only_once():
    router = AgentRouter([replace(BASE, max_parallel=2)], Limits(5, 21, 20, 42))
    one, two = router.reserve(JOB), router.reserve(JOB)
    router.finish(one, tokens_used=1)
    with pytest.raises(RoutingError, match="completed"):
        router.finish(one, tokens_used=0)
    router.finish(two)
    router.reserve(JOB)
    with pytest.raises(RoutingError, match="token"):
        router.reserve(replace(JOB, tokens=1))


# DEV-385 AC-2
def test_elapsed_wall_time_and_overruns_stop_fallback():
    clock = [0]
    router = AgentRouter([BASE], LIMITS, clock=lambda: clock[0])
    clock[0] = 96
    with pytest.raises(RoutingError, match="time"):
        router.reserve(JOB)
    ticket = router.reserve(replace(JOB, seconds=4))
    with pytest.raises(RoutingError, match="exceeded"):
        router.finish(ticket, tokens_used=11)
    with pytest.raises(RoutingError, match="exceeded"):
        router.reserve(replace(JOB, seconds=1))


# DEV-385 AC-2
def test_invalid_numbers_and_policy_types_fail_closed():
    with pytest.raises(RoutingError):
        replace(BASE, cost_per_token=-1)
    with pytest.raises(RoutingError):
        replace(BASE, local="false")
    with pytest.raises(RoutingError):
        replace(JOB, seconds=float("nan"))
    with pytest.raises(RoutingError):
        replace(LIMITS, max_spend=float("inf"))
    with pytest.raises(RoutingError):
        AgentRouter([BASE], LIMITS, allowed_external="base")
    with pytest.raises(RoutingError):
        AgentRouter([BASE, BASE], LIMITS)
