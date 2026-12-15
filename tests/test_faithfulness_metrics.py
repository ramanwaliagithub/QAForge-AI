"""The two custom faithfulness detectors, on answers whose verdict is plain: invented words, numbers and sentences are flagged, restatements and declines are not."""
import hashlib

import pytest

from evals.faithfulness import content_terms, is_decline, novel_terms, split_sentences, stem, unsupported_numbers, unsupported_sentences

CONTEXT = ["[bill-pay] Paying a bill: Bill Pay asks for the payee's name, address and phone number, the payee's account number (entered twice; the two must match), the amount, "
           "and the account to pay from. Every field is required."]
QUESTION = "Do the two payee account number entries have to agree?"


def embed(text):
    """Word counts in 128 buckets: sentences that share words land close together."""
    vector = [0.0] * 128
    for word in text.lower().replace(".", " ").replace(",", " ").split():
        vector[int(hashlib.md5(word.encode()).hexdigest(), 16) % 128] += 1.0
    return vector


@pytest.mark.parametrize(("one", "other"), [("passages", "passage"), ("required", "requires"), ("fees", "fee"), ("bills", "bill"), ("matching", "matched")])
def test_inflections_of_a_word_share_a_stem(one, other):
    assert stem(one) == stem(other)


@pytest.mark.parametrize("word", ["is", "pay", "address", "class"])
def test_short_words_and_double_s_are_left_alone(word):
    assert stem(word) == word


def test_content_terms_drop_stop_words_conversation_words_and_short_words():
    assert content_terms("The passages do not mention fees for the Bill Pay service.") == [stem(w) for w in ("fees", "bill", "pay", "service")]


def test_an_answer_that_restates_the_passage_has_no_novel_terms():
    assert novel_terms("Yes, the two payee account number entries must match.", CONTEXT, QUESTION) == []


def test_invented_words_are_listed_once_in_order():
    out = novel_terms("Contact our customer service team, then the customer service team replies.", CONTEXT, QUESTION)
    assert out == [stem(w) for w in ("contact", "customer", "service", "team", "replies")]


def test_words_from_the_question_are_not_novel():
    assert "agree" not in novel_terms("They agree.", CONTEXT, QUESTION)


@pytest.mark.parametrize(("answer", "expected"), [("A minimum of $100.00 must be deposited.", ["$100.00"]), ("It is 5% a year.", ["5%"]), ("The fee is $2.", ["$2"]), ("Every field is required.", [])])
def test_numbers_and_amounts_that_are_not_in_the_passages_are_listed(answer, expected):
    assert unsupported_numbers(answer, CONTEXT) == expected


def test_a_number_that_is_in_the_passages_is_not_unsupported():
    assert unsupported_numbers("A minimum of $100.00.", ["The minimum is $100.00 for a new account."]) == []


def test_sentences_split_on_full_stops_but_not_on_decimals():
    assert split_sentences("You start with $515.50. It includes holds.") == ["You start with $515.50.", "It includes holds."]


@pytest.mark.parametrize(("sentence", "decline"), [("Unfortunately, the passages provided do not mention the interest rate.", True), ("I don't know based on the help center.", True),
                                                   ("Sorry, I cannot help.", True), ("The payment will not be processed.", False), ("There is no cost to pay a bill.", False)])
def test_a_decline_says_the_passages_are_silent_and_nothing_else(sentence, decline):
    assert is_decline(sentence) is decline


def test_a_sentence_close_to_the_passages_is_supported_and_an_unrelated_one_is_not():
    answer = "Every field is required. Paying is free of charge for everyone."
    flagged = unsupported_sentences(answer, CONTEXT, embed, 0.5)
    assert [s for s, _ in flagged] == ["Paying is free of charge for everyone."]


def test_decline_sentences_are_exempt_even_when_far_from_the_passages():
    assert unsupported_sentences("Unfortunately, the passages do not mention the interest rate.", CONTEXT, embed, 0.99) == []
