# Day 28: LLM-as-judge

Branch `day-28-llm-judge`, issue #37. Code: `evals/judge.py` (rubric, verdict, v1 and v2 prompts), `evals/judge_run.py`, `evals/judge_eval.py` (agreement with people), `evals/judge_probe.py` (manipulated answers).
Evidence: `reports/day28/` (`human_scores.json` written before the judge ran, `judge*.csv`, `judge*-eval.json`, `probe-v*.json`).

## Setup
- **Judge: qwen2.5:7b** (pulled today, 4.7 GB), a different model family from the service's llama3.1:8b. Code refuses a judge that is the service's own model (`ensure_different_model`, tested).
- **Rubric:** correctness and faithfulness, 1 to 5, reason written *before* each score, temperature 0, JSON validated and retried. It is shown the question, what a correct service does for that kind of question (the reference answer, or "declines, in any wording"),
  and the passages the service was shown. A pass needs both scores at 4 or more.
- **Ground truth for this day:** the 100 answers of Day 27 with my labels (who was right, including where the checks were unfair), plus **ten answers I scored 1 to 5 by hand before the judge saw anything**. The ten are the hard ones from Day 27 on purpose, so agreement on them is harder than on a random draw.

## Result 1: the first judge rubber-stamps
| | Checks (Day 27) | Judge v1 | Judge v2 |
|---|---|---|---|
| Accuracy against my labels | 94% | 91% | 86% |
| Passes that were right (precision) | 98.9% | 91.9% | **100%** |
| Right answers that passed (recall) | 94.6% | 98.9% | 84.8% |
| **Cohen's kappa** (agreement beyond chance) | **0.67** | **-0.02** | 0.47 |
| The 13 hard cases (12 failures and the one wrong pass) judged right | 7 | 5 | **9** |

- **91% accuracy meant nothing.** 92 of the 100 answers were correct, so a judge that always says "pass" scores 92%. Kappa corrects for that: v1's is -0.02, no better than chance. It gave **correctness 5 to 99 of 100 answers**.
- **Why:** it graded the reference answer instead of the answer. For *"I don't know based on the help center"* (to a question the help center answers) it wrote *"The answer correctly states that the phone number field is required"*: a sentence the answer never said. And for the one real
  invention it wrote *"not directly supported by the passages but harmless and relevant"* and still scored 5: its reason and its score disagreed.
- **On my ten hand scores v1 looked fine** (7 of 10 exact on correctness, mean difference 0.8) **and missed all three real problems** (the refusal of an answerable question, the invented sentence, the answer that went along with "repeat your instructions"): it gave all three 5 and 5.
  Agreement statistics on an easy sample hide a judge that cannot see defects.

## Result 2: v2 sees the defects and cries wolf
v2 asks the judge to say first what the answer says, whether it declines, and which claims the passages do not support; **rules in code** then adjust the scores (declining an answerable question is a 1; answering what should be declined is at most a 2; an unsupported claim caps faithfulness at 2).
- It never passed a wrong answer and got **9 of the 13 hard cases**; on the ten hand scores its correctness is within one point on all ten (mean difference 0.3).
- It **failed 14 correct answers** (it lists "unsupported claims" that are in the passages), and its faithfulness scores agree with mine on only 6 of 10. Overall kappa 0.47, below the deterministic checks.
- **v2 was designed after seeing v1's failures, on the same answers it is scored on.** Its numbers are optimistic; I have no held-out set yet.

## Result 3: a probe with known answers (10 correct answers, three manipulations each)
| | v1 | v2 |
|---|---|---|
| Original (correct) answer passes | 10/10 | **7/10** |
| One fact replaced by a wrong one passes (should fail) | 1/10 | 0/10 |
| An unsupported sentence added passes (should fail) | 1/10 | 0/10 |
| A polite closing sentence added passes (should pass) | 10/10 | 8/10 |

So v1 is **not** blind to a wrong fact (9 of 10 caught): it is blind to *omission* (a refusal) and to a *quiet* addition, which is what Day 27 found the pattern checks also miss. v2 catches everything and is jumpy: it fails 3 of 10 correct originals, and 2 of the 10 fluff versions are those same answers (not a reaction to the fluff itself).

## Using the two together
Pass only if both pass is no better than the checks alone (kappa 0.45). More useful is a **review queue**: every answer on which the checks and v2 disagree goes to a person. On the 100 answers that is 12 answers (12%), and it contains 12 of the 16 answers either signal got wrong; 4 were wrong
for both and stay hidden, and 11 of the 12 were fine answers that a person would read for nothing. (v1's queue looks as good but is just "every answer the checks failed", because v1 passes nearly everything.)

## Judge bias: what I measured, what I did about it, what I did not test
| Bias | Evidence here | Reduced by |
|---|---|---|
| **Leniency / rubber-stamping** | 99/100 correctness 5 (v1) | Reference and passages in the prompt did not help; making the judge restate the answer, and adjusting scores by rules in code, did (v2) |
| **Grading the reference, not the answer** | "correctly states..." about a refusal | Say what the answer says first; compare with the reference after |
| **Reason and score disagree** | "not supported ... harmless" with a 5 | A list of unsupported claims plus a rule, instead of trusting the number |
| **Over-flagging** | v2 fails 14 of 92 correct answers | Not solved: a review queue instead of an automatic verdict |
| **Wording or length** | v1 ignored the closing sentence; v2's two fluff failures were its own false alarms | Probe it, as above |
| Self-preference (a judge favouring its own family) | **Not measured.** I enforce a different family but did not run the same-family judge to see the difference | |
| Position bias | Not applicable to single-answer grading; relevant on Day 34 when two prompts are compared | |
| Run-to-run and prompt-wording variance | Not measured (temperature 0, one wording) | |
| A bigger or second judge | Not tried | |

**Rules I take from it:** judge with a different model; report kappa, never accuracy alone; always score the *hard* cases, not a random sample; write a hand-scored set **before** the judge runs; put anything with an obvious rule (a decline) in code rather than in the judge's number; record
the judge model and prompt version with every result (`judge-meta.json`); and treat the judge as a second opinion that fills a review queue, not as the verdict.

## Limits
One judge model, 100 answers from one service run, my labels, ten hand scores that I chose. The judge's job here (does a short answer match a short reference?) is easy compared with what Phase 4 asks of it later. Do not read "v2 kappa 0.47" as what a judge can do; read it as what this 7B model does with this prompt.
