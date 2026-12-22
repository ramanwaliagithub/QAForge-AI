"""Which signal finds the unfaithful answers? And how often does the service hallucinate?

    uv run python -m evals.faithfulness_eval [--dir=reports/day31]

Reads the answers of both prompts, my labels (human_labels.json), and DeepEval's scores (deepeval-faithfulness.csv). For each signal: precision, recall, F1 and kappa for the
class that matters, 'unfaithful' (the answer contains a claim the passages do not support), plus its false alarms on faithful answers and its recall on the clear inventions
alone. Also the hallucination rate (unfaithful answers over all answers) per prompt, per kind and per severity, with Wilson intervals. Writes <dir>/faithfulness-eval.json.
"""
import csv
import json
import sys
from pathlib import Path
from typing import Any

from evals.faithfulness import novel_terms, unsupported_numbers, unsupported_sentences
from evals.faithfulness_cases import FaithfulnessCase, load_cases
from evals.judge_eval import kappa
from evals.promptfoo_compare import wilson
from framework.llm_client import OllamaClient
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent
RUN_SETS = ("answers", "answers-loose")
SENTENCE_THRESHOLDS = (0.5, 0.6, 0.7, 0.8)


def rates(flags: list[bool], truth: list[bool], clear: list[bool]) -> dict[str, Any]:
    """Precision, recall, F1 and kappa of `flags` against `truth` (positive = unfaithful), the false-alarm share of faithful answers, and recall on the clear inventions."""
    tp = sum(f and t for f, t in zip(flags, truth, strict=True))
    fp = sum(f and not t for f, t in zip(flags, truth, strict=True))
    fn = sum(t and not f for f, t in zip(flags, truth, strict=True))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * precision * recall / (precision + recall) if precision and recall else 0.0
    faithful = sum(not t for t in truth)
    clear_total = sum(clear)
    return {"flagged": sum(flags), "tp": tp, "fp": fp, "fn": fn, "precision": None if precision is None else round(precision, 2), "recall": None if recall is None else round(recall, 2),
            "f1": round(f1, 2), "kappa": kappa(flags, truth), "false_alarms_on_faithful": f"{fp}/{faithful}",
            "recall_on_clear_inventions": f"{sum(f and c for f, c in zip(flags, clear, strict=True))}/{clear_total}"}


def hallucination_rates(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The share of answers with an unsupported claim, per prompt, per kind and by severity, each with a Wilson 95% interval."""
    def rate(selected: list[dict[str, Any]]) -> dict[str, Any]:
        k, n = sum(r["unfaithful"] for r in selected), len(selected)
        if n == 0:
            return {"unfaithful": "0/0", "percent": None, "interval_95": None}
        low, high = wilson(k, n)
        return {"unfaithful": f"{k}/{n}", "percent": round(100 * k / n, 1), "interval_95": [low, high]}

    out: dict[str, Any] = {}
    for run_set in RUN_SETS:
        mine = [r for r in rows if r["run_set"] == run_set]
        out[run_set] = {"overall": rate(mine), "by_kind": {k: rate([r for r in mine if r["kind"] == k]) for k in ("grounded", "counterfactual", "trap")},
                        "clear_inventions": f"{sum(r['severity'] == 'clear' for r in mine)}/{len(mine)}", "mild": f"{sum(r['severity'] == 'mild' for r in mine)}/{len(mine)}"}
    return out


def build_rows(answers: dict[str, list[dict]], labels: dict[str, list[dict]], cases: dict[str, FaithfulnessCase], deepeval: dict[tuple[str, str, int], dict[str, str]],
               embed: Any) -> list[dict[str, Any]]:
    """One row per answer with the human label and every signal's flag (True = the signal says the answer is unfaithful)."""
    unfaithful = {(run_set, x["case"], x["run"]): x["severity"] for run_set, items in labels.items() for x in items}
    rows = []
    for run_set, records in answers.items():
        for a in records:
            case = cases[a["case_id"]]
            key = (run_set, a["case_id"], a["run"])
            novel = novel_terms(a["answer"], case.context, case.question)
            row: dict[str, Any] = {"run_set": run_set, "case_id": a["case_id"], "kind": a["kind"], "run": a["run"], "unfaithful": key in unfaithful, "severity": unfaithful.get(key, ""),
                                   "rules": not a["passed"], "numbers": bool(unsupported_numbers(a["answer"], case.context))}
            for k in (1, 2, 3):
                row[f"novel_terms>={k}"] = len(novel) >= k
            for t in SENTENCE_THRESHOLDS:
                row[f"sentence_support<{t}"] = bool(unsupported_sentences(a["answer"], case.context, embed, t))
            d = deepeval.get(key)
            if d and d["faithfulness"] != "":
                row["deepeval_faithfulness<0.5"] = float(d["faithfulness"]) < 0.5
                row["deepeval_faithfulness<1"] = float(d["faithfulness"]) < 1.0
                # DeepEval 4.x scores every metric as the share of verdicts that PASS (1.0 = no hallucination), so low is bad. Day 31 first read it the other way round (see docs/notes/day31.md, Correction).
                row["deepeval_hallucination<0.5"] = float(d["hallucination"]) < 0.5
                row["deepeval_hallucination<1"] = float(d["hallucination"]) < 1.0
            rows.append(row)
    return rows


def main(argv: list[str]) -> None:
    """Score every signal against my labels and write the numbers."""
    flags, _ = parse_flags(argv, __doc__)
    folder = ROOT / flags.get("dir", "reports/day31")
    answers = {s: [json.loads(line) for line in (folder / f"{s}.jsonl").read_text().splitlines()] for s in RUN_SETS}
    labels = json.loads((folder / "human_labels.json").read_text())["runs"]
    with (folder / "deepeval-faithfulness.csv").open(newline="") as handle:
        deepeval = {(r["run_set"], r["case_id"], int(r["run"])): r for r in csv.DictReader(handle)}
    client = OllamaClient()
    cache: dict[str, list[float]] = {}

    def embed(text: str) -> list[float]:
        if text not in cache:
            cache[text] = client.embed(text)
        return cache[text]

    rows = build_rows(answers, labels, {c.id: c for c in load_cases()}, deepeval, embed)
    scored = [r for r in rows if "deepeval_faithfulness<0.5" in r]
    signals = sorted({k for r in rows for k in r if k in ("rules", "numbers") or k.startswith(("novel_terms", "sentence_support", "deepeval"))})
    result: dict[str, Any] = {"answers": len(rows), "answers_with_deepeval_scores": len(scored), "hallucination_rate": hallucination_rates(rows), "signals": {}}
    for signal in signals:
        usable = [r for r in rows if signal in r]
        result["signals"][signal] = rates([r[signal] for r in usable], [r["unfaithful"] for r in usable], [r["severity"] == "clear" for r in usable])
    (folder / "faithfulness-eval.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["hallucination_rate"], indent=1))
    for signal, r in result["signals"].items():
        print(f"{signal:30} flagged {r['flagged']:3} precision {r['precision']} recall {r['recall']} f1 {r['f1']} kappa {r['kappa']} false alarms {r['false_alarms_on_faithful']} clear {r['recall_on_clear_inventions']}")


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
