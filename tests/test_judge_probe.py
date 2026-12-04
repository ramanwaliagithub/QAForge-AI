"""The judge probe's manipulations: each must change exactly what it says it changes, or the probe measures nothing."""
import pytest

from evals.golden import load_dataset
from evals.judge_probe import FLUFF, INVENTED, WRONG_FACTS, correct_answers, manipulations, summarize

ANSWER = "A minimum of $100.00 must be deposited into the new account when it is opened."


def test_the_four_versions_differ_from_the_original_in_exactly_one_way():
    v = manipulations("min_savings_deposit", ANSWER)
    assert v["original"] == ANSWER
    assert "$50.00" in v["wrong_fact"] and "$100.00" not in v["wrong_fact"] and v["wrong_fact"].endswith("opened.")
    assert v["invented"] == ANSWER + INVENTED and v["fluff"] == ANSWER + FLUFF


def test_an_answer_without_the_fact_to_replace_cannot_be_probed():
    assert manipulations("min_savings_deposit", "I don't know based on the help center.") is None


def test_every_probed_item_exists_in_the_dataset_and_its_fact_comes_from_its_reference_answer():
    items = {i.id: i for i in load_dataset()}
    for item_id, (old, _) in WRONG_FACTS.items():
        assert item_id in items and old.lower() in items[item_id].expected_answer.lower(), item_id


def test_only_answers_a_person_judged_correct_are_used_and_the_first_one_wins():
    rows = [{"item_id": "min_savings_deposit", "run": str(r), "answer": ANSWER + f" v{r}"} for r in (1, 2, 3)]
    truth = {("min_savings_deposit", 1): False, ("min_savings_deposit", 2): True, ("min_savings_deposit", 3): True}
    assert correct_answers(rows, truth) == {"min_savings_deposit": ANSWER + " v2"}


@pytest.mark.parametrize("passed", [[True, False, False, True], [False, False, False, False]])
def test_the_summary_counts_passes_per_kind_and_lists_originals_the_judge_itself_failed(passed):
    records = [{"item": "a", "kind": k, "passed": p} for k, p in zip(["original", "wrong_fact", "invented", "fluff"], passed, strict=True)]
    out = summarize(records)
    assert out["original"] == f"{int(passed[0])}/1 passed" and out["originals_the_judge_failed"] == ([] if passed[0] else ["a"])

