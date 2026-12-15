"""Finite research model, not Ag2sa application code or a production proof.

Run: python3 research/2026-09-15/evidence/logic-model.py
Scope: two required claims, four evidence states, and six boolean guards.
The algebra and counterexamples help evaluate the proposed design.
"""
from itertools import product
import json

STATES = ((0, 0), (1, 0), (0, 1), (1, 1))
NAMES = {(0, 0): "unknown", (1, 0): "supported", (0, 1): "refuted", (1, 1): "conflicting"}
GUARDS = ("valid_policy", "complete_required_check_set", "approved_scope", "current_subject", "current_policy", "current_authority_epoch")


def merge(left, right):
    return (left[0] | right[0], left[1] | right[1])


def ready(states, guards):
    return bool(states) and all(state == (1, 0) for state in states) and all(guards)


def observe(records, subject):
    state = (0, 0)
    for record in records:
        if record["subject"] == subject and record["admissible"]:
            state = merge(state, record["result"])
    return state


algebra_checks = 0
for a, b, c in product(STATES, repeat=3):
    assert merge(a, b) == merge(b, a)
    assert merge(a, a) == a
    assert merge(merge(a, b), c) == merge(a, merge(b, c))
    merged = merge(a, b)
    assert merged[0] >= a[0] and merged[1] >= a[1]
    algebra_checks += 4

evaluated = 0
allowed = 0
for states in product(STATES, repeat=2):
    for guards in product((False, True), repeat=len(GUARDS)):
        result = ready(states, guards)
        evaluated += 1
        allowed += int(result)
        if any(state in ((0, 0), (0, 1), (1, 1)) for state in states):
            assert not result
        if not all(guards):
            assert not result
assert allowed == 1
assert not ready((), (True,) * len(GUARDS))

base = {"subject": "A", "admissible": True, "result": (1, 0)}
stale = {"subject": "B", "admissible": True, "result": (0, 1)}
untrusted = {"subject": "A", "admissible": False, "result": (0, 1)}
opposition = {"subject": "A", "admissible": True, "result": (0, 1)}
assert observe([base], "A") == (1, 0)
assert observe([base, stale, untrusted], "A") == (1, 0)
assert observe([base, base], "A") == (1, 0)
assert observe([base, opposition], "A") == (1, 1)

# Decision validity is tied to all relevant inputs, not just a source commit.
basis = ("source-A", "requirements-A", "policy-A", "evidence-17", "authority-4")
mutations = []
for i, label in enumerate(("source", "requirements", "policy", "evidence", "authority")):
    changed = list(basis)
    changed[i] += "-changed"
    assert tuple(changed) != basis
    mutations.append(label)

# Illustrative set cover: all four obligations are needed; no outcome predicted.
obligations = frozenset("ABCD")
checks = {
    "x": (frozenset("AB"), 2),
    "y": (frozenset("C"), 1),
    "z": (frozenset("BCD"), 2),
    "w": (frozenset("AD"), 2),
}
plans = []
names = tuple(checks)
for bits in product((False, True), repeat=len(names)):
    chosen = [name for name, include in zip(names, bits) if include]
    covered = frozenset().union(*(checks[name][0] for name in chosen))
    if covered >= obligations:
        plans.append({"checks": chosen, "cost": sum(checks[name][1] for name in chosen)})
minimum = min(plan["cost"] for plan in plans)
assert minimum == 4

result = {
    "scope": "finite illustrative model; not production verification or empirical product benefit",
    "four_states": [NAMES[s] for s in STATES],
    "algebra_law_checks": algebra_checks,
    "two_claim_guard_combinations": evaluated,
    "ready_combinations": allowed,
    "guard_names": GUARDS,
    "input_changes_requiring_reevaluation": mutations,
    "counterexamples": {
        "positive_only_rule": {"input": "conflicting evidence (1,1)", "naive_has_pass": True, "strict_ready": False},
        "vacuous_all_rule": {"input": "empty required set", "python_all_empty": all([]), "strict_ready": False},
        "append_only_means_permanent_readiness": {"before": "supported", "append": "applicable refutation", "after": "conflicting; not ready"},
        "source_hash_only_decision_key": {"source_unchanged": True, "policy_changed": True, "requires_reevaluation": True},
    },
    "illustrative_cover": {"obligations": sorted(obligations), "minimum_cost": minimum, "optimal_plans": [p for p in plans if p["cost"] == minimum], "meaning": "coverage of declared mappings only; does not predict passing results"},
}
print(json.dumps(result, indent=2))
