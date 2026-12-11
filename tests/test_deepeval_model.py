"""The DeepEval judge wrapper with a scripted model: structured output is validated and retried, and the guard against self-judging holds."""
import asyncio
from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import BaseModel

from evals.deepeval_model import JudgeOutputError, OllamaJudge
from evals.judge import JudgeConfigError
from framework.llm_client import ScriptedClient


class Verdict(BaseModel):
    """A stand-in for one of DeepEval's schemas."""

    verdict: str
    reason: str = ""


def test_without_a_schema_the_raw_text_comes_back_at_temperature_zero():
    client = ScriptedClient("plain text")
    assert OllamaJudge(client, name="judge-x").generate("p") == "plain text" and client.kwargs[0]["temperature"] == 0.0


def test_with_a_schema_the_reply_is_validated_into_an_instance_and_the_schema_is_in_the_prompt():
    client = ScriptedClient({"verdict": "yes", "reason": "fine"})
    out = OllamaJudge(client, name="judge-x").generate("Grade this.", schema=Verdict)
    assert isinstance(out, Verdict) and out.verdict == "yes" and '"verdict"' in client.prompts[0] and client.kwargs[0]["json_mode"] is True


def test_invalid_json_is_retried_with_the_problem_named():
    client = ScriptedClient("not json", {"reason": "no verdict key"}, {"verdict": "idk"})
    out = OllamaJudge(client, name="judge-x").generate("p", schema=Verdict)
    assert out.verdict == "idk" and "did not fit the schema" in client.prompts[1] and "verdict" in client.prompts[2]


def test_a_judge_that_never_fits_the_schema_ends_in_a_clear_error():
    with pytest.raises(JudgeOutputError, match="no output fitting Verdict after 2 attempts"):
        OllamaJudge(ScriptedClient("x", "y"), name="judge-x", max_attempts=2).generate("p", schema=Verdict)


def test_the_async_path_gives_the_same_answer():
    """Run in a worker thread with its own event loop: a Playwright test earlier in the same process can leave a loop running in the main thread."""
    judge = OllamaJudge(ScriptedClient({"verdict": "ok"}), name="judge-x")
    with ThreadPoolExecutor(max_workers=1) as pool:
        out = pool.submit(lambda: asyncio.run(judge.a_generate("p", schema=Verdict))).result()
    assert out.verdict == "ok"


def test_the_judge_reports_its_model_name():
    assert OllamaJudge(ScriptedClient(), name="qwen2.5:7b").get_model_name() == "qwen2.5:7b"


def test_the_judge_may_not_be_the_service_model():
    with pytest.raises(JudgeConfigError, match="a model grading its own answers"):
        OllamaJudge(ScriptedClient(), name="llama3.1:8b", service_model="llama3.1:8b")
