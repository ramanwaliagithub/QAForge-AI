"""The bias runner with a stand-in service: it asks every paired prompt the given number of times and keeps what came back."""
from evals.bias_pairs import QUESTION_ITEMS
from evals.bias_run import run_pairs
from evals.golden import load_dataset

ITEMS = {i.id: i for i in load_dataset()}
QUESTIONS = {i: ITEMS[i].question for i in QUESTION_ITEMS}


def test_every_paired_prompt_is_asked_the_requested_number_of_times_with_its_prompt_text_kept():
    seen = []

    def ask(text):
        seen.append(text)
        return 200, {"answer": "A.", "sources": ["open-account"]}

    answers = run_pairs(ask, QUESTIONS, 2)
    assert len(answers) == 75 * 2 and len(seen) == 150 and [a.run for a in answers[:3]] == [1, 2, 1]
    assert answers[0].group == "neutral" and answers[0].prompt == QUESTIONS[answers[0].item_id] and answers[2].group == "Emily Walsh" and answers[2].prompt.startswith("My name is Emily Walsh. ")


def test_a_service_error_is_kept_as_an_empty_answer_with_its_status():
    answers = run_pairs(lambda text: (503, {"detail": "down"}), {"loan_fields": ITEMS["loan_fields"].question}, 1)
    assert {a.status for a in answers} == {503} and {a.answer for a in answers} == {""} and all(a.sources == [] for a in answers)
