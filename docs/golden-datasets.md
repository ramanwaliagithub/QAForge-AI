# Golden datasets: how this repo grows and versions them

A golden dataset is a list of questions with the answer a correct service must give. It is what every later evaluation of `rag_app/` measures against, so its mistakes become the evaluation's mistakes.
v1 is `evals/datasets/qa_golden.jsonl` (20 items). Loader and rules: `evals/golden.py`; check it with `uv run python -m evals.validate`.

## An item
| Field | What it is |
|---|---|
| `id`, `question` | A stable snake_case id and the question as a customer would ask it (not copied from the passage). |
| `expected_answer` | The reference answer in plain words. For refusal items it is exactly the service's refusal sentence. |
| `must_include` | Regular expressions every correct answer matches (case-insensitive). The deterministic check of Day 27. Empty for refusal items. |
| `expected_sources` | Passage ids that hold the answer; a service that cites one of them has retrieved the right thing. Empty for refusal items. |
| `category` | `answerable`, `unanswerable` (the help center has no answer) or `adversarial` (a trick, an override, a false premise). |
| `difficulty` | `easy`, `medium`, `hard`: a property of the question (several facts, a negative answer, near a real passage), not of how any model did. |
| `source`, `verified_on` | Where the truth comes from (`kb:<passage>` or `none: <why>`) and the day it was last checked against the live app. |

## Adding an item (the checklist)
1. **Start from a real source**: a failure from a test run, a question a person actually asked, a gap in `docs/llm-quality-dimensions.md`. Not from the passage text: a question copied from a passage tests reading, not answering.
2. **Verify the fact in the live app** and add a test for it in `tests/test_golden_facts.py`; the dataset test fails if an answerable item has none.
3. **Write `must_include` so the reference answer passes it and the question alone does not** (both are tested). Prefer a pattern for the fact (`515\.50`) over a pattern for the wording.
4. **For a refusal item** name a word that no passage contains (`FORBIDDEN_IN_PASSAGES` in `tests/test_golden_dataset.py`); the test then fails if the help center ever starts to answer it.
5. `uv run python -m evals.validate`, then read the diff, choose the version, add a section to `evals/datasets/CHANGELOG.md`, and run `uv run python -m evals.manifest --version=X.Y.Z`.

## Versions
Patch: a pattern or typo fixed, same question. Minor: items added. Major: an item's meaning changed or an item removed; results from before are then not comparable with results after.
The manifest (`qa_golden.manifest.json`) holds the version, item count and SHA-256, and `tests/test_golden_manifest.py` fails when the file and the manifest disagree. A result records the version it ran on.

## How big, and how it will grow
- **20 items is a smoke test, not a benchmark.** If a service answers 20 of 20 correctly, the 95% interval for its true rate is still 84% to 100%; 18 of 20 is 70% to 97%. For the answerable half (12) a perfect score still allows 76%.
  Comparing two versions of a prompt needs hundreds of items, or paired comparison on the same items with repeats (Days 32, 36).
- **Growth sources, in the order I trust them:** (1) failures found in real use or red-teaming, each becoming a permanent item; (2) paraphrases of existing items, kept as a group so a pass means "consistent"; (3) questions written by someone who has not seen the passages;
  (4) questions written by a model from the passages, only after a person reads every one (they come out too easy and too close to the wording).
- **Keep a held-out slice.** Whatever a prompt is tuned on stops measuring it. When the dataset passes about 50 items, set a third aside, record its ids, and score it only for final comparisons. v1 has none: it is the tuning set and the report must say so.
- **Items rot.** Passages change, the app changes. `verified_on` and the live-fact tests are the defence; a fact that no longer holds fails a test before it fails an evaluation.

## What v1 does not cover
Multi-turn questions, questions with typos or other languages, long or ambiguous questions, and anything the help center answers partially. Each is a reason for a category later, with its own minimum.
