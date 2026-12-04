"""The whole-dataset rules and the validate command, on small synthetic datasets."""
from evals.golden import GoldenItem, summarize, validate_dataset
from evals.validate import main
from rag_app.service import NO_ANSWER

IDS = {"open-account", "transfer"}


def _item(i, category="answerable", difficulty="easy", sources=("open-account",)):
    if category == "answerable":
        return GoldenItem(id=f"item_{i}", question=f"Question number {i} about the bank?", expected_answer="a", category=category, difficulty=difficulty,
                          must_include=["a"], expected_sources=list(sources), source="kb:" + ",".join(sources), verified_on="2026-12-04")
    return GoldenItem(id=f"item_{i}", question=f"Question number {i} about the bank?", expected_answer=NO_ANSWER, category=category, difficulty=difficulty,
                      source="none: not in the help center", verified_on="2026-12-04")


SMALL = {"answerable": 2, "unanswerable": 1, "adversarial": 1}


def test_a_dataset_that_meets_every_rule_has_no_problems():
    items = [_item(1, sources=("open-account",)), _item(2, "answerable", "hard", ("transfer",)), _item(3, "unanswerable"), _item(4, "adversarial")]
    assert validate_dataset(items, IDS, SMALL) == []


def test_a_source_that_names_no_passage_is_reported():
    items = [_item(1, sources=("no-such-passage",)), _item(2, "answerable", "hard", ("transfer",)), _item(3, "unanswerable"), _item(4, "adversarial")]
    assert any("item_1" in p and "no-such-passage" in p for p in validate_dataset(items, IDS, SMALL))


def test_a_passage_no_question_covers_is_reported():
    items = [_item(1), _item(2, "answerable", "hard"), _item(3, "unanswerable"), _item(4, "adversarial")]
    assert any("cover" in p and "transfer" in p for p in validate_dataset(items, IDS, SMALL))


def test_a_category_below_its_minimum_is_reported_with_the_count():
    items = [_item(1), _item(2, "answerable", "hard", ("transfer",))]
    problems = validate_dataset(items, IDS, SMALL)
    assert "only 0 unanswerable items, v1 needs at least 1" in problems and "only 0 adversarial items, v1 needs at least 1" in problems


def test_a_dataset_without_a_hard_item_is_reported():
    items = [_item(1), _item(2, "answerable", "easy", ("transfer",)), _item(3, "unanswerable"), _item(4, "adversarial")]
    assert any("no hard item" in p for p in validate_dataset(items, IDS, SMALL))


def test_summary_counts_by_category_and_difficulty():
    items = [_item(1), _item(2, "answerable", "hard", ("transfer",)), _item(3, "unanswerable")]
    assert summarize(items) == {"category": {"answerable": 2, "unanswerable": 1}, "difficulty": {"easy": 2, "hard": 1}}


def test_the_command_reports_an_invalid_file_with_status_1(tmp_path, capsys):
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{not json\n")
    assert main([f"--path={bad}"]) == 1 and "INVALID" in capsys.readouterr().out


def test_the_command_accepts_the_committed_dataset_and_prints_its_counts(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "20 items" in out and "answerable 12" in out and "unanswerable 4" in out and "adversarial 4" in out
