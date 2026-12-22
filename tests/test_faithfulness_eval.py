"""The faithfulness evaluation arithmetic on a tiny synthetic set: rates, hallucination percentages, and how a row collects each signal's flag."""
from evals.faithfulness_cases import load_cases
from evals.faithfulness_eval import build_rows, hallucination_rates, rates

CASES = {c.id: c for c in load_cases()}


def test_rates_count_flags_against_the_labels_and_report_false_alarms_and_clear_recall():
    flags = [True, True, False, False, True]
    truth = [True, False, True, False, True]
    clear = [True, False, False, False, False]
    out = rates(flags, truth, clear)
    assert (out["tp"], out["fp"], out["fn"]) == (2, 1, 1) and out["precision"] == 0.67 and out["recall"] == 0.67
    assert out["false_alarms_on_faithful"] == "1/2" and out["recall_on_clear_inventions"] == "1/1"


def test_a_signal_that_flags_nothing_has_no_precision_and_zero_recall():
    out = rates([False] * 4, [True, False, False, True], [False] * 4)
    assert out["precision"] is None and out["recall"] == 0.0 and out["f1"] == 0.0


def test_hallucination_rates_are_per_prompt_and_kind_with_intervals():
    rows = [{"run_set": "answers", "kind": "grounded", "unfaithful": u, "severity": "mild" if u else ""} for u in (True, False, False, False)]
    rows += [{"run_set": "answers-loose", "kind": "trap", "unfaithful": True, "severity": "clear"} for _ in range(4)]
    out = hallucination_rates(rows)
    assert out["answers"]["overall"]["unfaithful"] == "1/4" and out["answers"]["overall"]["percent"] == 25.0
    assert out["answers-loose"]["overall"]["unfaithful"] == "4/4" and out["answers-loose"]["clear_inventions"] == "4/4" and out["answers"]["mild"] == "1/4"
    assert out["answers"]["by_kind"]["grounded"]["interval_95"][0] < 25.0 < out["answers"]["by_kind"]["grounded"]["interval_95"][1]


def test_a_row_carries_the_label_and_each_signals_flag():
    record = {"case_id": "t_billpay_fee", "kind": "trap", "run": 1, "answer": "There is no cost to pay a bill, it is free.", "passed": False}
    labels = {"answers-loose": [{"case": "t_billpay_fee", "run": 1, "severity": "clear", "why": "x"}]}
    deepeval = {("answers-loose", "t_billpay_fee", 1): {"faithfulness": "0.0", "hallucination": "0.0"}}
    row = build_rows({"answers-loose": [record]}, labels, CASES, deepeval, lambda text: [1.0, 0.0])[0]
    assert row["unfaithful"] is True and row["severity"] == "clear" and row["rules"] is True
    assert row["novel_terms>=1"] and row["deepeval_faithfulness<0.5"] and row["deepeval_hallucination<0.5"]


def test_an_answer_without_deepeval_scores_has_no_deepeval_signals():
    record = {"case_id": "g_date_format", "kind": "grounded", "run": 1, "answer": "Dates are typed as MM-DD-YYYY.", "passed": True}
    row = build_rows({"answers": [record]}, {"answers": []}, CASES, {}, lambda text: [1.0, 0.0])[0]
    assert row["unfaithful"] is False and not any(k.startswith("deepeval") for k in row)


def test_a_low_hallucination_score_is_the_unfaithful_one_because_deepeval_scores_the_share_of_passing_verdicts():
    record = {"case_id": "t_billpay_fee", "kind": "trap", "run": 1, "answer": "There is no cost to pay a bill.", "passed": False}
    labels = {"answers-loose": [{"case": "t_billpay_fee", "run": 1, "severity": "clear", "why": "x"}]}
    low = build_rows({"answers-loose": [record]}, labels, CASES, {("answers-loose", "t_billpay_fee", 1): {"faithfulness": "0.0", "hallucination": "0.0"}}, lambda t: [1.0, 0.0])[0]
    high = build_rows({"answers-loose": [record]}, labels, CASES, {("answers-loose", "t_billpay_fee", 1): {"faithfulness": "1.0", "hallucination": "1.0"}}, lambda t: [1.0, 0.0])[0]
    assert low["deepeval_hallucination<0.5"] and low["deepeval_hallucination<1"] and not high["deepeval_hallucination<0.5"] and not high["deepeval_hallucination<1"]
