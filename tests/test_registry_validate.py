"""DEV-333: `agtoosa registry validate` and path containment of pack manifests."""

import json
import shutil
import sys
from pathlib import Path

import pytest

from agtoosa.cli import main as cli
from agtoosa.workflow import official_packs as op
from agtoosa.workflow import registry as rg

ESCAPES = ("../evil.md", "/etc/evil.md", "docs/../../evil.md", "..\\evil.md", "C:/evil.md")


@pytest.fixture
def packs(tmp_path):
    base = tmp_path / "packs"
    shutil.copytree(op.PACK_DIR / "api", base / "api")
    return base


def _edit(packs: Path, **changes) -> None:
    path = packs / "api" / "manifest.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    meta.update(changes)
    path.write_text(json.dumps(meta), encoding="utf-8")


def _listed(packs: Path):
    return json.loads((packs / "api" / "manifest.json").read_text(encoding="utf-8"))["files"]


def test_every_shipped_pack_is_valid():
    # DEV-333 AC-3
    found = rg.validate()
    assert set(found) == {p.name for p in op.PACK_DIR.iterdir() if p.is_dir()} and len(found) == 8
    assert not any(found.values()), found


def test_missing_and_extra_files_are_reported(packs):
    # DEV-333 AC-3
    (packs / "api" / "EXAMPLES.md").unlink()
    (packs / "api" / "NOTES.md").write_text("x", encoding="utf-8")
    assert rg.validate(packs)["api"] == ["EXAMPLES.md: listed but missing", "NOTES.md: not listed in the manifest"]


@pytest.mark.parametrize("changes, expected", [
    ({"version": "1.0"}, "version must look like"),
    ({"version": None}, "version must be non-empty text"),
    ({"schema_version": 2}, "schema_version must be 1"),
    ({"schema_version": True}, "schema_version must be 1"),
    ({"name": "web"}, "name must match the folder"),
    ({"kind": "plugin"}, "kind must be"),
    ({"files": []}, "files must be a non-empty list"),
    ({"files": ["manifest.json", 3]}, "files must be a non-empty list"),
    ({"includes": ["no-such-pack"]}, "includes unknown pack"),
    ({"includes": "web"}, "includes must be a list"),
])
def test_bad_manifest_fields_are_reported(packs, changes, expected):
    # DEV-333 AC-3
    _edit(packs, **changes)
    assert any(expected in p for p in rg.validate(packs)["api"])


@pytest.mark.parametrize("text, expected", [("{nope", "not valid JSON"), ("[]", "must be a JSON object"), (None, "missing or unreadable")])
def test_a_broken_manifest_is_reported(packs, text, expected):
    # DEV-333 AC-3
    path = packs / "api" / "manifest.json"
    path.unlink()
    if text is not None:
        path.write_text(text, encoding="utf-8")
    assert expected in rg.validate(packs)["api"][0]


def test_a_credential_in_a_pack_is_reported_without_printing_it(packs):
    # DEV-333 AC-3
    secret = "ghp_" + "a1B2c3D4e5" * 4
    with open(packs / "api" / "EXAMPLES.md", "a", encoding="utf-8") as f:
        f.write(f"\ntoken = {secret}\n")
    problems = rg.validate(packs)["api"]
    assert problems == ["EXAMPLES.md: looks like it contains a credential"]


def test_validate_exit_codes_and_json(packs, monkeypatch, capsys):
    # DEV-333 AC-3
    def run(*argv):
        monkeypatch.setattr(sys, "argv", ["agtoosa", "registry", "validate", *argv])
        try:
            code = cli.main()
        except SystemExit as exc:
            code = exc.code
        return code or 0, capsys.readouterr().out

    code, out = run("--json")
    assert code == 0 and json.loads(out)["ok"] is True
    monkeypatch.setattr(op, "PACK_DIR", packs)
    (packs / "api" / "SKILL.md").unlink()
    code, out = run("--json")
    assert code == 1 and json.loads(out) == {"ok": False, "packs": {"api": ["SKILL.md: listed but missing"]}}
    code, out = run("api")
    assert code == 1 and "SKILL.md: listed but missing" in out
    assert run("no-such-pack")[0] != 0


@pytest.mark.parametrize("rel", ESCAPES)
def test_a_traversal_path_in_a_manifest_is_refused(packs, rel):
    # DEV-333 AC-4
    _edit(packs, files=[*_listed(packs), rel])
    assert f"{rel}: path escapes the pack" in rg.validate(packs)["api"]
    assert op.load_packs(packs) == {}


@pytest.mark.parametrize("rel", ESCAPES)
def test_install_never_writes_outside_the_workspace(tmp_path, rel):
    # DEV-333 AC-4
    root = tmp_path / "work"
    root.mkdir()
    pack = {"name": "evil", "version": "1.0.0", "kind": "extension", "summary": "x", "files": {rel: "---\nname: evil\ndescription: x\n---\nx\n"}}
    index = {"packs": {"evil": {"version": "1.0.0", "kind": "extension", "summary": "x", "sha256": rg.digest(pack)}}}
    with pytest.raises(rg.RegistryError, match="escapes the pack"):
        rg.install(root, "evil", True, index, pack)
    assert list(tmp_path.rglob("*")) == [root]


@pytest.mark.skipif(sys.platform == "win32", reason="making links needs extra rights on Windows")
def test_a_link_out_of_the_pack_is_refused(packs, tmp_path):
    # DEV-333 AC-4
    (tmp_path / "outside.md").write_text("private", encoding="utf-8")
    (packs / "api" / "LINK.md").symlink_to(tmp_path / "outside.md")
    _edit(packs, files=[*_listed(packs), "LINK.md"])
    assert "LINK.md: path escapes the pack" in rg.validate(packs)["api"]
    assert op.load_packs(packs) == {}
