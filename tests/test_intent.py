import pytest

from agtoosa.workflow import intent


@pytest.mark.parametrize("text", ["add payments", "Please fix the login button", "can you add a search bar?",
                                  "let's rename the export module", "the save button doesn't work"])
def test_a_clear_change_is_an_edit(text):
    # DEV-409 AC-1
    found = intent.classify(text)
    assert found.kind == "edit" and intent.EDIT in found.effects and intent.RELEASE not in found.effects


@pytest.mark.parametrize("text", ["save payments for later", "add dark mode to the backlog", "note AI search for later"])
def test_saving_for_later_never_edits_code(text):
    # DEV-409 AC-1 AC-5
    found = intent.classify(text)
    assert found.kind == "save" and intent.EDIT not in found.effects


@pytest.mark.parametrize("text", [
    "how hard is it to add payments?", "do not build payments", "don't release it", "could we add payments later?",
    "let's discuss whether we need payments", 'why does "release this version" appear in the docs?', '"release it"',
    "I wonder how others handle payments", "should I ship it?", "ship a button on the toolbar",
])
def test_questions_negations_and_quotes_grant_no_write(text):
    # DEV-409 AC-2
    effects = intent.classify(text).effects
    assert intent.RELEASE not in effects
    if "ship a button" not in text:
        assert effects == (intent.READ,)


def test_an_unclear_target_gets_one_question():
    # DEV-409 AC-2
    found = intent.classify("make it better")
    assert found.uncertain and found.question.count("?") == 1 and found.effects == (intent.READ,)


@pytest.mark.parametrize("text", ["release it", "ship it", "please publish v0.1.7", "deploy"])
def test_only_a_direct_instruction_releases(text):
    # DEV-409 AC-2
    assert intent.RELEASE in intent.classify(text).effects


@pytest.mark.parametrize("text, kind", [("did it publish?", "status"), ("what's left?", "status"), ("stop", "stop"),
                                        ("stop building and wait", "stop"), ("cancel the release", "stop")])
def test_status_reads_and_stop_wins(text, kind):
    # DEV-409 AC-5
    found = intent.classify(text)
    assert found.kind == kind and found.effects == (intent.READ,)


def test_classification_is_bounded_and_repeatable():
    # DEV-409 AC-4
    text = "add search " * 1000
    assert intent.classify(text) == intent.classify(text)
    assert len(intent.classify(text).target) <= 120
    assert intent.classify("").effects == (intent.READ,)
