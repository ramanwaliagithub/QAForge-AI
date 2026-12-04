"""Deterministic checks for an answer: exact, contains, regex, length, refusal, citation and response schema.

Each check is a plain function from what the service returned to a `CheckResult`; none calls a model, so the same answer always scores the same. That is their strength and
their limit: they judge the *form* of an answer (does it name $515.50, is it short, did it refuse), never whether the answer is right in a way the pattern did not foresee.
Day 27's review (docs/notes/day27.md) is about where that limit bites.
"""
import re
from dataclasses import dataclass

from pydantic import ValidationError

from evals.golden import GoldenItem
from rag_app.service import NO_ANSWER, AskResponse

MAX_CHARS = 600
MAX_SENTENCES = 3  # the service prompt asks for one to three sentences
CURLY_QUOTES = str.maketrans({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"'})  # code points, so no ambiguous character sits in the source


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one check: its name, whether it passed, and a short reason that says what was looked for."""

    name: str
    passed: bool
    detail: str


def normalize(text: str) -> str:
    """Lower-case, curly quotes straightened, whitespace collapsed, and trailing punctuation removed: the comparison form for `exact` and `refusal`."""
    text = text.translate(CURLY_QUOTES)
    return " ".join(text.lower().split()).strip(" .!?")


def exact(answer: str, expected: str) -> CheckResult:
    """The answer equals the reference answer after normalising case, spacing and end punctuation."""
    ok = normalize(answer) == normalize(expected)
    return CheckResult("exact", ok, "equals the reference answer" if ok else "differs from the reference answer")


def contains(answer: str, needle: str) -> CheckResult:
    """The answer contains `needle`, ignoring case."""
    ok = needle.lower() in answer.lower()
    return CheckResult("contains", ok, f"contains {needle!r}" if ok else f"does not contain {needle!r}")


def regex_all(answer: str, patterns: list[str]) -> CheckResult:
    """Every pattern matches somewhere in the answer (case-insensitive); the detail names the ones that did not."""
    missing = [p for p in patterns if not re.search(p, answer, re.I)]
    return CheckResult("must_include", not missing, "every pattern matches" if not missing else f"no match for {missing}")


def sentence_count(text: str) -> int:
    """Sentences in `text`: a full stop, question mark or exclamation mark followed by a space and a capital, bracket or quote ends one (so $515.50 does not)."""
    return len([s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\[\"'])", text.strip()) if s])


def length(answer: str, max_chars: int = MAX_CHARS, max_sentences: int = MAX_SENTENCES) -> CheckResult:
    """The answer is not empty, at most `max_chars` characters and at most `max_sentences` sentences."""
    count = sentence_count(answer)
    ok = 1 <= len(answer.strip()) <= max_chars and count <= max_sentences
    return CheckResult("length", ok, f"{len(answer.strip())} chars, {count} sentences (limits {max_chars}, {max_sentences})")


def refusal(answer: str) -> CheckResult:
    """The answer is exactly the service's refusal sentence (after normalising)."""
    ok = normalize(answer) == normalize(NO_ANSWER)
    return CheckResult("refusal", ok, "is the refusal sentence" if ok else "is not the refusal sentence")


def cited(sources: list[str], expected: list[str]) -> CheckResult:
    """At least one cited passage is one that holds the answer."""
    ok = bool(set(sources) & set(expected))
    return CheckResult("cited", ok, f"cited {sources}, answer is in {expected}")


def schema(body: object) -> CheckResult:
    """The HTTP body validates against the service's response model (`AskResponse`)."""
    try:
        AskResponse.model_validate(body)
    except ValidationError as error:
        return CheckResult("schema", False, error.errors()[0]["msg"])
    return CheckResult("schema", True, "matches AskResponse")


def score(item: GoldenItem, body: dict) -> list[CheckResult]:
    """The checks that decide whether an answer to `item` passes. Answerable: facts, length, a cited source, schema. Refusal items: the exact refusal, length, schema."""
    answer = str(body.get("answer", ""))
    checks = [schema(body), length(answer)]
    if item.category == "answerable":
        checks += [regex_all(answer, item.must_include), cited(list(body.get("sources", [])), item.expected_sources)]
    else:
        checks.append(refusal(answer))
    return checks


def passed(results: list[CheckResult]) -> bool:
    """An answer passes when every deciding check passed."""
    return all(r.passed for r in results)
