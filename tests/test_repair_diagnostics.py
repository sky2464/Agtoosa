from agtoosa.workflow import doctor


def test_manual_and_read_only(tmp_path):  # DEV-394 AC-3
    path = tmp_path / ".claude/settings.json"
    path.parent.mkdir()
    path.write_text("{")
    result = doctor.check_old_hooks(tmp_path)
    assert result["status"] == "warn" and "by hand" in str(result)
    assert path.read_text() == "{"


def test_each_hook_has_an_action(tmp_path, monkeypatch):  # DEV-396 AC-3
    import json
    from test_hook_repair import originals, project
    assert doctor.check_old_hooks(tmp_path)["status"] == "ok"
    settings = project(tmp_path, originals(), monkeypatch)
    before = settings.read_bytes()
    result = doctor.check_old_hooks(tmp_path)
    assert str(result).count("can be removed") == 4 and "stays" not in str(result) and "migrate legacy" in result["fix"]
    path = tmp_path / ".codex/hooks.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"hooks": originals()}))
    result = doctor.check_old_hooks(tmp_path)
    assert "stays: .codex/hooks.json Stop #1" in str(result) and "by hand" in result["fix"]
    assert settings.read_bytes() == before
