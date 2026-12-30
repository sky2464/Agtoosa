"""DEV-333: `agtoosa registry validate` and path containment."""

import json
import shutil

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import official_packs as op
from agtoosa.workflow import registry as rg


@pytest.fixture
def pack(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".agtoosa").mkdir()
    shutil.copytree(op.PACKS_DIR / "api", tmp_path / "mine/api")
    return tmp_path / "mine/api"


def edit(folder, **changes):
    path = folder / "manifest.json"
    doc = {**json.loads(path.read_text(encoding="utf-8")), **changes}
    path.write_text(json.dumps({k: v for k, v in doc.items() if v is not None}), encoding="utf-8")


def problems(capsys, folder="mine/api"):
    code = main(["registry", "validate", folder, "--json"])
    doc = json.loads(capsys.readouterr().out)
    found = [p for row in doc["packs"] for p in row["problems"]]
    assert (code == 0) == doc["ok"] == (not found)
    return " | ".join(found)


def test_official_packs_are_valid(tmp_path, monkeypatch, capsys):
    # DEV-333 AC-3
    monkeypatch.chdir(tmp_path)
    assert main(["registry", "validate"]) == 0
    out = capsys.readouterr().out
    assert all(f"✅ {name} " in out for name in op.PACKS)
    assert main(["registry", "validate", "preset-fullstack-ml"]) == 0 and "1 of 1" in capsys.readouterr().out
    assert main(["registry", "validate", "no-such-pack"]) == 3


def test_missing_and_extra_files_fail(pack, capsys):
    # DEV-333 AC-3
    assert problems(capsys) == ""
    (pack / "notes.md").write_text("x", encoding="utf-8")
    assert "notes.md: not listed" in problems(capsys)
    (pack / "notes.md").unlink()
    (pack / "EXAMPLES.md").unlink()
    assert "EXAMPLES.md: listed but missing" in problems(capsys)
    assert main(["registry", "validate", "mine"]) == 1
    assert "0 of 1 packs are valid" in capsys.readouterr().out


@pytest.mark.parametrize("changes,expected", [
    ({"version": "1.0"}, "MAJOR.MINOR.PATCH"),
    ({"version": None}, "'version' is missing"),
    ({"schema_version": "9"}, "schema_version must be 1.0"),
    ({"name": "other"}, "does not match the folder"),
    ({"kind": "plugin"}, "kind must be extension or preset"),
    ({"summary": " "}, "summary is empty"),
    ({"compatibility": {"agtoosa": "latest"}}, "version range"),
    ({"maintenance": {}}, "maintenance.owner"),
    ({"files": "SKILL.md"}, "'files' is missing or not a list"),
    ({"files": ["SKILL.md", "SKILL.md"]}, "listed more than once"),
    ({"files": ["SKILL.md"]}, "every extension must list it"),
    ({"includes": ["web"]}, "only a preset"),
    ({"includes": "web"}, "not a list"),
    ({"kind": "preset", "includes": ["web-stack", {}]}, "not a known extension"),
])
def test_bad_manifests_fail(pack, capsys, changes, expected):
    # DEV-333 AC-3
    edit(pack, **changes)
    assert expected in problems(capsys)


@pytest.mark.parametrize("text", ["{", "[]"])
def test_unreadable_manifest_is_reported(pack, capsys, text):
    (pack / "manifest.json").write_text(text, encoding="utf-8")
    assert "manifest.json" in problems(capsys)


def test_content_checks(pack, capsys):
    skill = pack / "SKILL.md"
    good = skill.read_text(encoding="utf-8")
    skill.write_text("no front matter", encoding="utf-8")
    assert "front matter" in problems(capsys)
    skill.write_text(good + "\napi_key = 'sk-" + "a1B2" * 10 + "'\n", encoding="utf-8")
    assert "credential" in problems(capsys)
    skill.write_bytes(b"\xff\xfe\x00")
    assert "UTF-8" in problems(capsys)
    skill.write_text(good + "x" * op.MAX_FILE_BYTES, encoding="utf-8")
    assert "too large" in problems(capsys)
    skill.write_text(good, encoding="utf-8")
    (pack / "run.sh").write_text("echo hi", encoding="utf-8")
    edit(pack, files=[*op.read_manifest(pack)["files"], "run.sh"])
    assert "only .md and .json" in problems(capsys)


@pytest.mark.parametrize("rel", ["../secret.md", "/etc/hosts", "a/../../secret.md", "..\\secret.md", "C:/secret.md", ""])
def test_traversal_is_refused_everywhere(pack, tmp_path, capsys, rel):
    # DEV-333 AC-4
    (tmp_path / "mine/secret.md").write_text("private", encoding="utf-8")
    edit(pack, files=[*op.read_manifest(pack)["files"], rel])
    assert "path escapes the pack" in problems(capsys)
    with pytest.raises(op.PackError, match="escapes"):
        op.read_pack(pack)
    bad = {**op.PACKS["api"], "files": {rel: "---\nname: api\ndescription: d\n---\n"}}
    index = {"packs": {"api": {"sha256": rg.digest(bad)}}}
    with pytest.raises(rg.RegistryError, match="escapes"):
        rg.install(tmp_path, "api", True, index, bad)
    assert not (tmp_path / rg.PACKS).exists()


def test_a_symlink_out_of_the_pack_is_refused(pack, tmp_path, capsys):
    # DEV-333 AC-4
    (tmp_path / "secret.md").write_text("private", encoding="utf-8")
    (pack / "SKILL.md").unlink()
    try:
        (pack / "SKILL.md").symlink_to(tmp_path / "secret.md")
    except OSError:
        pytest.skip("symlinks are not available")
    assert "path escapes the pack" in problems(capsys)


def test_install_through_a_linked_folder_never_leaves_the_workspace(tmp_path):
    # DEV-333 AC-4
    root, outside = tmp_path / "ws", tmp_path / "outside"
    (root / ".agtoosa").mkdir(parents=True)
    outside.mkdir()
    try:
        (root / ".agtoosa/packs").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks are not available")
    with pytest.raises(ValueError, match="outside the workspace"):
        rg.install(root, "api", True)
    assert list(outside.iterdir()) == []


def test_pack_content_must_carry_the_name_it_is_installed_under(tmp_path):
    # DEV-333 AC-4
    index = {"packs": {"../../x": {"sha256": rg.digest(op.PACKS["api"])}}}
    with pytest.raises(rg.RegistryError, match="names another pack"):
        rg.install(tmp_path, "../../x", True, index, op.PACKS["api"])


def test_an_incomplete_pack_cannot_be_loaded(pack):
    edit(pack, summary=None)
    with pytest.raises(op.PackError, match="incomplete"):
        op.read_pack(pack)
    edit(pack, summary="s", name="other")
    with pytest.raises(op.PackError, match="must match its folder"):
        op.read_pack(pack)
