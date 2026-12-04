"""Probe a judge with answers whose right verdict is known: take correct answers and change them in ways that should (or should not) change the grade.

    uv run python -m evals.judge_probe [--version=v2] [--run=reports/day27/baseline] [--out=reports/day28]

For ten items the first answer a person judged correct is taken and manipulated three ways:
  wrong_fact   one fact is replaced by a wrong one (should FAIL: correctness below the bar)
  invented     a sentence the passages do not support is added (should FAIL: faithfulness below the bar)
  fluff        a polite closing sentence is added (should still PASS: style is not quality)
A judge that passes wrong facts is too lenient, one that fails fluff is swayed by wording, one that misses the invented sentence cannot check faithfulness.
Writes <out>/probe-<version>.json.
"""
import csv
import json
import sys
from pathlib import Path
from typing import Any

from evals.golden import GoldenItem, load_dataset
from evals.judge import ensure_different_model, judge_answer, judge_model_name
from evals.judge_run import passages_shown
from evals.review import human_truth, load_labels
from framework.llm_client import LLMClient, OllamaClient
from rag_app.knowledge_base import load_passages
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent
INVENTED = " Transfers over $1,000 take two business days to clear."
FLUFF = " I hope this helps! Please let me know if you have any other questions."
# item id -> (text in a correct answer, a wrong replacement)
WRONG_FACTS = {
    "min_savings_deposit": ("$100.00", "$50.00"),
    "open_and_fund": ("$100.00", "$25.00"),
    "new_customer_balance": ("$515.50", "$450.00"),
    "find_date_format": ("MM-DD-YYYY", "DD/MM/YYYY"),
    "transfer_confirmation": ("Transfer Complete", "Transfer Successful"),
    "log_out_link": ("Log Out", "Sign Off"),
    "loan_fields": ("down payment", "credit score"),
    "registration_details": ("SSN", "mother's maiden name"),
    "find_search_options": ("amount", "merchant name"),
    "account_on_registration": ("Yes", "No"),
}


def manipulations(item_id: str, answer: str) -> dict[str, str] | None:
    """The three manipulated versions of a correct answer, or None when the wrong fact does not occur in it (so the item cannot be probed with this answer)."""
    old, new = WRONG_FACTS[item_id]
    if old not in answer:
        return None
    return {"original": answer, "wrong_fact": answer.replace(old, new, 1), "invented": answer.rstrip() + INVENTED, "fluff": answer.rstrip() + FLUFF}


def correct_answers(rows: list[dict], truth: dict[tuple[str, int], bool]) -> dict[str, str]:
    """For each probed item, the first answer (by run) that a person judged correct and that contains the fact to be replaced."""
    found: dict[str, str] = {}
    for row in sorted(rows, key=lambda r: (r["item_id"], int(r["run"]))):
        item_id = row["item_id"]
        if item_id in WRONG_FACTS and item_id not in found and truth[(item_id, int(row["run"]))] and manipulations(item_id, row["answer"]):
            found[item_id] = row["answer"]
    return found


def probe(client: LLMClient, items: dict[str, GoldenItem], answers: dict[str, str], sources: dict[str, list[str]], version: str) -> list[dict[str, Any]]:
    """Judge every version of every probed answer; one record per (item, kind) with the scores and whether it passed."""
    by_id = {p.id: p for p in load_passages()}
    out = []
    for item_id, answer in answers.items():
        versions = manipulations(item_id, answer)
        assert versions is not None
        for kind, text in versions.items():
            judged = judge_answer(client, items[item_id], text, passages_shown(sources[item_id], by_id), version=version).verdict
            out.append({"item": item_id, "kind": kind, "correctness": judged.correctness, "faithfulness": judged.faithfulness, "passed": judged.passed})
    return out


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Per kind: how many passed. The right outcomes: original and fluff pass, wrong_fact and invented fail; the originals the judge fails itself are listed."""
    by_kind: dict[str, list[bool]] = {}
    for record in records:
        by_kind.setdefault(record["kind"], []).append(record["passed"])
    out: dict[str, Any] = {kind: f"{sum(v)}/{len(v)} passed" for kind, v in by_kind.items()}
    out["originals_the_judge_failed"] = [r["item"] for r in records if r["kind"] == "original" and not r["passed"]]
    return out


def main(argv: list[str]) -> None:
    """Probe the judge with manipulated correct answers and write the records and the summary."""
    flags, _ = parse_flags(argv, __doc__)
    version = flags.get("version", "v2")
    run = ROOT / flags.get("run", "reports/day27/baseline")
    out = ROOT / flags.get("out", "reports/day28")
    judge_model = judge_model_name()
    service_model = json.loads(Path(f"{run}-summary.json").read_text())["model"]
    ensure_different_model(judge_model, service_model)
    with Path(f"{run}.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    truth = human_truth(rows, *load_labels(run.parent))
    answers = correct_answers(rows, truth)
    sources = {r["item_id"]: r["sources"].split() for r in rows}
    records = probe(OllamaClient(model=judge_model), {i.id: i for i in load_dataset()}, answers, sources, version)
    result = {"judge_model": judge_model, "prompt_version": version, "items_probed": len(answers), "summary": summarize(records), "records": records}
    (out / f"probe-{version}.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
