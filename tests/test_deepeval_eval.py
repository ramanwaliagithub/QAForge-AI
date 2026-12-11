"""The DeepEval agreement arithmetic: ranks with ties, Spearman, and the per-metric summaries on a small synthetic result."""
import pytest

from evals.deepeval_eval import evaluate, ranks, spearman


def test_ranks_start_at_one_and_ties_share_the_average():
    assert ranks([10, 30, 20]) == [1.0, 3.0, 2.0]
    assert ranks([1, 1, 2, 2, 2]) == [1.5, 1.5, 4.0, 4.0, 4.0]


def test_spearman_is_one_for_the_same_order_minus_one_for_the_reverse_and_none_without_spread():
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == 1.0 and spearman([1, 2, 3, 4], [4, 3, 2, 1]) == -1.0
    assert spearman([1, 1, 1], [1, 2, 3]) is None


def test_spearman_handles_a_monotone_but_nonlinear_relation_as_perfect():
    assert spearman([1, 2, 3, 4], [1, 4, 9, 16]) == 1.0


def _row(item, run, category, relevancy, geval, passed, judge, checks, human):
    return {"item_id": item, "run": str(run), "category": category, "relevancy": str(relevancy), "geval": str(geval), "deepeval_passed": passed, "judge_passed": judge,
            "checks_passed": checks, "human_correct": human}


ROWS = [_row("a", 1, "answerable", 1.0, 1.0, "1", "1", "1", "1"), _row("a", 2, "answerable", 0.0, 0.0, "0", "0", "0", "0"),
        _row("b", 1, "unanswerable", 0.0, 1.0, "1", "1", "1", "1"), _row("b", 2, "unanswerable", 0.0, 0.0, "0", "1", "1", "1"), _row("c", 1, "answerable", 0.5, 0.2, "", "1", "1", "1")]


def test_an_answer_deepeval_could_not_score_is_counted_apart_and_left_out():
    out = evaluate(ROWS, {})
    assert out["answers_scored"] == 4 and out["answers_failed_to_score"] == 1


def test_each_signal_is_scored_against_the_human_truth_on_the_same_answers():
    out = evaluate(ROWS, {})
    assert out["deepeval_deciding"]["accuracy"] == 0.75 and out["deepeval_deciding"]["fn"] == 1   # fails the correct refusal b/2
    assert out["judge_day28_v2"]["accuracy"] == 1.0 and out["checks_day27"]["accuracy"] == 1.0  # the other two signals pass that correct refusal


def test_answer_relevancy_is_reported_per_category_and_alone_on_answerable_items():
    out = evaluate(ROWS, {})
    assert out["mean_answer_relevancy_by_category"] == {"answerable": 0.5, "unanswerable": 0.0}
    assert out["answer_relevancy_alone_on_answerable"]["n"] == 2


def test_the_geval_score_is_correlated_with_the_other_judges_correctness_on_the_answers_both_scored():
    out = evaluate(ROWS, {("a", 1): 5, ("a", 2): 1, ("b", 1): 5, ("b", 2): 1})
    assert out["geval_vs_day28_correctness_spearman"] == pytest.approx(1.0, abs=0.001)
    assert out["geval_score_distribution"] == {"0": 2, "0<s<1": 0, "1": 2}


def test_the_probe_summary_counts_passes_per_kind_and_metric():
    from evals.deepeval_probe import summarize

    records = [{"kind": k, "relevancy_passed": rp, "geval_passed": gp} for k, rp, gp in
               [("original", True, True), ("wrong_fact", True, False), ("invented", True, False), ("fluff", True, True), ("original", True, False)]]
    out = summarize(records)
    assert out["original/relevancy"] == "2/2 passed" and out["original/geval"] == "1/2 passed" and out["wrong_fact/relevancy"] == "1/1 passed" and out["wrong_fact/geval"] == "0/1 passed"
