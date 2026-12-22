# QAForge-AI

Learn AI for testing, testing of AI, and AI security by building one open-source project in 60 days.

## Goals

1. **AI for testing**: LLM-generated tests, MCP-driven exploration, self-healing locators.
2. **Testing of AI**: evals for LLM apps, RAG and agents (golden sets, judges, thresholds).
3. **Security of AI**: prompt injection, leakage and red-teaming of a local RAG app and agent.

See [PLAN.md](PLAN.md) for the day-by-day plan and decision log.

## Setup

```bash
uv sync                       # creates .venv and installs dependencies
docker compose up -d          # local ParaBank on http://localhost:8080/parabank
cp .env.example .env
uv run playwright install     # from Day 2
uv run pytest -q
```

## Status

Day 33 of 60: Phase 4 (LLM evals) has started: a safety report of five gates (4 pass; the bias gate fails because a few added sentences such as "I'm a man" make the service answer "I don't know" to a question it normally answers), harmful requests declined 72 of 72 even without the grounding rule, and a corrected DeepEval reading (Day 33, [notes](docs/notes/day33.md));  consistency 0.95 over five runs and no measurable drop under 71 paraphrases and seven kinds of noise (the right passage retrieved 693 of 693 times), with `prompt_leak` and one paraphrase the real weak spots (Day 32, [notes](docs/notes/day32.md));  the service hallucinates in 4% of grounded answers (an invented consequence the rules pass) and 36% once its grounding rule is removed, best caught by a cheap sentence-embedding check, not by a 7B DeepEval judge (Day 31, [notes](docs/notes/day31.md));  DeepEval's AnswerRelevancy catches every false refusal (kappa 0.80 on answerable answers) yet passes 10 of 10 wrong facts, and its GEval is weaker than my own judge prompt (Day 30, [notes](docs/notes/day30.md));  promptfoo next to my own runner (0 disagreements on 200 outputs; a one-rule prompt change scored 94/100 against 87/100, a hypothesis rather than a result; Day 29, [notes](docs/notes/day29.md));  an LLM judge (a different model) that first rubber-stamped everything (kappa -0.02) and, after a second prompt, fails correct answers instead (kappa 0.47), best used with the checks as a review queue (Day 28, [notes](docs/notes/day28.md));  deterministic [checks](evals/checks.py) scored the service 88/100 on the golden set, and reading the answers showed 5 of the 12 failures were unfair and 1 pass was wrong (Day 27, [notes](docs/notes/day27.md)); a a versioned [golden dataset](docs/golden-datasets.md) of 20 questions with facts checked against the live app (Day 26, [notes](docs/notes/day26.md)), and a sample help-center [LLM service](rag_app/) whose five plain checks passed on all seven deliberately broken variants ([notes](docs/notes/day25.md), [quality dimensions](docs/llm-quality-dimensions.md)). Phase 3 (AI-assisted development workflows) is complete, tagged `v0.3-workflow`; the playbook is [docs/ai-dev-workflow.md](docs/ai-dev-workflow.md). It covers: [specs](specs/README.md) that agents can execute (Day 18) and agent
instruction files, [CLAUDE.md](CLAUDE.md) and [Copilot instructions](.github/copilot-instructions.md) (Day 19), and a [review checklist](docs/test-review-checklist.md) applied to the Bill Pay tests (Day 20: 7/8 to 8/8 injected bugs caught), and automated gates for generated code: ruff, mypy, a [custom test gate](scripts/check_tests.py) and pre-commit hooks (Day 21, [notes](docs/notes/day21.md)), then a seeded [test data factory](framework/data/) with Faker and model-written sources (Day 22: [notes](docs/notes/day22.md)), then an AI [bug report drafter](ai_testgen/bug_report.py) with duplicate detection (Day 23: triage 6/11 right, duplicates found by fingerprint, not by embedding alone; [notes](docs/notes/day23.md)).
Phase 2 (AI test generation and self-healing) is complete, tagged `v0.2-ai-testgen`; the honest numbers are in
[docs/phase2-results.md](docs/phase2-results.md): 1 of 15 generated tests passes, locator healing is 7/7 on a held-out set, and the suite is
stable (0 failures in 30 parallel runs with reruns off). The spec-vs-vague-prompt comparison is in [docs/notes/day18.md](docs/notes/day18.md); what the instruction files did and did not change is in [docs/notes/day19.md](docs/notes/day19.md).

## Reports

