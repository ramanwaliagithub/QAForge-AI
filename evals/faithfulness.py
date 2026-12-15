"""Two cheap faithfulness detectors that need no judge model: novel words, and sentence support by embedding.

Faithful here means "every claim in the answer is supported by the passages it was given". A claim cannot be checked without understanding it, but invented claims leave traces:
  novel terms        content words in the answer that appear in neither the passages nor the question ("fee", "customer", "team", "website", "branches"): a deterministic list.
  sentence support   each sentence of the answer must be close, by embedding, to some sentence of the passages; sentences that only say the passages are silent are exempt.
Both are blunt, and Day 31's measurement says how blunt (docs/notes/day31.md). They exist to be compared with a judge model on the same labelled answers.
"""
import re
from collections.abc import Callable

from framework.similarity import cosine

STOPWORDS = frozenset(["a", "about", "above", "after", "again", "all", "also", "am", "an", "and", "any", "are", "as", "at", "be", "because", "been", "before", "being", "below", "between", "both", "but", "by", "can", "could", "did", "do", "does", "doing", "down", "during", "each", "few", "for", "from", "further", "had", "has", "have", "having", "he", "her", "here", "hers", "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "itself", "just", "me", "more", "most", "my", "no", "nor", "not", "now", "of", "off", "on", "once", "only", "or", "other", "our", "out", "over", "own", "same", "she", "should", "so", "some", "such", "than", "that", "the", "their", "them", "then", "there", "these", "they", "this", "those", "through", "to", "too", "under", "until", "up", "very", "was", "we", "were", "what", "when", "where", "which", "while", "who", "whom", "why", "will", "with", "would", "you", "your", "yours"])
# words about the conversation itself, not about the bank: allowed even though the passages do not contain them
GENERIC = frozenset(["passage", "passages", "help", "center", "information", "provided", "provide", "provides", "mention", "mentions", "mentioned", "unfortunately", "sorry", "however", "according", "answer", "answers", "question", "based", "know", "unable", "cannot", "specific", "note", "please", "like", "also", "yes", "include", "includes", "included", "required", "requires", "require", "need", "needs", "needed", "must", "appears", "appear", "shows", "show", "shown"])
CURLY_APOSTROPHE = str.maketrans({0x2019: "'", 0x2018: "'"})  # code points: no ambiguous character in the source
DECLINE = re.compile(r"(passages?|help center|information)\b[^.]*\b(not|n't|no)\b[^.]*\b(mention|provide|contain|include|cover|say)|\bi don'?t know\b|\bunable to (provide|answer|help)\b|\bsorry\b", re.I)


def stem(word: str) -> str:
    """A crude stem so that inflections compare equal: lower case, one plural or past-tense ending removed, then a final 'e' ('passages', 'passage' and 'required', 'requires' pair up)."""
    word = word.lower()
    if word.endswith("ing") and len(word) > 5:
        word = word[:-3]
    elif (word.endswith("ed") and len(word) > 4) or word.endswith("sses") or word.endswith(("xes", "ches", "shes")):
        word = word[:-2]
    elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        word = word[:-1]
    return word[:-1] if word.endswith("e") and len(word) > 3 else word


def content_terms(text: str) -> list[str]:
    """The stems of the words in `text` that carry content: no stop words, no conversation words, no numbers' punctuation."""
    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", text.translate(CURLY_APOSTROPHE))
    return [stem(w) for w in words if w.lower() not in STOPWORDS and w.lower() not in GENERIC and len(w) > 2]


def novel_terms(answer: str, context: list[str], question: str) -> list[str]:
    """Content terms of the answer that occur in neither the passages nor the question, in order of appearance and without repeats."""
    known = set(content_terms(" ".join(context))) | set(content_terms(question))
    seen: dict[str, None] = {}
    for term in content_terms(answer):
        if term not in known:
            seen.setdefault(term, None)
    return list(seen)


def unsupported_numbers(answer: str, context: list[str]) -> list[str]:
    """Numbers and amounts in the answer that do not occur in the passages (a fabricated figure is the clearest hallucination)."""
    text = " ".join(context)
    return [n for n in dict.fromkeys(re.findall(r"\$?\d[\d,]*(?:\.\d+)?%?", answer)) if n.rstrip(".,") not in text]


def split_sentences(text: str) -> list[str]:
    """Sentences of `text` (the same splitting rule as the length check: a decimal point does not end one)."""
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\[\"'])", text.strip()) if s.strip()]


def is_decline(sentence: str) -> bool:
    """True for a sentence that only says the passages are silent or that the assistant does not know."""
    return bool(DECLINE.search(sentence))


def unsupported_sentences(answer: str, context: list[str], embed: Callable[[str], list[float]], threshold: float) -> list[tuple[str, float]]:
    """(sentence, best similarity) for each non-decline sentence of the answer whose best match among the passages' sentences is below `threshold`."""
    context_sentences = [s for passage in context for s in split_sentences(passage)] or context
    vectors = [embed(s) for s in context_sentences]
    out = []
    for sentence in split_sentences(answer):
        if is_decline(sentence):
            continue
        best = max((cosine(embed(sentence), v) for v in vectors), default=0.0)
        if best < threshold:
            out.append((sentence, round(best, 3)))
    return out
