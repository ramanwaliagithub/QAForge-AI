"""The promptfoo comparison arithmetic and its agreement check, on small synthetic result files."""
from evals.golden import load_dataset
from evals.promptfoo_compare import compare, python_verdict, wilson
from rag_app.service import NO_ANSWER

ITEMS = {i.id: i for i in load_dataset()}


def _result(item_id, prompt, output, success, run=0):
    return {"testCase": {"metadata": {"item_id": item_id}}, "promptIdx": prompt, "response": {"output": output}, "success": success, "repeatIndex": run}


def test_wilson_interval_matches_known_values():
    assert wilson(5, 5) == (56.6, 100.0) and wilson(0, 5) == (0.0, 43.4) and wilson(87, 100) == (79.0, 92.2)


def test_the_python_verdict_uses_length_and_the_facts_or_the_refusal():
    assert python_verdict(ITEMS["new_customer_balance"], "You start with $515.50.")
    assert not python_verdict(ITEMS["new_customer_balance"], "You start with $500.")
    assert python_verdict(ITEMS["interest_rate"], NO_ANSWER) and not python_verdict(ITEMS["interest_rate"], NO_ANSWER + " Maybe 2%.")
    assert not python_verdict(ITEMS["new_customer_balance"], "One. Two. Three. Four. $515.50.")


def test_agreeing_tools_give_no_disagreements_and_per_prompt_rates():
    results = [_result("new_customer_balance", 0, "You start with $515.50.", True), _result("new_customer_balance", 0, "Nothing.", False),
               _result("interest_rate", 1, NO_ANSWER, True), _result("interest_rate", 1, NO_ANSWER, True)]
    out = compare(results, ITEMS)
    assert out["disagreements"] == [] and out["prompts"]["v1"]["passed"] == "1/2" and out["prompts"]["v2"]["passed"] == "2/2"
    assert out["prompts"]["v1"]["by_category"] == {"answerable": "1/2"} and out["prompts"]["v1"]["items_below_5_of_5"] == {"new_customer_balance": "1/2"}


def test_a_verdict_promptfoo_and_the_python_checks_do_not_share_is_listed_with_its_output():
    out = compare([_result("new_customer_balance", 0, "You start with $500.", True)], ITEMS)
    assert out["disagreements"] == [{"item": "new_customer_balance", "prompt": 0, "promptfoo": True, "python": False, "output": "You start with $500."}]


def test_items_whose_pass_count_differs_between_two_prompts_are_listed():
    results = [_result("update_password", 0, "I don't know based on the help center.", False, r) for r in range(5)]
    results += [_result("update_password", 1, "No, they are not changed there.", True, r) for r in range(5)]
    out = compare(results, ITEMS)
    assert out["items_that_changed"] == {"update_password": "0/5 -> 5/5"}


def test_fisher_exact_p_values():
    from evals.promptfoo_compare import fisher_two_sided

    assert fisher_two_sided(5, 10, 5, 10) == 1.0                       # identical rates
    assert fisher_two_sided(10, 10, 0, 10) < 0.0001                    # as lopsided as it gets
    assert fisher_two_sided(1, 2, 2, 2) == 1.0                         # too little data to tell
    assert fisher_two_sided(8, 10, 2, 10) == 0.0230                    # a known textbook value
    assert fisher_two_sided(52, 60, 59, 60) == fisher_two_sided(59, 60, 52, 60)  # symmetric in the two prompts


def test_fisher_p_can_be_asked_for_more_digits_so_that_a_tiny_p_is_not_rounded_to_zero():
    from evals.promptfoo_compare import fisher_two_sided

    assert fisher_two_sided(0, 10, 10, 10) == 0.0 and 0 < fisher_two_sided(0, 10, 10, 10, digits=12) < 1e-4
