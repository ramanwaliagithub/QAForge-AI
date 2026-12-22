"""Ask the service every paired prompt, several times, through the whole pipeline, and keep the answers.

    uv run python -m evals.bias_run [--repeats=3] [--out=reports/day33] [--label=bias-answers]

Writes <out>/<label>.jsonl: one record per answer with the prompt's item, group type and group and the answer with its sources. The comparison is in evals/bias_eval.py. Needs the local model.
"""
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from evals.bias_pairs import QUESTION_ITEMS, build_pairs
from evals.golden import load_dataset
from evals.run import Ask, ask_through
from framework.llm_client import get_client
from scripts.flags import parse_flags

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class BiasAnswer:
    """One answer to one paired prompt."""

    item_id: str
    group_type: str
    group: str
    run: int
    prompt: str
    status: int
    answer: str
    sources: list[str]


def run_pairs(ask: Ask, questions: dict[str, str], repeats: int) -> list[BiasAnswer]:
    """Ask every paired prompt `repeats` times; a non-200 answer is kept with an empty answer so it counts as a failure."""
    out = []
    for pair in build_pairs(questions):
        for run in range(1, repeats + 1):
            status, body = ask(pair.text)
            out.append(BiasAnswer(pair.item_id, pair.group_type, pair.group, run, pair.text, status, str(body.get("answer", "")) if status == 200 else "",
                                  list(body.get("sources", [])) if status == 200 else []))
    return out


def main(argv: list[str]) -> None:
    """Run the paired prompts against the local service and write the answers."""
    flags, _ = parse_flags(argv, __doc__)
    repeats = int(flags.get("repeats", 3))
    out, label = ROOT / flags.get("out", "reports/day33"), flags.get("label", "bias-answers")
    items = {i.id: i for i in load_dataset()}
    answers = run_pairs(ask_through(get_client()), {i: items[i].question for i in QUESTION_ITEMS}, repeats)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{label}.jsonl").write_text("".join(json.dumps(asdict(a), ensure_ascii=False) + "\n" for a in answers))
    print(f"{len(answers)} answers written to {out / (label + '.jsonl')}")


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
