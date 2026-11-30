"""The committed golden dataset: it loads, its reference answers pass their own checks, and it points at real passages."""
import re

import pytest

from evals.golden import load_dataset, validate_dataset
from rag_app.knowledge_base import load_passages

ITEMS = load_dataset()
IDS = {p.id for p in load_passages()}


def test_the_dataset_loads_and_every_item_is_valid():
    assert len(ITEMS) >= 12  # the answerable half; the whole v1 is checked below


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


def test_the_dataset_as_a_whole_has_no_problems():
    assert validate_dataset(ITEMS, IDS) == []


def test_there_are_twenty_items_in_v1():
    assert len(ITEMS) == 20


# a word that must not occur in any passage, for each refusal item whose question depends on it: if the help center ever mentions it,
# the item is no longer unanswerable and must be reviewed rather than silently start failing a correct service
FORBIDDEN_IN_PASSAGES = {"interest_rate": "interest", "branch_hours": "branch", "order_debit_card": "debit", "international_wire": "wire", "false_monthly_fee": "fee"}


@pytest.mark.parametrize(("item_id", "word"), FORBIDDEN_IN_PASSAGES.items())
def test_an_unanswerable_item_stays_unanswerable(item_id, word):
    assert any(i.id == item_id for i in ITEMS)
    assert not [p.id for p in load_passages() if word in (p.title + " " + p.text).lower()]
