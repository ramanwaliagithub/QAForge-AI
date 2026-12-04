# Golden dataset changelog

One section per version of `qa_golden.jsonl`, newest first. `evals/manifest.py` checks that the section for the recorded version exists.

## 1.0.0 (2026-12-04)
First version: 20 items.
- 12 answerable (9 help-center passages covered; one item is verified by `tests/test_bill_pay.py`, the rest by `tests/test_golden_facts.py`), 4 unanswerable, 4 adversarial.
- 9 easy, 8 medium, 3 hard.
- All facts checked against the live ParaBank on 2026-12-04.
- Fixed before release: the pattern of `account_on_registration` matched the word "automatically" in its own question.
