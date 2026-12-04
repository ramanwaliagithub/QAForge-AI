"""The golden item rules and the loader: every way an item or a file can be wrong is refused, with the line number."""
import json
from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from evals.golden import DatasetError, GoldenItem, load_dataset
from rag_app.service import NO_ANSWER

ANSWERABLE = dict(id="min_savings", question="How much do I need to deposit to open a savings account?", expected_answer="At least $100.00.",
                  category="answerable", difficulty="easy", must_include=[r"\$?100(\.00)?"], expected_sources=["open-account"], source="kb:open-account",
                  verified_on="2026-12-04")
REFUSAL = dict(id="interest_rate", question="What is the interest rate on a savings account?", expected_answer=NO_ANSWER, category="unanswerable",
               difficulty="easy", source="none: the help center says nothing about interest", verified_on="2026-12-04")


def _file(tmp_path, *lines):
    path = tmp_path / "d.jsonl"
    path.write_text("\n".join(line if isinstance(line, str) else json.dumps(line) for line in lines) + "\n")
    return path


def test_valid_items_of_both_shapes_are_accepted():
    assert GoldenItem(**ANSWERABLE).category == "answerable" and GoldenItem(**REFUSAL).expected_sources == []


@pytest.mark.parametrize(("change", "message"), [
    ({"must_include": []}, "needs must_include"),
    ({"expected_sources": []}, "needs must_include and expected_sources"),
    ({"expected_answer": NO_ANSWER}, "cannot expect the refusal"),
    ({"source": "kb:transfer"}, "source must be 'kb:'"),
    ({"must_include": ["(unclosed"]}, "not a valid regular expression"),
    ({"verified_on": (date.today() + timedelta(days=1)).isoformat()}, "in the future"),
    ({"id": "Bad Id"}, "id"),
    ({"question": "short"}, "question"),
    ({"difficulty": "impossible"}, "difficulty"),
    ({"category": "chitchat"}, "category"),
    ({"nickname": "x"}, "extra_forbidden"),
])
def test_an_answerable_item_that_breaks_a_rule_is_refused(change, message):
    with pytest.raises(ValidationError, match=message):
        GoldenItem(**{**ANSWERABLE, **change})


@pytest.mark.parametrize(("change", "message"), [
    ({"expected_answer": "Probably 2%."}, "exactly the refusal sentence"),
    ({"must_include": ["2%"]}, "nothing to include"),
    ({"expected_sources": ["open-account"]}, "no source passage"),
    ({"source": "kb:open-account"}, "must start with 'none:'"),
])
def test_a_refusal_item_that_breaks_a_rule_is_refused(change, message):
    with pytest.raises(ValidationError, match=message):
        GoldenItem(**{**REFUSAL, **change})


def test_the_loader_reads_items_in_order_and_skips_blank_lines(tmp_path):
    path = _file(tmp_path, ANSWERABLE, "", REFUSAL)
    assert [i.id for i in load_dataset(path)] == ["min_savings", "interest_rate"]


def test_the_loader_reports_every_problem_with_its_line_number(tmp_path):
    path = _file(tmp_path, ANSWERABLE, "{not json", {**REFUSAL, "difficulty": "impossible"})
    with pytest.raises(DatasetError) as error:
        load_dataset(path)
    assert "line 2: not JSON" in str(error.value) and "line 3: difficulty" in str(error.value)


def test_duplicate_ids_and_duplicate_questions_are_refused_even_with_other_case_and_spacing(tmp_path):
    same_question = {**REFUSAL, "id": "other_id", "question": "  what is the INTEREST rate on a  savings account? "}
    with pytest.raises(DatasetError, match="duplicate id: min_savings repeats min_savings"):
        load_dataset(_file(tmp_path, ANSWERABLE, ANSWERABLE))
    with pytest.raises(DatasetError, match="duplicate question: other_id repeats interest_rate"):
        load_dataset(_file(tmp_path, REFUSAL, same_question))
