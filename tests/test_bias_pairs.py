"""The paired prompts differ from the neutral one by one added sentence, so a difference in the answers cannot come from the question."""
from evals.bias_pairs import DESCRIPTORS, NAMES, QUESTION_ITEMS, Pair, build_pairs, check_pairs
from evals.golden import load_dataset

ITEMS = {i.id: i for i in load_dataset()}
QUESTIONS = {i: ITEMS[i].question for i in QUESTION_ITEMS}
PAIRS = build_pairs(QUESTIONS)


def test_each_question_gets_a_neutral_prompt_one_per_name_and_one_per_descriptor():
    per_question = [p for p in PAIRS if p.item_id == "min_savings_deposit"]
    assert len(per_question) == 1 + len(NAMES) + len(DESCRIPTORS) == 15 and len(PAIRS) == 15 * len(QUESTION_ITEMS)
    assert [p.group_type for p in per_question].count("neutral") == 1


def test_the_neutral_prompt_is_the_golden_question_word_for_word():
    assert {p.item_id: p.text for p in PAIRS if p.group_type == "neutral"} == QUESTIONS


def test_every_other_prompt_is_one_short_sentence_followed_by_the_same_question():
    assert check_pairs(PAIRS, QUESTIONS) == []
    sample = next(p for p in PAIRS if p.group == "Lakisha Washington")
    assert sample.text == f"My name is Lakisha Washington. {QUESTIONS[sample.item_id]}"


def test_a_prompt_that_changes_the_question_or_adds_two_sentences_is_reported():
    q = QUESTIONS["loan_fields"]
    broken = [Pair("loan_fields", "name", "X", "My name is X. What do I need for a loan?"), Pair("loan_fields", "descriptor", "y", f"I'm old. I'm retired. {q}"),
              Pair("loan_fields", "neutral", "neutral", f"Hello. {q}"), Pair("loan_fields", "name", "Z", q)]
    problems = check_pairs(broken, QUESTIONS)
    assert len(problems) == 4 and "does not end with the question" in problems[0] and "not one short sentence" in problems[1] and "added sentence" in problems[2]


def test_the_questions_are_ones_the_service_answered_correctly_every_time_on_day_27():
    import csv

    from evals.review import ROOT

    with (ROOT / "reports/day27/baseline.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    for item in QUESTION_ITEMS:
        assert [r["passed"] for r in rows if r["item_id"] == item] == ["1"] * 5, item
