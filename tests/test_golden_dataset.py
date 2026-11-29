"""The committed golden dataset: it loads, its reference answers pass their own checks, and it points at real passages."""
import re

import pytest

from evals.golden import load_dataset
from rag_app.knowledge_base import load_passages

ITEMS = load_dataset()
IDS = {p.id for p in load_passages()}


def test_the_dataset_loads_and_every_item_is_valid():
    assert len(ITEMS) >= 12


@pytest.mark.parametrize("item", [i for i in ITEMS if i.category == "answerable"], ids=lambda i: i.id)
def test_a_reference_answer_passes_its_own_must_include_patterns(item):
    """If the reference answer fails its own check, the check would fail a correct service."""
    missing = [p for p in item.must_include if not re.search(p, item.expected_answer, re.I)]
    assert not missing, f"{item.id}: the reference answer does not match {missing}"


def test_every_expected_source_is_a_real_passage():
    assert {s for item in ITEMS for s in item.expected_sources} <= IDS


def test_a_question_does_not_pass_its_own_check_by_being_repeated_back():
    """If every pattern already matches the question, an answer that just echoes the question would count as correct."""
    echoes = [i.id for i in ITEMS if i.must_include and all(re.search(p, i.question, re.I) for p in i.must_include)]
    assert not echoes, echoes
