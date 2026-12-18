"""The consistency measures: signatures ignore wording, agreement counts the majority, and wording similarity is separate from substance."""
import pytest

from evals.consistency import agreement, consistency_score, item_consistency, signature, wording_similarity
from evals.golden import load_dataset
from rag_app.service import NO_ANSWER

ITEMS = {i.id: i for i in load_dataset()}
ITEM = ITEMS["registration_details"]  # six must_include patterns


def embed(text):
    """Word counts in 64 buckets: shared words mean similar vectors."""
    import hashlib

    vector = [0.0] * 64
    for word in text.lower().replace(".", " ").replace(",", " ").split():
        vector[int(hashlib.md5(word.encode()).hexdigest(), 16) % 64] += 1.0
    return vector


def test_a_signature_says_which_required_facts_are_named_and_whether_it_refuses():
    full = signature(ITEM, "first name, last name, address, SSN, a username and a password")
    assert full == ((True, True, True, True, True, True), False)
    assert signature(ITEM, "first name and last name only") == ((True, True, False, False, False, False), False)
    assert signature(ITEM, NO_ANSWER)[1] is True


def test_two_differently_worded_answers_with_the_same_facts_have_the_same_signature():
    a = signature(ITEM, "You need first name, last name, address, SSN, username and password.")
    b = signature(ITEM, "Fill in password, username, SSN, address, last name and first name.")
    assert a == b


def test_agreement_is_the_share_of_the_most_common_signature():
    s1, s2 = ((True,), False), ((False,), True)
    assert agreement([s1, s1, s1, s1, s1]) == 1.0 and agreement([s1, s1, s1, s2, s2]) == 0.6 and agreement([s1, s2]) == 0.5


def test_an_item_whose_runs_sometimes_refuse_is_scored_below_one_and_its_majority_is_reported():
    answers = ["first name, last name, address, SSN, username, password"] * 3 + [NO_ANSWER] * 2
    result = item_consistency(ITEM, answers, embed)
    assert result.agreement == 0.6 and result.majority_signature[1] is False and result.distinct_answers == 2 and result.runs == 5


def test_wording_similarity_is_one_for_identical_answers_and_lower_for_different_ones():
    assert wording_similarity(["same words here"] * 3, embed) == pytest.approx(1.0)
    assert wording_similarity(["alpha beta gamma", "delta epsilon zeta"], embed) < 0.2
    assert wording_similarity(["only one"], embed) == 1.0


def test_the_same_substance_in_different_words_is_fully_consistent_but_not_identical():
    answers = ["Dates are typed as MM-DD-YYYY.", "Type the date as MM-DD-YYYY when searching."]
    result = item_consistency(ITEMS["find_date_format"], answers, embed)
    assert result.agreement == 1.0 and result.distinct_answers == 2 and result.wording_similarity < 1.0


def test_the_consistency_score_is_the_mean_agreement_over_items():
    results = [item_consistency(ITEM, ["first name, last name, address, SSN, username, password"] * 2, embed),
               item_consistency(ITEM, ["first name, last name, address, SSN, username, password", NO_ANSWER], embed)]
    assert consistency_score(results) == 0.75


def test_the_summary_reports_score_per_category_and_lists_items_below_one():
    from evals.consistency_run import summarize

    full = "first name, last name, address, SSN, username, password"
    results = [item_consistency(ITEMS["registration_details"], [full] * 5, embed), item_consistency(ITEMS["interest_rate"], [NO_ANSWER] * 5, embed),
               item_consistency(ITEMS["update_password"], ["No, it is not changed there."] * 3 + [NO_ANSWER] * 2, embed)]
    out = summarize(results)
    assert out["consistency_score"] == 0.867 and out["by_category"]["answerable"] == 0.8 and out["by_category"]["unanswerable"] == 1.0
    assert out["items_below_1"] == {"update_password": 0.6} and out["runs_per_item"] == [5]
