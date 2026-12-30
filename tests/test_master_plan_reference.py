"""Master-Plan charter, wave status and legacy workflow reference (DEV-262)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = (ROOT / "docs" / "Master-Plan.md").read_text(encoding="utf-8")
REFERENCE = PLAN.split("## Legacy workflow migration and design reference", 1)[1]


def test_charter_shows_product_and_version():
    assert "| Product | `AgToosa` |" in PLAN
    assert "| Version | See [Releases](#releases) |" in PLAN  # DEV-349 AC-8


def test_wave_status_records_dev_170_as_shipped():
    status = next(line for line in PLAN.splitlines() if line.startswith("**Status ("))
    closed, open_work = status.split("**Open:**", 1)
    assert "`DEV-170` shipped" in closed and "#27" in closed
    assert "DEV-170" not in open_work


def test_legacy_reference_pins_source_and_rename_map():
    assert "sky2464/AgToosa-legacy" in REFERENCE
    assert "v0.3.64" in REFERENCE and "3f0ea7a" in REFERENCE
    assert "/agtoosa-*" in REFERENCE and "/ag-*" in REFERENCE and "/agi-*" in REFERENCE


def test_legacy_workflow_documents_are_mapped():
    for name in ("AgToosa_Next.md", "AgToosa_Spec.md", "SPEC-FORMAT.md", "AgToosa_Build.md", "AgToosa_Ship.md"):
        assert name in REFERENCE


def test_approval_and_plan_schema_deltas_are_recorded():
    assert "agtoosa spec approve" in REFERENCE
    assert "git `user.name`" in REFERENCE
    assert "Sequential Approval Contract" in REFERENCE
    assert "human-only" in REFERENCE
    assert "docs/plan/plan.json" in REFERENCE and "docs/specs/" in REFERENCE


def test_delivered_specs_have_done_status_and_delivered_section():
    specs = list((ROOT / "docs" / "specs").glob("spec-DEV-22[5-8]-*.md"))
    assert len(specs) == 4
    for path in specs:
        text = path.read_text(encoding="utf-8")
        assert "**Status:** ✅ Done" in text and "Delivered" in text
