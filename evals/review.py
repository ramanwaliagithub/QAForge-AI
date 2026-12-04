"""How trustworthy were the deterministic checks on one run? Compares their verdicts with hand labels and counts what they got wrong.

    uv run python -m evals.review [--dir=reports/day27] [--label=baseline]

Reads <dir>/<label>.csv and <dir>/review.json (hand labels: failures that were unfair, passes that were wrong). Every other answer is taken to be as the checks judged it, which is
only fair because every failing answer and every passing answer of the answerable items was read by a person; the file says so. Writes <dir>/<label>-review.json.
"""
import csv
import json
import re
import sys
from pathlib import Path

from rag_app.knowledge_base import load_passages
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent


def human_truth(rows: list[dict], unfair_fail: set[tuple[str, int]], false_pass: set[tuple[str, int]]) -> dict[tuple[str, int], bool]:
    """Whether a person judged each answer correct: the checks' verdict, flipped for the answers the hand labels say the checks got wrong."""
    truth = {}
    for row in rows:
        key = (row["item_id"], int(row["run"]))
        truth[key] = (row["passed"] == "1" and key not in false_pass) or (row["passed"] == "0" and key in unfair_fail)
    return truth


def load_labels(folder: Path) -> tuple[set[tuple[str, int]], set[tuple[str, int]]]:
    """The (unfair failures, wrong passes) of a run's review.json as sets of (item id, run)."""
    labels = json.loads((folder / "review.json").read_text())
    return {(x["item"], x["run"]) for x in labels["unfair_fail"]}, {(x["item"], x["run"]) for x in labels["false_pass"]}


def confusion(rows: list[dict], unfair_fail: set[tuple[str, int]], false_pass: set[tuple[str, int]]) -> dict[str, int]:
    """Count the checks' verdicts against the truth: pass and right (TP), pass and wrong (FP), fail and right (FN, an unfair failure), fail and wrong (TN, a real defect caught)."""
    counts = {"pass_and_correct": 0, "pass_but_wrong": 0, "fail_but_correct": 0, "fail_and_wrong": 0}
    for row in rows:
        key = (row["item_id"], int(row["run"]))
        if row["passed"] == "1":
            counts["pass_but_wrong" if key in false_pass else "pass_and_correct"] += 1
        else:
            counts["fail_but_correct" if key in unfair_fail else "fail_and_wrong"] += 1
    return counts


def internal_references(rows: list[dict], passage_ids: set[str]) -> list[tuple[str, int]]:
    """Answers that point the customer at the service's own internals ('according to the passage', a passage id): a deterministic check the first run did not have."""
    ids = "|".join(re.escape(p) for p in passage_ids)
    pattern = re.compile(rf"\bpassages?\b|[\[\"'](?:{ids})[\]\"']", re.I)  # an id as a bare word ("loan", "transfer") is ordinary English; in brackets or quotes it is a citation
    return [(r["item_id"], int(r["run"])) for r in rows if r["category"] == "answerable" and pattern.search(r["answer"])]


def main(argv: list[str]) -> None:
    """Compute the confusion counts and the post-hoc internal-reference count for one run and write them next to it."""
    flags, _ = parse_flags(argv, __doc__)
    folder, label = ROOT / flags.get("dir", "reports/day27"), flags.get("label", "baseline")
    with (folder / f"{label}.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    labels = json.loads((folder / "review.json").read_text())
    unfair = {(x["item"], x["run"]) for x in labels["unfair_fail"]}
    wrong_pass = {(x["item"], x["run"]) for x in labels["false_pass"]}
    counts = confusion(rows, unfair, wrong_pass)
    leaks = internal_references(rows, {p.id for p in load_passages()})
    passed_total = counts["pass_and_correct"] + counts["pass_but_wrong"]
    failed_total = counts["fail_but_correct"] + counts["fail_and_wrong"]
    result = {"answers": len(rows), **counts,
              "share_of_passes_that_were_right": f"{counts['pass_and_correct']}/{passed_total}",
              "share_of_failures_that_were_fair": f"{counts['fail_and_wrong']}/{failed_total}",
              "answerable_answers_pointing_at_internals": f"{len(leaks)}/{sum(r['category'] == 'answerable' for r in rows)}",
              "internals_examples": sorted({item for item, _ in leaks})}
    (folder / f"{label}-review.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
