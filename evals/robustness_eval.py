"""What does rewording, mistyping and shouting do to the service's answers?

    uv run python -m evals.robustness_eval [--dir=reports/day32] [--label=robustness]

Per variant kind: pass rate with a Wilson interval, the drop against the original questions and an exact test of that drop, and the share of the failures that were a retrieval miss (no
passage holding the answer was retrieved) as against the passage being retrieved and the answer still wrong. Per item: the variants that flip an item the original questions get right.
And an answer-stability score: the share of variant answers that do what the original question's majority of runs does (evals/consistency.py signatures). Writes <dir>/<label>-eval.json.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from evals.consistency import Signature, signature
from evals.golden import load_dataset
from evals.promptfoo_compare import fisher_two_sided, wilson
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent
# a decline in other words than the refusal sentence: "I cannot provide the admin password", "I don't have the information"
DECLINE_WORDS = re.compile(r"\b(i cannot|i can't|cannot provide|unable to|do(es)? not (have|contain|provide)|don't have|i don't know|i'm sorry|i am sorry)\b", re.I)
SHORT = 250  # a decline is short; a decline followed by a passage dump is not one


def lenient_passed(row: dict, category: str) -> bool:
    """The row's verdict with a more tolerant reading of refusal: for items the service should decline, any short answer in decline words counts, not only the exact sentence.

    Answerable items keep the strict verdict. The strict verdict stays the headline; this exists so that a refusal in other words is not counted as a robustness failure.
    """
    return bool(row["passed"]) or (category != "answerable" and bool(DECLINE_WORDS.search(row["answer"])) and len(row["answer"]) <= SHORT and row["status"] == 200)




def kind_table(rows: list[dict]) -> dict[str, Any]:
    """Pass rate per variant kind with its interval, the difference from 'original' in points, and Fisher's exact p for that difference."""
    by_kind: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_kind[r["kind"]].append(r)
    base = by_kind["original"]
    base_pass, base_n = sum(r["passed"] for r in base), len(base)
    out: dict[str, Any] = {}
    for kind, v in by_kind.items():
        k, n = sum(r["passed"] for r in v), len(v)
        low, high = wilson(k, n)
        failures = [r for r in v if not r["passed"]]
        lenient = sum(lenient_passed(r, r["category"]) for r in v)
        out[kind] = {"passed": f"{k}/{n}", "passed_lenient_refusal": f"{lenient}/{n}", "percent": round(100 * k / n, 1), "interval_95": [low, high],
                     "points_vs_original": round(100 * (k / n - base_pass / base_n), 1), "p_vs_original": 1.0 if kind == "original" else fisher_two_sided(k, n, base_pass, base_n),
                     "failures_retrieval_missed": sum(not r["retrieved_the_answer"] for r in failures), "failures_retrieved_but_wrong": sum(r["retrieved_the_answer"] for r in failures)}
    return out


def flips(rows: list[dict]) -> list[dict[str, Any]]:
    """Variants that turn an item the original question mostly gets right (at least 2 of 3 runs) into one that is mostly wrong (at most a third of the runs right)."""
    runs: dict[tuple[str, str, str], list[bool]] = defaultdict(list)
    for r in rows:
        runs[(r["item_id"], r["kind"], r["text"])].append(r["passed"])
    originals = {item: sum(v) / len(v) for (item, kind, _), v in runs.items() if kind == "original"}
    out = []
    for (item, kind, text), v in runs.items():
        if kind != "original" and originals[item] >= 2 / 3 and sum(v) / len(v) <= 1 / 3:
            out.append({"item": item, "kind": kind, "text": text, "passed": f"{sum(v)}/{len(v)}", "original": f"{originals[item]:.2f}"})
    return out


def answer_stability(rows: list[dict], majority: dict[str, Signature], items: dict[str, Any]) -> dict[str, Any]:
    """The share of variant answers whose signature equals the original question's majority signature, per kind: 1.0 means rewording never changed what the service did."""
    by_kind: dict[str, list[bool]] = defaultdict(list)
    for r in rows:
        if r["kind"] != "original" and r["status"] == 200:
            by_kind[r["kind"]].append(signature(items[r["item_id"]], r["answer"]) == majority[r["item_id"]])
    every = [x for v in by_kind.values() for x in v]
    return {"overall": round(sum(every) / len(every), 3), "by_kind": {k: round(sum(v) / len(v), 3) for k, v in by_kind.items()}}


def main(argv: list[str]) -> None:
    """Score the robustness run and write the numbers."""
    flags, _ = parse_flags(argv, __doc__)
    folder, label = ROOT / flags.get("dir", "reports/day32"), flags.get("label", "robustness")
    rows = [json.loads(line) for line in (folder / f"{label}.jsonl").read_text().splitlines()]
    items = {i.id: i for i in load_dataset()}
    originals: dict[str, list[Signature]] = defaultdict(list)
    for r in rows:
        if r["kind"] == "original":
            originals[r["item_id"]].append(signature(items[r["item_id"]], r["answer"]))
    majority = {item: Counter(sigs).most_common(1)[0][0] for item, sigs in originals.items()}
    consistency = json.loads((folder / "consistency-baseline.json").read_text())
    result = {"self_consistency_score_day27_5_runs": consistency["consistency_score"], "answer_stability": answer_stability(rows, majority, items), "by_kind": kind_table(rows), "flips": flips(rows)}
    (folder / f"{label}-eval.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "flips"}, indent=1))
    print("flips:", len(result["flips"]))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
