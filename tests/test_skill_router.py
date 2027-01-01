import json

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import skill_router as sk


def cfg(tmp_path, text):
    (tmp_path / ".agtoosa").mkdir(exist_ok=True)
    (tmp_path / ".agtoosa/skills.yml").write_text(text, encoding="utf-8")


def test_same_input_always_routes_the_same(tmp_path):
    text = "please refactor and rename this, then review it"
    results = {json.dumps(sk.route(tmp_path, text), sort_keys=True) for _ in range(5)}
    assert len(results) == 1
    assert sk.route(tmp_path, text)["skill"] == "agtoosa-refactor"  # two triggers beat one at equal priority


def test_priority_beats_trigger_count(tmp_path):
    cfg(tmp_path, "skills:\n  agtoosa-explore:\n    priority: 99\n    triggers: [review]\n")
    assert sk.route(tmp_path, "review refactor rename")["skill"] == "agtoosa-explore"


def test_no_match_uses_fallback_and_says_so(tmp_path):
    res = sk.route(tmp_path, "hello there")
    assert res["via"] == "fallback" and res["skill"] == "ag" and res["candidates"] == [] and res["install"] == ""


def test_custom_default_fallback(tmp_path):
    cfg(tmp_path, "default_fallback: agtoosa-review\n")
    assert sk.route(tmp_path, "zzz")["skill"] == "agtoosa-review"


def test_whole_word_match_only(tmp_path):
    assert sk.route(tmp_path, "the specification")["via"] == "fallback"  # 'spec' is not inside 'specification' as a word


def test_deprecated_skill_redirects(tmp_path):
    cfg(tmp_path, "skills:\n  agtoosa-review:\n    status: deprecated\n    replaced_by: agtoosa-refactor\n")
    res = sk.route(tmp_path, "review this")
    assert res["skill"] == "agtoosa-refactor" and res["via"] == "replacement" and "deprecated" in res["note"]


def test_deprecated_without_replacement_falls_back(tmp_path):
    cfg(tmp_path, "skills:\n  agtoosa-review:\n    status: deprecated\n")
    assert sk.route(tmp_path, "review this")["via"] == "fallback"
    assert any("deprecated without" in p["message"] for p in sk.check(tmp_path))


def test_builtin_catalog_is_consistent():
    assert not [p for p in sk.check(None) if p["level"] == "error"]


def test_governance_catches_bad_fallback_cycle_and_ties(tmp_path):
    cfg(tmp_path, "skills:\n  a1:\n    priority: 5\n    triggers: [x]\n    fallback: a2\n  a2:\n    priority: 5\n    triggers: [x]\n    fallback: a1\n"
                  "  a3:\n    priority: 1\n    triggers: [y]\n    fallback: nope\n")
    msgs = " | ".join(p["message"] for p in sk.check(tmp_path))
    assert "fallback cycle" in msgs and "'nope' is not in the catalog" in msgs and "share trigger" in msgs


def test_unknown_keys_rejected(tmp_path):
    cfg(tmp_path, "skills:\n  foo:\n    bogus: 1\n")
    with pytest.raises(sk.RouterError):
        sk.load_catalog(tmp_path)


def test_cli_route_and_check(tmp_path, capsys):
    assert main(["--workspace", str(tmp_path), "skill", "route", "draw", "an", "architecture", "diagram", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["skill"] == "agtoosa-architecture"
    cfg(tmp_path, "skills:\n  a3:\n    priority: 1\n    triggers: [y]\n    fallback: nope\n")
    assert main(["--workspace", str(tmp_path), "skill", "check"]) == 1


def test_plain_phrases_route_to_the_simple_flow(tmp_path):
    cases = {
        "plan this feature for me": "ag-plan",
        "start a project": "ag-plan",
        "build the next task": "ag-build",
        "ship it": "ag-ship",
        "save a handoff for the next session": "ag-handoff",
        "clear context and end this session": "ag-handoff",
        "what next": "ag",
        "review the master plan": "ag-status",
        "show the plan health": "ag-status",
        "where is the parser": "agtoosa-explore",
    }
    for text, want in cases.items():
        assert sk.route(tmp_path, text)["skill"] == want, text


def test_a_removed_command_is_never_the_answer(tmp_path):
    # DEV-349 AC-5
    from agtoosa.workflow import workflow_skills as ws
    for text in ("spec", "write a spec", "approve the user story", "acceptance criteria", "next", "review", "status", "agi", "zzz"):
        assert sk.route(tmp_path, text)["skill"] not in ws.REMOVED, text
    cfg(tmp_path, "default_fallback: agi-status\nskills:\n  agtoosa-review:\n    status: deprecated\n    replaced_by: agtoosa-spec\n")
    assert sk.route(tmp_path, "review this")["skill"] == "ag-status"
    assert sk.route(tmp_path, "zzz")["skill"] == "ag-status"
    assert not [p for p in sk.check(tmp_path) if p["level"] == "error"]


def test_an_opt_in_command_that_is_missing_names_its_install_command(tmp_path, capsys):
    # DEV-349 AC-5
    from agtoosa.workflow import workflow_skills as ws
    ask = ["-C", str(tmp_path), "skill", "route", "where", "is", "the", "parser"]
    assert main(ask) == 0
    assert "/agtoosa-explore is not installed here" in (out := capsys.readouterr().out) and ws.ADVANCED_INSTALL in out
    assert main(["-C", str(tmp_path), "skill", "install", "--workflows", "--advanced"]) == 0
    capsys.readouterr()
    assert main(ask) == 0 and "not installed" not in capsys.readouterr().out


@pytest.mark.parametrize("text, skill", [("/ag-ship", "ag-ship"), ("/ag ship", "ag-ship"), ("/ag-plan add a release page", "ag-plan"),
                                         ("/ag-build", "ag-build"), ("/ag next", "ag"), ("/ag shipping page is broken", "ag"),
                                         ("/ag-next", "ag")])
def test_typed_commands_and_aliases_resolve_first(tmp_path, text, skill):
    # DEV-409 AC-3
    assert sk.route(tmp_path, text)["skill"] == skill


def test_a_switched_off_command_stays_unavailable_and_allows_nothing(tmp_path):
    # DEV-409 AC-3 AC-4
    cfg(tmp_path, "skills:\n  ag-ship:\n    status: off\n")
    res = sk.route(tmp_path, "/ag-ship")
    assert res["skill"] != "ag-ship" and res["intent"]["effects"] == ["read"]


def test_a_skill_match_alone_grants_nothing(tmp_path):
    # DEV-409 AC-4
    before = list(tmp_path.rglob("*"))
    res = sk.route(tmp_path, "how does the release work?")
    assert res["skill"] == "ag-ship" and res["intent"]["effects"] == ["read"]
    assert sk.route(tmp_path, "/ag-ship --status")["intent"]["effects"] == ["read"]
    assert list(tmp_path.rglob("*")) == before
