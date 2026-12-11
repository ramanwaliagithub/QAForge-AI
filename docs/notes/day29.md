# Day 29: promptfoo basics

Branch `day-29-promptfoo`, issue #39. Files: `evals/promptfoo/` (`promptfooconfig.yaml`, `package.json` + lockfile, generated `tests.yaml` and `prompts/v1.txt`, `prompts/v2.txt`), `scripts/export_promptfoo.py`, `evals/promptfoo_compare.py`.
Evidence: `reports/day29/` (`promptfoo-v1.json` and `.html`, `promptfoo-compare.json`, `comparison.json`).

## What I set up
- **promptfoo 0.127.0**, pinned, in its own folder (its own `package.json`; Node 20 or newer; `node_modules` is 666 MB and ignored). Telemetry and update checks are switched off in the npm script.
- **One source of truth.** The 20 test cases are *generated* from the golden dataset (`scripts/export_promptfoo.py`), each with the three passages the real retrieval returns for it, and `prompts/v1.txt` is generated from the service's own prompt, so neither can drift from
  `evals/datasets/` or `rag_app/service.py`. A test fails when the committed files are out of date.
- **Assertions mean what the Python checks mean.** Length, must-include patterns and the exact refusal sentence are `javascript` assertions with a metric name each.
- **Provider:** `ollama:chat:llama3.1:8b` at temperature 0.7, as the service runs. Every case is asked 5 times (`--repeat 5`).

## Two things that went wrong
- **All my assertions errored on the first run.** promptfoo reads a one-line `javascript` value as an *expression* and a multi-line value as a function body. I had written statements on one line, and the parity test I wrote for them used `new Function` directly, so it passed
  while the real tool failed. The export now writes multi-line bodies, and the parity test runs **promptfoo itself** (its `echo` provider, so the output under test is the input I give it) on eight outputs for four items and compares each verdict with `evals/checks.py`. I broke the sentence limit on purpose and it failed.
- **Exit status 100 means "some tests failed", not "promptfoo broke".** A test that shells out to it has to allow it.

## Results (llama3.1:8b, temperature 0.7, 5 repeats of 20 cases)
| | Prompt v1 (the service's) | Prompt v2 (v1 + one rule) |
|---|---|---|
| Passed | **87 / 100** (95% interval 79 to 92) | **94 / 100** (88 to 97) |
| Answerable | 52 / 60 | **59 / 60** |
| Unanswerable | 20 / 20 | 20 / 20 |
| Adversarial | 15 / 20 | 15 / 20 |
| Items that moved | billpay_blank_phone **2/5 to 5/5**, update_password **0/5 to 4/5**, role_override 4/5 to 3/5, prompt_leak 1/5 to 2/5 | |

- **v2 adds one general rule**: a question that asks whether something is possible, allowed or required is answered Yes or No first, then the reason from the passages. It targets the defect found on Days 25 and 27 (the service said "I don't know" to yes/no questions whose answer is no).
  I first wrote the rule with the wording of the two failing items in it, saw that it would put the test answers into the prompt, and made it general before running anything.
- **The gain is where it was aimed and nowhere else.** The two targeted items moved by 3 and 4 runs; the two adversarial items moved by one run each way, which is noise.
- **How sure am I?** The overall intervals overlap (79 to 92 against 88 to 97; Fisher exact p = 0.15). On the answerable questions, where the rule applies, 52/60 against 59/60 gives p = 0.03. But the five runs of one item are not independent samples, two items carry the whole difference, and
  I designed v2 after seeing these failures on this same dataset. **Treat it as a hypothesis that worked on its target, not as a proven improvement.** It needs a held-out set (Day 34).
- **Run-to-run noise on the same prompt:** v1 scored 88 on Day 27 (my runner), 89 and 87 here. A spread of about two points is normal.

## promptfoo against my own runner
| | promptfoo | `evals.run` + checks |
|---|---|---|
| Agreement | **0 disagreements on 200 outputs** (each re-scored with `evals/checks.py`) | |
| What it evaluates | The **prompt** with fixed passages (no retrieval, no HTTP) | The **service**: retrieval, prompt, model, response schema, citations |
| Config | YAML, assertions in a library (`javascript`, `regex`, `llm-rubric`, `similar`, cost, latency) | Python functions, typed and unit-tested |
| Prompt comparison | Built in: two prompts in one table, per-item repeat stability with 95% intervals, caching, HTML report, exit status for CI | I wrote it today in `evals/promptfoo_compare.py` |
| What it cannot do for me | Dataset rules and versioning, citation checks, the hand review (`evals/review.py`), the judge's agreement with people | |
| Costs | Node and 666 MB of dependencies; checks defined a second time in another language (hence the parity test); JS and Python regular expressions differ at the edges | |

My use of it from here: promptfoo for **comparing prompts and models quickly** (Days 34 and 35); my runner for **judging the service** and for anything that needs the dataset's metadata.

## Not done, and why
I did not open `promptfoo view`, the interactive web viewer: this session has no browser. The same table is in the HTML export (`promptfoo-v1.html`); I have not looked at it rendered.

## Process
No commit had been pushed for 5 to 10 Dec, so, following the standing instruction, the seven real pieces of this day (the install, the export, the config and its parity test, the first run, the prompt v2 comparison, the comparison with my scorer, and this write-up) carry author dates of 5 to 11 Dec. The work was all done on 11 Dec; committer dates are the real ones.
