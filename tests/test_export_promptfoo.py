"""The promptfoo export: the cases mirror the dataset, the prompt mirrors the service, and the JavaScript assertions mean the same as the Python checks (verified with node)."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from evals.checks import length, refusal, regex_all
from evals.golden import load_dataset
from rag_app.knowledge_base import load_passages
from rag_app.service import NO_ANSWER, PROMPT
from scripts.export_promptfoo import YES_NO_RULE, assertions, build_tests, length_js, passages_text, prompt_template, prompt_template_v2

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


PROMPTFOO_DIR = Path(__file__).resolve().parent.parent / "evals" / "promptfoo"


@pytest.mark.skipif(shutil.which("node") is None or not (PROMPTFOO_DIR / "node_modules").is_dir(), reason="node or the promptfoo install (npm install in evals/promptfoo) is missing")
def test_the_assertions_give_the_same_verdicts_in_the_real_promptfoo_engine_as_the_python_checks(tmp_path):
    """Run promptfoo itself with its `echo` provider (the output is the prompt), so what is checked is promptfoo's reading of the assertions, not mine."""
    outputs = [NO_ANSWER, "  " + NO_ANSWER.upper() + "  ", NO_ANSWER + " But it is probably 2%.", "A minimum of $100.00 must be deposited into the new account.",
               "You start with $515.50. That is all. Really. Truly.", "x" * 601, "Yes, your first account is created. The balance is $515.50.",
               "I don" + chr(0x2019) + "t know based on the help center."]
    item_ids = ("min_savings_deposit", "new_customer_balance", "update_password", "interest_rate")
    tests = [{"vars": {"out": o}, "assert": assertions(ITEMS[i]), "metadata": {"item": i, "n": n}} for i in item_ids for n, o in enumerate(outputs)]
    (tmp_path / "config.json").write_text(json.dumps({"providers": ["echo"], "prompts": ["{{out}}"], "tests": tests}))
    run = subprocess.run(["npx", "promptfoo", "eval", "-c", str(tmp_path / "config.json"), "--no-cache", "--no-write", "--no-progress-bar", "-o", str(tmp_path / "out.json")],
                   cwd=PROMPTFOO_DIR, check=False, capture_output=True, text=True, env={**os.environ, "PROMPTFOO_DISABLE_TELEMETRY": "1", "PROMPTFOO_DISABLE_UPDATE": "1"})
    assert run.returncode in (0, 100), run.stderr[-500:]  # promptfoo exits 100 when any test fails, which many of these should
    results = json.loads((tmp_path / "out.json").read_text())["results"]["results"]
    assert len(results) == len(tests)
    for result in results:
        item, n = ITEMS[result["testCase"]["metadata"]["item"]], result["testCase"]["metadata"]["n"]
        output = outputs[n]
        expected = [length(output).passed] + ([regex_all(output, [p]).passed for p in item.must_include] if item.category == "answerable" else [refusal(output).passed])
        assert [c["pass"] for c in result["gradingResult"]["componentResults"]] == expected, f"{item.id}: {output!r}"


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


def test_prompt_v2_is_v1_with_exactly_one_rule_added_before_the_length_instruction():
    v1, v2 = prompt_template(), prompt_template_v2()
    assert v2 != v1 and v2.replace(YES_NO_RULE, "", 1) == v1
    assert v2.index(YES_NO_RULE) < v2.index("Keep the answer to one to three sentences.") and "{{passages}}" in v2 and "{{question}}" in v2


def test_the_committed_prompts_are_the_generated_ones():
    from scripts.export_promptfoo import ROOT

    assert (ROOT / "evals" / "promptfoo" / "prompts" / "v2.txt").read_text() == prompt_template_v2()
