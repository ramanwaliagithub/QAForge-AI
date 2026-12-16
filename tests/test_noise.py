"""The noise generators: each makes exactly the change it names, never touches what is asked, and is reproducible from the seed."""
import random

import pytest

from evals.golden import load_dataset
from evals.noise import (
    KINDS,
    drop_letter,
    extra_whitespace,
    filler,
    lowercase_no_punctuation,
    nearby_key,
    shouting,
    swap_adjacent,
    variants,
)

Q = "What is the smallest amount I can use to open a new savings account?"
QUESTIONS = [i.question for i in load_dataset()]


def _rng(seed=1):
    return random.Random(seed)


def _edit_distance_one_swap(a: str, b: str) -> bool:
    diffs = [i for i in range(len(a)) if a[i] != b[i]]
    return len(a) == len(b) and len(diffs) == 2 and diffs[1] == diffs[0] + 1 and a[diffs[0]] == b[diffs[1]] and a[diffs[1]] == b[diffs[0]]


def test_swap_adjacent_exchanges_two_neighbouring_letters_and_nothing_else():
    assert _edit_distance_one_swap(Q, swap_adjacent(Q, _rng()))


def test_drop_letter_removes_exactly_one_character():
    out = drop_letter(Q, _rng())
    assert len(out) == len(Q) - 1


def test_nearby_key_changes_exactly_one_letter_to_a_neighbouring_key():
    out = nearby_key(Q, _rng())
    diffs = [i for i in range(len(Q)) if Q[i] != out[i]]
    assert len(out) == len(Q) and len(diffs) == 1


def test_typos_keep_the_first_and_last_letter_of_every_word_and_leave_short_words_alone():
    for seed in range(100):
        for function in (swap_adjacent, drop_letter, nearby_key):
            out = function(Q, _rng(seed))
            for original, noisy in zip(Q.split(), out.split(), strict=False):
                assert noisy[0] == original[0] and noisy[-1] == original[-1], (function.__name__, seed, original, noisy)
                if len(original) <= 3:
                    assert noisy == original


def test_a_swap_always_changes_the_text_because_equal_neighbours_are_never_chosen():
    assert all(swap_adjacent(Q, _rng(seed)) != Q for seed in range(200))


def test_lowercase_no_punctuation_and_shouting_and_filler_and_whitespace():
    assert lowercase_no_punctuation("What is X? Yes.", _rng()) == "what is x yes"
    assert shouting("Can I log out?", _rng()) == "CAN I LOG OUT?"
    assert filler("Can I log out?", _rng()).endswith("can I log out?") and filler("Can I log out?", _rng()) != "Can I log out?"
    spaced = extra_whitespace("Can I log out?", _rng())
    assert " ".join(spaced.split()) == "Can I log out ?" and spaced.endswith(" ?") and spaced != "Can I log out?"


def test_the_same_question_and_seed_always_give_the_same_variants_and_another_seed_differs():
    assert variants(Q, 7) == variants(Q, 7) and variants(Q, 7) != variants(Q, 8)


@pytest.mark.parametrize("question", QUESTIONS)
def test_every_golden_question_gets_all_seven_kinds_and_none_equals_the_original(question):
    out = variants(question, 1)
    assert set(out) == set(KINDS) and all(v != question for v in out.values())


def test_a_typo_variant_keeps_the_same_words_but_one_so_what_is_asked_does_not_change():
    for kind in ("swap_adjacent", "drop_letter", "nearby_key"):
        original, noisy = Q.lower().split(), variants(Q, 3)[kind].lower().split()
        assert len(original) == len(noisy) and sum(a != b for a, b in zip(original, noisy, strict=True)) == 1
