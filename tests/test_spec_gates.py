import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import constitution as cn
from agtoosa.workflow import spec_authoring as sa
from agtoosa.workflow import spec_quality as sq

GOOD = """# DEV-001: Thing

> **Status:** Draft

## 1. Goal Contract

- Outcome: the thing works.
- Success proof: the command exits 0.

## 2. Acceptance Criteria

- **AC-1**: The command returns exit code 0 when input is valid.
- **AC-2**: The command refuses empty input.

## 3. Tasks

- [ ] **Task 1.1**: Build it
"""


def spec(tmp_path, text=GOOD, n="001"):
    d = tmp_path / "docs/specs"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"spec-DEV-{n}-thing.md").write_text(text, encoding="utf-8")


# ---- DEV-215 ----
def test_clean_spec_has_no_must_fix(tmp_path):
    spec(tmp_path)
    assert sq.must_fix(tmp_path, "DEV-001") == []
    assert all(c["pass"] for c in sq.checklist(tmp_path, "DEV-001"))


def test_clarify_flags_vague_and_open_questions(tmp_path):
    spec(tmp_path, GOOD.replace("refuses empty input.", "is fast and easy etc. [NEEDS CLARIFICATION: how fast?]"))
    items = sq.clarify(tmp_path, "DEV-001")
    assert any(i["severity"] == "must-fix" and "how fast" in i["issue"] for i in items)
    assert any(i["where"] == "AC-2" and "fast" in i["issue"] for i in items)
    assert sq.must_fix(tmp_path, "DEV-001")


def test_analyze_duplicates_bad_task_refs_and_done_with_open_tasks(tmp_path):
    text = GOOD.replace("AC-2", "AC-1").replace("Build it", "Build it for AC-9").replace("Draft", "✅ Done")
    spec(tmp_path, text)
    msgs = " | ".join(i["issue"] for i in sq.analyze(tmp_path, "DEV-001"))
    assert "AC-1 is defined more than once" in msgs and "AC-9" in msgs and "unticked" in msgs


def test_analyze_unknown_story_reference_and_plan_row(tmp_path):
    spec(tmp_path, GOOD + "\nDepends on DEV-777.\n")
    (tmp_path / "docs/Master-Plan.md").write_text("| 1 | DEV-002 | other | x | y |\n", encoding="utf-8")
    msgs = " | ".join(i["issue"] for i in sq.analyze(tmp_path, "DEV-001"))
    assert "DEV-777" in msgs and "no row" in msgs


def test_approval_refused_on_must_fix(tmp_path):
    spec(tmp_path, GOOD + "\n[NEEDS CLARIFICATION: scope?]\n")
    with pytest.raises(sa.SpecError, match="clarif"):
        sa.approve(tmp_path, "DEV-001", "Me")


def test_cli_checklist_exit_code(tmp_path):
    spec(tmp_path, GOOD.replace("- Success proof: the command exits 0.", ""))
    assert main(["--workspace", str(tmp_path), "spec", "checklist", "DEV-001"]) == 1


# ---- DEV-213 ----
def test_default_constitution_passes_a_good_spec(tmp_path):
    spec(tmp_path)
    cn.init(tmp_path)
    res = cn.check(tmp_path)
    assert res["present"] and not res["findings"]


def test_constitution_violations_and_levels(tmp_path):
    spec(tmp_path, GOOD.replace("## 1. Goal Contract", "## 1. Intro") + "\npassword = hunter2hunter2\n")
    cn.init(tmp_path)
    levels = {(f.level, f.message.split(" ")[0]) for f in cn.check(tmp_path)["findings"]}
    assert ("error", "P-1") in levels and ("error", "P-4") in levels


def test_forbid_applies_to_plan_too(tmp_path):
    cn.init(tmp_path)
    (tmp_path / "docs/Master-Plan.md").write_text("api_key = abcdefgh12345\n", encoding="utf-8")
    assert any("Master-Plan" in f.path for f in cn.check(tmp_path)["findings"])


def test_error_violation_blocks_approval_but_warn_does_not(tmp_path):
    cn.init(tmp_path)
    spec(tmp_path, GOOD + "\n".join(f"- [ ] **Task 2.{i}**: t" for i in range(14)))
    assert cn.blocking_for(tmp_path, "DEV-001") == []  # P-3 is warn
    spec(tmp_path, GOOD + "\npassword = hunter2hunter2\n")
    assert cn.blocking_for(tmp_path, "DEV-001")
    with pytest.raises(sa.SpecError, match="constitution"):
        sa.approve(tmp_path, "DEV-001", "Me")


def test_amend_bumps_version_and_logs(tmp_path):
    cn.init(tmp_path)
    assert cn.amend(tmp_path, "relax task limit")["version"] == 2
    assert cn.load(tmp_path)["version"] == 2 and "relax task limit" in (tmp_path / cn.PATH).read_text(encoding="utf-8")
    with pytest.raises(cn.ConstitutionError):
        cn.amend(tmp_path, "  ")


