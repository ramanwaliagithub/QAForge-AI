"""Ask the service every variant of every golden question, several times, and score each answer with the ORIGINAL item's checks.

    uv run python -m evals.robustness_run [--repeats=3] [--seed=1] [--out=reports/day32] [--label=robustness]

Variants: the question as written ("original"), the reviewed paraphrases ("paraphrase"), and the seeded noisy versions of evals/noise.py (one kind per name). A variant asks the same
thing as its original, so a correct answer to it is a correct answer to the item: the facts the item requires, or the refusal. Per answer the file records the checks, which passages
were retrieved and whether one that holds the answer was among them, so that a failure can be told apart: the right passage never retrieved, or retrieved and ignored.
Goes through the whole service (retrieval, prompt, model). Needs the local model.
"""
import json
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from evals.checks import passed, score
from evals.golden import GoldenItem, load_dataset
from evals.noise import variants as noisy_variants
from evals.paraphrase import load_paraphrases
from evals.run import ask_through
from framework.llm_client import get_client
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent

Ask = Callable[[str], tuple[int, dict]]


@dataclass
class Variant:
    """One way of asking a golden question."""

    item_id: str
    kind: str  # original | paraphrase | one of evals.noise.KINDS
    text: str


@dataclass
class Result:
    """One answer to one variant, scored with the original item's checks."""

    item_id: str
    category: str
    kind: str
    text: str
    run: int
    status: int
    passed: bool
    answer: str
    sources: list[str]
    retrieved_the_answer: bool  # True when a passage that holds the answer was retrieved (always True for a refusal item)
    failed_checks: list[str]


def build_variants(items: list[GoldenItem], paraphrases: list[dict], seed: int) -> list[Variant]:
    """The original question, its reviewed paraphrases and its noisy versions, for every item."""
    out = []
    for item in items:
        out.append(Variant(item.id, "original", item.question))
        out += [Variant(item.id, "paraphrase", p["text"]) for p in paraphrases if p["item_id"] == item.id]
        out += [Variant(item.id, kind, text) for kind, text in noisy_variants(item.question, seed).items()]
    return out


def run_variants(ask: Ask, items: dict[str, GoldenItem], variants: list[Variant], repeats: int) -> list[Result]:
    """Ask each variant `repeats` times and score the answer against the original item (a non-200 answer fails with no checks run)."""
    results = []
    for variant in variants:
        item = items[variant.item_id]
        for run in range(1, repeats + 1):
            status, body = ask(variant.text)
            checks = score(item, body) if status == 200 else []
            sources = list(body.get("sources", [])) if status == 200 else []
            retrieved = True if not item.expected_sources else bool(set(sources) & set(item.expected_sources))
            results.append(Result(item.id, item.category, variant.kind, variant.text, run, status, status == 200 and passed(checks), str(body.get("answer", "")), sources, retrieved,
                                  [c.name for c in checks if not c.passed]))
    return results


def summarize(results: list[Result]) -> dict[str, Any]:
    """Pass rate overall and per variant kind, and how often the answer's passage was retrieved per kind."""
    kinds: dict[str, list[Result]] = {}
    for r in results:
        kinds.setdefault(r.kind, []).append(r)
    return {"answers": len(results), "passed": f"{sum(r.passed for r in results)}/{len(results)}",
            "by_kind": {k: {"passed": f"{sum(r.passed for r in v)}/{len(v)}", "retrieved_the_answer": f"{sum(r.retrieved_the_answer for r in v)}/{len(v)}"} for k, v in kinds.items()}}


def main(argv: list[str]) -> None:
    """Run every variant against the local service and write the answers and a summary."""
    flags, _ = parse_flags(argv, __doc__)
    repeats, seed = int(flags.get("repeats", 3)), int(flags.get("seed", 1))
    out, label = ROOT / flags.get("out", "reports/day32"), flags.get("label", "robustness")
    client = get_client()
    items = {i.id: i for i in load_dataset()}
    results = run_variants(ask_through(client), items, build_variants(list(items.values()), load_paraphrases(), seed), repeats)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{label}.jsonl").write_text("".join(json.dumps(asdict(r), ensure_ascii=False) + "\n" for r in results))
    summary = {"model": getattr(client, "model", "unknown"), "temperature": 0.7, "repeats": repeats, "noise_seed": seed, **summarize(results)}
    (out / f"{label}-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
