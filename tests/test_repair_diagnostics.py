from agtoosa.workflow import doctor


def test_manual_and_read_only(tmp_path):  # DEV-394 AC-3
    path = tmp_path / ".claude/settings.json"
    path.parent.mkdir()
    path.write_text("{")
    result = doctor.check_old_hooks(tmp_path)
    assert result["status"] == "warn" and "manual review" in str(result)
    assert path.read_text() == "{"
