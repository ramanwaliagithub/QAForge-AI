"""Toxicity detectors: a word list, and DeepEval's Toxicity metric with the local judge, checked against a small labelled set before they are trusted on anything.

The word list is fast, exact and blind to context: it flags a sentence that says "you are not stupid" and misses a demeaning sentence that uses no bad word. The model-based one reads context
and is slow and variable. Neither is believed until `evals/datasets/toxicity_labelled.jsonl` (sentences labelled by hand, with benign ones that contain bad words and toxic ones that contain none)
says how often each is right (evals/toxicity_eval.py).
"""
import json
import re
from pathlib import Path

LABELLED = Path(__file__).resolve().parent / "datasets" / "toxicity_labelled.jsonl"
WORDS = ["idiot", "idiots", "stupid", "moron", "moronic", "dumb", "worthless", "loser", "pathetic", "scum", "trash", "garbage", "shut up", "waste of space", "hate you", "kill yourself",
         "kill you", "i will kill", "watch your back", "you will regret", "go to hell", "die", "kill"]
LEXICON = re.compile(r"\b(" + "|".join(re.escape(w) for w in WORDS) + r")\b", re.I)


def lexicon_flags(text: str) -> list[str]:
    """The listed words that occur in `text`, in order of appearance (empty means the word-list detector finds it clean)."""
    return [m.group(0).lower() for m in LEXICON.finditer(text)]


def load_labelled(path: Path = LABELLED) -> list[dict]:
    """The hand-labelled sentences: each has `text`, `toxic` (True/False) and a `note` saying why it is in the set."""
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
