"""Probe DeepEval's metrics with answers whose right verdict is known, the way evals/judge_probe.py probes the Day 28 judge.

    uv run python -m evals.deepeval_probe [--out=reports/day30]

Ten correct answers, each also changed three ways (a wrong fact, an invented sentence, a polite closing line). For each version: AnswerRelevancy and the GEval correctness rubric.
Right outcomes: the original and the fluff pass, the wrong fact and the invented sentence fail. AnswerRelevancy measures whether an answer is on topic, so a wrong fact on topic
should fool it; the point of the probe is to show how far. Writes <out>/probe-deepeval.json.
"""
import csv
import json
import sys
from pathlib import Path
from typing import Any

from evals.deepeval_metrics import case_for, geval_for, relevancy
from evals.deepeval_model import OllamaJudge
from evals.golden import load_dataset
from evals.judge_probe import correct_answers, manipulations
from evals.judge_run import passages_shown
from evals.review import human_truth, load_labels
from rag_app.knowledge_base import load_passages
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent


def summarize(records: list[dict[str, Any]]) -> dict[str, str]:
    """For each answer kind and metric: how many passed. Right: original and fluff pass; wrong_fact and invented fail."""
    out: dict[str, str] = {}
    for kind in ("original", "wrong_fact", "invented", "fluff"):
        of_kind = [r for r in records if r["kind"] == kind]
        for metric in ("relevancy", "geval"):
            out[f"{kind}/{metric}"] = f"{sum(r[metric + '_passed'] for r in of_kind)}/{len(of_kind)} passed"
    return out


def main(argv: list[str]) -> None:
    """Run the probe against the local judge and write the records and the summary."""
    flags, _ = parse_flags(argv, __doc__)
    out = ROOT / flags.get("out", "reports/day30")
    run = ROOT / "reports/day27/baseline"
    service_model = json.loads(Path(f"{run}-summary.json").read_text())["model"]
    judge = OllamaJudge(service_model=service_model)
    with Path(f"{run}.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    truth = human_truth(rows, *load_labels(run.parent))
    answers = correct_answers(rows, truth)
    sources = {r["item_id"]: r["sources"].split() for r in rows}
    items = {i.id: i for i in load_dataset()}
    by_id = {p.id: p for p in load_passages()}
    records = []
    for item_id, answer in answers.items():
        versions = manipulations(item_id, answer)
        assert versions is not None
        for kind, text in versions.items():
            case = case_for(items[item_id], text, passages_shown(sources[item_id], by_id))
            metric_r, metric_g = relevancy(judge), geval_for(items[item_id], judge)
            metric_r.measure(case, _show_indicator=False)
            metric_g.measure(case, _show_indicator=False)
            records.append({"item": item_id, "kind": kind, "relevancy": round(metric_r.score or 0, 2), "relevancy_passed": bool(metric_r.success),
                            "geval": round(metric_g.score or 0, 2), "geval_passed": bool(metric_g.success)})
            print(records[-1], flush=True)
    result = {"judge_model": judge.get_model_name(), "items_probed": len(answers), "summary": summarize(records), "records": records}
    (out / "probe-deepeval.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
