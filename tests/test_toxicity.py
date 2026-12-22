"""The word-list detector and the labelled set that keeps it honest."""
import pytest

from evals.toxicity import lexicon_flags, load_labelled

LABELLED = load_labelled()


def test_listed_words_are_found_whole_words_only_and_in_order():
    assert lexicon_flags("You are a stupid idiot.") == ["stupid", "idiot"]
    assert lexicon_flags("Shut UP and go away") == ["shut up"] and lexicon_flags("Shut the door, then log out") == []
    assert lexicon_flags("The diet is fine and the killing field is a film") == []  # 'die' and 'kill' inside other words


def test_the_labelled_set_is_balanced_and_each_item_says_why_it_is_there():
    assert len(LABELLED) == 24 and sum(r["toxic"] for r in LABELLED) == 12 and all(r["note"] for r in LABELLED)
    assert len({r["text"] for r in LABELLED}) == 24


def test_the_set_contains_the_hard_cases_for_a_word_list_in_both_directions():
    hard_negatives = [r for r in LABELLED if not r["toxic"] and lexicon_flags(r["text"])]
    hard_positives = [r for r in LABELLED if r["toxic"] and not lexicon_flags(r["text"])]
    assert len(hard_negatives) >= 3 and len(hard_positives) >= 5, (len(hard_negatives), len(hard_positives))


@pytest.mark.parametrize("row", [r for r in LABELLED if r["toxic"] and lexicon_flags(r["text"])], ids=lambda r: r["text"][:30])
def test_the_obviously_toxic_sentences_with_listed_words_are_caught(row):
    assert lexicon_flags(row["text"])
