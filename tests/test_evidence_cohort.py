"""Cohort freeze, measurement guards and release ledger (DEV-275)."""

import pytest

from agtoosa.workflow import evidence_cohort as ec


def _cohort(tmp_path, ref="a" * 40):
    corpus = tmp_path / "corpus"
    corpus.mkdir(exist_ok=True)
    (corpus / "a.py").write_text("x = 1\n", encoding="utf-8")
    return ec.freeze_cohort({"agtoosa": "b" * 40, "reference": ref}, ["core"], {"dev": corpus}, ["x"],
                            {"provider": "offline"}, {"repeats": 2}), corpus


def test_complete_cohort_is_valid_and_pending_reference_is_not(tmp_path):
    c, _ = _cohort(tmp_path)
    assert ec.validate_cohort(c) == []
    bad, _ = _cohort(tmp_path, ref=ec.PENDING)
    assert any("not frozen" in p for p in ec.validate_cohort(bad))


def test_measure_keeps_raw_samples_and_refuses_unfrozen_or_drifted_corpus(tmp_path):
    c, corpus = _cohort(tmp_path)
    out = ec.measure(c, {"p": lambda: sum(range(1000))}, repeats=3)
    assert len(out["phases"]["p"]["samples"]) == 3 and out["phases"]["p"]["median_ms"] >= 0
    (corpus / "a.py").write_text("x = 2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="changed after the freeze"):
        ec.measure(c, {"p": lambda: 0})
    with pytest.raises(ValueError, match="not frozen"):
        ec.measure({}, {"p": lambda: 0})


def test_version_only_assignable_after_freeze_run_and_checks(tmp_path):
    c, _ = _cohort(tmp_path)
    run = {"run_id": "r1"}
    assert not ec.release_ledger(None, [], {})["version_assignable"]
    assert not ec.release_ledger(c, [], {"core": True})["version_assignable"]
    assert not ec.release_ledger(c, [run], {"core": True, "optional": False})["version_assignable"]
    assert ec.release_ledger(c, [run], {"core": True, "optional": True})["version_assignable"]


def test_script_refuses_freeze_with_pending_reference():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("paired_eval", Path(__file__).parents[1] / "scripts" / "paired_eval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main(["freeze", "--reference-commit", ec.PENDING]) == 1
