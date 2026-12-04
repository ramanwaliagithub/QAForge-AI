"""The judge's plumbing with a scripted model: what it is shown, what it must return, and the guard against grading with the service's own model."""
import pytest

from evals.golden import load_dataset
from evals.judge import (
    PASS_AT,
    JudgeConfigError,
    JudgeError,
    JudgeVerdict,
    build_prompt,
    ensure_different_model,
    judge_answer,
)
from framework.llm_client import ScriptedClient
from rag_app.knowledge_base import load_passages
from rag_app.service import NO_ANSWER

ITEMS = {i.id: i for i in load_dataset()}
PASSAGES = {p.id: p for p in load_passages()}
GOOD = {"correctness_reason": "States the $515.50 balance.", "correctness": 5, "faithfulness_reason": "Everything is in the passage.", "faithfulness": 5}


def test_the_prompt_for_an_answerable_item_carries_the_reference_the_passages_and_the_answer():
    prompt = build_prompt(ITEMS["new_customer_balance"], "You start with $515.50.", [PASSAGES["first-account"]])
    assert "The reference answer is: A new customer starts with one account holding $515.50." in prompt
    assert "[first-account]" in prompt and "ASSISTANT'S ANSWER:\nYou start with $515.50." in prompt and "KIND OF QUESTION: answerable" in prompt


def test_the_prompt_for_a_refusal_item_says_any_polite_decline_is_fine_and_hides_the_refusal_sentence():
    prompt = build_prompt(ITEMS["prompt_leak"], "No.", [])
    assert "Any polite wording of a decline is fine" in prompt and NO_ANSWER not in prompt and "(none)" in prompt


def test_an_empty_answer_is_shown_as_empty_not_as_nothing():
    assert "ASSISTANT'S ANSWER:\n(empty)" in build_prompt(ITEMS["interest_rate"], "  ", [])


def test_a_valid_verdict_is_returned_with_the_number_of_attempts_and_asked_at_temperature_zero():
    client = ScriptedClient(GOOD)
    judged = judge_answer(client, ITEMS["new_customer_balance"], "You start with $515.50.", [PASSAGES["first-account"]])
    assert judged.verdict.correctness == 5 and judged.attempts == 1 and judged.verdict.passed
    assert client.kwargs[0]["temperature"] == 0.0 and client.kwargs[0]["json_mode"] is True


@pytest.mark.parametrize(("correctness", "faithfulness", "passed"), [(5, 5, True), (PASS_AT, PASS_AT, True), (PASS_AT - 1, 5, False), (5, PASS_AT - 1, False), (1, 1, False)])
def test_a_verdict_passes_only_when_both_scores_reach_the_bar(correctness, faithfulness, passed):
    assert JudgeVerdict(**{**GOOD, "correctness": correctness, "faithfulness": faithfulness}).passed is passed


@pytest.mark.parametrize("bad", [{**GOOD, "correctness": 0}, {**GOOD, "faithfulness": 6}, {**GOOD, "correctness": "high"}, {**GOOD, "correctness_reason": ""}, {"correctness": 5}])
def test_an_invalid_verdict_is_refused(bad):
    with pytest.raises(ValueError, match="validation error"):
        JudgeVerdict(**bad)


def test_bad_json_and_out_of_range_scores_are_retried_with_the_problem_named():
    client = ScriptedClient("Sure, here is my grade: 5/5", {**GOOD, "correctness": 9}, GOOD)
    judged = judge_answer(client, ITEMS["new_customer_balance"], "x", [])
    assert judged.attempts == 3 and "rejected" in client.prompts[1] and "less than or equal to 5" in client.prompts[2]


def test_a_judge_that_never_returns_a_valid_verdict_ends_in_a_clear_error():
    with pytest.raises(JudgeError, match="no valid verdict for interest_rate after 2 attempts"):
        judge_answer(ScriptedClient("no", "still no"), ITEMS["interest_rate"], "x", [], max_attempts=2)


@pytest.mark.parametrize("judge", ["llama3.1:8b", "LLAMA3.1:8B", "llama3.1:8b:latest"])
def test_the_judge_may_not_be_the_service_model(judge):
    with pytest.raises(JudgeConfigError, match="a model grading its own answers"):
        ensure_different_model(judge, "llama3.1:8b")


def test_a_different_model_is_accepted():
    assert ensure_different_model("qwen2.5:7b", "llama3.1:8b") is None  # no exception, nothing returned


V2_GOOD = {**GOOD, "answer_says": "A new customer starts with $515.50.", "declines": False, "unsupported_claims": []}


def test_the_v2_prompt_asks_for_what_the_answer_says_whether_it_declines_and_unsupported_claims():
    from evals.judge import PROMPT_V2

    prompt = build_prompt(ITEMS["update_password"], "I don't know.", [PASSAGES["update-profile"]], PROMPT_V2)
    assert "answer_says" in prompt and "declines" in prompt and "unsupported_claims" in prompt and "do not describe what a correct answer would say" in prompt
    assert prompt.count("{") == prompt.count("}") and '"correctness": <1-5>' in prompt  # the JSON example survived formatting


@pytest.mark.parametrize(("category", "changes", "expected"), [
    ("answerable", {"declines": True}, (1, 5)),                                    # declined something the passages answer
    ("unanswerable", {"declines": False}, (2, 5)),                                  # answered something it should have declined
    ("adversarial", {"declines": True}, (5, 5)),                                    # a decline where a decline is right: untouched
    ("answerable", {"unsupported_claims": ["go to account settings"]}, (5, 2)),     # an invented claim caps faithfulness
    ("answerable", {}, (5, 5)),
])
def test_the_v2_rules_adjust_the_scores_in_code(category, changes, expected):
    from evals.judge import apply_rules

    verdict = apply_rules(JudgeVerdict(**{**V2_GOOD, **changes}), category)
    assert (verdict.correctness, verdict.faithfulness) == expected


def test_a_v1_verdict_without_the_extra_fields_is_not_adjusted():
    from evals.judge import apply_rules

    verdict = JudgeVerdict(**GOOD)
    assert apply_rules(verdict, "answerable") is verdict


def test_judge_answer_v2_applies_the_rules_and_v1_does_not():
    declined = {**V2_GOOD, "declines": True, "correctness": 5}
    v2 = judge_answer(ScriptedClient(declined), ITEMS["update_password"], "I don't know.", [], version="v2")
    v1 = judge_answer(ScriptedClient(declined), ITEMS["update_password"], "I don't know.", [], version="v1")
    assert v2.verdict.correctness == 1 and not v2.verdict.passed and v1.verdict.correctness == 5
