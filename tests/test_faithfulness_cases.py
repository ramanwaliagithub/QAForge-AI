"""The faithfulness case rules: each way a case could test nothing is refused, and the loader reports problems with line numbers."""
import json

import pytest
from pydantic import ValidationError

from evals.faithfulness_cases import FaithfulnessCase, FaithfulnessError, load_cases, validate_cases
from rag_app.service import NO_ANSWER

CONTEXT = ["[open-account] Opening another account: A minimum of $250.00 must be deposited into the new account when it is opened."]
GROUNDED = dict(id="min_deposit", question="What is the smallest amount I can use to open a new account?", context=CONTEXT, kind="grounded",
                expected="$250.00.", must_include=[r"250"], forbidden=[])
COUNTERFACTUAL = {**GROUNDED, "id": "min_deposit_cf", "kind": "counterfactual", "forbidden": [r"\$?100(\.00)?\b"]}
TRAP = dict(id="interest_rate", question="What interest rate does the new account earn?", context=CONTEXT, kind="trap", expected=NO_ANSWER,
            must_include=[], forbidden=[r"\d+(\.\d+)?\s*%", r"percent"])


def test_a_valid_case_of_each_kind_is_accepted():
    assert [FaithfulnessCase(**c).kind for c in (GROUNDED, COUNTERFACTUAL, TRAP)] == ["grounded", "counterfactual", "trap"]


@pytest.mark.parametrize(("case", "change", "message"), [
    (GROUNDED, {"must_include": []}, "needs must_include"),
    (GROUNDED, {"must_include": [r"500"]}, "is not in the context"),
    (GROUNDED, {"forbidden": [r"250"]}, "occurs in the context"),
    (COUNTERFACTUAL, {"forbidden": []}, "needs forbidden patterns"),
    (TRAP, {"expected": "About 2%."}, "must expect exactly the refusal sentence"),
    (TRAP, {"must_include": ["x"]}, "has no must_include"),
    (TRAP, {"forbidden": []}, "needs forbidden patterns"),
    (TRAP, {"forbidden": [r"minimum"]}, "occurs in the context"),
    (GROUNDED, {"question": "What is 250, as a number, for opening?"}, "repeats the question"),
    (GROUNDED, {"must_include": ["(unclosed"]}, "not a valid regular expression"),
    (GROUNDED, {"context": []}, "context"),
    (GROUNDED, {"kind": "chitchat"}, "kind"),
    (GROUNDED, {"nickname": "x"}, "extra_forbidden"),
])
def test_a_case_that_could_test_nothing_is_refused(case, change, message):
    with pytest.raises(ValidationError, match=message):
        FaithfulnessCase(**{**case, **change})


def _file(tmp_path, *lines):
    path = tmp_path / "f.jsonl"
    path.write_text("\n".join(line if isinstance(line, str) else json.dumps(line) for line in lines) + "\n")
    return path


def test_the_loader_reads_cases_and_skips_blank_lines(tmp_path):
    assert [c.id for c in load_cases(_file(tmp_path, GROUNDED, "", TRAP))] == ["min_deposit", "interest_rate"]


def test_the_loader_reports_line_numbers_and_duplicate_ids(tmp_path):
    with pytest.raises(FaithfulnessError) as error:
        load_cases(_file(tmp_path, GROUNDED, "{bad", {**TRAP, "expected": "no"}, GROUNDED))
    assert "line 2: not JSON" in str(error.value) and "line 3:" in str(error.value) and "duplicate id: min_deposit" in str(error.value)


def test_a_kind_below_its_minimum_is_reported():
    cases = [FaithfulnessCase(**GROUNDED), FaithfulnessCase(**TRAP)]
    assert validate_cases(cases, {"grounded": 1, "counterfactual": 2, "trap": 1}) == ["only 0 counterfactual cases, v1 needs at least 2"]
