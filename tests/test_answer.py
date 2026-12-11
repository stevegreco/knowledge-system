"""The parts around the model, with a stand-in for Claude. No API calls."""

import pytest
from conftest import claude_saying

from knowledge.answer import Draft, answer, build_prompt, check_citations
from knowledge.claude import ServiceError
from knowledge.search import Hit

HITS = [Hit(7, 0.1, "company", "a.md", "A", "markdown", "A > Apples", "Apples are red.", False), Hit(9, 0.2, "company", "b.md", "B", "markdown", "B > Pears", "Pears are green.", False)]


def test_prompt_numbers_the_sources_from_one():
    prompt = build_prompt("What color?", HITS)
    assert '<source number="1" catalog="company" section="A > Apples">\nApples are red.' in prompt
    assert '<source number="2" catalog="company" section="B > Pears">' in prompt
    assert prompt.endswith("<question>What color?</question>")


def test_citations_are_split_into_real_and_made_up():
    assert check_citations("Red [1][2]. Red again [1]. Blue [3], [0].", 2) == ([1, 2], [0, 3])


def test_answer_keeps_a_refusal():
    result = answer("What is kiwi?", HITS, claude_saying(Draft(answered=False, answer="Kiwis aren't covered.").model_dump_json()))
    assert not result.answered and result.citations == []


def test_incomplete_reply_is_an_error():
    with pytest.raises(ServiceError, match="refusal"):
        answer("What color?", HITS, claude_saying("", "refusal"))


def test_a_reply_in_the_wrong_shape_is_an_error():
    with pytest.raises(ServiceError, match="shape"):
        answer("What color?", HITS, claude_saying('{"answered": true}'))


def test_prompt_marks_a_replaced_concept():
    old = Hit(3, 0.1, "ietf-rfcs", "old.md", "TLS 1.2", "markdown", "TLS 1.2", "TLS 1.2.", False,
              {"type": "RFC", "status": "deprecated", "sources": [], "superseded_by": {"path": "new.md", "title": "TLS 1.3"}})
    assert '<source number="1" catalog="ietf-rfcs" section="TLS 1.2" replaced_by="TLS 1.3">' in build_prompt("Which?", [old])
