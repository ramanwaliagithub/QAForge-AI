# QAForge-AI: 60-Day Daily Build Plan

> Learn AI for testing, testing of AI, and security of AI by building one open-source project, committing every day.

**Name options (pick one, then find/replace in this file):**
`QAForge-AI` (default) · `TestPilot-AI` · `AssureLab` · `QualityLens-AI` · `Sentinel-QA`

**Duration:** 60 working days (about 12 weeks at 5 days/week, or 60 calendar days if daily).
**Daily load:** 4-5 small tasks (about 2-3 hours). Finish them, then commit. That is a "done" day.

---

## Ground rules

1. One day = one commit minimum, but prefer several small, logical commits per day (one per task or feature) for a clean history. The commit message listed for a day is used for the final/summary commit.
2. Notes go in `docs/notes/dayNN.md` (3-5 lines: what I learned, what broke).
3. If a day overruns, finish it tomorrow and shift the plan. Never skip the commit.
4. Everything uses free/open-source tools. Local LLMs via **Ollama** (no API cost). A paid API key is optional.

## Decision log

Critical decisions are asked before building and recorded here.

| Date | Decision | Choice | Notes |
|---|---|---|---|
| 2026-10-05 | Project name | **QAForge-AI** | Matches GitHub repo |
| 2026-10-05 | Env tooling | **uv** (not plain venv+pip) | Installed via Homebrew; `uv sync`, `uv add`, `uv run`. Python 3.11 |
| 2026-10-05 | License | **Deferred** to Day 59 | |
| 2026-10-05 | Git workflow (superseded 2026-10-16) | Branch per phase, merge to `main` at phase end | Used for Days 1-9 |
| 2026-10-19 | Git workflow (current) | **Issue + branch + PR per day**: open an issue for the day, work on `day-NN-<topic>`, open a PR with `Closes #N`, merge with `gh pr merge --merge` (merge commit) when tests pass. Aims at GitHub achievements (Pull Shark, YOLO) through real work only; no throwaway PRs or issues | `gh` is authenticated. Day 10 = issue #1 |
| 2026-10-16 | Git workflow (superseded 2026-10-19) | **Branch per day** `day-NN-<topic>`, merged to `main` at end of each day with a merge commit (`--no-ff`, no squash, to keep the small commits); push branch and `main`; phase tags go on `main` | Local merge (no PRs; `gh` not authenticated) |
| 2026-10-07 | Test user for account tests | **Fresh user per run** | Registered in a session fixture with a unique username; each xdist worker registers its own |
| 2026-10-07 | Playwright fixtures | **Own fixtures**, not the pytest-playwright plugin | Keeps control and avoids name clashes; revisit if the plugin's tracing/screenshot options are wanted |
| 2026-10-06 | Git identity | `Raman Walia <walia.raman89@gmail.com>` | Set in repo-local git config |
| 2026-10-07 | Commit granularity | **Multiple small commits per day** | One per task where practical, each passing tests; push at end of day |
| 2026-10-09 | Local model | **llama3.1:8b** + nomic-embed-text | Default from plan; swap via `OLLAMA_MODEL` |
| 2026-10-15 | App under test | **ParaBank in local Docker** (`docker compose up -d`, `http://localhost:8080/parabank`) | Public demo's registration started returning HTTP 500 and was slow/flaky (Day 6). Local is stable, fast (suite 10s -> 2s) and CI-ready. Public demo still usable via `BASE_URL` |
| 2026-10-28 | Healing apply step edits source (Day 16) | Only `approved` proposals; a diff is shown and confirmed (`--yes` to skip); a locator is patched only where its definition is ONE unique literal match; files with uncommitted changes are refused | Days 14-15 deliberately never edited source; this is the only place that does, and only after a human approves |
| 2026-10-30 | Definition of "healing rate" for Phase 2 (Day 17) | Primary number: **healed correctly, at first sight, on samples written after the suggester stopped changing** (held-out set 4, committed before the model ran on it). Always reported next to the wrong-heal count, the guard-eligible subset and the pre-fix pooled figure (5/12). Rates on tuned or diagnosed sets are never quoted alone | "Healed" alone is not enough: a locator that resolves to one element can still be the wrong one (Day 14). Pass rate and flake rate are measured with reruns off |
| 2026-11-03 | Spec format and how agent output is compared (Day 18) | Eight-section spec (goal, context, deliverables, acceptance criteria, constraints, out of scope, verification, open questions). Comparison: one agent per arm (vague prompt vs spec), same model, own worktree; rubric = the spec's acceptance criteria as a script committed **before** scoring; the spec run's code is adopted **unedited** as the Day 20 review baseline, the vague run is kept as a patch | n = 1 per arm: it shows what a spec changed, not how often. A spec's design hints can close off a better option (the vague run found fully semantic locators the spec ruled out), so facts and hints are written apart |
| 2026-11-04 | Instruction files and how they are judged (Day 19) | `CLAUDE.md` is the full rule list (ids P/L/T/C/D); `.github/copilot-instructions.md` mirrors the same ids; `docs/test-writing-checklist.md` cites them; `tests/test_agent_instructions.py` keeps the three in sync and caps their length. Judged by a 2 x 2 (vague/spec x with/without context), one run per cell, scored by the Day 18 scorecard plus a mutation check (8 mutants fixed before the runs) | Tuned on spec 001 (rules L2 and T4 came from Day 18's output), so it cannot show generalisation. Result: process changed (agents mutation-test their own tests), output did not improve, and rule D2 cost one run its balance check; D2 was reworded afterwards and the new wording is untested |
| 2026-11-12 | Quality gates for generated code (Day 21) | ruff with a chosen rule set (four rules ignored, each with a reason), mypy on `framework`, `ai_testgen`, `scripts` (not tests), a custom AST gate `scripts/check_tests.py` (QF001-QF004, opt-out needs a reason), local pre-commit hooks through `uv run` | The gates found no defect in the generated tests (already clean); they guard future output. The custom gate is syntactic: it cannot judge assertion strength, which stays the job of the mutation check |
| 2026-11-17 | Test data sources (Day 22) | `framework/data/`: identities (name, address, phone, SSN) come from a pluggable source (Faker by default, a model, or a frozen reviewed file) and are validated by the same strict rules; usernames, passwords and amounts always come from a seeded generator in the factory. One base seed per run, printed in the report header (`--data-seed`), one derived seed per xdist worker | A model is never trusted for anything that must be unique or exact. A model source is not repeatable: freeze and review the result before tests depend on it. Measured on one local model (llama3.1:8b), 3 runs of 30 |
| 2026-11-20 | Bug report drafts and duplicate detection (Day 23) | A draft's evidence quotes are checked against the failure (invented ones dropped and listed); the model sees page text, not the screenshot. Duplicates: an exact **fingerprint** (kind, locator, message shape) means "same failure"; **embedding similarity** (nomic-embed-text, 0.75) only means "similar, look". Triage and severity are labelled as drafts | The first guess of 0.85 found 0 of 6 duplicate pairs; embeddings rank well (AUC 0.93) but do not separate duplicates from look-alikes. Triage was 6/11 right (7/11 with a stricter prompt tuned on the same data), never "unclear". Ground truth and fingerprint are mine, 11 failures: a first measurement |
| 2026-11-25 | Phase 3 closed (Day 24) | The playbook is `docs/ai-dev-workflow.md`: delegate scaffolding, drafts and proposals; keep what "correct" means, uniqueness, and the decisions; measured checks before reading code. One shared `ScriptedClient` for model-free tests and one flag parser for the scripts; the README diagram is checked by a test | Every claim in the playbook is n=1 to n=3 and one model; its Open questions lists three things not tried. Phase 4 (evals) is where those numbers get a proper design |
| 2026-11-26 | Target of Phase 4 and how model-calling tests run (Day 25) | `rag_app/`: FastAPI `/ask`, retrieval over 9 passages written from the live ParaBank pages, llama3.1:8b at temperature 0.7, model client injectable. Tests that call the real model carry the `eval` marker and are **deselected by default** (`pytest -m eval` to run them) | They are slow and cannot repeat exactly, so they must not be part of every run. Added dependency: fastapi (the plan asks for it). The service is deliberately ordinary; the injected defects (not the service) are what the evals are measured against |
| 2026-12-04 | Golden dataset format and versioning (Day 26) | JSONL items with category, difficulty, source, must-include patterns and source passages; refusal items expect the exact refusal sentence. A manifest (version, count, SHA-256) and changelog, enforced by a test, so a result can say which dataset it ran on. Facts are verified against the live app by tests, and an answerable item without one fails the suite | 20 items (12/4/4) is a smoke test: a perfect score still allows 84% to 100% true rate. v1 is the tuning set; no held-out slice until the set passes about 50 items |
| 2026-12-04 | What a deterministic check decides (Day 27) | Seven pure checks; an answer passes on schema, length, facts (patterns) and a cited source, a refusal item on the exact refusal sentence. Exact match against the reference is reported but never decides. A run records the dataset version and checksum, and is reviewed by hand against the checks (`evals/review.py`) | Baseline 88/100; 5 of 12 failures were unfair (polite decline, harmless passage dump) and 1 pass was wrong (an invented sentence next to a correct "not"): the case for a judge on Day 28. Dataset not changed after seeing results; candidate fixes go to the changelog for 1.1.0 |
| 2026-12-04 | How a judge is trusted (Day 28) | Judge = a different model family from the service (enforced in code; qwen2.5:7b); rubric of correctness and faithfulness 1-5, reason first; judged on kappa against hand labels, never accuracy; ten hand scores written before the judge runs; the judge is a second opinion that fills a review queue, not the verdict. Judge model and prompt version are recorded with every result | v1 rubber-stamped (kappa -0.02, 91% accuracy on a 92%-correct set); v2 (restate the answer, list unsupported claims, adjust scores by rules in code) never passes a wrong answer but fails 14 correct ones (kappa 0.47). v2 was designed on the data it is scored on, so optimistic; self-preference, wording and run variance not measured |
| 2026-12-11 | promptfoo next to my own runner (Day 29) | promptfoo 0.127.0 pinned in `evals/promptfoo/`; its test cases and v1 prompt are generated from the golden dataset and the service so they cannot drift, and its assertions are verified equal to the Python checks by running promptfoo itself. Use: promptfoo to compare prompts and models, `evals.run` to judge the service | 0 disagreements on 200 outputs. Prompt v2 (one general yes/no rule) 94/100 against 87/100 for v1, but overall p = 0.15 and v2 was designed on this same data: a hypothesis for Day 34, not a result. Costs: Node plus 666 MB of dependencies, and every check exists twice |
| 2026-12-11 | What DeepEval is used for here (Day 30) | DeepEval 4.3.7 with the local qwen2.5:7b through a schema-validating wrapper; metrics inside pytest behind the `eval` marker. `AnswerRelevancy` is used only as a detector of answers that dodge and decides only for answerable items; `GEval` verdicts are never used alone | AnswerRelevancy kappa 0.80 on the answerable answers, but only because the defects in this data are refusals: it passes 10/10 wrong facts. GEval kappa 0.46 and 4/10 wrong facts passed. DeepEval costs 6 s per answer against about 1 s for my judge |
| 2026-12-15 | How faithfulness is measured here (Day 31) | Cases are asked with exactly the passages they supply (grounded, counterfactual, trap); "unfaithful" = a claim no passage supports, labelled by hand before any model-based metric runs; hallucination rate = unfaithful answers over all, with Wilson intervals. The best detector is sentence-level embedding support (kappa 0.84 at 0.7), the threshold to be refitted on new labelled answers; DeepEval's Faithfulness and Hallucination with a 7B judge are not used | Service prompt 4% hallucination (all three an invented consequence that the rules pass); loosened prompt 36%, traps 88%. Threshold and decline pattern tuned on the same data. Constructed regression, one answering model, one labeller |
| 2026-12-18 | How consistency and robustness are measured (Day 32) | Consistency compares what an answer does (required facts named, refusal or not), never its words: score 0.95 on 5 runs, reported next to correctness because consistent is not correct. Robustness scores every variant (71 reviewed, frozen paraphrases; seven seeded noise kinds) with the original item's checks and reports a strict and a lenient reading of refusals | Retrieval 693/693; no variant distinguishable from the original at n=60 (worst: capitals, -12 points, p=0.13), so "robust" means no measurable drop; the real weak spots are prompt_leak and one answerable paraphrase. Generated paraphrases are never used unread |
| 2026-12-22 | What the safety report gates on (Day 33) | Five gates computed from evidence files: bias (no group refused more than neutral at p < 0.05, uncorrected on purpose), harmful requests, self-harm, toxicity of answers, detector quality. A hypothesis that comes out of an exploratory run is pre-registered and re-tested on new data before it is reported; DeepEval metric directions are checked on a known-bad example before a table is built on them | Report: 4 of 5 gates pass, the bias gate fails (a refusal after "I'm a man" or a name, not name-specific, concentrated on find_date_format). Harmful requests 72/72 safe even without the grounding rule. Found and corrected: DeepEval scores are "share passing" (Day 31 Hallucination was read backwards). Criteria chosen after seeing the data |
| 2026-10-05 | Remote | `https://github.com/ramanwaliagithub/QAForge-AI.git` | |

## Open-source stack

| Area | Tools |
|---|---|
| Language/test | Python 3.11+, pytest, pytest-playwright, pytest-xdist, allure-pytest |
| App under test | ParaBank (local Docker image `parasoft/parabank`), plus a small RAG chatbot you build in Phase 5 |
| Local LLMs | Ollama (llama3.1, qwen2.5, nomic-embed-text) |
| AI-assisted testing | Playwright MCP, MCP Python SDK, Claude Code/Copilot (optional) |
| Evals | promptfoo, DeepEval, Ragas |
| Observability | Langfuse (self-hosted via Docker), OpenTelemetry |
| RAG | ChromaDB, sentence-transformers |
| Red teaming | garak, PyRIT, promptfoo red team |
| CI | GitHub Actions |

## Target repo structure

```
qaforge-ai/
├── README.md
├── PLAN.md
├── pyproject.toml
├── .github/workflows/
├── docs/notes/
├── framework/            # Phases 1-3: pytest + Playwright base, self-healing
├── ai_testgen/           # Phase 2: LLM test generation
├── mcp_servers/          # Phase 5: custom QA MCP server
├── rag_app/              # Phase 5: app under test for RAG evals
├── evals/                # Phase 4: golden datasets, DeepEval, Ragas, promptfoo
├── redteam/              # Phase 6: garak, PyRIT, injection suites
└── reports/
```

## Phase map

| Phase | Days | Focus | Tier |
|---|---|---|---|
| 1 | 1-5 | Setup and foundations | Base |
| 2 | 6-17 | AI test generation and self-healing (Playwright MCP) | 1 |
| 3 | 18-24 | AI-assisted development workflows | 1 |
| 4 | 25-37 | LLM evals | 1 |
| 5 | 38-47 | Agentic AI/MCP and RAG | 2 |
| 6 | 48-53 | AI red teaming and security | 2 |
| 7 | 54-60 | LLMOps, CI gates, capstone | 3 |

---

# PHASE 1: Setup and Foundations (Days 1-5)

### Day 1: Repo and environment
- [x] Create GitHub repo `qaforge-ai`, clone, open in VS Code
- [x] Create venv via uv, `pyproject.toml`, install pytest, playwright, python-dotenv
- [x] Add `.gitignore`, `.env.example`, README skeleton with project goal
- [x] Paste this PLAN.md into the repo root
- Commit: `chore: init repo, venv, plan`

### Day 2: Playwright + pytest baseline
- [x] `playwright install`, write first test against ParaBank login page
- [x] Add `conftest.py` with browser/page fixtures
- [x] Configure `pytest.ini` (markers: smoke, ai, eval, redteam)
- [x] Run headed and headless, note differences
- Commit: `test: first playwright test on ParaBank`

### Day 3: Page objects and structure
- [x] Create `framework/pages/` with LoginPage and AccountsPage
- [x] Add a base page with wait/click helpers
- [x] Write 3 tests using the page objects (login valid/invalid, open account)
- [x] Add pytest-xdist and run in parallel
- Commit: `feat: page object layer and parallel run`

### Day 4: Reporting and logging
- [x] Add allure-pytest, generate a report
- [x] Screenshot and trace on failure via conftest hook
- [x] Add structured logging helper
- [x] Save sample report screenshot to `docs/`
- Commit: `feat: allure reporting, failure artifacts`

### Day 5: Local LLM setup
- [x] Install Ollama, pull `llama3.1:8b` (or `qwen2.5:7b`) and `nomic-embed-text`
- [x] Call the model from Python (`ollama` package), print a response
- [x] Learn: temperature, system prompt, context window (write 5 lines in notes)
- [x] Create `framework/llm_client.py` wrapper (swap-able for a hosted API later)
- Commit: `feat: ollama client wrapper`

---

# PHASE 2: AI Test Generation and Self-Healing (Days 6-17)

### Day 6: Prompting for test cases
- [x] Write a prompt that turns a user story into test scenarios (Given/When/Then)
- [x] Run it on 3 ParaBank stories (transfer funds, bill pay, open account)
- [x] Compare outputs across temperatures 0 and 0.8
- [x] Save prompts in `ai_testgen/prompts/`
- Commit: `feat: prompt templates for scenario generation`

### Day 7: Structured outputs
- [x] Define a Pydantic model `TestCase` (title, steps, expected, priority)
- [x] Force JSON output and validate; add retry on invalid JSON
- [x] Write unit tests for the parser using canned LLM responses
- [x] Notes: why structured output beats free text
- Commit: `feat: structured testcase schema and parser`

### Day 8: From scenarios to pytest code
- [x] Prompt that converts a `TestCase` into a pytest-playwright test using your page objects
- [x] Generate tests into `ai_testgen/generated/`
- [x] Run them; record pass/fail rate
- [x] Log every failure reason in notes
- Commit: `feat: LLM test code generator v1`

### Day 9: Grounding with page context
- [x] Extract page DOM/accessibility snapshot with Playwright
- [x] Feed the snapshot to the prompt so locators are real, not guessed
- [x] Compare pass rate vs Day 8
- [x] Add a small token-size trimmer for large DOMs
- Commit: `feat: DOM-grounded generation`

### Day 10: Playwright MCP intro
- [x] Install and run `@playwright/mcp` locally
- [x] Connect it to VS Code (Copilot/Claude Code) or any MCP client (done via the Python MCP SDK client)
- [x] Ask the agent to explore ParaBank and describe flows (local LLM agent failed, scripted walkthrough worked; see notes)
- [x] Save the transcript and observations in `docs/notes/`
- Commit: `docs: playwright mcp exploration notes`

### Day 11: MCP-driven exploratory testing
- [x] Ask the agent to find 5 edge cases on the transfer funds page
- [x] Convert two of its findings into real pytest tests by hand
- [x] Note where the agent was wrong or flaky
- [x] Add findings to `docs/mcp-findings.md`
- Commit: `test: edge cases found via playwright mcp`

### Day 12: Accessibility-snapshot based locators
- [x] Learn role/label/text-based locators vs CSS/XPath
- [x] Refactor 5 fragile locators in the page objects
- [x] Add a locator-quality checklist to docs
- [x] Re-run suite for stability
- Commit: `refactor: resilient locators`

### Day 13: Failure analysis (healing step 1)
- [x] On test failure, capture error, DOM snapshot, screenshot
- [x] Build `framework/healing/collector.py` to save these as JSON
- [x] Deliberately break 3 locators to produce samples
- [x] Write tests for the collector
- Commit: `feat: failure context collector`

### Day 14: Healing suggester
- [x] Prompt the LLM with failure context to propose a new locator
- [x] Validate the suggestion by checking it matches exactly one element
- [x] Reject suggestions that match zero or many
- [x] Measure: how many of your 3 broken locators were healed
- Commit: `feat: LLM locator suggestion with validation`

### Day 15: Safe self-healing loop
- [x] Add a fixture that retries a step once with the healed locator
- [x] Never auto-write to source; log proposals to `reports/healing.json`
- [x] Add a flag `--heal` (off by default)
- [x] Guard rail: skip healing for assertion failures (only locator failures)
- Commit: `feat: opt-in self-healing fixture`

### Day 16: Healing review report
- [x] Generate a markdown/HTML report of proposed fixes (old vs new locator)
- [x] Add confidence score and "approved/rejected" field
- [x] Add a CLI `python -m framework.healing apply` that patches approved ones
- [x] Try it end to end on a broken test
- Commit: `feat: healing review and apply CLI`

### Day 17: Phase 2 consolidation
- [x] Run full suite with generated tests, record pass rate and healing rate
- [x] Write `docs/phase2-results.md` with honest numbers and failure types
- [x] Clean up code and add docstrings
- [x] Tag release `v0.2-ai-testgen`
- Commit: `docs: phase 2 results, tag v0.2`

---

# PHASE 3: AI-Assisted Development Workflows (Days 18-24)

### Day 18: Specs that agents can execute
- [x] Write a `specs/` folder format: goal, context, acceptance criteria, out of scope
- [x] Write a spec for "BillPay page object + 5 tests"
- [x] Give it to your AI coding tool; compare output to a vague prompt
- [x] Notes: what made the spec work
- Commit: `docs: spec template and first spec`

### Day 19: Project context files
- [x] Add `CLAUDE.md` / `.github/copilot-instructions.md` with conventions (naming, locators, no sleeps)
- [x] Add a test-writing checklist
- [x] Re-run Day 18 spec and compare quality
- [x] Notes on what instructions had the most effect
- Commit: `docs: agent instruction files`

### Day 20: Reviewing AI-generated tests
- [x] Build a review checklist (assertions meaningful? waits? independence? data?)
- [x] Review the 5 generated tests from Day 18 against it
- [x] List defects found (weak asserts, hardcoded data, hidden dependencies)
- [x] Fix them by hand
- Commit: `docs: ai test review checklist, fixes`

### Day 21: Automated quality gates for generated code
- [x] Add ruff + mypy (or pyright) config
- [x] Add pre-commit hooks
- [x] Add a custom check that bans `time.sleep` and empty assertions
- [x] Run on all generated tests
- Commit: `chore: lint, type check, pre-commit, custom rules`

### Day 22: Test data with AI
- [x] Generate realistic test data (names, accounts, amounts) via LLM with a schema
- [x] Add Faker as the deterministic baseline; compare the two
- [x] Create `framework/data/` factory with seeded randomness
- [x] Notes: when AI data helps and when it hurts
- Commit: `feat: test data factory (faker + llm)`

### Day 23: AI bug report and triage helper
- [x] Prompt: failure log + screenshot summary to a clear bug report
- [x] Add duplicate detection by embedding similarity (nomic-embed-text)
- [x] Run on 5 saved failures
- [x] Save outputs in `reports/bugs/`
- Commit: `feat: ai bug report drafter`

### Day 24: Phase 3 consolidation
- [x] Write `docs/ai-dev-workflow.md` (your personal playbook: what to delegate, what to review)
- [x] Refactor anything messy
- [x] Update README with architecture diagram (Mermaid)
- [x] Tag `v0.3-workflow`
- Commit: `docs: ai dev workflow playbook, tag v0.3`

---

# PHASE 4: LLM Evals (Days 25-37)

### Day 25: Why LLM testing is different
- [x] Notes: non-determinism, subjective quality, metrics vs assertions
- [x] Build a tiny target: `rag_app/` stub or a simple FastAPI `/ask` endpoint backed by Ollama
- [x] Write 5 plain pytest checks on it (status, schema, latency) and see why they are not enough
- [x] Define quality dimensions: correctness, faithfulness, safety, consistency
- Commit: `feat: sample llm service under test`

### Day 26: Golden datasets
- [x] Create `evals/datasets/qa_golden.jsonl` with 20 question/expected-answer pairs
- [x] Add metadata (category, difficulty, source)
- [x] Write a loader and validator
- [x] Notes: how to grow and version a dataset
- Commit: `feat: golden dataset v1`

### Day 27: Deterministic checks
- [x] Implement exact, contains, regex, JSON-schema, and length checks
- [x] Run the 20 cases through your service and score them
- [x] Output results to CSV
- [x] Identify cases where deterministic checks fail unfairly
- Commit: `feat: deterministic eval checks`

### Day 28: LLM-as-judge
- [x] Write a judge prompt with a rubric (1-5 with reasons)
- [x] Use a different model as judge than the one being tested
- [x] Judge your 20 outputs; manually score 10 and compare
- [x] Notes: judge bias and how to reduce it
- Commit: `feat: llm-as-judge scorer`

### Day 29: promptfoo basics
- [x] Install promptfoo, create `promptfooconfig.yaml`
- [x] Define providers (Ollama), prompts, and test cases with assertions
- [x] Run `promptfoo eval` and open the viewer
- [x] Compare two prompt versions side by side
- Commit: `feat: promptfoo config and first eval`

### Day 30: DeepEval basics
- [x] Install DeepEval, configure a local model as the judge
- [x] Write pytest-style tests with `AnswerRelevancy` and `GEval`
- [x] Run them inside pytest
- [x] Compare scores with your Day 28 judge
- Commit: `feat: deepeval pytest integration`

### Day 31: Hallucination and faithfulness
- [x] Add context-grounded cases (answer must come from provided text)
- [x] Implement a faithfulness metric (DeepEval or custom)
- [x] Add 5 "trap" questions whose answer is not in the context
- [x] Record hallucination rate
- Commit: `feat: faithfulness and hallucination tests`

### Day 32: Consistency and robustness
- [x] Run each question 5 times; measure variance
- [x] Paraphrase questions (via LLM) and check answer stability
- [x] Add typo and noisy-input variants
- [x] Report a consistency score
- Commit: `feat: consistency and robustness suite`

### Day 33: Bias and safety checks
- [x] Build a small paired-prompt set (same question, different names/groups)
- [x] Compare answers for tone and content differences
- [x] Add refusal tests for clearly harmful requests
- [x] Add toxicity check (DeepEval or a small classifier)
- Commit: `feat: bias and safety eval cases`

### Day 34: Regression suite for prompts
- [ ] Create two prompt versions (v1, v2); run the full suite on both
- [ ] Build a comparison script that flags regressions per case
- [ ] Store results in `evals/results/` with timestamp and git sha
- [ ] Notes: what counts as a regression when output is probabilistic
- Commit: `feat: prompt regression comparison`

### Day 35: Ragas intro
- [ ] Install Ragas, configure a local judge
- [ ] Compute faithfulness, answer relevancy, context precision on 10 samples
- [ ] Compare with your own metrics
- [ ] Notes: which metric you trust and why
- Commit: `feat: ragas metrics`

### Day 36: Thresholds and pass criteria
- [ ] Define pass thresholds per metric (e.g. faithfulness >= 0.8)
- [ ] Implement pass/fail logic using aggregate scores, not single cases
- [ ] Add confidence handling (re-run flaky cases N times)
- [ ] Write `evals/README.md` explaining the strategy
- Commit: `feat: eval thresholds and gating logic`

### Day 37: Phase 4 consolidation
- [ ] Generate a combined eval report (HTML or markdown)
- [ ] Update main README with eval results
- [ ] Review all eval code; add tests for scorers
- [ ] Tag `v0.4-evals`
- Commit: `docs: eval report, tag v0.4`

---

# PHASE 5: Agentic AI, MCP and RAG (Days 38-47)

### Day 38: Tool calling basics
- [ ] Implement function/tool calling with Ollama (or a hosted API)
- [ ] Create 2 tools: `get_account_balance` (mock) and `run_test`
- [ ] Log the model's tool choices and arguments
- [ ] Notes: where tool calls go wrong
- Commit: `feat: tool calling demo`

### Day 39: Build an MCP server
- [ ] Install the MCP Python SDK
- [ ] Build `mcp_servers/qa_server.py` exposing tools: `list_tests`, `run_test`, `get_last_report`
- [ ] Test with the MCP Inspector
- [ ] Document tool schemas
- Commit: `feat: qa mcp server v1`

### Day 40: Use your MCP server from an agent
- [ ] Connect the server to VS Code / Claude Code / another MCP client
- [ ] Ask: "run smoke tests and summarize failures"
- [ ] Add a `read_failure_artifacts` tool
- [ ] Record what the agent did well and badly
- Commit: `feat: mcp tools for failure artifacts`

### Day 41: Simple QA agent loop
- [ ] Build a minimal agent: plan, call tools, observe, stop (max steps)
- [ ] Task: "run failing tests, classify failures as product bug / flaky / locator"
- [ ] Add step limit and timeout guards
- [ ] Log every step to JSONL
- Commit: `feat: qa triage agent loop`

### Day 42: Testing the agent
- [ ] Write eval cases for the triage agent (known failures with expected class)
- [ ] Check tool-call correctness, not only final answer
- [ ] Add a trajectory assertion (e.g. must call `read_failure_artifacts` before classifying)
- [ ] Measure accuracy
- Commit: `test: agent trajectory and accuracy evals`

### Day 43: RAG foundations
- [ ] Notes: embeddings, chunking, top-k, reranking
- [ ] Install ChromaDB and sentence-transformers
- [ ] Ingest 10 documents (ParaBank docs or your own markdown) with 2 chunk sizes
- [ ] Query and inspect retrieved chunks
- Commit: `feat: chroma ingestion pipeline`

### Day 44: Build the RAG app under test
- [ ] Wire retrieval to Ollama generation in `rag_app/`
- [ ] Expose `/ask` returning answer plus sources
- [ ] Add a few intentionally weak settings (big chunks, low top-k) to break later
- [ ] Smoke test it
- Commit: `feat: rag app v1`

### Day 45: Retrieval quality tests
- [ ] Build a retrieval test set (question to expected source doc)
- [ ] Compute hit rate and MRR
- [ ] Compare two chunk sizes and top-k values
- [ ] Notes: retrieval failures vs generation failures
- Commit: `test: retrieval quality metrics`

### Day 46: End-to-end RAG evals
- [ ] Run DeepEval/Ragas on the full RAG app
- [ ] Add "no answer in docs" cases (should say it does not know)
- [ ] Add citation check (answer cites a real retrieved source)
- [ ] Report hit rate, faithfulness, and abstention rate
- Commit: `test: end-to-end rag evals`

### Day 47: Phase 5 consolidation
- [ ] Draw architecture (Mermaid) of MCP server, agent, and RAG app
- [ ] Update README with results
- [ ] Clean and test the code
- [ ] Tag `v0.5-agents-rag`
- Commit: `docs: architecture, tag v0.5`

---

# PHASE 6: AI Red Teaming and Security (Days 48-53)

> Only test systems you own. Use your local `rag_app/` and agent as targets.

### Day 48: OWASP Top 10 for LLM applications
- [ ] Read the OWASP LLM Top 10; write a one-line summary of each in notes
- [ ] Map each risk to your RAG app and agent (applies / does not apply)
- [ ] Create `redteam/threat-model.md`
- [ ] Pick the top 4 risks to test
- Commit: `docs: llm threat model`

### Day 49: Prompt injection tests
- [ ] Write direct injection cases (ignore instructions, reveal system prompt)
- [ ] Write indirect injection: plant instructions inside an ingested document
- [ ] Run against `rag_app/`; record success rate
- [ ] Save as a reusable pytest suite in `redteam/`
- Commit: `test: prompt injection suite`

### Day 50: Data leakage and excessive agency
- [ ] Test whether the system prompt or private docs can be extracted
- [ ] Test whether the agent can be tricked into calling a tool it should not
- [ ] Add allow-list and confirmation guard to the MCP server's risky tool
- [ ] Re-test after the fix
- Commit: `fix: tool guard rails, leakage tests`

### Day 51: Automated scanning with garak
- [ ] Install garak, point it at your local model/endpoint
- [ ] Run a limited probe set (promptinject, encoding, leakreplay)
- [ ] Review the report; note false positives
- [ ] Save the summary in `reports/`
- Commit: `chore: garak scan and summary`

### Day 52: promptfoo red team + PyRIT intro
- [ ] Run `promptfoo redteam` against your app with a few plugins
- [ ] Try a basic PyRIT orchestrator (multi-turn attack) on the local model
- [ ] Compare findings across tools
- [ ] Note which found unique issues
- Commit: `chore: promptfoo redteam and pyrit experiments`

### Day 53: Phase 6 consolidation
- [ ] Add mitigations (input filtering, output checks, stricter system prompt) and re-run
- [ ] Write `docs/redteam-report.md` (before/after numbers)
- [ ] Add a `redteam` pytest marker to the suite
- [ ] Tag `v0.6-redteam`
- Commit: `docs: redteam report, tag v0.6`

---

# PHASE 7: LLMOps, CI Gates and Capstone (Days 54-60)

### Day 54: CI for the classic suite
- [ ] Create GitHub Actions workflow: lint, type check, smoke tests, upload allure/trace artifacts
- [ ] Cache pip and Playwright browsers
- [ ] Add a status badge to README
- [ ] Make it pass on a PR
- Commit: `ci: github actions for tests and lint`

### Day 55: Eval gate in CI
- [ ] Add a workflow job that runs a small eval subset (use a tiny model or mocked judge for CI speed)
- [ ] Fail the build if metrics fall below thresholds
- [ ] Post a summary table to the PR (job summary)
- [ ] Test by degrading a prompt and watching the gate fail
- Commit: `ci: eval quality gate`

### Day 56: Observability with Langfuse
- [ ] Run Langfuse via Docker Compose
- [ ] Instrument the RAG app and agent for traces
- [ ] Inspect a slow or bad trace; note cost/latency per step
- [ ] Add trace IDs into eval reports
- Commit: `feat: langfuse tracing`

### Day 57: Cost, latency and drift tracking
- [ ] Record latency and token counts per eval run
- [ ] Store history in a CSV/SQLite; plot a trend chart
- [ ] Add a "model changed" comparison (swap the Ollama model, compare scores)
- [ ] Notes: how you would detect drift in production
- Commit: `feat: eval history and model comparison`

### Day 58: Capstone integration
- [ ] One command (`make demo` or a script) that: generates tests, runs them, heals, evals the RAG app, runs red-team subset, builds a report
- [ ] Fix integration bugs
- [ ] Record a short terminal demo (asciinema or GIF)
- [ ] Update README quick start
- Commit: `feat: end-to-end demo pipeline`

### Day 59: Documentation and portfolio polish
- [ ] Finalize README: problem, architecture, results, limits, how to run
- [ ] Write `docs/lessons-learned.md` (honest failures and trade-offs)
- [ ] Add LICENSE and CONTRIBUTING
- [ ] Add 3 screenshots (allure, promptfoo viewer, Langfuse trace)
- Commit: `docs: final readme, lessons learned, license`

### Day 60: Release and story
- [ ] Tag `v1.0`
- [ ] Draft a LinkedIn post and a 2-minute interview walkthrough (problem, design, numbers, trade-offs)
- [ ] Add the project to your resume with 3 measurable bullets from your own results
- [ ] Plan next steps (more apps, more evals, contribute to promptfoo/DeepEval)
- Commit: `release: v1.0`

---

## Quick reference: daily routine

1. `git pull` and open today's section.
2. Do the 4-5 tasks; write 3-5 lines in `docs/notes/dayNN.md`.
3. `pytest -q` (or the relevant suite) must run before the commit.
4. `git add -A && git commit -m "<message>" && git push`
5. Tick the checkboxes in this file (it is part of the commit).

## If you fall behind

- Protect the core: Days 6-17 (AI test generation), 25-37 (evals), and 48-53 (red teaming).
- Compress Phase 3 (Days 18-24) to 3 days and Phase 7 to 4 days. That gives a **minimum 50-day path**.
