import json
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.core import agent_rules as ar
from agtoosa.workflow import adapters as ad
from agtoosa.workflow import doctor as dr
from agtoosa.workflow import legacy_migrate as lm
from agtoosa.workflow import plan_health as ph


# ---- adapters (DEV-233) ----
@pytest.mark.parametrize("pid", list(ad.PLATFORMS))
def test_each_adapter_installs_renders_and_carries_scenarios(pid):
    assert ad.check_install(pid)["passed"]
    assert ad.check_render(pid)["passed"]
    assert ad.check_scenarios_static(pid)["passed"]


def test_cursor_second_install_does_not_nest_front_matter(tmp_path):
    ar.install_all(tmp_path) if hasattr(ar, "install_all") else None
    ad.install(tmp_path, ["cursor"])
    ad.install(tmp_path, ["cursor"])
    text = (tmp_path / ".cursor/rules/agtoosa.mdc").read_text(encoding="utf-8")
    assert text.count("---\n") == 2 and text.count(ar.RULES_START_TAG) == 1


def test_matrix_tiers_and_live_downgrade(tmp_path):
    m = ad.build_matrix(tmp_path)
    assert all(p["tier"] == 2 for p in m["platforms"].values())  # static checks cannot reach tier 3
    for s in ad.SCENARIOS:
        ad.record_live(tmp_path, "codex", s["id"], True, "run-1")
    assert ad.build_matrix(tmp_path)["platforms"]["codex"]["tier"] == 3
    ad.record_live(tmp_path, "codex", "S2-sync-graph", False, "run-2 failed")
    codex = ad.build_matrix(tmp_path)["platforms"]["codex"]
    assert codex["tier"] == 2 and codex["downgraded_by"] == ["S2-sync-graph"]


def test_record_requires_evidence(tmp_path):
    with pytest.raises(ad.AdapterError):
        ad.record_live(tmp_path, "codex", "S1-discover-before-change", True, "  ")


def test_committed_matrix_is_current():
    root = Path(__file__).resolve().parent.parent
    committed = json.loads((root / "docs/adapter-matrix.json").read_text(encoding="utf-8"))
    current = ad.build_matrix(root / "nonexistent-no-live")
    assert {k: v["tier"] for k, v in committed["platforms"].items()} == {k: v["tier"] for k, v in current["platforms"].items()}


# ---- legacy migration (DEV-242, DEV-266) ----
PLATFORM_COMMANDS = (
    (".claude/commands/agtoosa-run.md", ".claude/legacy-agtoosa/commands/agtoosa-run.md"),
    (".cursor/commands/agtoosa-run.md", ".cursor/legacy-agtoosa/commands/agtoosa-run.md"),
    (".gemini/commands/agtoosa-run.toml", ".gemini/legacy-agtoosa/commands/agtoosa-run.toml"),
    (".github/prompts/agtoosa-run.prompt.md", ".github/prompts/legacy-agtoosa/agtoosa-run.prompt.md"),
    (".windsurf/workflows/agtoosa-run.md", ".windsurf/workflows/legacy-agtoosa/agtoosa-run.md"),
    (".codex/prompts/agtoosa-run.md", ".codex/legacy-agtoosa/prompts/agtoosa-run.md"),
)