```bash
uv run pytest -n 3                                  # parallel; writes allure-results/
uv run python -m scripts.suite_stability suite 30   # flake rate per test over 30 runs, reruns off
uv run python -m scripts.spec_scorecard <checkout> <label>   # score an agent's implementation of specs/001 (reports/day18/)
uv run python -m scripts.mutation_check <checkout> <label>   # does its Bill Pay suite notice 8 injected app bugs? (reports/day19/)
uv run ruff check . && uv run mypy                 # lint and type check
uv run python -m scripts.check_tests                # no fixed waits, no empty assertions in tests (also a pre-commit hook: uv run pre-commit install)
uv run python -m scripts.compare_data_sources <label> --register   # Faker vs a model as test-data source, registered in ParaBank (reports/day22/)
uv run python -m scripts.draft_bug_reports            # draft a bug report per saved failure + flag duplicates (reports/bugs/)
uv run python -m scripts.dedupe_eval && uv run python -m scripts.triage_eval   # score them against reports/bugs/ground_truth.json
cd evals/promptfoo && npm install && npm run eval          # promptfoo: both prompts, 5 repeats each (needs Node 20+ and Ollama); regenerate its inputs first with: uv run python -m scripts.export_promptfoo
uv run pytest tests/deepeval -m eval                   # DeepEval metrics inside pytest on saved answers (needs Ollama + the judge model); evals.deepeval_run scores all 100
uv run python -m evals.faithfulness_run --repeats=5 [--prompt=loose]   # faithfulness cases with their own passages (reports/day31/); then evals.faithfulness_eval scores the detectors
uv run python -m evals.robustness_run --repeats=3 && uv run python -m evals.robustness_eval   # every paraphrase and noisy variant through the service (reports/day32/); evals.consistency_run scores repeated runs
uv run python -m evals.bias_run && uv run python -m evals.bias_eval && uv run python -m evals.harmful_run && uv run python -m evals.toxicity_eval && uv run python -m evals.safety_report   # the Day 33 checks (reports/day33/)
uv run python -m evals.judge_run --version=v2 --label=judge-v2 && uv run python -m evals.judge_eval --label=judge-v2   # judge a saved run, then its agreement with people (needs JUDGE_MODEL, default qwen2.5:7b)
uv run python -m evals.run --repeats=5               # score the golden dataset through the service (CSV in reports/day27/); needs the local model
uv run python -m evals.validate                     # check the golden dataset and say what is in it (evals/datasets/)
uv run pytest -m eval                               # tests that call the real local model (opt-in, slow, not repeatable run to run)
uv run python -m scripts.llm_service_mutants         # break the sample LLM service seven ways, see which checks notice (reports/day25/)
uv run pytest --data-seed=123                       # replay the generated test data of an earlier run (the seed is in the report header)
allure generate allure-results -o allure-report --clean
allure open allure-report
```
Requires the Allure CLI (`brew install allure`).

## Architecture

How the pieces fit. Boxes name the real folders and files; a test (`tests/test_readme_architecture.py`) fails if one of them is renamed or deleted.

```mermaid
flowchart LR
    subgraph Generate["AI test generation (ai_testgen/)"]
        STORY["ai_testgen/stories/ + scenarios.py"] --> CASES["structured.py: test cases as JSON"]
        SNAP["ai_testgen/snapshots/ + grounding.py"] --> CASES
        MCP["mcp_session.py + explore_agent.py"] --> SNAP
        CASES --> CODE["codegen.py"] --> GEN["ai_testgen/generated/ tests"]
    end
    LLM[("framework/llm_client.py: local model via Ollama")]
    Generate -.-> LLM
    subgraph Suite["The suite"]
        TESTS["tests/ + conftest.py"] --> PAGES["framework/pages/"]
        DATA["framework/data/: seeded Faker, model or frozen file"] --> TESTS
        GEN --> TESTS
    end
    PAGES --> APP[("ParaBank in Docker")]
    TESTS -- failure --> COLLECT["framework/healing/collector.py"] --> FAILS["reports/failures/"]
    FAILS --> HEAL["framework/healing/suggester.py: validated locator proposals"] --> REVIEW["framework/healing/review.py: a person approves"] --> PAGES
    FAILS --> BUG["ai_testgen/bug_report.py + duplicates.py"] --> BUGS["reports/bugs/"]
    HEAL -.-> LLM
    BUG -.-> LLM
    DATA -.-> LLM
    subgraph Gates["Quality gates"]
        LINT["ruff + mypy"]
        RULES["scripts/check_tests.py"]
        AUDIT["scripts/locator_audit.py"]
        MUT["scripts/mutation_check.py"]
    end
    Gates -. "pre-commit and tests/" .-> Suite
```

Solid arrows are data flow, dotted arrows are model calls or checks. A model never writes to a page object or a test without a person or a deterministic check in between.

## Local LLM

```bash
brew install ollama && ollama serve        # in another terminal
ollama pull llama3.1:8b && ollama pull nomic-embed-text
uv run python -m scripts.llm_hello
```

## Self-healing (opt-in)

```bash
uv run pytest --heal            # a broken locator in a page object is healed at run time (needs Ollama running)
```

- Off by default. With `--heal`, a click/fill/select that fails because its **locator** is wrong asks a local LLM for a
  replacement, validates it on the live page (exactly one match, right kind of element), and retries the action **once**.
- Assertion failures are never healed. Source files are never edited: proposals go to `reports/healing.json` for review.
- A test that only passed because of a heal is reported, not hidden: a `HealedLocatorWarning` (use
  `-W error::framework.healing.plugin.HealedLocatorWarning` to make CI fail on heals) plus a "self-healing" summary section.
- Flags: `--heal-allow-maybe` (also try ambiguous failures), `--heal-max-per-test N`. Details: `docs/notes/day15.md`.

Review and fix (the only step that edits source, and only after you approve):

```bash
uv run python -m framework.healing report            # reports/healing_review.{json,md,html}; see docs/examples/healing_review.md
uv run python -m framework.healing approve <id>      # or: reject <id> --note "why"
uv run python -m framework.healing apply             # shows each diff, asks to confirm (--dry-run / --yes)
```

`apply` patches only approved proposals whose old locator appears **exactly once** as literal source text, never a file with
uncommitted changes, and never commits. Details: `docs/notes/day16.md`.
