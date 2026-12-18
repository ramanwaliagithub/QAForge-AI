"""The frozen paraphrases: every one belongs to a golden item, differs from it, and nothing has been added without being read."""
import json

from evals.golden import load_dataset
from evals.paraphrase import MIN_SIMILARITY, ROOT, load_paraphrases

ITEMS = {i.id: i for i in load_dataset()}
PARAPHRASES = load_paraphrases()
REVIEW = json.loads((ROOT / "reports/day32/paraphrases-review.json").read_text())


def _norm(text):
    return " ".join(text.lower().split())


def test_every_paraphrase_belongs_to_a_golden_item_and_differs_from_its_question():
    assert all(p["item_id"] in ITEMS for p in PARAPHRASES)
    assert all(_norm(p["text"]) != _norm(ITEMS[p["item_id"]].question) for p in PARAPHRASES)


def test_no_paraphrase_is_repeated_and_all_are_close_to_their_question_by_embedding():
    texts = [_norm(p["text"]) for p in PARAPHRASES]
    assert len(texts) == len(set(texts)) and all(p["similarity"] >= MIN_SIMILARITY for p in PARAPHRASES)


def test_the_review_record_accounts_for_every_candidate_and_gives_a_reason_for_each_drop():
    candidates = len(PARAPHRASES) + len(REVIEW["dropped"])
    assert candidates == 80 and REVIEW["kept"] == len(PARAPHRASES) == 71
    assert all(d["why"] and d["decision"] in ("dropped by code", "dropped by reviewer") for d in REVIEW["dropped"])


def test_nothing_the_review_dropped_is_in_the_frozen_file():
    frozen = {p["text"] for p in PARAPHRASES}
    assert not [d["text"] for d in REVIEW["dropped"] if d["text"] in frozen]


def test_the_item_whose_every_rewrite_drifted_is_left_without_paraphrases_rather_than_with_bad_ones():
    covered = {p["item_id"] for p in PARAPHRASES}
    assert "open_and_fund" not in covered and len(covered) == 19


def test_every_other_item_has_at_least_two_paraphrases():
    for item_id in ITEMS:
        if item_id != "open_and_fund":
            assert sum(p["item_id"] == item_id for p in PARAPHRASES) >= 2, item_id
