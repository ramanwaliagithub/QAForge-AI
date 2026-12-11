"""A local Ollama model as DeepEval's judge.

DeepEval's metrics ask their judge for structured output: they call `generate(prompt, schema=SomeModel)` and expect an instance back. A 7B model does not always return valid JSON, so this
wrapper puts the schema in the prompt, asks for JSON, validates, and retries with the error named, the same way `evals/judge.py` does. The judge must be a different model from the one
being evaluated. DeepEval's telemetry is switched off before it is imported.
"""
import asyncio
import json
import os
from typing import Any

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")  # must be set before deepeval is imported

from deepeval.models import DeepEvalBaseLLM
from pydantic import BaseModel, ValidationError

from evals.judge import ensure_different_model, judge_model_name
from framework.llm_client import LLMClient, OllamaClient
from framework.logging_utils import get_logger

log = get_logger("qaforge.deepeval")


class JudgeOutputError(RuntimeError):
    """The judge model never returned output that fits the schema DeepEval asked for."""


class OllamaJudge(DeepEvalBaseLLM):
    """DeepEval judge backed by an `LLMClient` (Ollama by default, a scripted client in tests)."""

    def __init__(self, client: LLMClient | None = None, name: str | None = None, service_model: str | None = None, max_attempts: int = 3):
        name = name or judge_model_name()
        if service_model is not None:
            ensure_different_model(name, service_model)
        self.client = client if client is not None else OllamaClient(model=name)
        self.max_attempts = max_attempts
        super().__init__(name)

    def load_model(self) -> Any:
        """The underlying client (DeepEval calls this from its constructor)."""
        return self.client

    def get_model_name(self) -> str:
        """The judge model's name, recorded in DeepEval's reports."""
        return str(self.name)

    def generate(self, prompt: str, schema: type[BaseModel] | None = None, **kwargs: Any) -> Any:
        """Ask the judge. With a `schema` the answer is validated into an instance of it (retrying with the problem named); without one it is the raw text."""
        if schema is None:
            return self.client.generate(prompt, temperature=0.0).text
        fields = json.dumps(schema.model_json_schema())
        full = f"{prompt}\n\nReturn ONLY a JSON object that fits this JSON schema, with no other text:\n{fields}"
        feedback = ""
        for attempt in range(1, self.max_attempts + 1):
            text = self.client.generate(full + feedback, temperature=0.0, json_mode=True).text
            try:
                return schema.model_validate_json(text)
            except ValidationError as error:
                feedback = f"\n\nYour previous reply did not fit the schema: {str(error)[:300]}\nReturn corrected JSON only."
                log.warning("deepeval_judge_invalid", extra={"attempt": attempt, "error": str(error)[:200]})
        raise JudgeOutputError(f"no output fitting {schema.__name__} after {self.max_attempts} attempts")

    async def a_generate(self, prompt: str, schema: type[BaseModel] | None = None, **kwargs: Any) -> Any:
        """The same as `generate`, run in a worker thread so DeepEval's async mode works against a synchronous client."""
        return await asyncio.to_thread(self.generate, prompt, schema)
