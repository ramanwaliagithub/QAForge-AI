"""Check the golden dataset and say what is in it.

    uv run python -m evals.validate [--path=evals/datasets/qa_golden.jsonl]

Prints the number of items per category and difficulty, then every problem found (exit status 1 if any). Run it after editing the dataset; tests/test_golden_dataset.py
runs the same checks on every test run.
"""
import sys
from pathlib import Path

from evals.golden import DATASET, DatasetError, load_dataset, summarize, validate_dataset
from rag_app.knowledge_base import load_passages
from scripts.flags import parse_flags


def main(argv: list[str]) -> int:
    """Load and validate the dataset; returns the process exit status."""
    flags, _ = parse_flags(argv, __doc__)
    path = Path(flags["path"]) if "path" in flags else DATASET
    try:
        items = load_dataset(path)
    except DatasetError as error:
        print(f"INVALID: {error}")
        return 1
    summary = summarize(items)
    print(f"{path.name}: {len(items)} items")
    for kind, counts in summary.items():
        print(f"  by {kind}: " + ", ".join(f"{name} {count}" for name, count in sorted(counts.items())))
    problems = validate_dataset(items, {p.id for p in load_passages()})
    for problem in problems:
        print(f"PROBLEM: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
