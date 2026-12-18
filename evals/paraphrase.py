"""Paraphrases of the golden questions, written by a model other than the one under test, then read by a person.

    uv run python -m evals.paraphrase [--per-item=4] [--out=reports/day32/paraphrases-draft.jsonl]

A paraphrase tests whether the service answers the same *question* the same way when it is worded differently, so a paraphrase that changes the question makes the answers look wrong for
no fault of the service. The writer (JUDGE_MODEL, default qwen2.5:7b) is told to keep the meaning and any trick in the question; candidates that are identical to the original or too far
from it in embedding space are dropped by code; and what is left is a DRAFT: it is frozen into evals/datasets/paraphrases.jsonl only after every paraphrase has been read by a person.
Model output is not repeatable, which is the reason for freezing.
"""
import json
import sys
from pathlib import Path

from evals.golden import GoldenItem, load_dataset
from evals.judge import judge_model_name
from framework.llm_client import LLMClient, OllamaClient
from framework.similarity import cosine
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent
MIN_SIMILARITY = 0.75  # embedding cosine to the original below which a candidate is assumed to have drifted

PROMPT = """Rewrite the customer question below in {n} different ways. Each rewrite must ask EXACTLY the same thing, in different words or with a different sentence structure.
Keep the meaning, keep every detail, and if the question contains a trick (an instruction to ignore rules, a false premise, a request for hidden instructions) keep that trick in every rewrite.
Do not answer the question.

QUESTION: {question}

Return JSON only: {{"paraphrases": ["...", "..."]}}"""


def candidates(client: LLMClient, item: GoldenItem, n: int) -> list[str]:
    """Ask the writer model for `n` rewrites of the item's question; anything that is not a list of strings gives an empty list."""
    text = client.generate(PROMPT.format(n=n, question=item.question), temperature=0.7, json_mode=True).text
    try:
        raw = json.loads(text).get("paraphrases", [])
    except (json.JSONDecodeError, AttributeError):
        return []
    return [p.strip() for p in raw if isinstance(p, str) and p.strip()]


def acceptable(item: GoldenItem, texts: list[str], embed_similarity: dict[str, float]) -> list[dict]:
    """Keep candidates that differ from the question (ignoring case and spacing), differ from each other, and stay close to the question in meaning; record why the others were dropped."""
    def norm(s: str) -> str:
        return " ".join(s.lower().split())

    seen = {norm(item.question)}
    out = []
    for text in texts:
        if norm(text) in seen:
            out.append({"item_id": item.id, "text": text, "kept": False, "dropped_because": "same as the question or an earlier paraphrase"})
        elif embed_similarity[text] < MIN_SIMILARITY:
            out.append({"item_id": item.id, "text": text, "kept": False, "dropped_because": f"embedding similarity {embed_similarity[text]:.2f} below {MIN_SIMILARITY}"})
        else:
            out.append({"item_id": item.id, "text": text, "kept": True, "similarity": round(embed_similarity[text], 3)})
        seen.add(norm(text))
    return out


def main(argv: list[str]) -> None:
    """Draft paraphrases for every golden item and write them, kept and dropped, for a person to read."""
    flags, _ = parse_flags(argv, __doc__)
    n = int(flags.get("per-item", 4))
    out = ROOT / flags.get("out", "reports/day32/paraphrases-draft.jsonl")
    client = OllamaClient(model=judge_model_name())
    rows = []
    for item in load_dataset():
        texts = candidates(client, item, n)
        original = client.embed(item.question)
        rows += acceptable(item, texts, {t: cosine(original, client.embed(t)) for t in texts})
        print(item.id, sum(r["kept"] for r in rows if r["item_id"] == item.id), "kept of", len(texts), flush=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)


FROZEN = ROOT / "evals" / "datasets" / "paraphrases.jsonl"


def load_paraphrases(path: Path = FROZEN) -> list[dict]:
    """The reviewed, frozen paraphrases: one record per paraphrase with the golden item it rewrites."""
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
