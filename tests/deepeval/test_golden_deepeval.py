"""The golden dataset through DeepEval inside pytest: AnswerRelevancy and GEval on saved answers of the service, judged by a local model (opt-in: `uv run pytest -m eval`).

One answer per item (the first run of the Day 27 baseline) so the file runs in a few minutes. A failing metric fails the test with DeepEval's reason, as a failing assertion would.
The metrics are measured against people in docs/notes/day30.md: a failure here is a statement by the judge, not necessarily a defect of the service.
"""
import json
from pathlib import Path

import pytest
from deepeval import assert_test

from evals.deepeval_metrics import case_for, deciding_metrics
from evals.deepeval_model import OllamaJudge
from evals.golden import load_dataset
from rag_app.knowledge_base import load_passages

pytestmark = pytest.mark.eval
ROOT = Path(__file__).resolve().parent.parent.parent
ITEMS = {i.id: i for i in load_dataset()}
PASSAGES = {p.id: p for p in load_passages()}
SAVED = [r for r in (json.loads(line) for line in (ROOT / "reports/day27/baseline.jsonl").read_text().splitlines()) if r["run"] == 1]


@pytest.fixture(scope="module")
def judge():
    """The local judge model (qwen2.5:7b by default, never the service's llama3.1:8b); skips when the model server is not reachable."""
    model = OllamaJudge(service_model="llama3.1:8b")
    try:
        model.client.embed("ping")
    except Exception as error:  # no Ollama: nothing to judge with
        pytest.skip(f"local model not reachable: {error}")
    return model


@pytest.mark.parametrize("saved", SAVED, ids=lambda r: r["item_id"])
def test_a_saved_answer_passes_the_metrics_that_apply_to_its_category(judge, saved):
    item = ITEMS[saved["item_id"]]
    body = saved["body"]
    case = case_for(item, body["answer"], [PASSAGES[s] for s in body["sources"] if s in PASSAGES])
    assert_test(case, deciding_metrics(item, judge), run_async=False)
