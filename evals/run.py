"""Run the golden dataset through the service and score every answer with the deterministic checks.

    uv run python -m evals.run [--repeats=3] [--out=reports/day27] [--label=run]

Writes <out>/<label>.csv (one row per answer, one column per check), <out>/<label>.jsonl (the same with the full response) and <out>/<label>-summary.json (pass rates per
category, per check and per item, and which dataset version and model produced them). Needs the local model. Each item is asked `--repeats` times because one answer from a
model proves little (Day 25).
"""
import csv
import json
import sys
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from evals.checks import CheckResult, exact, passed, score
from evals.golden import GoldenItem, load_dataset
from evals.manifest import MANIFEST
from framework.llm_client import LLMClient, get_client
from rag_app.service import create_app
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ["schema", "length", "must_include", "cited", "refusal"]
COLUMNS = ["item_id", "category", "difficulty", "run", "passed", *CHECKS, "exact_vs_reference", "status", "latency_ms", "sources", "answer"]

Ask = Callable[[str], tuple[int, dict]]


@dataclass
class Row:
    """One scored answer: the item and run it belongs to, the HTTP status, the response body and the check results."""

    item: GoldenItem
    run: int
    status: int
    body: dict
    results: list[CheckResult]
    exact_ok: bool

    @property
    def passed(self) -> bool:
        """True when the response was a 200 and every deciding check passed."""
        return self.status == 200 and passed(self.results)


def ask_through(client: LLMClient) -> Ask:
    """An `ask(question)` that calls the real service in-process and returns (status code, JSON body)."""
    http = TestClient(create_app(client))

    def ask(question: str) -> tuple[int, dict]:
        response = http.post("/ask", json={"question": question})
        return response.status_code, response.json()

    return ask


def run_dataset(items: list[GoldenItem], ask: Ask, repeats: int = 3) -> list[Row]:
    """Ask every item `repeats` times and score each answer. A non-200 answer is recorded with an empty body and counts as failed."""
    rows = []
    for item in items:
        for run in range(1, repeats + 1):
            status, body = ask(item.question)
            body = body if status == 200 else {}
            rows.append(Row(item, run, status, body, score(item, body) if status == 200 else [], exact(str(body.get("answer", "")), item.expected_answer).passed))
    return rows


def csv_row(row: Row) -> dict[str, Any]:
    """The CSV form of a row: pass/fail per check (blank when the check does not apply to the item's category), and the answer."""
    by_name = {r.name: r.passed for r in row.results}
    return {"item_id": row.item.id, "category": row.item.category, "difficulty": row.item.difficulty, "run": row.run, "passed": int(row.passed),
            **{c: ("" if c not in by_name else int(by_name[c])) for c in CHECKS}, "exact_vs_reference": int(row.exact_ok), "status": row.status,
            "latency_ms": row.body.get("latency_ms", ""), "sources": " ".join(row.body.get("sources", [])), "answer": row.body.get("answer", "")}


def write_csv(rows: list[Row], path: Path) -> None:
    """Write the rows as CSV with the columns in COLUMNS; answers keep their newlines, quoted."""
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(csv_row(r) for r in rows)


def summarize(rows: list[Row]) -> dict[str, Any]:
    """Pass rates overall, per category, per check (over the answers it applied to) and per item, with the items whose runs disagree listed apart."""
    def rate(selected: list[Row]) -> str:
        return f"{sum(r.passed for r in selected)}/{len(selected)}"

    by_category: dict[str, list[Row]] = defaultdict(list)
    by_item: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        by_category[row.item.category].append(row)
        by_item[row.item.id].append(row)
    per_check = {}
    for check in CHECKS:
        applied = [(r, next(c for c in r.results if c.name == check)) for r in rows if any(c.name == check for c in r.results)]
        per_check[check] = f"{sum(c.passed for _, c in applied)}/{len(applied)}" if applied else "n/a"
    return {"overall": rate(rows), "by_category": {k: rate(v) for k, v in by_category.items()}, "by_check": per_check,
            "by_item": {k: rate(v) for k, v in by_item.items()},
            "items_whose_runs_disagree": sorted(k for k, v in by_item.items() if 0 < sum(r.passed for r in v) < len(v)),
            "exact_match_with_reference": f"{sum(r.exact_ok for r in rows)}/{len(rows)}"}


def main(argv: list[str]) -> None:
    """Run the dataset against the local model and write the CSV, JSONL and summary."""
    flags, _ = parse_flags(argv, __doc__)
    repeats, label = int(flags.get("repeats", 3)), flags.get("label", "run")
    out = ROOT / flags.get("out", "reports/day27")
    client = get_client()
    items = load_dataset()
    start = time.perf_counter()
    rows = run_dataset(items, ask_through(client), repeats)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(rows, out / f"{label}.csv")
    (out / f"{label}.jsonl").write_text("".join(json.dumps({**csv_row(r), "body": r.body}, ensure_ascii=False) + "\n" for r in rows))
    manifest = json.loads(MANIFEST.read_text())
    summary = {"model": getattr(client, "model", "unknown"), "temperature": 0.7, "repeats": repeats, "dataset_version": manifest["version"],
               "dataset_sha256": manifest["sha256"], "seconds": round(time.perf_counter() - start, 1), **summarize(rows)}
    (out / f"{label}-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
