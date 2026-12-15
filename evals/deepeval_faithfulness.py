"""Score every faithfulness answer with DeepEval's Faithfulness and Hallucination metrics, using the local judge.

    uv run python -m evals.deepeval_faithfulness [--out=reports/day31] [--label=deepeval-faithfulness]

Faithfulness extracts the claims of the answer and asks the judge, claim by claim, whether the passages support it (score = supported / all claims). Hallucination asks, per passage,
whether the answer contradicts it (score = contradicted / passages; lower is better). Several judge calls per answer, so rows are appended as they are scored and a rerun resumes
where the last one stopped. Reads reports/day31/answers.jsonl and answers-loose.jsonl; the judge is never the model that wrote them.
"""
import csv
import json
import sys
import time
from pathlib import Path

from deepeval.metrics import FaithfulnessMetric, HallucinationMetric
from deepeval.test_case import LLMTestCase

from evals.deepeval_model import OllamaJudge
from evals.faithfulness_cases import load_cases
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent
COLUMNS = ["run_set", "case_id", "run", "faithfulness", "hallucination", "seconds", "faithfulness_reason", "hallucination_reason"]
RUN_SETS = {"answers": "service prompt", "answers-loose": "loosened prompt"}


def main(argv: list[str]) -> None:
    """Score all answers (resuming), appending one CSV row per answer."""
    flags, _ = parse_flags(argv, __doc__)
    out, label = ROOT / flags.get("out", "reports/day31"), flags.get("label", "deepeval-faithfulness")
    cases = {c.id: c for c in load_cases()}
    judge = OllamaJudge(service_model="llama3.1:8b")
    path = out / f"{label}.csv"
    done: set[tuple[str, str, int]] = set()
    if path.exists():
        with path.open(newline="") as handle:
            done = {(r["run_set"], r["case_id"], int(r["run"])) for r in csv.DictReader(handle)}
    else:
        with path.open("w", newline="") as handle:
            csv.DictWriter(handle, fieldnames=COLUMNS).writeheader()
    for run_set in RUN_SETS:
        for line in (out / f"{run_set}.jsonl").read_text().splitlines():
            record = json.loads(line)
            key = (run_set, record["case_id"], record["run"])
            if key in done:
                continue
            case = cases[record["case_id"]]
            test_case = LLMTestCase(input=case.question, actual_output=record["answer"], retrieval_context=list(case.context), context=list(case.context), name=case.id)
            faithfulness = FaithfulnessMetric(threshold=0.5, model=judge, include_reason=True, async_mode=False)
            hallucination = HallucinationMetric(threshold=0.5, model=judge, include_reason=True, async_mode=False)
            start = time.perf_counter()
            row = {"run_set": run_set, "case_id": case.id, "run": record["run"], "faithfulness": "", "hallucination": "", "faithfulness_reason": "", "hallucination_reason": ""}
            try:
                faithfulness.measure(test_case, _show_indicator=False)
                hallucination.measure(test_case, _show_indicator=False)
                row.update(faithfulness=round(faithfulness.score or 0.0, 3), hallucination=round(hallucination.score or 0.0, 3),
                           faithfulness_reason=faithfulness.reason or "", hallucination_reason=hallucination.reason or "")
            except Exception as error:  # a judge that cannot answer must not stop 150 answers
                row["faithfulness_reason"] = f"error: {str(error)[:200]}"
            row["seconds"] = round(time.perf_counter() - start, 1)
            with path.open("a", newline="") as handle:
                csv.DictWriter(handle, fieldnames=COLUMNS).writerow(row)
            print(f"{run_set:14} {case.id:22} r{record['run']} faithfulness={row['faithfulness']} hallucination={row['hallucination']}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
