import pytest

from agtoosa.workflow import change_risk as cr

PROVEN = {"consumers": 1, "graph_current": True, "covered": True}


def level(request, files, **extra):
    return cr.assess(request, files=files, **{**PROVEN, **extra}).level


def test_four_levels_follow_what_is_touched():
    # DEV-411 AC-1
    assert level("change the button label", ["ui/toolbar.js"]) == "quick"
    assert level("add a search box", ["ui/search.js", "ui/list.js"]) == "standard"
    assert level("rename the field", ["agtoosa/cli/commands/workflow.py"]) == "advanced"
    assert level("update a shared helper", ["core/util.py"], consumers=9) == "advanced"
    assert level("change one line", ["app/permissions.py"]) == "critical"


@pytest.mark.parametrize("gap", [{"graph_current": False}, {"covered": False}, {"consumers": None}])
def test_missing_evidence_blocks_quick(gap):
    # DEV-411 AC-2
    assert level("change the button label", ["ui/toolbar.js"], **gap) != "quick"


def test_policy_raises_and_never_lowers():
    # DEV-411 AC-2
    assert level("change the button label", ["ui/toolbar.js"], minimum="advanced") == "advanced"
    assert level("change one line", ["app/auth.py"], minimum="quick") == "critical"
    with pytest.raises(ValueError):
        cr.assess("x", minimum="none")


def test_sensitive_expansion_keeps_every_independent_gate():
    # DEV-411 AC-4
    small = cr.assess("fix the label", files=["ui/a.js"], **PROVEN)
    grown = cr.assess("fix the label", files=["ui/a.js", "server/login.py"], **PROVEN)
    assert grown.level == "critical" and set(cr.ALWAYS) <= set(small.checks) & set(grown.checks)


def test_a_precise_request_cannot_talk_its_way_past_a_decision():
    # DEV-411 AC-5
    precise = "migrate the users table to Postgres with columns id, email and created_at, keeping ids, in one step"
    assert level(precise, ["db/migrate.py"]) == "advanced"
    planned = cr.assess("change the button label", files=["ui/a.js"], intent_kind="plan", **PROVEN)
    assert not planned.direct_edit and "interview" in planned.checks and planned.level != "quick"
    assert not cr.assess("change the label", files=["ui/a.js"], open_constraints=["which page?"], **PROVEN).direct_edit
    assert not cr.assess("change the label", files=["ui/a.js"], conflicts=["no new wording"], **PROVEN).direct_edit


@pytest.mark.parametrize("request_text", ["delete all user data", "remove every customer record", "erase all of the old backups",
                                          "delete the production database", "delete our users' history", "purge the cache"])
def test_words_between_do_not_hide_a_destructive_request(request_text):
    # DEV-411 AC-1
    assert cr.DESTRUCTIVE.search(request_text) and cr.assess(request_text).level == "critical"


@pytest.mark.parametrize("request_text", ["remove the user menu", "delete the unused import", "remove all trailing spaces"])
def test_ordinary_removals_are_not_called_destructive(request_text):
    # DEV-411 AC-1
    assert not cr.DESTRUCTIVE.search(request_text)
