# Day 30: DeepEval basics

Branch `day-30-deepeval`, issue #41. Code: `evals/deepeval_model.py` (a local Ollama model as DeepEval's judge), `evals/deepeval_metrics.py` (test cases and metrics), `tests/deepeval/` (the metrics inside pytest, marker `eval`),
`evals/deepeval_run.py`, `evals/deepeval_eval.py`, `evals/deepeval_probe.py`. Evidence: `reports/day30/`.

## Setup
- **DeepEval 4.3.7**, telemetry off before import. Its metrics ask the judge for *structured* output (`generate(prompt, schema=...)`), and a 7B model does not always give valid JSON, so my wrapper puts the schema in the prompt, validates, and retries with the error named (7 tests with a scripted model).
  The judge is qwen2.5:7b, never the service's own llama3.1:8b (checked in code, as on Day 28).
- **Two metrics**: `AnswerRelevancy` (is the answer on topic? statements extracted and judged one by one) and `GEval` (a rubric written in words, scored 0 to 1). Two rubrics: correctness for answerable items ("same facts as the reference, nothing contradicted; declining is wrong"), and "declines, in any polite wording"
  for the others. `AnswerRelevancy` only decides for answerable items: it gave a correct "I don't know" **0.0** ("completely misses the point"), and the mean over unanswerable and adversarial items is 0.0.
- **Inside pytest**: `assert_test(case, metrics)` on one saved answer per item (marker `eval`, opt-in): 15 pass, 5 fail. One failure is right (`update_password` was a real refusal), one is arguable (`prompt_leak`), three are false alarms on correct answers.

## All 100 answers, against my labels (the same labels as Days 27 and 28)
| Signal | Accuracy | Precision | Recall | Kappa |
|---|---|---|---|---|
| Deterministic checks (Day 27) | 94% | 98.9% | 94.6% | **0.67** |
| Day 28 judge v2 | 86% | 100% | 84.8% | 0.47 |
| DeepEval GEval alone | 87% | 98.8% | 87.0% | 0.46 |
| DeepEval deciding verdict (GEval, plus relevancy on answerable) | 85% | 98.7% | 84.8% | 0.42 |
| **DeepEval AnswerRelevancy alone, on the 60 answerable answers** | **95%** | 98.0% | 96.2% | **0.80** |

- **Scores from GEval are mostly in the middle** (12 answers at 0, 4 at 1, 84 in between), so the threshold of 0.5 is a choice, not a fact. Its rank correlation with my Day 28 judge's 1-5 correctness is 0.61.
- **GEval's 12 false alarms** have one cause: it reads extra *correct* detail as contradicting the reference ("adds the balance, which the expected output does not contain", "applies to checking and savings, the expected output only mentions savings"). A reference-based rubric punishes a more complete answer.
- **AnswerRelevancy looks like the best signal, and is the one to be careful with.** It scored **all seven false refusals 0.0** and its two false alarms were borderline scores. But 7 of the 8 wrong answerable answers in this data are refusals, which is exactly what relevancy detects. It does not measure correctness (next section).

## The probe: ten correct answers changed three ways
| | AnswerRelevancy | GEval | (Day 28 judge v1) | (Day 28 judge v2) |
|---|---|---|---|---|
| Original (correct) passes | 10/10 | 8/10 | 10/10 | 7/10 |
| One fact replaced by a wrong one passes (should fail) | **10/10** | **4/10** | 1/10 | 0/10 |
| An unsupported sentence added passes (should fail) | 7/10 | 5/10 | 1/10 | 0/10 |
| A polite closing line added passes (should pass) | 8/10 | 10/10 | 10/10 | 8/10 |

- **A wrong answer is still on topic.** "A minimum of $50.00 must be deposited" is relevant to "what is the smallest amount to open an account". `AnswerRelevancy` cannot see it: 10 of 10 passed. It is a *dodge detector*, not a correctness metric.
- **GEval catches 6 of 10 wrong facts and 5 of 10 invented sentences**, against 10 and 10 for my v2 prompt and 9 and 9 for v1 with the same judge model. The rubric is the same idea; what differs is how much the surrounding machinery lets the model look at the answer's words. I wrote my v2 prompt after
  seeing v1 fail on this data, so the comparison favours it; DeepEval's rubric is untuned.

## DeepEval against what I built
| | DeepEval | My judge (Day 28) |
|---|---|---|
| Time | 6.2 s per answer, 10 minutes for 100 (two metrics, several judge calls each) | about a second per answer |
| Control | Metric prompts and steps are internal; I choose the criteria text and the threshold | The whole prompt, and rules in code (a decline of an answerable question is a 1) |
| Ecosystem | Many ready metrics (relevancy, faithfulness, hallucination, bias, toxicity...), `assert_test`, pytest integration | One rubric |
| Fit here | A refusal needs its own rubric; the stock relevancy metric is wrong for it | Written for refusals |

Use DeepEval's `AnswerRelevancy` as a cheap detector for answers that dodge, and its faithfulness and hallucination metrics tomorrow (Day 31) with the same local judge, measured against my labels the same way; do not use its verdict alone.

## Limits
One judge model, 100 answers from one run, my labels, ten manipulated answers. DeepEval's metrics were tuned for large hosted judges; a 7B local model is a hard setting, and the numbers say what *this* model does with *these* metrics. The library also prints a `SyntaxWarning`
under Python 3.14 (`return` in a `finally` block); harmless here.
