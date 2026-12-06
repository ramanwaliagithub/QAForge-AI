"""The promptfoo export: the cases mirror the dataset, the prompt mirrors the service, and the JavaScript assertions mean the same as the Python checks (verified with node)."""
import json
import shutil
import subprocess

import pytest

from evals.checks import length, refusal, regex_all
from evals.golden import load_dataset
from rag_app.knowledge_base import load_passages
from rag_app.service import NO_ANSWER, PROMPT
from scripts.export_promptfoo import assertions, build_tests, length_js, passages_text, prompt_template

ITEMS = {i.id: i for i in load_dataset()}
PASSAGES = {p.id: p for p in load_passages()}


def fake_retrieve(question):
    return [PASSAGES["open-account"], PASSAGES["first-account"]]


def test_there_is_one_test_per_item_with_its_question_passages_and_metadata():
    tests = build_tests(list(ITEMS.values()), fake_retrieve)
    assert len(tests) == 20 and [t["metadata"]["item_id"] for t in tests] == list(ITEMS)
    first = tests[0]
    assert first["vars"]["question"] == ITEMS[first["metadata"]["item_id"]].question and first["vars"]["passages"].startswith("[open-account] ")
    assert first["description"] == "min_savings_deposit (answerable, easy)"


def test_the_passages_block_is_exactly_what_the_service_puts_in_its_prompt():
    hits = [PASSAGES["transfer"], PASSAGES["loan"]]
    assert passages_text(hits) == f"[transfer] {PASSAGES['transfer'].title}: {PASSAGES['transfer'].text}\n[loan] {PASSAGES['loan'].title}: {PASSAGES['loan'].text}"


def test_the_prompt_template_is_the_services_prompt_with_the_refusal_filled_in_and_nunjucks_variables():
    text = prompt_template()
    assert NO_ANSWER in text and "{{passages}}" in text and "{{question}}" in text and "{no_answer}" not in text
    assert text == PROMPT.replace("{no_answer}", NO_ANSWER).replace("{passages}", "{{passages}}").replace("{question}", "{{question}}") + "\n"


def test_an_answerable_item_gets_length_and_one_assertion_per_pattern_and_a_refusal_item_gets_length_and_the_refusal():
    assert [a["metric"] for a in assertions(ITEMS["registration_details"])] == ["length"] + ["must_include"] * 6
    assert [a["metric"] for a in assertions(ITEMS["interest_rate"])] == ["length", "refusal"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_javascript_assertions_agree_with_the_python_checks_on_the_same_outputs():
    outputs = [NO_ANSWER, "  " + NO_ANSWER.upper() + "  ", NO_ANSWER + " But it is probably 2%.", "A minimum of $100.00 must be deposited into the new account.",
               "You start with $515.50. That is all. Really. Truly.", "x" * 601, "", "Yes, your first account is created. The balance is $515.50.",
               "I don" + chr(0x2019) + "t know based on the help center."]
    runner = ("const cases = JSON.parse(process.argv[1]); const out = cases.map(c => c.code.map(code => "
              "new Function('output', code)(c.output))); console.log(JSON.stringify(out));")
    for item_id in ("min_savings_deposit", "new_customer_balance", "update_password", "interest_rate"):
        item = ITEMS[item_id]
        codes = [a["value"] for a in assertions(item)]
        cases = [{"output": o, "code": codes} for o in outputs]
        js = json.loads(subprocess.run(["node", "-e", runner, json.dumps(cases)], capture_output=True, text=True, check=True).stdout)
        for output, verdicts in zip(outputs, js, strict=True):
            expected = [length(output).passed] + ([regex_all(output, [p]).passed for p in item.must_include] if item.category == "answerable" else [refusal(output).passed])
            assert verdicts == expected, f"{item_id}: {output!r}: js {verdicts}, python {expected}"


def test_the_length_assertion_states_the_same_limits_as_the_python_check():
    assert "600" in length_js() and "n <= 3" in length_js()


def test_the_committed_export_is_up_to_date_with_the_dataset_and_the_service():
    """tests.yaml and prompts/v1.txt are generated: if the dataset or the service prompt changed, they must be regenerated."""
    import yaml

    from scripts.export_promptfoo import ROOT

    folder = ROOT / "evals" / "promptfoo"
    committed = yaml.safe_load((folder / "tests.yaml").read_text())
    assert [(t["metadata"]["item_id"], t["vars"]["question"]) for t in committed] == [(i.id, i.question) for i in ITEMS.values()]
    assert [t["assert"] for t in committed] == [assertions(i) for i in ITEMS.values()]
    assert (folder / "prompts" / "v1.txt").read_text() == prompt_template()
