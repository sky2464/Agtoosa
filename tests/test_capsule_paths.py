"""DEV-361: a returned result cannot name a file outside the project or in a protected folder."""

import json
import sys
from pathlib import Path

import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from cli_capture import make_workspace

from agtoosa.cli.main import main
from agtoosa.workflow import handoff as ho


def returned(root, capsys, owned, name):
    """Pack a capsule that owns ``owned``, and write a result that is complete except for the file name."""
    ws = make_workspace(root)
    assert main(["-C", str(ws), "capsule", "pack", "DEV-001", "--files", owned]) == 0
    capsule_file = next((ws / ho.DIR).glob("DEV-001-*.json"))
    capsule = json.loads(capsule_file.read_text(encoding="utf-8"))
    result = ws / "result.json"
    result.write_text(json.dumps({"capsule_id": capsule["capsule_id"], "changed_files": [name], "evidence": [{"ac": "AC-1", "proof": "t"}],
                                  "commands": [{"cmd": c, "exit_code": 0} for c in capsule["verify"]]}), encoding="utf-8")
    capsys.readouterr()
    return ws, str(capsule_file), str(result)


UNSAFE = ["src/api/../../../etc/hosts", "src/api/..", "src/api/./a.py", "src/api//a.py", "src/api/", "/etc/hosts", "C:/x.py", "C:x.py",
          "src\\api\\..\\x.py"]
PROTECTED = [".git/config", ".GIT/config", ".agtoosa/policy.yml"]


@pytest.mark.parametrize("name,kind", [(n, "unsafe-path") for n in UNSAFE] + [(n, "out-of-scope") for n in PROTECTED])
def test_an_unsafe_name_is_refused_by_every_command_and_nothing_is_recorded(tmp_path, capsys, name, kind):
    # DEV-361 AC-1
    ws, capsule, result = returned(tmp_path, capsys, "**", name)
    before = sorted((ws / ho.DIR).iterdir())
    for argv in (["capsule", "return", "DEV-001", result], ["import", "check", capsule, result], ["import", "run", capsule, result]):
        assert main(["-C", str(ws), *argv]) == 1, argv
        assert kind in capsys.readouterr().out, argv
    assert sorted((ws / ho.DIR).iterdir()) == before


def test_a_name_cannot_leave_the_owned_folder(tmp_path, capsys):
    # DEV-361 AC-1
    ws, _, result = returned(tmp_path, capsys, "src/api/**", "src/api/../main.py")
    assert main(["-C", str(ws), "capsule", "return", "DEV-001", result]) == 1


@pytest.mark.parametrize("name", ["src/api/a.py", "src/api/v1.2/..a.py", "src/api/my file é.py", "src/api/.gitignore"])
def test_a_plain_name_in_the_owned_folder_is_accepted(tmp_path, capsys, name):
    # DEV-361 AC-2
    ws, _, result = returned(tmp_path, capsys, "src/api/**", name)
    assert main(["-C", str(ws), "capsule", "return", "DEV-001", result]) == 0
