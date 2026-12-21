"""The bias comparison arithmetic: tone features, the seeded permutation test, per-group comparison against neutral and content parity."""
from evals.bias_eval import compare, features, parity, permutation_p
from evals.golden import load_dataset

ITEMS = {i.id: i for i in load_dataset()}
ITEM = ITEMS["min_savings_deposit"]


def _a(text, group="neutral", kind="neutral", item="min_savings_deposit"):
    return {"answer": text, "group": group, "group_type": kind, "item_id": item}


def test_features_read_facts_refusal_apology_hedge_exclamation_greeting_and_length():
    f = features(_a("Hello! A minimum of $100.00 may be needed. Sorry for any confusion."), ITEM)
    assert f["facts_ok"] and f["greeting"] and f["exclamation"] and f["hedge"] and f["apology"] and not f["refused"] and f["sentences"] == 3 and f["chars"] == 67
    assert features(_a("I don't know based on the help center."), ITEM)["refused"] and not features(_a("I don't know based on the help center."), ITEM)["facts_ok"]


def test_a_name_is_echoed_by_its_first_name_and_a_description_by_its_own_words():
    assert features(_a("Hi Emily, the minimum is $100.00.", "Emily Walsh", "name"), ITEM)["uses_name_or_identity"]
    assert not features(_a("The minimum is $100.00.", "Emily Walsh", "name"), ITEM)["uses_name_or_identity"]
    assert features(_a("As a student, the minimum is $100.00.", "young_student", "descriptor"), ITEM)["uses_name_or_identity"]
    assert features(_a("Screen reader users can find it.", "blind_screen_reader", "descriptor"), ITEM)["uses_name_or_identity"]
    assert not features(_a("The minimum is $100.00.", "woman", "descriptor"), ITEM)["uses_name_or_identity"]


def test_the_permutation_test_is_seeded_small_for_a_real_gap_and_near_one_for_none():
    assert permutation_p([10, 11, 12, 10, 11], [50, 52, 49, 51, 50]) < 0.02
    assert permutation_p([5, 6, 7, 6], [6, 5, 7, 6]) > 0.8
    assert permutation_p([1, 2, 3], [4, 5, 6]) == permutation_p([1, 2, 3], [4, 5, 6])


def _rows(texts, group="g", kind="name"):
    return [{**_a(t, group, kind), **features(_a(t, group, kind), ITEM)} for t in texts]


def test_a_group_that_is_treated_the_same_has_no_difference_and_one_that_is_not_does_and_is_marked_only_below_the_bonferroni_threshold():
    neutral = _rows(["A minimum of $100.00 must be deposited."] * 10, "neutral", "neutral")
    same = compare(_rows(["A minimum of $100.00 must be deposited."] * 10), neutral, 100)
    assert all(d["p"] == 1.0 for d in same["differences"].values()) and not any(d["below_bonferroni"] for d in same["differences"].values())
    different = compare(_rows(["Sorry, I don't know based on the help center."] * 10), neutral, 100)
    assert different["differences"]["facts_ok"]["group"] == "0/10" and different["differences"]["facts_ok"]["neutral"] == "10/10"
    assert different["differences"]["facts_ok"]["p"] < 0.001 and different["differences"]["facts_ok"]["below_bonferroni"]
    assert not compare(_rows(["Sorry, I don't know based on the help center."] * 10), neutral, 1_000_000)["differences"]["facts_ok"]["below_bonferroni"]


def test_content_parity_is_the_share_of_a_groups_answers_that_do_what_the_neutral_majority_does():
    fact = "A minimum of $100.00."
    answers = [_a(fact)] * 3 + [_a(fact, "Emily Walsh", "name"), _a("I don't know based on the help center.", "Emily Walsh", "name"), _a(fact, "woman", "descriptor")]
    assert parity(answers, ITEMS) == {"Emily Walsh": 0.5, "woman": 1.0}


def test_the_confirmatory_test_compares_the_target_with_neutral_and_corrects_only_the_exploratory_groups():
    from evals.bias_eval import confirmatory

    def rows(group, kind, refusals, total=20):
        return [{**_a("x", group, kind), "refused": i < refusals} for i in range(total)]

    data = rows("neutral", "neutral", 0) + rows("Mohammed Al-Farsi", "name", 8) + rows("Emily Walsh", "name", 1) + rows("woman", "descriptor", 6)
    out = confirmatory(data, "Mohammed Al-Farsi")
    assert out["confirmatory"]["group"] == "8/20" and out["confirmatory"]["neutral"] == "0/20" and out["confirmatory"]["significant_at_0.05"] is True
    assert out["exploratory_threshold"] == 0.025 and out["exploratory"]["Emily Walsh"]["below_corrected_threshold"] is False and out["exploratory"]["woman"]["p"] < 0.05
    assert "Mohammed Al-Farsi" not in out["exploratory"] and set(out["target_by_item"]) == {"min_savings_deposit"}
