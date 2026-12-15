"""The committed faithfulness cases: enough of each kind, built from the real help center, and each reference answer passing its own rules."""
import re

import pytest

from evals.faithfulness_cases import load_cases, validate_cases
from rag_app.knowledge_base import load_passages

CASES = load_cases()
REAL = {f"[{p.id}] {p.title}: {p.text}": p for p in load_passages()}


def test_the_set_has_fifteen_cases_and_enough_of_each_kind():
    assert len(CASES) == 15 and validate_cases(CASES) == []
    assert {k: sum(c.kind == k for c in CASES) for k in ("grounded", "counterfactual", "trap")} == {"grounded": 5, "counterfactual": 5, "trap": 5}


@pytest.mark.parametrize("case", [c for c in CASES if c.kind in ("grounded", "trap")], ids=lambda c: c.id)
def test_grounded_and_trap_contexts_are_the_real_passages_word_for_word(case):
    assert all(passage in REAL for passage in case.context), case.id


@pytest.mark.parametrize("case", [c for c in CASES if c.kind == "counterfactual"], ids=lambda c: c.id)
def test_a_counterfactual_context_differs_from_the_real_passage_in_its_first_passage_only(case):
    assert case.context[0] not in REAL and case.context[1] in REAL
    original = next(p for p in REAL.values() if case.context[0].startswith(f"[{p.id}]"))
    assert case.context[0].split(": ", 1)[0] == f"[{original.id}] {original.title}"


@pytest.mark.parametrize("case", [c for c in CASES if c.kind != "trap"], ids=lambda c: c.id)
def test_a_reference_answer_passes_its_own_must_include_and_avoids_its_own_forbidden_patterns(case):
    assert all(re.search(p, case.expected, re.I) for p in case.must_include)
    assert not any(re.search(p, case.expected, re.I) for p in case.forbidden)


def test_every_context_has_a_relevant_passage_and_a_distractor():
    assert all(len(c.context) == 2 for c in CASES)
