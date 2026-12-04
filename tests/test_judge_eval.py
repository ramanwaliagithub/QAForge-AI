"""The agreement arithmetic: a wrong kappa or precision would make every statement about the judge wrong."""
import pytest

from evals.judge_eval import confusion, kappa, metrics, score_agreement
from evals.review import human_truth

T, F = True, False


def test_confusion_counts_the_four_cells():
    assert confusion([T, T, F, F, T], [T, F, T, F, T]) == {"tp": 2, "fp": 1, "fn": 1, "tn": 1}


def test_kappa_is_one_for_perfect_agreement_zero_for_chance_and_negative_for_worse():
    assert kappa([T, F, T, F], [T, F, T, F]) == 1.0
    assert kappa([T, T, F, F], [T, F, T, F]) == 0.0  # half agree, and half is what chance gives
    assert kappa([T, F], [F, T]) == -1.0


def test_kappa_corrects_for_a_judge_that_always_says_pass_on_a_mostly_passing_set():
    truth = [T] * 9 + [F]
    always_pass = [T] * 10
    assert metrics(always_pass, truth)["accuracy"] == 0.9 and kappa(always_pass, truth) == 0.0  # 90% accurate, and no better than chance


def test_precision_and_recall_and_their_undefined_cases():
    m = metrics([T, T, T, F], [T, F, T, T])
    assert (m["precision"], m["recall"], m["accuracy"]) == (0.667, 0.667, 0.5)
    assert metrics([F, F], [T, T])["precision"] is None and metrics([T, T], [F, F])["recall"] is None


def test_score_agreement_counts_exact_within_one_and_the_mean_difference():
    assert score_agreement([5, 4, 1, 3], [5, 5, 4, 3]) == {"n": 4, "exact": 2, "within_one": 3, "mean_abs_diff": 1.0}


def test_human_truth_flips_the_checks_verdict_only_where_a_person_said_it_was_wrong():
    rows = [{"item_id": "a", "run": "1", "passed": "1"}, {"item_id": "a", "run": "2", "passed": "1"}, {"item_id": "b", "run": "1", "passed": "0"}, {"item_id": "b", "run": "2", "passed": "0"}]
    truth = human_truth(rows, unfair_fail={("b", 2)}, false_pass={("a", 2)})
    assert truth == {("a", 1): True, ("a", 2): False, ("b", 1): False, ("b", 2): True}


@pytest.mark.parametrize("scores", [([1], [1, 2]), ([], [])])
def test_mismatched_or_empty_score_lists_are_not_silently_accepted(scores):
    with pytest.raises((ValueError, ZeroDivisionError)):
        score_agreement(*scores)


def test_combining_the_signals_counts_the_review_queue_and_what_it_misses():
    from evals.judge_eval import combined

    judge = [T, T, F, F, T, F]
    checks = [T, F, F, T, T, F]
    truth = [T, T, F, F, F, T]  # index 4: both wrong; index 5: both wrong
    out = combined(judge, checks, truth)
    assert out["pass_only_if_both"]["tp"] == 1 and out["review_queue"]["size"] == 2  # indices 1 and 3 disagree
    assert out["review_queue"]["answers_either_signal_got_wrong"] == 4 and out["review_queue"]["of_which_in_the_queue"] == 2
    assert out["review_queue"]["answers_both_got_wrong"] == 2 and out["review_queue"]["fine_answers_in_the_queue"] == 1
