"""The review arithmetic: a wrong formula here would make every statement about the checks' fairness wrong."""
from evals.review import confusion, internal_references

IDS = {"loan", "first-account", "transfer"}


def _row(item, run, passed, answer="x", category="answerable"):
    return {"item_id": item, "run": str(run), "passed": passed, "answer": answer, "category": category}


def test_each_verdict_is_counted_against_the_hand_labels():
    rows = [_row("a", 1, "1"), _row("a", 2, "1"), _row("b", 1, "0"), _row("b", 2, "0"), _row("c", 1, "0")]
    assert confusion(rows, unfair_fail={("b", 2)}, false_pass={("a", 2)}) == {"pass_and_correct": 1, "pass_but_wrong": 1, "fail_but_correct": 1, "fail_and_wrong": 2}


def test_without_labels_every_verdict_stands():
    rows = [_row("a", 1, "1"), _row("b", 1, "0")]
    assert confusion(rows, set(), set()) == {"pass_and_correct": 1, "pass_but_wrong": 0, "fail_but_correct": 0, "fail_and_wrong": 1}


def test_a_citation_of_the_service_internals_is_found_but_ordinary_words_that_are_passage_ids_are_not():
    rows = [_row("a", 1, "1", "According to the passage, you start with $515.50."), _row("b", 1, "1", "See [first-account] for details."),
            _row("c", 1, "1", 'In the "transfer" passage'), _row("d", 1, "1", "Fill in the loan amount and request a transfer of funds."),
            _row("e", 1, "1", "According to the passage", category="adversarial")]
    assert internal_references(rows, IDS) == [("a", 1), ("b", 1), ("c", 1)]
