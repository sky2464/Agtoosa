"""Installing Agtoosa's Git hooks keeps hooks the user already had."""

from agtoosa.watcher.hooks import HOOK_SIGNATURE, install_git_hooks, remove_git_hooks

MINE = "#!/bin/sh\necho my own check\n"


# DEV-292 AC-5: hooks the user already had are kept
def test_existing_hook_is_not_overwritten(tmp_path):
    hooks = tmp_path / ".git" / "hooks"
    hooks.mkdir(parents=True)
    (hooks / "pre-commit").write_text(MINE, encoding="utf-8")
    status = install_git_hooks(tmp_path)
    assert status["pre-commit"] is False
    assert (hooks / "pre-commit").read_text(encoding="utf-8") == MINE
    assert status["pre-push"] is True
    remove_git_hooks(tmp_path)
    assert (hooks / "pre-commit").read_text(encoding="utf-8") == MINE


def test_our_own_hook_is_refreshed(tmp_path):
    hooks = tmp_path / ".git" / "hooks"
    hooks.mkdir(parents=True)
    (hooks / "pre-commit").write_text(f"#!/bin/sh\n{HOOK_SIGNATURE}: old\n", encoding="utf-8")
    assert install_git_hooks(tmp_path)["pre-commit"] is True
    assert "review --strict" in (hooks / "pre-commit").read_text(encoding="utf-8")


def test_unreadable_non_text_hook_is_kept(tmp_path):
    hooks = tmp_path / ".git" / "hooks"
    hooks.mkdir(parents=True)
    (hooks / "pre-push").write_bytes(b"\x7fELF\x00\xff")
    assert install_git_hooks(tmp_path)["pre-push"] is False
    assert (hooks / "pre-push").read_bytes() == b"\x7fELF\x00\xff"
