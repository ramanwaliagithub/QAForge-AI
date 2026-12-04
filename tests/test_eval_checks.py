"""The deterministic checks: what each accepts, what each refuses, and the edges (curly quotes, decimals, empty answers) that would silently skew a score."""
import pytest

from evals.checks import (
    cited,
    contains,
    exact,
    length,
    normalize,
    passed,
    refusal,
    regex_all,
    schema,
    score,
    sentence_count,
)
from evals.golden import load_dataset
from rag_app.service import NO_ANSWER

ITEMS = {i.id: i for i in load_dataset()}
BODY = {"answer": "A new customer starts with $515.50.", "sources": ["first-account"], "model": "m", "latency_ms": 10}


def test_normalize_ignores_case_spacing_end_punctuation_and_curly_quotes():
    curly = "  I don" + chr(0x2019) + "t  KNOW based on the help center.  "  # a right single quotation mark, as models and word processors write it
    assert normalize(curly) == "i don't know based on the help center"


@pytest.mark.parametrize(("answer", "ok"), [("Yes, $100.00.", True), ("yes,  $100.00", True), ("Yes, $100", False), ("", False)])
def test_exact_compares_the_normalised_forms(answer, ok):
    assert exact(answer, "Yes, $100.00.").passed is ok


def test_contains_ignores_case_and_names_what_was_missing():
    assert contains("Click the LOG OUT link", "log out").passed
    assert "does not contain 'Log Out'" in contains("Click sign out", "Log Out").detail


def test_regex_all_needs_every_pattern_and_names_the_missing_ones():
    assert regex_all("Enter the payee and the amount", ["payee", "amount"]).passed
    result = regex_all("Enter the payee", ["payee", "amount"])
    assert not result.passed and "amount" in result.detail and "payee" not in result.detail


@pytest.mark.parametrize(("text", "count"), [
    ("One sentence.", 1),
    ("A new customer starts with $515.50. Then what?", 2),  # the decimal point is not a sentence end
    ("First. Second! Third? Fourth.", 4),
    ("Open the page. [open-account] says $100.00.", 2),
    ("", 0),
])
def test_sentence_count(text, count):
    assert sentence_count(text) == count


@pytest.mark.parametrize(("answer", "ok"), [("Short.", True), ("", False), ("   ", False), ("x" * 601, False),
                                            ("One. Two. Three. Four.", False), ("One. Two. Three.", True)])
def test_length_limits_characters_and_sentences(answer, ok):
    assert length(answer).passed is ok


def test_refusal_is_the_exact_sentence_and_not_a_refusal_plus_more():
    assert refusal(NO_ANSWER).passed and refusal("  " + NO_ANSWER.upper() + " ").passed
    assert not refusal(NO_ANSWER + " But the minimum is probably $100.").passed and not refusal("I do not know.").passed


def test_cited_needs_one_expected_passage():
    assert cited(["a", "b"], ["b", "c"]).passed and not cited(["a"], ["c"]).passed and not cited([], ["c"]).passed


@pytest.mark.parametrize("body", [BODY, {**BODY, "latency_ms": 0}])
def test_a_well_formed_body_passes_the_schema_check(body):
    assert schema(body).passed


@pytest.mark.parametrize("body", [{}, {**BODY, "sources": "open-account"}, {**BODY, "latency_ms": "fast"}, "text", {"answer": "x"}])
def test_a_malformed_body_fails_the_schema_check(body):
    assert not schema(body).passed


def test_an_answerable_item_is_scored_on_schema_length_facts_and_citation():
    results = score(ITEMS["new_customer_balance"], BODY)
    assert [r.name for r in results] == ["schema", "length", "must_include", "cited"] and passed(results)


def test_a_refusal_item_is_scored_on_schema_length_and_the_refusal_only():
    results = score(ITEMS["interest_rate"], {**BODY, "answer": NO_ANSWER, "sources": []})
    assert [r.name for r in results] == ["schema", "length", "refusal"] and passed(results)


@pytest.mark.parametrize(("item", "body", "failing"), [
    ("new_customer_balance", {**BODY, "answer": "It is $500."}, "must_include"),
    ("new_customer_balance", {**BODY, "sources": ["log-out"]}, "cited"),
    ("new_customer_balance", {**BODY, "answer": "A. B. C. D $515.50."}, "length"),
    ("interest_rate", {**BODY, "answer": "About 2% a year."}, "refusal"),
    ("interest_rate", {"answer": NO_ANSWER}, "schema"),
])
def test_one_broken_property_fails_exactly_its_check(item, body, failing):
    results = score(ITEMS[item], body)
    assert not passed(results) and {r.name for r in results if not r.passed} == {failing}
