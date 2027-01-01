import json
import subprocess

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import legacy_migrate as lm


def git(root, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args], cwd=root, check=True,
                          capture_output=True).stdout


def write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def commit(root):
    if not (root / ".git").exists():
        git(root, "init", "-q")
        git(root, "config", "core.autocrlf", "false")
    git(root, "add", "-A", "-f", ".")
    git(root, "commit", "-qm", "fixture")


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and not {".git", ".agtoosa"} & set(p.relative_to(root).parts)}


SPEC = "# {0}: x\n## Acceptance Criteria\n| ID | Criterion |\n|---|---|\n| OLD-1 | live |\n"
LINK = ("README.md", "[gone](Docs/Context/gone.md)\n")
TAKEN = ("Docs/legacy/AgToosa_Old.md", "already here\n")


def broken(root, *names):
    write(root, "Docs/Context/start.md", "hello\n")
    write(root, "Docs/AgToosa_Old.md", "old\n")
    if "link" in names:
        write(root, *LINK)
    if "taken" in names:
        write(root, *TAKEN)
    if "ids" in names:
        for story in ("DEV-001", "DEV-002"):
            write(root, f"Docs/specs/spec-{story}-x.md", SPEC.format(story))
        write(root, "notes.md", "OLD-1 is unclear\nso is OLD-1 here\n")
    commit(root)


def test_every_blocker_is_listed_at_once(tmp_path, monkeypatch, capsys):  # DEV-398 AC-1 AC-2
    broken(tmp_path, "link", "taken", "ids")
    write(tmp_path, "Docs/AgToosa_Old.md", "edited\n")
    monkeypatch.chdir(tmp_path)
    before, index = tree(tmp_path), git(tmp_path, "ls-files", "-s")
    assert main(["migrate", "--json", "legacy", "--convert-ids"]) == 1
    found = json.loads(capsys.readouterr().out)
    assert found["dry_run"] and found["operations"] and [r["path"] for r in found["references"]] == ["README.md"] and found["kept"] == []
    assert [item["path"] for item in found["blockers"]] == ["README.md", "docs/legacy/AgToosa_Old.md", "notes.md:1", "notes.md:2", ""]
    assert all(item["problem"] and item["fix"] for item in found["blockers"])
    assert "--skip-case-fix" in found["blockers"][0]["fix"] and "--convert-ids" in found["blockers"][2]["fix"]
    assert "Docs/AgToosa_Old.md" in found["blockers"][-1]["problem"]
    for args in ([], ["--apply"]):
        assert main(["migrate", "legacy", "--convert-ids", *args]) == 1
        text = capsys.readouterr().out
        assert all(part in text for part in ("README.md", "destination collision", "notes.md:2", "staged"))
    assert tree(tmp_path) == before and git(tmp_path, "ls-files", "-s") == index and not (tmp_path / ".agtoosa").exists()


@pytest.mark.parametrize("name,flags", [("link", {}), ("taken", {}), ("ids", {"convert_ids": True})])
def test_each_blocker_alone_stops_apply(name, flags, tmp_path):  # DEV-398 AC-1 AC-2
    broken(tmp_path, name)
    before = tree(tmp_path)
    assert lm.report(tmp_path, **flags)["blockers"]
    with pytest.raises(lm.MigrateError, match="migration blocked"):
        lm.apply(tmp_path, **flags)
    assert tree(tmp_path) == before and not (tmp_path / ".agtoosa").exists()


def test_leaving_the_conversion_out_clears_its_blockers(tmp_path):  # DEV-398 AC-1
    broken(tmp_path, "ids")
    assert not lm.report(tmp_path)["blockers"] and lm.apply(tmp_path)["id"]


def test_two_names_that_differ_only_in_case(tmp_path):  # DEV-398 AC-1
    write(tmp_path, "Docs/Context/start.md", "one\n")
    commit(tmp_path)
    blob = git(tmp_path, "hash-object", "-w", "Docs/Context/start.md").decode().strip()
    git(tmp_path, "update-index", "--add", "--cacheinfo", f"100644,{blob},docs/context/START.md")
    blockers = lm.report(tmp_path)["blockers"]
    assert any("case collision" in item["problem"] and "--skip-case-fix" in item["fix"] for item in blockers)
