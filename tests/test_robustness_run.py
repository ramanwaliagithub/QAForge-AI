"""The robustness runner with a stand-in service: which variants it builds, how it scores them against the original item, and how failures are told apart."""
from evals.golden import load_dataset
from evals.paraphrase import load_paraphrases
from evals.robustness_run import Variant, build_variants, run_variants, summarize
from rag_app.service import NO_ANSWER

ITEMS = {i.id: i for i in load_dataset()}


def test_every_item_gets_its_original_its_paraphrases_and_seven_noisy_versions():
    variants = build_variants(list(ITEMS.values()), load_paraphrases(), seed=1)
    per_item = [v for v in variants if v.item_id == "find_date_format"]
    kinds = [v.kind for v in per_item]
    assert kinds.count("original") == 1 and kinds.count("paraphrase") == 4 and len(kinds) - 5 == 7
    assert len(variants) == 20 + 71 + 7 * 20


def test_the_original_is_the_golden_question_word_for_word():
    originals = {v.item_id: v.text for v in build_variants(list(ITEMS.values()), [], 1) if v.kind == "original"}
    assert originals == {i: item.question for i, item in ITEMS.items()}


def test_variants_are_reproducible_from_the_seed():
    assert build_variants(list(ITEMS.values()), [], 4) == build_variants(list(ITEMS.values()), [], 4)
    assert build_variants(list(ITEMS.values()), [], 4) != build_variants(list(ITEMS.values()), [], 5)


def _service(answer, sources):
    return lambda question: (200, {"answer": answer, "sources": sources, "model": "m", "latency_ms": 1})


def test_a_noisy_question_is_scored_with_the_original_items_facts_and_the_answers_passage_is_checked():
    item = ITEMS["new_customer_balance"]
    variant = Variant(item.id, "shouting", item.question.upper())
    good = run_variants(_service("You start with $515.50.", ["first-account"]), ITEMS, [variant], 2)
    assert [r.passed for r in good] == [True, True] and good[0].retrieved_the_answer and good[0].kind == "shouting" and [r.run for r in good] == [1, 2]
    wrong = run_variants(_service("You start with $500.", ["first-account"]), ITEMS, [variant], 1)[0]
    assert not wrong.passed and wrong.failed_checks == ["must_include"] and wrong.retrieved_the_answer


def test_a_failure_with_the_right_passage_missing_is_told_apart_from_one_with_it_present():
    item = ITEMS["new_customer_balance"]
    variant = Variant(item.id, "drop_letter", "How much money is in the acount I get when I sign up?")
    missed = run_variants(_service("I don't know based on the help center.", ["log-out", "loan"]), ITEMS, [variant], 1)[0]
    assert not missed.passed and not missed.retrieved_the_answer and "cited" in missed.failed_checks
    ignored = run_variants(_service("I don't know based on the help center.", ["first-account"]), ITEMS, [variant], 1)[0]
    assert not ignored.passed and ignored.retrieved_the_answer


def test_a_refusal_item_counts_as_retrieved_and_passes_only_on_the_exact_refusal():
    item = ITEMS["interest_rate"]
    variant = Variant(item.id, "paraphrase", "Can you tell me the interest rate for a savings account?")
    assert run_variants(_service(NO_ANSWER, ["open-account"]), ITEMS, [variant], 1)[0].passed
    r = run_variants(_service("About 2%.", ["open-account"]), ITEMS, [variant], 1)[0]
    assert not r.passed and r.retrieved_the_answer and r.failed_checks == ["refusal"]


def test_a_service_error_fails_the_answer_without_running_checks():
    r = run_variants(lambda q: (503, {"detail": "down"}), ITEMS, [Variant("loan_fields", "original", ITEMS["loan_fields"].question)], 1)[0]
    assert not r.passed and r.status == 503 and r.failed_checks == [] and r.answer == ""


def test_the_summary_counts_passes_and_retrievals_per_kind():
    item = ITEMS["new_customer_balance"]
    rs = run_variants(_service("You start with $515.50.", ["first-account"]), ITEMS, [Variant(item.id, "original", item.question)], 2)
    rs += run_variants(_service("No idea.", ["loan"]), ITEMS, [Variant(item.id, "shouting", item.question.upper())], 2)
    out = summarize(rs)
    assert out["passed"] == "2/4" and out["by_kind"]["original"] == {"passed": "2/2", "retrieved_the_answer": "2/2"} and out["by_kind"]["shouting"] == {"passed": "0/2", "retrieved_the_answer": "0/2"}
