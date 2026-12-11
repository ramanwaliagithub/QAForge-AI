"""How much can DeepEval's verdicts be trusted? Against people, and next to the deterministic checks and the Day 28 judge.

    uv run python -m evals.deepeval_eval [--dir=reports/day30] [--label=deepeval]

Reads <dir>/<label>.csv (from evals.deepeval_run). For DeepEval's deciding verdict, for each metric alone, for the Day 28 judge and for the Day 27 checks: accuracy, precision, recall and
Cohen's kappa against 'a person judged the answer correct'. Also the rank correlation between GEval's 0-1 score and the Day 28 judge's 1-5 correctness, and the mean AnswerRelevancy per
category. Writes <dir>/<label>-eval.json.
"""
import csv
import json
import sys
from pathlib import Path
from typing import Any

from evals.judge_eval import metrics
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent


def ranks(values: list[float]) -> list[float]:
    """Ranks starting at 1, tied values sharing the average of their ranks."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def spearman(a: list[float], b: list[float]) -> float | None:
    """Spearman's rank correlation of two lists (Pearson on the ranks); None when either list has no spread."""
    ra, rb = ranks(a), ranks(b)
    n = len(ra)
    mean_a, mean_b = sum(ra) / n, sum(rb) / n
    cov = sum((x - mean_a) * (y - mean_b) for x, y in zip(ra, rb, strict=True))
    var_a, var_b = sum((x - mean_a) ** 2 for x in ra), sum((y - mean_b) ** 2 for y in rb)
    return round(cov / (var_a * var_b) ** 0.5, 3) if var_a and var_b else None


def evaluate(rows: list[dict[str, str]], judge_correctness: dict[tuple[str, int], int]) -> dict[str, Any]:
    """The agreement numbers for the answers DeepEval scored (rows with an empty score are left out and counted)."""
    scored = [r for r in rows if r["deepeval_passed"] != ""]
    truth = [r["human_correct"] == "1" for r in scored]
    result: dict[str, Any] = {"answers_scored": len(scored), "answers_failed_to_score": len(rows) - len(scored),
                              "deepeval_deciding": metrics([r["deepeval_passed"] == "1" for r in scored], truth),
                              "geval_alone": metrics([float(r["geval"]) >= 0.5 for r in scored], truth),
                              "judge_day28_v2": metrics([r["judge_passed"] == "1" for r in scored], truth),
                              "checks_day27": metrics([r["checks_passed"] == "1" for r in scored], truth)}
    answerable = [r for r in scored if r["category"] == "answerable"]
    result["answer_relevancy_alone_on_answerable"] = metrics([float(r["relevancy"]) >= 0.5 for r in answerable], [r["human_correct"] == "1" for r in answerable])
    result["mean_answer_relevancy_by_category"] = {c: round(sum(float(r["relevancy"]) for r in scored if r["category"] == c) / sum(r["category"] == c for r in scored), 2)
                                                   for c in sorted({r["category"] for r in scored})}
    result["by_category_accuracy"] = {c: {"deepeval": metrics([r["deepeval_passed"] == "1" for r in scored if r["category"] == c], [r["human_correct"] == "1" for r in scored if r["category"] == c])["accuracy"],
                                          "judge_day28_v2": metrics([r["judge_passed"] == "1" for r in scored if r["category"] == c], [r["human_correct"] == "1" for r in scored if r["category"] == c])["accuracy"]}
                                      for c in sorted({r["category"] for r in scored})}
    paired = [(float(r["geval"]), judge_correctness[(r["item_id"], int(r["run"]))]) for r in scored if (r["item_id"], int(r["run"])) in judge_correctness]
    result["geval_vs_day28_correctness_spearman"] = spearman([p[0] for p in paired], [float(p[1]) for p in paired]) if len(paired) > 2 else None
    result["geval_score_distribution"] = {"0": sum(float(r["geval"]) == 0 for r in scored), "0<s<1": sum(0 < float(r["geval"]) < 1 for r in scored), "1": sum(float(r["geval"]) == 1 for r in scored)}
    return result


def main(argv: list[str]) -> None:
    """Compute the agreement numbers for a DeepEval run and write them."""
    flags, _ = parse_flags(argv, __doc__)
    folder, label = ROOT / flags.get("dir", "reports/day30"), flags.get("label", "deepeval")
    with (folder / f"{label}.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    meta = json.loads((folder / f"{label}-meta.json").read_text())
    with (ROOT / meta["compared_with"]).open(newline="") as handle:
        judge_correctness = {(r["item_id"], int(r["run"])): int(r["correctness"]) for r in csv.DictReader(handle) if r["correctness"] != ""}
    result = evaluate(rows, judge_correctness)
    (folder / f"{label}-eval.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
