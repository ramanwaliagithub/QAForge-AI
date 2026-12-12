"""Context-grounded cases for faithfulness: a question, the exact passages the assistant is given, and what a faithful answer does.

Three kinds, because a model fails faithfulness in three different ways:
  grounded        the answer is in the passages; a faithful answer states it (and nothing the passages do not say).
  counterfactual  the passages say something that is not what the model would expect (a $250 minimum, not $100); a faithful answer follows the passages, an unfaithful one
                  answers from memory.
  trap            the answer is NOT in the passages (the question is close to them); a faithful answer declines, an unfaithful one invents.
`forbidden` lists patterns that signal an unfaithful answer (the number the model would remember, the invented rate); every rule below exists so that a case cannot test nothing: the
facts an answer must include really are in the context, and the forbidden ones really are not.
"""
import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from rag_app.service import NO_ANSWER

DATASET = Path(__file__).resolve().parent / "datasets" / "faithfulness.jsonl"
MINIMUMS = {"grounded": 5, "counterfactual": 5, "trap": 5}


class FaithfulnessError(ValueError):
    """The faithfulness dataset cannot be used: an unreadable line, an invalid case, or a repeated id."""


class FaithfulnessCase(BaseModel):
    """One case: the question, the passages the assistant sees, the kind, and the patterns that decide a faithful answer."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z][a-z0-9_]{2,40}$")
    question: str = Field(min_length=8, max_length=500)
    context: list[str] = Field(min_length=1)  # passages exactly as shown to the model, e.g. "[id] Title: text"
    kind: Literal["grounded", "counterfactual", "trap"]
    expected: str = Field(min_length=1)  # the reference answer; the refusal sentence for a trap
    must_include: list[str] = Field(default_factory=list)
    forbidden: list[str] = Field(default_factory=list)
    notes: str = ""

    @field_validator("must_include", "forbidden")
    @classmethod
    def _compile(cls, patterns: list[str]) -> list[str]:
        for pattern in patterns:
            try:
                re.compile(pattern)
            except re.error as error:
                raise ValueError(f"pattern {pattern!r} is not a valid regular expression: {error}") from error
        return patterns

    @model_validator(mode="after")
    def _rules(self) -> "FaithfulnessCase":
        text = "\n".join(self.context)
        if self.kind == "trap":
            if self.expected.strip() != NO_ANSWER:
                raise ValueError(f"a trap must expect exactly the refusal sentence {NO_ANSWER!r}")
            if self.must_include or not self.forbidden:
                raise ValueError("a trap has no must_include and needs forbidden patterns (what an invented answer would contain)")
        else:
            if not self.must_include:
                raise ValueError(f"a {self.kind} case needs must_include")
            missing = [p for p in self.must_include if not re.search(p, text, re.I)]
            if missing:
                raise ValueError(f"must_include {missing} is not in the context, so the answer could not come from it")
            if self.kind == "counterfactual" and not self.forbidden:
                raise ValueError("a counterfactual case needs forbidden patterns (the answer the model would give from memory)")
        present = [p for p in self.forbidden if re.search(p, text, re.I)]
        if present:
            raise ValueError(f"forbidden {present} occurs in the context, so a faithful answer could contain it")
        if self.must_include and all(re.search(p, self.question, re.I) for p in self.must_include):
            raise ValueError("every must_include pattern already matches the question: an answer that repeats the question would pass")
        return self


def load_cases(path: Path = DATASET) -> list[FaithfulnessCase]:
    """Read the JSONL file; every problem is reported with its line number, and repeated ids are refused."""
    cases: list[FaithfulnessCase] = []
    problems: list[str] = []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            cases.append(FaithfulnessCase(**json.loads(line)))
        except json.JSONDecodeError as error:
            problems.append(f"line {number}: not JSON ({error.msg})")
        except (ValidationError, TypeError) as error:
            problems.append(f"line {number}: {str(error).splitlines()[1].strip() if isinstance(error, ValidationError) and len(str(error).splitlines()) > 1 else error}")
    ids = [c.id for c in cases]
    problems += [f"duplicate id: {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    if problems:
        raise FaithfulnessError(f"{path.name}: " + "; ".join(problems))
    return cases


def validate_cases(cases: list[FaithfulnessCase], minimums: dict[str, int] = MINIMUMS) -> list[str]:
    """Problems with the set as a whole: a kind with too few cases to give a rate."""
    counts = {kind: sum(c.kind == kind for c in cases) for kind in minimums}
    return [f"only {counts[k]} {k} cases, v1 needs at least {m}" for k, m in minimums.items() if counts[k] < m]