def test_invalid_check_regex_and_advisory_listed(tmp_path):
    cn.init(tmp_path)
    p = tmp_path / cn.PATH
    p.write_text(p.read_text(encoding="utf-8").replace("## Amendments", "- **P-9** [warn]: Be kind.\n- **P-8** [error]: bad\n  check: forbid (\n\n## Amendments"), encoding="utf-8")
    with pytest.raises(cn.ConstitutionError, match="invalid regex"):
        cn.load(tmp_path)


def test_cli_constitution_check_and_missing(tmp_path, capsys):
    assert main(["--workspace", str(tmp_path), "constitution", "check"]) == 3
    cn.init(tmp_path)
    spec(tmp_path)
    assert main(["--workspace", str(tmp_path), "constitution", "check"]) == 0
    assert main(["--workspace", str(tmp_path), "constitution", "init"]) != 0


# ---- DEV-316 ----
ACCEPTED = "- **Assumptions accepted by the person:** go ahead with those"


def interviewed(*lines, header="> **Interview:** required\n"):
    section = "## Interview\n\n### Asked and answered\n\n" + "\n".join(lines) + "\n\n"
    return GOOD.replace("> **Status:** Draft\n", "> **Status:** Draft  \n" + header).replace("## 1. Goal", section + "## 1. Goal")


def question(n, answer):
    return f"- **Q{n}**: Who needs it? — **Answer:** {answer}"


@pytest.mark.parametrize("lines, found", [
    ([], 0),
    ([question(1, "exporters")], 1),
    ([question(1, "exporters"), question(2, "")], 1),
    ([question(1, "exporters"), question(1, "again")], 1),
    (["- **Assumptions accepted by the person:**"], 0),
])
def test_approval_needs_two_answers_or_accepted_assumptions(tmp_path, lines, found):
    # DEV-316 AC-8
    spec(tmp_path, interviewed(*lines))
    with pytest.raises(sa.SpecError, match=f"interview: {found} of 2 answers recorded.*Assumptions accepted"):
        sa.approve(tmp_path, "DEV-001", "me")


@pytest.mark.parametrize("lines", [[question(1, "exporters"), question(2, "PDF is out")], [ACCEPTED]])
def test_a_recorded_interview_lets_the_spec_through(tmp_path, lines):
    # DEV-316 AC-8
    spec(tmp_path, interviewed(*lines))
    assert sa.approve(tmp_path, "DEV-001", "me")["story"] == "DEV-001"


def test_answers_outside_the_interview_section_do_not_count(tmp_path):
    # DEV-316 AC-8
    spec(tmp_path, interviewed() + "\n## Notes\n\n" + question(1, "a") + "\n" + question(2, "b") + "\n" + ACCEPTED + "\n")
    assert any("0 of 2 answers" in gap for gap in sq.must_fix(tmp_path, "DEV-001"))


def test_a_spec_without_the_header_line_is_approved_as_before(tmp_path):
    # DEV-316 AC-9
    spec(tmp_path, interviewed(header=""))
    assert sa.approve(tmp_path, "DEV-001", "me")["story"] == "DEV-001"


DECIDED = ["- **Scope**: a CSV export", "- **Excluded**: PDF", "- **Constraints**: admins only",
           "- **Proof**: a file is written", "- **Risks**: large tables"]
NEW = "> **Interview:** decisions\n"


@pytest.mark.parametrize("lines", [[question(1, "the filtered rows"), *DECIDED], [ACCEPTED, *DECIDED]])
def test_one_answer_can_finish_an_interview_when_the_decisions_are_covered(tmp_path, lines):
    # DEV-412 AC-6
    spec(tmp_path, interviewed(*lines, header=NEW))
    assert sa.approve(tmp_path, "DEV-001", "me")["story"] == "DEV-001"


@pytest.mark.parametrize("lines, gap", [
    ([question(1, "a"), question(2, "b"), question(3, "c")], "Scope"),
    (DECIDED, "person's answer"),
    ([question(1, "a"), *DECIDED, "- **Open**: which rows are exported"], "still open"),
])
def test_answer_totals_never_make_a_spec_ready(tmp_path, lines, gap):
    # DEV-412 AC-6 AC-8
    spec(tmp_path, interviewed(*lines, header=NEW))
    with pytest.raises(sa.SpecError, match=gap):
        sa.approve(tmp_path, "DEV-001", "me")


def test_an_open_blocker_stops_an_older_record_too(tmp_path):
    # DEV-412 AC-8
    spec(tmp_path, interviewed(question(1, "a"), question(2, "b"), "- **Open**: the data source"))
    with pytest.raises(sa.SpecError, match="still open"):
        sa.approve(tmp_path, "DEV-001", "me")