def _tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def _legacy(root):
    (root / "Docs/archived/testplans").mkdir(parents=True)
    (root / "Docs/Context").mkdir()
    (root / "Docs/Master-Plan.md").write_text("# plan\n| DEV-001 | x |\n", encoding="utf-8")
    (root / "Docs/AgToosa_Spec.md").write_text("workflow\n", encoding="utf-8")
    (root / "Docs/AgToosa_Agent.md").write_text("agent\n", encoding="utf-8")
    (root / "Docs/agtoosa-verify.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    (root / "Docs/archived/spec-DEV-001.md").write_text("# spec\n", encoding="utf-8")
    (root / "Docs/archived/testplans/AgToosa_TestPlan-DEV-001.md").write_text("# test plan\n", encoding="utf-8")
    (root / "Docs/Context/product.md").write_text("# product\n", encoding="utf-8")
    for rel, _ in PLATFORM_COMMANDS:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("legacy cmd\n", encoding="utf-8")
    (root / "CLAUDE.md").write_text("# mine\nkeep\n", encoding="utf-8")


def test_migrate_dry_run_then_apply_then_revert_is_byte_exact(tmp_path):
    _legacy(tmp_path)
    before_files = _tree(tmp_path)
    before_dirs = {str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_dir()}
    assert lm.plan(tmp_path) and _tree(tmp_path) == before_files
    res = lm.apply(tmp_path)
    assert res["data_lost"] == []
    assert (tmp_path / "docs/Master-Plan.md").is_file()
    assert (tmp_path / "docs/specs/spec-DEV-001.md").is_file()
    assert (tmp_path / "docs/specs/testplans/AgToosa_TestPlan-DEV-001.md").is_file()
    assert (tmp_path / "docs/legacy/AgToosa_Spec.md").is_file()
    assert not (tmp_path / "docs/specs/AgToosa_Spec.md").exists()
    assert (tmp_path / "docs/context/product.md").is_file()
    assert (tmp_path / "docs/tools/agtoosa-verify.sh").is_file()
    for rel, legacy_rel in PLATFORM_COMMANDS:
        legacy_dst = tmp_path / legacy_rel
        assert legacy_dst.is_file() and legacy_dst.read_text(encoding="utf-8") == "legacy cmd\n"
        assert (tmp_path / res["backup"] / rel).is_file()
    assert "keep" in (tmp_path / "CLAUDE.md").read_text(encoding="utf-8")
    lm.revert(tmp_path, res["id"])
    assert _tree(tmp_path) == before_files
    assert {str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_dir()} == before_dirs


def test_revert_refuses_when_migrated_files_edited(tmp_path):
    _legacy(tmp_path)
    res = lm.apply(tmp_path)
    (tmp_path / "docs/specs/spec-DEV-001.md").write_text("edited after migration\n", encoding="utf-8")
    with pytest.raises(lm.MigrateError):
        lm.revert(tmp_path, res["id"])
    lm.revert(tmp_path, res["id"], force=True)
    assert (tmp_path / "Docs/archived/spec-DEV-001.md").read_text(encoding="utf-8") == "# spec\n"


def test_migrate_refuses_paths_outside_workspace(tmp_path):
    outside = tmp_path.parent / "outside-agtoosa-migrate.md"
    outside.write_text("outside\n", encoding="utf-8")
    root = tmp_path / "project"
    (root / "Docs").mkdir(parents=True)
    try:
        (root / "Docs/AgToosa_Spec.md").symlink_to(outside)
    except OSError:
        pytest.skip("symlinks are not available")
    with pytest.raises(lm.MigrateError, match="outside workspace root"):
        lm.plan(root)


def test_migrate_refuses_non_legacy_tree(tmp_path):
    with pytest.raises(lm.MigrateError):
        lm.plan(tmp_path)


# ---- plan health (DEV-241) ----
def _plan(root, rows, specs):
    (root / "docs/specs").mkdir(parents=True)
    (root / "docs/Master-Plan.md").write_text("# Plan\n\n| ID | Title | Spec | Status |\n|---|---|---|---|\n" + rows, encoding="utf-8")
    for n in specs:
        (root / f"docs/specs/spec-{n}-x.md").write_text(f"# {n}\n\nStatus: Draft\n", encoding="utf-8")


def test_expand_ids_handles_ranges_and_lists():
    assert ph.expand_ids("DEV-052–DEV-055") == ["DEV-052", "DEV-053", "DEV-054", "DEV-055"]
    assert ph.expand_ids("DEV-001, DEV-3") == ["DEV-001", "DEV-003"]


def test_health_reports_orphans_with_fix_and_unknown_factors(tmp_path):
    _plan(tmp_path, "| DEV-001 | a | [s](specs/spec-DEV-001-x.md) | Planned |\n", ["DEV-001", "DEV-009"])
    rep = ph.health(tmp_path)
    orphan = next(f for f in rep["factors"] if f["name"] == "no orphan specs")
    assert orphan["value"] == 0.5 and "DEV-009" in orphan["items"][0]["item"] and "fix" in orphan["items"][0]
    assert "evidence" in "".join(rep["unknown_factors"]).lower() or rep["unknown_factors"]
    assert rep["score"] is not None


def test_no_plan_gives_unknown_not_healthy(tmp_path):
    rep = ph.health(tmp_path)
    assert rep["score"] is None or rep["score"] < 100


def test_dashboard_is_offline_and_self_contained(tmp_path):
    _plan(tmp_path, "| DEV-001 | a | [s](specs/spec-DEV-001-x.md) | Planned |\n", ["DEV-001"])
    page = ph.dashboard_html(ph.health(tmp_path), ph.git_summary(tmp_path))
    assert "http://" not in page and "https://" not in page and "<script" not in page
    assert "unknown" in page.lower()


def test_cli_status_plan_writes_html(tmp_path, capsys):
    _plan(tmp_path, "| DEV-001 | a | [s](specs/spec-DEV-001-x.md) | Planned |\n", ["DEV-001"])
    out = tmp_path / "d.html"
    assert main(["--workspace", str(tmp_path), "status", "plan", "--html", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("<!doctype html>")


QUEUE = "| # | Story | Title | Spec |\n|---|---|---|---|\n"
DONE = "| Story | Title | Status | Spec |\n|---|---|---|---|\n"


def _tables(root, plan, specs):
    (root / "docs/specs").mkdir(parents=True)
    (root / "docs/Master-Plan.md").write_text("# Plan\n\n" + plan, encoding="utf-8")
    for sid, status in specs.items():
        (root / f"docs/specs/spec-{sid}-x.md").write_text(f"# {sid}\n\n> **Status:** {status}\n", encoding="utf-8")


def _consistency(root):
    return ph.factor_consistency(root, ph.parse_plan(root))


# DEV-302 AC-1: finished specs left in a queue are reported.
@pytest.mark.parametrize("status", ["✅ Done (all)", "Delivered"])
def test_queued_row_with_finished_spec_is_reported(tmp_path, status):
    _tables(tmp_path, QUEUE + "| 1 | DEV-001 | t | — |\n", {"DEV-001": status})
    factor = _consistency(tmp_path)
    assert factor.value == 0.0
    assert factor.items[0]["item"].startswith("DEV-001: still queued, spec says '")


# DEV-302 AC-3: a queue row title is never its status.
def test_queued_rows_with_open_or_missing_specs_pass(tmp_path):
    rows = "| 1 | DEV-001 | Delivered reports | — |\n| 2 | DEV-002 | t | — |\n"
    _tables(tmp_path, QUEUE + rows, {"DEV-001": "Build-ready"})
    factor = _consistency(tmp_path)
    assert (factor.value, factor.detail) == (1.0, "1 of 1 statuses agree")


# DEV-302 AC-2: "Delivered" is finished in spec and plan.
def test_delivered_agrees_on_both_sides(tmp_path):
    _tables(tmp_path, DONE + "| DEV-001 | t | Delivered 2026-12-23 | — |\n", {"DEV-001": "Delivered"})
    assert _consistency(tmp_path).value == 1.0


def test_queue_flag_follows_each_table_header(tmp_path):
    bold = "| # | **Story** | Title | **Spec** |\n|---|---|---|---|\n| 1 | DEV-001, DEV-002 | t | — |\n"
    _tables(tmp_path, bold + "\n" + DONE + "| DEV-003 | t | Done | — |\n",
            {"DEV-001": "Done", "DEV-002": "Done", "DEV-003": "Done"})
    assert [r["queued"] for r in ph.parse_plan(tmp_path)["rows"]] == [True, True, False]
    assert [i["item"].split(":")[0] for i in _consistency(tmp_path).items] == ["DEV-001", "DEV-002"]


# DEV-302 AC-1: other status columns are not queues.
@pytest.mark.parametrize("column", ["State", "Shipped", "Delivered", "Done"])
def test_table_with_another_status_column_is_not_a_queue(tmp_path, column):
    table = f"| Story | Title | {column} | Spec |\n|---|---|---|---|\n| DEV-001 | t | Done | - |\n"
    _tables(tmp_path, table, {"DEV-001": "Done"})
    assert _consistency(tmp_path).value == 1.0


# DEV-302 AC-5: the fix checks readiness first.
def test_queued_fix_text_checks_readiness_first(tmp_path):
    _tables(tmp_path, QUEUE + "| 1 | DEV-001 | t | - |\n", {"DEV-001": "Done"})
    fix = _consistency(tmp_path).items[0]["fix"]
    assert fix == "check `agtoosa ship DEV-001 --readiness`, then release it or move the row out of the queue"


# DEV-302 AC-4: a failed check never rounds to 100.
def test_score_is_not_100_while_any_check_fails(tmp_path):
    ids = [f"DEV-{n:03d}" for n in range(1, 61)]
    rows = "".join(f"| {n} | {sid} | t | — |\n" for n, sid in enumerate(ids, 1))
    specs = dict.fromkeys(ids, "Build-ready")
    specs["DEV-001"] = "Done"
    _tables(tmp_path, QUEUE + rows, specs)
    assert ph.health(tmp_path)["score"] == 99


# ---- doctor (DEV-253) ----
def test_doctor_json_schema_and_fix_hints(tmp_path):
    rep = dr.run(tmp_path)
    assert rep["schema"] == 1 and {"checks", "summary", "healthy", "agtoosa_version"} <= set(rep)
    for c in rep["checks"]:
        assert c["status"] in ("ok", "info", "warn", "fail") and {"id", "message", "fix"} <= set(c)
        if c["status"] in ("warn", "fail"):
            assert c["fix"]


def test_doctor_flags_damaged_adapter_block(tmp_path):
    ad.install(tmp_path, ["claude-code"])
    p = tmp_path / "CLAUDE.md"
    p.write_text(p.read_text(encoding="utf-8").replace(ar.RULES_END_TAG, ""), encoding="utf-8")
    rep = dr.run(tmp_path)
    adapters = next(c for c in rep["checks"] if c["id"] == "adapters")
    assert adapters["status"] in ("warn", "fail") and adapters["fix"]


def test_doctor_refuses_to_migrate_newer_state(tmp_path):
    (tmp_path / ".agtoosa").mkdir()
    (tmp_path / ".agtoosa/policy.yml").write_text("version: 999\n", encoding="utf-8")
    assert dr.run(tmp_path)["healthy"] is False
    with pytest.raises(ValueError):
        dr.migrate_state(tmp_path)


def test_doctor_cli_json(tmp_path, capsys):
    main(["--workspace", str(tmp_path), "doctor", "--json"])
    assert json.loads(capsys.readouterr().out)["schema"] == 1
