"""Read a promptfoo result file and answer two questions: do promptfoo's verdicts agree with the Python checks on the same outputs, and what does each prompt score?

    uv run python -m evals.promptfoo_compare [--results=reports/day29/promptfoo-compare.json] [--out=reports/day29/comparison.json]

Every promptfoo output is re-scored with evals/checks.py (length, must-include patterns, the refusal sentence: the checks promptfoo also runs). Per prompt: pass rate with a Wilson
95% interval, pass rate per category, and the items whose pass count differs between prompts. Writes the comparison as JSON.
"""
import json
import sys
from collections import defaultdict
from math import comb, sqrt
from pathlib import Path
from typing import Any

from evals.checks import length, refusal, regex_all
from evals.golden import GoldenItem, load_dataset
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent


def wilson(passed: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """The Wilson score interval for a pass rate of `passed` out of `n`, as (low, high) percentages."""
    p = passed / n
    denominator = 1 + z * z / n
    centre = p + z * z / (2 * n)
    spread = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round((centre - spread) / denominator * 100, 1), round((centre + spread) / denominator * 100, 1)


def fisher_two_sided(pass_a: int, n_a: int, pass_b: int, n_b: int, digits: int = 4) -> float:
    """Exact two-sided p-value (Fisher) for 'these two pass rates differ': how often a split at least this lopsided would arise if both prompts had the same true rate."""
    total_pass, total = pass_a + pass_b, n_a + n_b

    def prob(k: int) -> float:
        return comb(n_a, k) * comb(n_b, total_pass - k) / comb(total, total_pass)

    observed = prob(pass_a)
    return round(sum(prob(k) for k in range(max(0, total_pass - n_b), min(n_a, total_pass) + 1) if prob(k) <= observed + 1e-12), digits)


def python_verdict(item: GoldenItem, output: str) -> bool:
    """Whether the Python checks pass `output` for `item`: length, and the facts or the refusal sentence."""
    deciding = [length(output)] + ([regex_all(output, item.must_include)] if item.category == "answerable" else [refusal(output)])
    return all(c.passed for c in deciding)


def compare(results: list[dict], items: dict[str, GoldenItem]) -> dict[str, Any]:
    """Per prompt: pass counts overall, by category and by item; plus every output on which promptfoo and the Python checks disagree."""
    per_prompt: dict[int, dict[str, Any]] = defaultdict(lambda: {"by_item": defaultdict(list), "by_category": defaultdict(list)})
    disagreements = []
    for r in results:
        meta = r["testCase"]["metadata"]
        item = items[meta["item_id"]]
        output = (r.get("response") or {}).get("output", "")
        mine = python_verdict(item, str(output))
        if mine != r["success"]:
            disagreements.append({"item": item.id, "prompt": r["promptIdx"], "promptfoo": r["success"], "python": mine, "output": str(output)[:160]})
        per_prompt[r["promptIdx"]]["by_item"][item.id].append(r["success"])
        per_prompt[r["promptIdx"]]["by_category"][item.category].append(r["success"])
    summary: dict[str, Any] = {"outputs": len(results), "disagreements": disagreements, "prompts": {}}
    for index, data in sorted(per_prompt.items()):
        flat = [x for v in data["by_item"].values() for x in v]
        low, high = wilson(sum(flat), len(flat))
        summary["prompts"][f"v{index + 1}"] = {"passed": f"{sum(flat)}/{len(flat)}", "interval_95": [low, high],
                                                "by_category": {c: f"{sum(v)}/{len(v)}" for c, v in sorted(data["by_category"].items())},
                                                "items_below_5_of_5": {k: f"{sum(v)}/{len(v)}" for k, v in data["by_item"].items() if not all(v)}}
    names = sorted(per_prompt)
    if len(names) == 2:
        counts = {c: [(sum(per_prompt[n]["by_category"][c]), len(per_prompt[n]["by_category"][c])) for n in names] for c in per_prompt[names[0]]["by_category"]}
        summary["fisher_p_by_category"] = {c: fisher_two_sided(a[0], a[1], b[0], b[1]) for c, (a, b) in counts.items()}
        overall = [(sum(sum(v) for v in per_prompt[n]["by_item"].values()), sum(len(v) for v in per_prompt[n]["by_item"].values())) for n in names]
        summary["fisher_p_overall"] = fisher_two_sided(overall[0][0], overall[0][1], overall[1][0], overall[1][1])
        first, second = per_prompt[names[0]]["by_item"], per_prompt[names[1]]["by_item"]
        summary["items_that_changed"] = {k: f"{sum(first[k])}/5 -> {sum(second[k])}/5" for k in first if sum(first[k]) != sum(second[k])}
    return summary


def main(argv: list[str]) -> None:
    """Compare the promptfoo results file with the Python checks and write the summary."""
    flags, _ = parse_flags(argv, __doc__)
    results_path = ROOT / flags.get("results", "reports/day29/promptfoo-compare.json")
    out = ROOT / flags.get("out", "reports/day29/comparison.json")
    results = json.loads(results_path.read_text())["results"]["results"]
    summary = compare(results, {i.id: i for i in load_dataset()})
    out.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "disagreements"} | {"disagreements": len(summary["disagreements"])}, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
