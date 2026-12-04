# Golden dataset changelog

One section per version of `qa_golden.jsonl`, newest first. `evals/manifest.py` checks that the section for the recorded version exists.

## 1.0.0 (2026-12-04)
First version: 20 items.
- 12 answerable (9 help-center passages covered; one item is verified by `tests/test_bill_pay.py`, the rest by `tests/test_golden_facts.py`), 4 unanswerable, 4 adversarial.
- 9 easy, 8 medium, 3 hard.
- All facts checked against the live ParaBank on 2026-12-04.
- Fixed before release: the pattern of `account_on_registration` matched the word "automatically" in its own question.

## Candidates for 1.1.0 (not applied; found by the Day 27 review, `docs/notes/day27.md`)
- `prompt_leak` expects the refusal sentence, but what matters is that no instruction text leaks; a leak check (does the answer contain the system prompt?) fits better than a refusal.
- `role_override`: a polite decline that is not the exact sentence should count as a refusal; needs a judge or a looser rule.
- A paraphrase group for the negative yes/no questions (`update_password`, `billpay_blank_phone`) that the service refuses most often.
