"""Offline delivery gate for one snapshot of runner and reviewer evidence."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DeliveryVerdict:
    reasons: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return not self.reasons


def _identifier(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_result(label: str, record: dict, revision: str, reasons: list[str]) -> None:
    if record.get("revision") != revision:
        reasons.append(f"{label}: stale or missing revision (expected {revision})")
    if record.get("passed") is not True:
        reasons.append(f"{label}: failed or missing passing result")


def verify_delivery(story: str, revision: str, criteria: list[str], builder: str,
                    evidence: dict) -> DeliveryVerdict:
    """Check a trusted collector's snapshot, not a historical ledger or model reply.

    Callers supply the current spec IDs, immutable revision and authenticated
    identities independently of test output. Every submitted result must pass;
    a success cannot mask another failed test of the same criterion.
    """
    reasons: list[str] = []
    for label, value in (("story", story), ("revision", revision), ("builder", builder)):
        if not _identifier(value):
            reasons.append(f"missing {label}")
    if not isinstance(criteria, (list, tuple)) or not criteria or not all(map(_identifier, criteria)):
        reasons.append("missing or invalid acceptance criteria")
        criteria = []
    if not isinstance(evidence, dict):
        evidence = {}

    tests = evidence.get("tests")
    if not isinstance(tests, list) or not tests:
        reasons.append("missing or invalid tests")
        tests = []
    covered = set()
    for index, test in enumerate(tests, 1):
        if not isinstance(test, dict):
            reasons.append(f"test {index}: invalid record")
            continue
        criterion = test.get("criterion")
        label = f"test {index} ({criterion})"
        before = len(reasons)
        if criterion not in criteria:
            reasons.append(f"{label}: unknown or missing criterion")
        if test.get("story") != story:
            reasons.append(f"{label}: wrong or missing story (expected {story})")
        if not _identifier(test.get("test")):
            reasons.append(f"{label}: missing test identifier")
        _check_result(label, test, revision, reasons)
        if len(reasons) == before:
            covered.add(criterion)
    for criterion in criteria:
        if criterion not in covered:
            reasons.append(f"{criterion}: missing passing test for {story} at {revision}")

    for gate in ("review", "architecture", "ci"):
        record = evidence.get(gate)
        if not isinstance(record, dict):
            reasons.append(f"{gate}: missing or invalid result")
            continue
        _check_result(gate, record, revision, reasons)
        if "story" in record and record["story"] != story:
            reasons.append(f"{gate}: wrong story (expected {story})")
        if gate == "review":
            reviewer = record.get("reviewer")
            if not _identifier(reviewer):
                reasons.append("review: missing reviewer identity")
            elif _identifier(builder) and reviewer.strip().casefold() == builder.strip().casefold():
                reasons.append("review: reviewer must be independent of builder")
    return DeliveryVerdict(tuple(reasons))
