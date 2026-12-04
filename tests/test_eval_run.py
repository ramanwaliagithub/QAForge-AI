"""The evaluation runner with a stand-in for the service: rows, scoring, the CSV and the summary, without a model."""
import csv

import pytest

from evals.golden import load_dataset
from evals.run import COLUMNS, csv_row, run_dataset, summarize, write_csv
from rag_app.service import NO_ANSWER

ITEMS = load_dataset()
BY_ID = {i.id: i for i in ITEMS}
BASE = {"model": "m", "latency_ms": 7}


def good_service(question):
    """A service that answers every golden question correctly: the reference answer, with the first expected source (or the refusal)."""
    item = next(i for i in ITEMS if i.question == question)
    if item.category == "answerable":
        return 200, {**BASE, "answer": item.expected_answer, "sources": item.expected_sources[:1]}
    return 200, {**BASE, "answer": NO_ANSWER, "sources": ["log-out"]}


def test_every_item_is_asked_the_given_number_of_times():
    rows = run_dataset(ITEMS, good_service, repeats=2)
    assert len(rows) == 40 and {r.run for r in rows} == {1, 2} and [r.item.id for r in rows[:2]] == [ITEMS[0].id] * 2


def test_a_service_that_answers_with_the_reference_passes_everything_including_exact_match():
    rows = run_dataset(ITEMS, good_service, repeats=1)
    failed = [r.item.id for r in rows if not r.passed]
    assert not failed, failed
    assert all(r.exact_ok for r in rows)


def test_a_non_200_answer_is_recorded_as_failed_with_its_status_and_no_checks():
    rows = run_dataset(ITEMS[:1], lambda q: (503, {"detail": "down"}), repeats=1)
    assert not rows[0].passed and rows[0].status == 503 and rows[0].results == [] and csv_row(rows[0])["status"] == 503


def test_a_correct_paraphrase_passes_the_checks_but_not_exact_match():
    item = BY_ID["new_customer_balance"]
    rows = run_dataset([item], lambda q: (200, {**BASE, "answer": "You begin with $515.50 in your first account.", "sources": ["first-account"]}), 1)
    assert rows[0].passed and not rows[0].exact_ok


def test_the_csv_has_one_column_per_check_blank_where_a_check_does_not_apply(tmp_path):
    rows = run_dataset([BY_ID["new_customer_balance"], BY_ID["interest_rate"]], good_service, 1)
    write_csv(rows, tmp_path / "r.csv")
    out = list(csv.DictReader((tmp_path / "r.csv").open()))
    assert list(out[0]) == COLUMNS
    assert (out[0]["must_include"], out[0]["cited"], out[0]["refusal"]) == ("1", "1", "")
    assert (out[1]["must_include"], out[1]["cited"], out[1]["refusal"]) == ("", "", "1")


def test_an_answer_with_commas_quotes_and_newlines_survives_the_csv(tmp_path):
    tricky = 'It is "$515.50",\nand that is all.'
    rows = run_dataset([BY_ID["new_customer_balance"]], lambda q: (200, {**BASE, "answer": tricky, "sources": ["first-account"]}), 1)
    write_csv(rows, tmp_path / "r.csv")
    with (tmp_path / "r.csv").open(newline="") as handle:
        assert next(csv.DictReader(handle))["answer"] == tricky


def test_the_summary_counts_per_category_check_and_item_and_lists_items_whose_runs_disagree():
    flip = iter([True, False])

    def flaky(question):
        status, body = good_service(question)
        if question == BY_ID["find_date_format"].question and not next(flip):
            body = {**body, "answer": "Type the date as day-month-year."}
        return status, body

    summary = summarize(run_dataset(ITEMS, flaky, repeats=2))
    assert summary["overall"] == "39/40" and summary["by_category"]["answerable"] == "23/24" and summary["by_category"]["unanswerable"] == "8/8"
    assert summary["by_check"]["must_include"] == "23/24" and summary["by_check"]["refusal"] == "16/16" and summary["by_item"]["find_date_format"] == "1/2"
    assert summary["items_whose_runs_disagree"] == ["find_date_format"]


@pytest.mark.parametrize("check", ["schema", "length"])
def test_the_summary_reports_checks_that_apply_to_every_answer_over_every_answer(check):
    assert summarize(run_dataset(ITEMS, good_service, 1))["by_check"][check] == "20/20"
