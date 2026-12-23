"""Automated mathematical tests for Submodular Context Optimization (DEV-053, DEV-286 AC-4 and AC-5)."""

import itertools
import random
import re
from pathlib import Path
from agtoosa.core.submodular import SubmodularContextOptimizer, estimate_token_cost


def test_monotone_submodularity_property():
    """Formally verify that f(S) satisfies monotone submodularity (DEV-053 AC-1):

        1. Monotonicity: A subseteq B => f(A) <= f(B)
        2. Diminishing returns: A subseteq B => f(A union {v}) - f(A) >= f(B union {v}) - f(B)
    """
    seeds = [
        {"id": "seed1", "name": "PaymentProcessor", "docstring": "Handles credit card checkouts and tokenization", "weight": 2.0},
        {"id": "seed2", "name": "UserAccount", "docstring": "Manages customer profile and billing address", "weight": 1.0}
    ]

    candidates = [
        {"id": f"c{i}", "name": f"Module_{i}", "docstring": f"Subsystem {i} related to payment and authentication"}
        for i in range(6)
    ]

    opt = SubmodularContextOptimizer(seeds, candidates)

    # Test for subsets A subseteq B
    A = {0, 1}
    B = {0, 1, 2, 3}
    v = 4

    f_A = opt.evaluate_coverage(A)
    f_B = opt.evaluate_coverage(B)
    assert f_A <= f_B, "Monotonicity violated!"

    marginal_gain_A = opt.evaluate_coverage(A | {v}) - f_A
    marginal_gain_B = opt.evaluate_coverage(B | {v}) - f_B

    # Diminishing returns with floating point tolerance
    assert marginal_gain_A >= marginal_gain_B - 1e-9, f"Submodularity violated: gain_A={marginal_gain_A}, gain_B={marginal_gain_B}"


def test_budget_constraint_satisfaction():
    """Verify that the greedy optimizer strictly respects the token budget (DEV-053 AC-2)."""
    seeds = [{"id": "s1", "name": "Engine", "docstring": "Core engine"}]
    candidates = [
        {"id": f"c{i}", "name": f"Component_{i}", "content": "x" * 200}  # 50 tokens each
        for i in range(10)
    ]

    opt = SubmodularContextOptimizer(seeds, candidates)
    budget = 120  # Can fit at most ~2 components

    res = opt.optimize(budget_tokens=budget)
    assert res["tokens_used"] <= budget
    assert res["tokens_used"] > 0
    assert len(res["selected"]) <= 3


def _random_case(rng):
    seeds = [{"id": f"s{k}", "weight": rng.choice([1, 1, 5, 20])} for k in range(rng.randint(1, 4))]
    cands = [{"id": f"c{i}", "content": "x" * rng.choice([4, 8, 20, 80, 150, 300, 370])} for i in range(rng.randint(1, 8))]
    table = {(s["id"], c["id"]): rng.choice([0, 0, 0.05, 0.5, 1, 30]) for s in seeds for c in cands}
    opt = SubmodularContextOptimizer(seeds, cands, similarity_fn=lambda s, c: table[(s["id"], c["id"])])
    return opt, [estimate_token_cost(c["content"]) for c in cands], rng.choice([3, 40, 60, 100, 120])


def test_certified_ratio_never_exceeds_the_true_ratio():
    """DEV-286 AC-4, which replaces DEV-053 AC-3: check the certificate against 1,000 brute-forced cases."""
    rng = random.Random(278)
    informative = 0
    for _ in range(1000):
        opt, costs, budget = _random_case(rng)
        n = len(costs)
        best = max(opt.evaluate_coverage(set(c)) for r in range(n + 1) for c in itertools.combinations(range(n), r)
                   if sum(costs[i] for i in c) <= budget)
        res = opt.optimize(budget)
        chosen = {opt.candidates.index(c) for c in res["selected"]}
        value = opt.evaluate_coverage(chosen)
        assert res["tokens_used"] == sum(costs[i] for i in chosen) <= budget
        assert abs(value - res["coverage_score"]) < 1e-3
        true_ratio = value / best if best > 0 else 1.0
        assert res["certified_ratio"] <= true_ratio + 1e-9
        informative += res["certified_ratio"] >= 0.5
    assert informative > 800  # a certificate that is always near zero would pass the check above and say nothing


def test_lazy_selection_matches_plain_greedy():
    rng = random.Random(5)
    for _ in range(200):
        opt, costs, budget = _random_case(rng)
        chosen, room = set(), budget
        while True:
            base = opt.evaluate_coverage(chosen)
            fits = [(opt.evaluate_coverage(chosen | {i}) - base, i) for i in range(len(costs)) if i not in chosen and costs[i] <= room]
            fits = [(g / costs[i], g, i) for g, i in fits if g > 1e-9]
            if not fits:
                break
            _, _, i = max(fits)
            chosen.add(i)
            room -= costs[i]
        assert opt.optimize(budget)["coverage_score"] >= opt.evaluate_coverage(chosen) - 0.02 * max(1.0, opt.evaluate_coverage(chosen))


def test_nothing_affordable_or_no_candidates():
    seeds = [{"id": "s", "name": "a"}]
    for cands, budget in (([], 10), ([{"id": "c", "content": "x" * 400}], 10), ([{"id": "c", "content": "x"}], 0)):
        res = SubmodularContextOptimizer(seeds, cands).optimize(budget)
        assert (res["selected"], res["tokens_used"], res["certified_ratio"]) == ([], 0, 1.0)


def test_rendered_costs_override_the_text_estimate():
    cands = [{"id": "a", "name": "x"}, {"id": "b", "name": "x"}]
    res = SubmodularContextOptimizer([{"id": "s", "name": "x"}], cands).optimize(10, costs=[11, 9])
    assert [c["id"] for c in res["selected"]] == ["b"] and res["tokens_used"] == 9


def test_the_fixed_guarantee_is_gone():
    """DEV-286 AC-5: only per-pack certificates are claimed."""
    root = Path(__file__).resolve().parent.parent
    files = [*(root / "agtoosa").rglob("*.py"), *(root / "agtoosa").rglob("*.js"), root / "docs" / "Capability-Matrix.md"]
    old = re.compile(r"0\.632|63\.2|1 ?- ?1/e")
    assert [str(f) for f in files if old.search(f.read_text(encoding="utf-8"))] == []
    assert "Correction (2026-12-23, DEV-286)" in next((root / "docs" / "specs").glob("spec-DEV-053-*.md")).read_text(encoding="utf-8")
