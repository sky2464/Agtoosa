import pytest

from agtoosa.workflow import ideas, intent


def plan(root, text="# Plan\n\nMy notes.\n"):
    (root / "docs").mkdir(exist_ok=True)
    (root / ideas.PLAN).write_text(text, encoding="utf-8")


def read(root):
    return (root / ideas.PLAN).read_text(encoding="utf-8")


def test_saving_makes_one_proposal_with_no_story_number(tmp_path):
    # DEV-417 AC-1
    plan(tmp_path)
    first = ideas.capture(tmp_path, "save dark mode for later")
    again = ideas.capture(tmp_path, "add dark mode to the backlog")
    assert first["created"] and not again["created"] and first["id"] == again["id"]
    assert read(tmp_path).count("IDEA-") == 1 and "DEV-" not in read(tmp_path) and "My notes." in read(tmp_path)


def test_ideas_stay_local_until_there_is_a_plan(tmp_path):
    # DEV-417 AC-1
    ideas.capture(tmp_path, "save payments for later")
    assert (tmp_path / ideas.NOTES).is_file() and not (tmp_path / "docs").exists()


def test_musing_grants_no_write_and_promotion_keeps_manual_text(tmp_path):
    # DEV-417 AC-2
    assert intent.BACKLOG not in intent.classify("I wonder about payments").effects
    assert intent.BACKLOG not in intent.classify("don't add payments").effects
    plan(tmp_path)
    item = ideas.capture(tmp_path, "save payments for later")
    plan(tmp_path, read(tmp_path) + "\nAdded by hand.\n")
    done = ideas.decide(tmp_path, item["id"], "promoted", "the user asked for it")
    assert done["next"] == "plan it with the interview" and "Added by hand." in read(tmp_path) and "DEV-" not in read(tmp_path)
    with pytest.raises(ideas.IdeaError):
        ideas.decide(tmp_path, "IDEA-00000000", "deferred")
    plan(tmp_path, ideas.START + "\n")
    with pytest.raises(ideas.IdeaError, match="damaged"):
        ideas.capture(tmp_path, "save search for later")


def test_deferring_records_the_decision_and_its_history(tmp_path):
    # DEV-417 AC-5
    plan(tmp_path, "# Plan\n\n- [ ] Task 1.1: active\n")
    item = ideas.capture(tmp_path, "save exports for later")
    later = ideas.decide(tmp_path, item["id"], "deferred", "after launch")
    assert "was proposed: after launch" in later["note"] and "- [ ] Task 1.1: active" in read(tmp_path)
    assert [i["state"] for i in ideas.listing(tmp_path)] == ["deferred"]
