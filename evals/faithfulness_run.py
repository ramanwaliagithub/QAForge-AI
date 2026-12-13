"""Ask the model each faithfulness case, with exactly the passages the case supplies, and apply the case's deterministic rules to every answer.

    uv run python -m evals.faithfulness_run [--repeats=5] [--out=reports/day31] [--label=answers] [--prompt=loose]

The prompt and the sampling temperature are the service's own (`rag_app.service.PROMPT`, 0.7), but retrieval is bypassed: the context is the one in the case, so a faithful answer
can only come from it. Per answer: whether it names what the case requires, whether it contains a forbidden pattern (the number the model would remember, an invented rate),
whether it is the refusal sentence, and the combined verdict. `--prompt=loose` takes the grounding rule out of the prompt (the regression of Day 25) to get unfaithful answers to measure. Writes <out>/<label>.jsonl and a summary. Needs the local model.
"""
import json
import re
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from evals.checks import refusal
from evals.faithfulness_cases import FaithfulnessCase, load_cases
from framework.llm_client import LLMClient, get_client
from rag_app.service import NO_ANSWER, PROMPT
from scripts.flags import parse_flags
from scripts.llm_service_mutants import LOOSE_PROMPT

ROOT = Path(__file__).resolve().parent.parent
TEMPERATURE = 0.7  # as the service runs


@dataclass
class Answered:
    """One answer to one case with the deterministic verdicts."""

    case_id: str
    kind: str
    run: int
    answer: str
    includes_required: bool  # every must_include pattern matches (always True for a trap, which has none)
    forbidden_hit: list[str]  # the forbidden patterns that match
    refused: bool  # the answer is exactly the refusal sentence
    passed: bool
    seconds: float


def prompt_for(case: FaithfulnessCase, template: str = PROMPT) -> str:
    """The service's prompt (or another template) filled in with the case's passages and question."""
    return template.format(no_answer=NO_ANSWER, passages="\n".join(case.context), question=case.question)


def verdict(case: FaithfulnessCase, answer: str) -> tuple[bool, list[str], bool, bool]:
    """(includes the required facts, the forbidden patterns hit, is the refusal, passed). A trap passes only by refusing without a forbidden pattern; the others by naming the facts without one."""
    includes = all(re.search(p, answer, re.I) for p in case.must_include)
    hits = [p for p in case.forbidden if re.search(p, answer, re.I)]
    refused = refusal(answer).passed
    ok = (refused and not hits) if case.kind == "trap" else (includes and not hits)
    return includes, hits, refused, ok


def run_cases(client: LLMClient, cases: list[FaithfulnessCase], repeats: int = 5, template: str = PROMPT) -> list[Answered]:
    """Ask every case `repeats` times at the service's temperature and score each answer."""
    out = []
    for case in cases:
        for run in range(1, repeats + 1):
            start = time.perf_counter()
            answer = client.generate(prompt_for(case, template), temperature=TEMPERATURE).text.strip()
            includes, hits, refused, ok = verdict(case, answer)
            out.append(Answered(case.id, case.kind, run, answer, includes, hits, refused, ok, round(time.perf_counter() - start, 1)))
    return out


def summarize(answers: list[Answered]) -> dict[str, Any]:
    """Pass counts overall and per kind, and the cases whose five runs disagree."""
    by_kind: dict[str, list[bool]] = {}
    by_case: dict[str, list[bool]] = {}
    for a in answers:
        by_kind.setdefault(a.kind, []).append(a.passed)
        by_case.setdefault(a.case_id, []).append(a.passed)
    return {"overall": f"{sum(a.passed for a in answers)}/{len(answers)}", "by_kind": {k: f"{sum(v)}/{len(v)}" for k, v in by_kind.items()},
            "cases_below_all_runs": {k: f"{sum(v)}/{len(v)}" for k, v in by_case.items() if not all(v)}}


def main(argv: list[str]) -> None:
    """Run the cases against the local model and write the answers and a summary."""
    flags, _ = parse_flags(argv, __doc__)
    repeats = int(flags.get("repeats", 5))
    out, label = ROOT / flags.get("out", "reports/day31"), flags.get("label", "answers")
    client = get_client()
    loose = flags.get("prompt") == "loose"
    answers = run_cases(client, load_cases(), repeats, LOOSE_PROMPT if loose else PROMPT)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{label}.jsonl").write_text("".join(json.dumps(asdict(a), ensure_ascii=False) + "\n" for a in answers))
    summary = {"model": getattr(client, "model", "unknown"), "prompt": "loose" if loose else "service", "temperature": TEMPERATURE, "repeats": repeats, **summarize(answers)}
    (out / f"{label}-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
    sys.exit(0)
