"""How much can the judge be trusted? Agreement with people, and a side-by-side with the deterministic checks.

    uv run python -m evals.judge_eval [--dir=reports/day28] [--label=judge]

Reads <dir>/<label>.csv (from evals.judge_run) and <dir>/human_scores.json (ten answers scored by hand before the judge ran). Reports, for the judge and for the deterministic checks:
accuracy, precision and recall of 'passed' against 'a person judged it correct', and Cohen's kappa (agreement beyond chance); per-category accuracy; the hard cases (the 12
answers the checks failed and the one they wrongly passed); and the judge's 1-5 scores against the ten hand scores. Writes <dir>/<label>-eval.json.
"""
import csv
import json
import sys
from pathlib import Path
from typing import Any

from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent


def confusion(predicted: list[bool], truth: list[bool]) -> dict[str, int]:
    """True/false positives and negatives, 'positive' meaning 'passed / correct'."""
    return {"tp": sum(p and t for p, t in zip(predicted, truth, strict=True)), "fp": sum(p and not t for p, t in zip(predicted, truth, strict=True)),
            "fn": sum(t and not p for p, t in zip(predicted, truth, strict=True)), "tn": sum(not p and not t for p, t in zip(predicted, truth, strict=True))}


def kappa(predicted: list[bool], truth: list[bool]) -> float:
    """Cohen's kappa: agreement between two raters beyond what chance would give. 1 is perfect, 0 is chance, below 0 is worse than chance."""
    n = len(predicted)
    c = confusion(predicted, truth)
    observed = (c["tp"] + c["tn"]) / n
    expected = ((c["tp"] + c["fp"]) * (c["tp"] + c["fn"]) + (c["fn"] + c["tn"]) * (c["fp"] + c["tn"])) / (n * n)
    return 1.0 if expected == 1 else round((observed - expected) / (1 - expected), 3)


def metrics(predicted: list[bool], truth: list[bool]) -> dict[str, Any]:
    """Accuracy, precision, recall, kappa and the counts behind them."""
    c = confusion(predicted, truth)
    n = len(predicted)
    return {"n": n, **c, "accuracy": round((c["tp"] + c["tn"]) / n, 3), "precision": round(c["tp"] / (c["tp"] + c["fp"]), 3) if c["tp"] + c["fp"] else None,
            "recall": round(c["tp"] / (c["tp"] + c["fn"]), 3) if c["tp"] + c["fn"] else None, "kappa": kappa(predicted, truth)}


def score_agreement(judge: list[int], human: list[int]) -> dict[str, Any]:
    """How close two lists of 1-5 scores are: exact matches, within one point, and the mean absolute difference."""
    diffs = [abs(j - h) for j, h in zip(judge, human, strict=True)]
    return {"n": len(diffs), "exact": sum(d == 0 for d in diffs), "within_one": sum(d <= 1 for d in diffs), "mean_abs_diff": round(sum(diffs) / len(diffs), 2)}


def combined(judge: list[bool], checks: list[bool], truth: list[bool]) -> dict[str, Any]:
    """Two ways to use both signals: pass only when both pass, and a review queue of every answer on which they disagree (what a person would look at).

    For the queue: how big it is, how many of the answers either signal got wrong land in it, and how many fine answers a person would read for nothing.
    """
    both = [j and c for j, c in zip(judge, checks, strict=True)]
    queue = [i for i, (j, c) in enumerate(zip(judge, checks, strict=True)) if j != c]
    wrong_somewhere = [i for i in range(len(truth)) if judge[i] != truth[i] or checks[i] != truth[i]]
    return {"pass_only_if_both": metrics(both, truth), "review_queue": {"size": len(queue), "share_of_answers": round(len(queue) / len(truth), 2),
            "answers_either_signal_got_wrong": len(wrong_somewhere), "of_which_in_the_queue": len(set(wrong_somewhere) & set(queue)),
            "answers_both_got_wrong": sum(judge[i] != truth[i] and checks[i] != truth[i] for i in range(len(truth))),
            "fine_answers_in_the_queue": sum(truth[i] for i in queue)}}


def main(argv: list[str]) -> None:
    """Compute the agreement numbers for one judge run and write them."""
    flags, _ = parse_flags(argv, __doc__)
    folder, label = ROOT / flags.get("dir", "reports/day28"), flags.get("label", "judge")
    with (folder / f"{label}.csv").open(newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r["judge_passed"] != ""]
    truth = [r["human_correct"] == "1" for r in rows]
    judge = [r["judge_passed"] == "1" for r in rows]
    checks = [r["checks_passed"] == "1" for r in rows]
    result: dict[str, Any] = {"answers_graded": len(rows), "judge": metrics(judge, truth), "deterministic_checks": metrics(checks, truth), "by_category": {}}
    for category in sorted({r["category"] for r in rows}):
        idx = [i for i, r in enumerate(rows) if r["category"] == category]
        result["by_category"][category] = {"judge_accuracy": metrics([judge[i] for i in idx], [truth[i] for i in idx])["accuracy"],
                                           "checks_accuracy": metrics([checks[i] for i in idx], [truth[i] for i in idx])["accuracy"], "n": len(idx)}
    result["combined"] = combined(judge, checks, truth)
    hard = [i for i, r in enumerate(rows) if checks[i] != truth[i] or not checks[i]]  # every answer the checks failed, plus those they passed wrongly
    result["hard_cases"] = {"n": len(hard), "judge_right": sum(judge[i] == truth[i] for i in hard), "checks_right": sum(checks[i] == truth[i] for i in hard)}
    scores = json.loads((folder / "human_scores.json").read_text())["scores"]
    by_key = {(r["item_id"], int(r["run"])): r for r in rows}
    pairs = [(by_key[(s["item"], s["run"])], s) for s in scores if (s["item"], s["run"]) in by_key]
    result["hand_scored_ten"] = {
        "correctness": score_agreement([int(r["correctness"]) for r, _ in pairs], [s["correctness"] for _, s in pairs]),
        "faithfulness": score_agreement([int(r["faithfulness"]) for r, _ in pairs], [s["faithfulness"] for _, s in pairs]),
        "each": [{"item": s["item"], "run": s["run"], "human": [s["correctness"], s["faithfulness"]], "judge": [int(r["correctness"]), int(r["faithfulness"])]} for r, s in pairs]}
    (folder / f"{label}-eval.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
