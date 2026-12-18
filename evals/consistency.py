"""How consistent is the service, when the same question is asked again? A signature says what an answer *does*; agreement says how often the runs do the same.

Wording always varies at temperature 0.7 (Day 25), so comparing strings measures nothing. Two answers are consistent when they do the same thing for the same question: they name the same
required facts (each golden `must_include` pattern matched or not) and they refuse or do not. The signature of an answer is that pair; the agreement of an item is the share of its runs that
carry the most common signature (1.0 = every run did the same). Wording similarity, by embedding, is reported separately so that "same substance, different words" and "different substance"
are not confused.
"""
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from evals.checks import refusal
from evals.golden import GoldenItem
from framework.similarity import cosine

Signature = tuple[tuple[bool, ...], bool]


def signature(item: GoldenItem, answer: str) -> Signature:
    """What the answer does for this item: which must-include patterns it matches, and whether it is the refusal sentence."""
    return tuple(bool(re.search(p, answer, re.I)) for p in item.must_include), refusal(answer).passed


def agreement(signatures: list[Signature]) -> float:
    """The share of runs that carry the most common signature (1.0 when all agree)."""
    return max(Counter(signatures).values()) / len(signatures)


def wording_similarity(answers: list[str], embed: Callable[[str], list[float]]) -> float:
    """The mean pairwise cosine similarity of the answers' embeddings: 1.0 for identical wording, lower the more the same thing is said differently (or something else is said)."""
    vectors = [embed(a) for a in answers]
    pairs = [cosine(vectors[i], vectors[j]) for i in range(len(vectors)) for j in range(i + 1, len(vectors))]
    return sum(pairs) / len(pairs) if pairs else 1.0


@dataclass
class ItemConsistency:
    """The consistency of one item across its runs."""

    item_id: str
    category: str
    runs: int
    agreement: float
    distinct_answers: int
    wording_similarity: float
    majority_signature: Signature


def item_consistency(item: GoldenItem, answers: list[str], embed: Callable[[str], list[float]]) -> ItemConsistency:
    """Agreement, distinct-answer count and wording similarity of one item's runs."""
    signatures = [signature(item, a) for a in answers]
    majority = Counter(signatures).most_common(1)[0][0]
    return ItemConsistency(item.id, item.category, len(answers), agreement(signatures), len({" ".join(a.lower().split()) for a in answers}),
                           round(wording_similarity(answers, embed), 3), majority)


def consistency_score(results: list[ItemConsistency]) -> float:
    """The mean agreement over items: the share of runs that do what the item's majority of runs does."""
    return round(sum(r.agreement for r in results) / len(results), 3)
