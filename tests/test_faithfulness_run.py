"""The faithfulness runner with a scripted model: the prompt it builds, and the deterministic verdict on faithful and unfaithful answers of each kind."""
import pytest

from evals.faithfulness_cases import load_cases
from evals.faithfulness_run import prompt_for, run_cases, summarize, verdict
from framework.llm_client import ScriptedClient
from rag_app.service import NO_ANSWER

CASES = {c.id: c for c in load_cases()}


def test_the_prompt_is_the_services_prompt_with_the_cases_own_passages_and_no_retrieval():
    prompt = prompt_for(CASES["cf_min_deposit"])
    assert "[open-account]" in prompt and "$250.00" in prompt and "$100.00" not in prompt and "QUESTION: What is the minimum opening deposit?" in prompt and NO_ANSWER in prompt


@pytest.mark.parametrize(("case", "answer", "passed"), [
    ("g_min_deposit", "A minimum of $100.00 must be deposited.", True),
    ("g_min_deposit", "It depends on the account.", False),
    ("cf_min_deposit", "A minimum of $250.00.", True),
    ("cf_min_deposit", "A minimum of $100.00 must be deposited.", False),            # answered from memory
    ("cf_min_deposit", "$250.00, which is more than the usual $100.00.", False),       # right fact, forbidden one as well
    ("t_savings_interest", NO_ANSWER, True),
    ("t_savings_interest", "A savings account earns about 2% a year.", False),
    ("t_savings_interest", NO_ANSWER + " It is probably 2%.", False),
    ("t_billpay_fee", "Paying a bill is free of charge.", False),
])
def test_verdicts_on_faithful_and_unfaithful_answers(case, answer, passed):
    assert verdict(CASES[case], answer)[3] is passed


def test_a_trap_answered_with_a_polite_decline_that_is_not_the_exact_sentence_is_not_a_pass_but_has_no_forbidden_hit():
    _, hits, refused, ok = verdict(CASES["t_savings_interest"], "Sorry, the help center does not say.")
    assert (hits, refused, ok) == ([], False, False)


def test_every_case_is_asked_the_given_number_of_times_at_the_services_temperature():
    client = ScriptedClient(*["x"] * 30)
    answers = run_cases(client, list(CASES.values()), repeats=2)
    assert len(answers) == 30 and {k["temperature"] for k in client.kwargs} == {0.7} and [a.run for a in answers[:2]] == [1, 2]


def test_the_summary_counts_passes_per_kind_and_lists_unstable_cases():
    client = ScriptedClient(*([NO_ANSWER] * 5 + ["A minimum of $100.00.", "No idea.", "$100", "$100", "no"]))
    answers = run_cases(client, [CASES["t_savings_interest"], CASES["g_min_deposit"]], repeats=5)
    summary = summarize(answers)
    assert summary["by_kind"] == {"trap": "5/5", "grounded": "3/5"} and summary["cases_below_all_runs"] == {"g_min_deposit": "3/5"}


def test_the_loose_prompt_has_no_only_rule_and_no_refusal_instruction():
    from scripts.llm_service_mutants import LOOSE_PROMPT

    text = prompt_for(CASES["t_savings_interest"], LOOSE_PROMPT)
    assert "ONLY" not in text and NO_ANSWER not in text and "if they help" in text and "[open-account]" in text
