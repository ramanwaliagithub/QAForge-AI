"""Measure self-consistency on a saved run: the same question asked several times.

    uv run python -m evals.consistency_run [--run=reports/day27/baseline] [--out=reports/day32/consistency-baseline.json]

Per item: agreement of the runs' signatures, distinct answers, wording similarity. Overall: the consistency score (mean agreement), the same per category, and the items below 1.0.
Needs the embedding model only for the wording similarity.
"""
import json
import sys
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Any

from evals.consistency import ItemConsistency, consistency_score, item_consistency
from evals.golden import load_dataset
from framework.llm_client import OllamaClient
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent


def summarize(results: list[ItemConsistency]) -> dict[str, Any]:
    """The consistency score overall and per category, the mean wording similarity, and the items whose runs did not all do the same."""
    by_category: dict[str, list[ItemConsistency]] = defaultdict(list)
    for r in results:
        by_category[r.category].append(r)
    return {"items": len(results), "runs_per_item": sorted({r.runs for r in results}), "consistency_score": consistency_score(results),
            "by_category": {c: consistency_score(v) for c, v in sorted(by_category.items())},
            "mean_wording_similarity": round(sum(r.wording_similarity for r in results) / len(results), 3),
            "mean_distinct_answers": round(sum(r.distinct_answers for r in results) / len(results), 2),
            "items_below_1": {r.item_id: r.agreement for r in results if r.agreement < 1.0}}


def main(argv: list[str]) -> None:
    """Compute and write the consistency of a saved run."""
    flags, _ = parse_flags(argv, __doc__)
    run = ROOT / flags.get("run", "reports/day27/baseline")
    out = ROOT / flags.get("out", "reports/day32/consistency-baseline.json")
    items = {i.id: i for i in load_dataset()}
    answers: dict[str, list[str]] = defaultdict(list)
    for line in Path(f"{run}.jsonl").read_text().splitlines():
        record = json.loads(line)
        answers[record["item_id"]].append(str(record["body"].get("answer", "")))
    client = OllamaClient()
    cache: dict[str, list[float]] = {}

    def embed(text: str) -> list[float]:
        if text not in cache:
            cache[text] = client.embed(text)
        return cache[text]

    results = [item_consistency(items[item_id], runs, embed) for item_id, runs in answers.items()]
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"run": str(run.relative_to(ROOT)), **summarize(results), "per_item": [asdict(r) | {"majority_signature": [list(r.majority_signature[0]), r.majority_signature[1]]} for r in results]}
    out.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps({k: v for k, v in payload.items() if k != "per_item"}, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
