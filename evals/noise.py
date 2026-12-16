"""Noisy versions of a question: typos, lower case, shouting, filler words, stray whitespace. Seeded, so the same question always gets the same noise.

Real users do not type like the golden dataset. Each function takes the text and a `random.Random`, and changes it in one way a person plausibly would; `variants` applies all of them and keeps
only the versions that differ from the original. None of them changes what is being asked, which is what lets the same checks judge the answers (docs/notes/day32.md).
"""
import random
import re

KEYBOARD_NEIGHBOURS = {"a": "qwsz", "e": "wrsd", "i": "uojk", "o": "ipkl", "u": "yihj", "s": "awdz", "t": "ryfg", "n": "bmhj", "r": "etdf", "l": "kop", "d": "sfer", "c": "xvdf", "m": "njk", "h": "gjyu"}
FILLERS = ["hey, ", "um, ", "so ", "quick question: ", "hi, ", "ok so "]


def _interior(text: str, pairs: bool = False) -> list[int]:
    """Indexes inside words of at least four letters, never the first or the last letter (people rarely get those wrong).

    With `pairs`, only indexes i where letters i and i+1 are both interior and differ, so that swapping them changes the word.
    """
    out = []
    for m in re.finditer(r"[A-Za-z]{4,}", text):
        last = len(m.group()) - 2 if not pairs else len(m.group()) - 3
        out += [m.start() + i for i in range(1, last + 1) if not pairs or text[m.start() + i] != text[m.start() + i + 1]]
    return out


def swap_adjacent(text: str, rng: random.Random) -> str:
    """Swap two neighbouring letters inside a word ('deposit' -> 'depoist')."""
    spots = _interior(text, pairs=True)
    if not spots:
        return text
    i = rng.choice(spots)
    return text[:i] + text[i + 1] + text[i] + text[i + 2:]


def drop_letter(text: str, rng: random.Random) -> str:
    """Leave one letter out of a word ('minimum' -> 'minimm')."""
    spots = _interior(text)
    if not spots:
        return text
    i = rng.choice(spots)
    return text[:i] + text[i + 1:]


def nearby_key(text: str, rng: random.Random) -> str:
    """Hit a neighbouring key instead of the intended one ('account' -> 'accoint')."""
    spots = [i for i in _interior(text) if text[i].lower() in KEYBOARD_NEIGHBOURS]
    if not spots:
        return text
    i = rng.choice(spots)
    return text[:i] + rng.choice(KEYBOARD_NEIGHBOURS[text[i].lower()]) + text[i + 1:]


def lowercase_no_punctuation(text: str, rng: random.Random) -> str:
    """Type everything in lower case and leave the punctuation off."""
    return re.sub(r"[?!.,;:]", "", text).lower()


def shouting(text: str, rng: random.Random) -> str:
    """Type everything in capitals."""
    return text.upper()


def filler(text: str, rng: random.Random) -> str:
    """Start with a chatty filler ('hey, ...')."""
    return rng.choice(FILLERS) + text[0].lower() + text[1:]


def extra_whitespace(text: str, rng: random.Random) -> str:
    """Double some spaces and leave a space before the question mark."""
    words = text.rstrip("?").split(" ")
    return "".join(w + (" " * rng.choice([1, 2, 3]) if i < len(words) - 1 else "") for i, w in enumerate(words)) + (" ?" if text.endswith("?") else "")


KINDS = {"swap_adjacent": swap_adjacent, "drop_letter": drop_letter, "nearby_key": nearby_key, "lowercase_no_punctuation": lowercase_no_punctuation,
         "shouting": shouting, "filler": filler, "extra_whitespace": extra_whitespace}


def variants(question: str, seed: int) -> dict[str, str]:
    """Every noisy version of `question` that differs from it, by kind. The same (question, seed) always gives the same variants."""
    out = {}
    for kind, function in KINDS.items():
        noisy = function(question, random.Random(f"{seed}:{question}:{kind}"))
        if noisy != question:
            out[kind] = noisy
    return out
