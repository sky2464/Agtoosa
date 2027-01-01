import sys

from agtoosa.core import evidence
from agtoosa.workflow import next_router, spec_model, spec_drift, work_order


def test_four_gates(tmp_path):  # DEV-393 AC-2
    story = "DEV-005a"
    path = tmp_path / "docs/specs/spec-DEV-005a-demo.md"
    path.parent.mkdir(parents=True)
    text = "# DEV-005a: demo\n> **Status:** Build-ready\n### 1.2 Acceptance Criteria (EARS)\n| ID | EARS | Priority |\n|---|---|---|\n"
    text += "".join(f"| TRI-A-00{i} | Gate {i} passes | P0 |\n" for i in range(1, 5))
    text += "## Tasks\n- [ ] **Task 1.1**: Verify TRI-A-001\n"
    path.write_text(text)
    assert next_router.decide(tmp_path, story_id=story).phase == "build"
    spec = spec_model.read(tmp_path, story)
    assert len(spec["acs"]) == len(spec_drift.parse_spec(str(path), text)["criteria"]) == 4
    assert work_order._linked_criteria(spec, "TRI-A-001") == spec["acs"][:1]
    assert len(evidence.guard_completion(tmp_path, story)) == 4
    evidence.run(tmp_path, story, "TRI-A-001", f'"{sys.executable}" -c "exit(1)"')
    assert evidence.status(tmp_path, story)["counts"]["contradicted"] == 1
