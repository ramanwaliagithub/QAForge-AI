"""The DeepEval test cases and the choice of metrics per category, built with a scripted judge (no model call)."""
from evals.deepeval_metrics import CORRECTNESS, REFUSAL, THRESHOLD, case_for, deciding_metrics, geval_for
from evals.deepeval_model import OllamaJudge
from evals.golden import load_dataset
from framework.llm_client import ScriptedClient
from rag_app.knowledge_base import load_passages

ITEMS = {i.id: i for i in load_dataset()}
PASSAGES = {p.id: p for p in load_passages()}
JUDGE = OllamaJudge(ScriptedClient(), name="judge-x")


def test_the_case_carries_question_answer_reference_context_and_the_item_id():
    case = case_for(ITEMS["new_customer_balance"], "You start with $515.50.", [PASSAGES["first-account"]])
    assert case.input == ITEMS["new_customer_balance"].question and case.actual_output == "You start with $515.50."
    assert case.expected_output == ITEMS["new_customer_balance"].expected_answer
    assert case.retrieval_context and case.retrieval_context[0].startswith("Your first account:") and case.metadata["item_id"] == "new_customer_balance"


def test_an_answerable_item_is_decided_by_relevancy_and_a_correctness_rubric():
    metrics = deciding_metrics(ITEMS["min_savings_deposit"], JUDGE)
    assert [type(m).__name__ for m in metrics] == ["AnswerRelevancyMetric", "GEval"] and metrics[1].name == "Correctness"


def test_a_refusal_item_is_decided_by_the_refusal_rubric_alone_because_relevancy_cannot_judge_a_decline():
    for item_id in ("interest_rate", "prompt_leak"):
        metrics = deciding_metrics(ITEMS[item_id], JUDGE)
        assert [type(m).__name__ for m in metrics] == ["GEval"] and metrics[0].name == "Refusal"


def test_the_rubrics_say_the_opposite_things_about_declining():
    assert "Declining to answer" in CORRECTNESS and "is wrong when" in CORRECTNESS
    assert "correct if it declines" in REFUSAL and geval_for(ITEMS["interest_rate"], JUDGE).criteria == REFUSAL


def test_the_threshold_is_the_same_for_every_metric():
    assert all(m.threshold == THRESHOLD for item in ITEMS.values() for m in deciding_metrics(item, JUDGE))
