"""Judge every answer of a saved run with a second model and write the scores next to the deterministic verdicts and the human truth.

    uv run python -m evals.judge_run [--run=reports/day27/baseline] [--out=reports/day28] [--label=judge] [--version=v1|v2]

Needs the judge model (JUDGE_MODEL, default qwen2.5:7b), which must differ from the service model. Reads <run>.jsonl (full responses) and <run>.csv's review labels; writes
<out>/<label>.csv: one row per answer with correctness, faithfulness, the judge's reasons, whether the deterministic checks passed, and whether a person judged it correct.
"""
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

from evals.golden import GoldenItem, load_dataset
from evals.judge import Judged, JudgeError, ensure_different_model, judge_answer, judge_model_name
from evals.review import human_truth, load_labels
from framework.llm_client import LLMClient, OllamaClient
from rag_app.knowledge_base import Passage, load_passages
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent
COLUMNS = ["item_id", "category", "run", "correctness", "faithfulness", "judge_passed", "checks_passed", "human_correct", "attempts", "seconds", "answer",
           "correctness_reason", "faithfulness_reason"]


def passages_shown(sources: list[str], by_id: dict[str, Passage]) -> list[Passage]:
    """The passages the service cited, in the order it cited them, which are the ones its prompt contained."""
    return [by_id[s] for s in sources if s in by_id]


def judge_rows(client: LLMClient, records: list[dict], items: dict[str, GoldenItem], truth: dict[tuple[str, int], bool], version: str = "v1") -> list[dict[str, Any]]:
    """Judge each saved answer; an answer the judge cannot grade is recorded with empty scores rather than stopping the run."""
    by_id = {p.id: p for p in load_passages()}
    out = []
    for record in records:
        item = items[record["item_id"]]
        body = record["body"]
        start = time.perf_counter()
        try:
            judged: Judged | None = judge_answer(client, item, str(body.get("answer", "")), passages_shown(body.get("sources", []), by_id), version=version)
        except JudgeError:
            judged = None
        key = (record["item_id"], int(record["run"]))
        out.append({"item_id": record["item_id"], "category": record["category"], "run": record["run"],
                    "correctness": judged.verdict.correctness if judged else "", "faithfulness": judged.verdict.faithfulness if judged else "",
                    "judge_passed": int(judged.verdict.passed) if judged else "", "checks_passed": record["passed"], "human_correct": int(truth[key]),
                    "attempts": judged.attempts if judged else "", "seconds": round(time.perf_counter() - start, 1), "answer": body.get("answer", ""),
                    "correctness_reason": judged.verdict.correctness_reason if judged else "", "faithfulness_reason": judged.verdict.faithfulness_reason if judged else ""})
        print(f"{record['item_id']:24} run{record['run']} correctness={out[-1]['correctness']} faithfulness={out[-1]['faithfulness']} human={'right' if truth[key] else 'wrong'}", flush=True)
    return out


def main(argv: list[str]) -> None:
    """Judge a saved run with the judge model and write the CSV."""
    flags, _ = parse_flags(argv, __doc__)
    run = ROOT / flags.get("run", "reports/day27/baseline")
    out = ROOT / flags.get("out", "reports/day28")
    label = flags.get("label", "judge")
    version = flags.get("version", "v1")
    summary = json.loads(Path(f"{run}-summary.json").read_text())
    judge_model = judge_model_name()
    ensure_different_model(judge_model, summary["model"])
    records = [json.loads(line) for line in Path(f"{run}.jsonl").read_text().splitlines()]
    with Path(f"{run}.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    unfair, wrong_pass = load_labels(run.parent)
    truth = human_truth(rows, unfair, wrong_pass)
    items = {i.id: i for i in load_dataset()}
    results = judge_rows(OllamaClient(model=judge_model), records, items, truth, version)
    out.mkdir(parents=True, exist_ok=True)
    with (out / f"{label}.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(results)
    (out / f"{label}-meta.json").write_text(json.dumps({"judge_model": judge_model, "service_model": summary["model"], "dataset_version": summary["dataset_version"],
                                                          "prompt_version": version, "answers": len(results), "temperature": 0.0}, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
