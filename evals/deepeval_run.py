"""Score every saved answer of a run with DeepEval's metrics and put the scores next to the human truth and the Day 28 judge's verdicts.

    uv run python -m evals.deepeval_run [--run=reports/day27/baseline] [--judge=reports/day28/judge-v2.csv] [--out=reports/day30] [--label=deepeval]

Per answer: AnswerRelevancy (0 to 1, reported for every answer), the GEval rubric for its category (0 to 1), whether DeepEval's deciding metrics passed, the seconds spent, and the
reasons. Needs the judge model (JUDGE_MODEL, default qwen2.5:7b, never the service's own).
"""
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

from evals.deepeval_metrics import case_for, geval_for, relevancy
from evals.deepeval_model import OllamaJudge
from evals.golden import load_dataset
from evals.judge_run import passages_shown
from evals.review import human_truth, load_labels
from rag_app.knowledge_base import load_passages
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent
COLUMNS = ["item_id", "category", "run", "relevancy", "geval", "deepeval_passed", "judge_passed", "checks_passed", "human_correct", "seconds", "answer", "relevancy_reason", "geval_reason"]


def score_answers(judge: OllamaJudge, records: list[dict], truth: dict[tuple[str, int], bool], judge_passed: dict[tuple[str, int], str]) -> list[dict[str, Any]]:
    """Score each saved answer; one that makes DeepEval raise is recorded with empty scores so the run goes on."""
    items = {i.id: i for i in load_dataset()}
    by_id = {p.id: p for p in load_passages()}
    rows = []
    for record in records:
        item = items[record["item_id"]]
        body = record["body"]
        case = case_for(item, str(body.get("answer", "")), passages_shown(body.get("sources", []), by_id))
        key = (record["item_id"], int(record["run"]))
        start = time.perf_counter()
        row: dict[str, Any] = {"item_id": item.id, "category": item.category, "run": record["run"], "relevancy": "", "geval": "", "deepeval_passed": "",
                               "judge_passed": judge_passed.get(key, ""), "checks_passed": record["passed"], "human_correct": int(truth[key]), "answer": body.get("answer", ""),
                               "relevancy_reason": "", "geval_reason": ""}
        try:
            metric_r, metric_g = relevancy(judge), geval_for(item, judge)
            metric_r.measure(case, _show_indicator=False)
            metric_g.measure(case, _show_indicator=False)
            row.update(relevancy=round(metric_r.score or 0.0, 2), geval=round(metric_g.score or 0.0, 2), relevancy_reason=metric_r.reason or "", geval_reason=metric_g.reason or "")
            row["deepeval_passed"] = int(bool(metric_g.success) and (bool(metric_r.success) if item.category == "answerable" else True))
        except Exception as error:  # a judge that cannot answer must not stop 100 answers
            row["geval_reason"] = f"error: {str(error)[:200]}"
        row["seconds"] = round(time.perf_counter() - start, 1)
        rows.append(row)
        print(f"{item.id:24} run{record['run']} relevancy={row['relevancy']} geval={row['geval']} human={'right' if truth[key] else 'wrong'}", flush=True)
    return rows


def main(argv: list[str]) -> None:
    """Score a saved run with DeepEval and write the CSV and a metadata file."""
    flags, _ = parse_flags(argv, __doc__)
    run = ROOT / flags.get("run", "reports/day27/baseline")
    out, label = ROOT / flags.get("out", "reports/day30"), flags.get("label", "deepeval")
    service_model = json.loads(Path(f"{run}-summary.json").read_text())["model"]
    judge = OllamaJudge(service_model=service_model)
    records = [json.loads(line) for line in Path(f"{run}.jsonl").read_text().splitlines()]
    with Path(f"{run}.csv").open(newline="") as handle:
        truth = human_truth(list(csv.DictReader(handle)), *load_labels(run.parent))
    judge_csv = ROOT / flags.get("judge", "reports/day28/judge-v2.csv")
    with judge_csv.open(newline="") as handle:
        judge_passed = {(r["item_id"], int(r["run"])): r["judge_passed"] for r in csv.DictReader(handle)}
    rows = score_answers(judge, records, truth, judge_passed)
    out.mkdir(parents=True, exist_ok=True)
    with (out / f"{label}.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    (out / f"{label}-meta.json").write_text(json.dumps({"judge_model": judge.get_model_name(), "service_model": service_model, "answers": len(rows), "threshold": 0.5,
                                                          "compared_with": str(judge_csv.relative_to(ROOT))}, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
