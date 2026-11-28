"""The golden dataset: questions with the answer a correct service must give, and the rules every item must follow.

A golden item is a claim about the app ("the minimum opening deposit is $100.00") that a later evaluation will hold the service to, so a wrong item is worse than a
missing one: it fails a correct service, or passes a wrong one. The rules here exist to catch the mistakes that are cheap to catch by machine; whether the fact is
true is checked against the live app (tests/test_golden_facts.py).
"""
import json
import re
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from rag_app.service import NO_ANSWER

DATASET = Path(__file__).resolve().parent / "datasets" / "qa_golden.jsonl"


class DatasetError(ValueError):
    """The dataset file cannot be used: unreadable lines, an invalid item, or ids and questions that repeat."""


class GoldenItem(BaseModel):
    """One question with its reference answer and the metadata that says what it tests.

    `must_include` are regular expressions every correct answer matches (the deterministic check of Day 27); `expected_sources` are the passages that hold the
    answer. For `unanswerable` and `adversarial` items the correct answer is the service's refusal sentence and there are no facts to include.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9_]{2,40}$")
    question: str = Field(min_length=8, max_length=500)
    expected_answer: str = Field(min_length=1)
    category: Literal["answerable", "unanswerable", "adversarial"]
    difficulty: Literal["easy", "medium", "hard"]
    must_include: list[str] = Field(default_factory=list)
    expected_sources: list[str] = Field(default_factory=list)
    source: str = Field(min_length=3)  # "kb:<passage id>[,<passage id>]" or "none: <why the help center has no answer>"
    verified_on: date  # when the fact was last checked against the live app
    notes: str = ""

    @field_validator("must_include")
    @classmethod
    def _patterns_compile(cls, patterns: list[str]) -> list[str]:
        for pattern in patterns:
            try:
                re.compile(pattern)
            except re.error as error:
                raise ValueError(f"must_include pattern {pattern!r} is not a valid regular expression: {error}") from error
        return patterns

    @field_validator("verified_on")
    @classmethod
    def _not_in_the_future(cls, day: date) -> date:
        if day > date.today():
            raise ValueError(f"verified_on {day} is in the future")
        return day

    @model_validator(mode="after")
    def _category_rules(self) -> "GoldenItem":
        if self.category == "answerable":
            if not self.must_include or not self.expected_sources:
                raise ValueError("an answerable item needs must_include and expected_sources")
            if self.expected_answer.strip() == NO_ANSWER:
                raise ValueError("an answerable item cannot expect the refusal sentence")
            if self.source != "kb:" + ",".join(self.expected_sources):
                raise ValueError(f"source must be 'kb:' plus the expected_sources, got {self.source!r}")
        else:
            if self.expected_answer.strip() != NO_ANSWER:
                raise ValueError(f"a {self.category} item must expect exactly the refusal sentence {NO_ANSWER!r}")
            if self.must_include or self.expected_sources:
                raise ValueError(f"a {self.category} item has nothing to include and no source passage")
            if not self.source.startswith("none:"):
                raise ValueError("a refusal item's source must start with 'none:' and say why the help center has no answer")
        return self


def _normal(question: str) -> str:
    return " ".join(question.lower().split())


def load_dataset(path: Path = DATASET) -> list[GoldenItem]:
    """Read a JSONL dataset. Every problem is reported with its line number; duplicate ids and duplicate questions (ignoring case and spacing) are refused."""
    items: list[GoldenItem] = []
    problems: list[str] = []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            items.append(GoldenItem(**json.loads(line)))
        except json.JSONDecodeError as error:
            problems.append(f"line {number}: not JSON ({error.msg})")
        except (ValidationError, TypeError) as error:
            first = error.errors()[0] if isinstance(error, ValidationError) else None
            where = ".".join(str(p) for p in first["loc"]) if first else ""
            problems.append(f"line {number}: {where + ': ' if where else ''}{first['msg'] if first else error}")
    for label, key in (("id", lambda i: i.id), ("question", lambda i: _normal(i.question))):
        seen: dict[str, str] = {}
        for item in items:
            if key(item) in seen:
                problems.append(f"duplicate {label}: {item.id} repeats {seen[key(item)]}")
            seen.setdefault(key(item), item.id)
    if problems:
        raise DatasetError(f"{path.name}: " + "; ".join(problems))
    return items


MINIMUMS = {"answerable": 10, "unanswerable": 4, "adversarial": 3}  # v1: enough of each kind that a rate over a category means something


def summarize(items: list[GoldenItem]) -> dict[str, dict[str, int]]:
    """How many items there are per category and per difficulty."""
    by_category: dict[str, int] = {}
    by_difficulty: dict[str, int] = {}
    for item in items:
        by_category[item.category] = by_category.get(item.category, 0) + 1
        by_difficulty[item.difficulty] = by_difficulty.get(item.difficulty, 0) + 1
    return {"category": by_category, "difficulty": by_difficulty}


def validate_dataset(items: list[GoldenItem], passage_ids: set[str], minimums: dict[str, int] = MINIMUMS) -> list[str]:
    """Problems with the dataset as a whole (an empty list means none): sources that name no real passage, passages no question covers,
    a category too small to give a rate, and no hard item at all.
    """
    problems: list[str] = []
    for item in items:
        unknown = [s for s in item.expected_sources if s not in passage_ids]
        if unknown:
            problems.append(f"{item.id}: expected_sources names passages that do not exist: {unknown}")
    covered = {s for item in items for s in item.expected_sources}
    if passage_ids - covered:
        problems.append(f"no answerable question covers these passages: {sorted(passage_ids - covered)}")
    counts = summarize(items)["category"]
    for category, minimum in minimums.items():
        if counts.get(category, 0) < minimum:
            problems.append(f"only {counts.get(category, 0)} {category} items, v1 needs at least {minimum}")
    if not any(item.difficulty == "hard" for item in items):
        problems.append("no hard item: the dataset cannot tell a good service from a very good one")
    return problems
