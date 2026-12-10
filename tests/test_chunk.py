from knowledge.chunk import chunk_document
from knowledge.config import CHUNK_TOKENS, MODEL_MAX_TOKENS
from knowledge.embed import token_spans


def test_sections_become_paths():
    chunks = chunk_document("Doc", "Intro.\n## A\nOne.\n### B\nTwo.\n## C\n```\n# not a heading\n```")
    assert [c.section_path for c in chunks] == ["Doc", "Doc > A", "Doc > A > B", "Doc > C"]


def test_long_section_is_split_with_overlap():
    text = " ".join(f"Sentence number {i} says something." for i in range(300))
    chunks = chunk_document("Doc", text)
    assert len(chunks) > 1
    assert all(len(token_spans(c.text)) <= CHUNK_TOKENS for c in chunks)
    for before, after in zip(chunks, chunks[1:]):
        first_sentence = after.text.split(". ")[0]
        assert first_sentence in before.text


def test_nothing_exceeds_the_model_limit():
    long_heading = "word " * 200
    chunks = chunk_document("Doc", f"## {long_heading}\n" + "x1y2" * 3000)  # one giant "word"
    assert all(len(token_spans(c.embedding_text)) + 2 <= MODEL_MAX_TOKENS for c in chunks)
