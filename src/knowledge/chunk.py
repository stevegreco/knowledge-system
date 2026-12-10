"""Split parsed text into chunks: first on headings, then by size."""

import re
from dataclasses import dataclass

from knowledge.config import CHUNK_TOKENS, MODEL_MAX_TOKENS, OVERLAP_TOKENS
from knowledge.embed import token_spans
from knowledge.parse import FENCE

SPECIAL_TOKENS = 2  # the model adds one at each end


@dataclass
class Chunk:
    section_path: str  # "Title > Section > Subsection"
    text: str

    @property
    def embedding_text(self) -> str:
        """What the model sees. The path gives a short chunk its context."""
        return f"{self.section_path}\n{self.text}"


def chunk_document(title: str, text: str) -> list[Chunk]:
    chunks = []
    for path, body in sections(title, text):
        room = MODEL_MAX_TOKENS - SPECIAL_TOKENS - len(token_spans(path))
        chunks += [Chunk(path, piece) for piece in split_by_size(body, min(CHUNK_TOKENS, room))]
    return chunks


def sections(title: str, text: str) -> list[tuple[str, str]]:
    """(section path, body) for every heading that has text directly under it."""
    found, body, in_code = [], [], False
    headings: list[tuple[int, str]] = []  # the headings we are currently inside

    def close():
        if content := "\n".join(body).strip():
            found.append((" > ".join([title] + [h for _, h in headings]), content))
        body.clear()

    for line in text.split("\n"):
        if FENCE.match(line):
            in_code = not in_code
        heading = None if in_code else re.match(r"(#{1,6})\s+(.+)", line)
        if not heading:
            body.append(line)
            continue
        close()
        level = len(heading[1])
        # A new heading ends every open heading at its level or deeper.
        headings = [h for h in headings if h[0] < level]
        headings.append((level, heading[2].strip("#*_ ")))
    close()
    return found


def split_by_size(text: str, limit: int) -> list[str]:
    """Pack sentences and lines into pieces of up to `limit` tokens.

    Each piece starts with the last OVERLAP_TOKENS or so of the one before it,
    so a fact on the boundary is whole in at least one of them.
    """
    pieces: list[str] = []
    current: list[tuple[str, int]] = []  # (unit, token count)
    for unit, size in units(text, limit):
        if current and sum(n for _, n in current) + size > limit:
            pieces.append("".join(u for u, _ in current).strip())
            # Keep the tail for overlap, as long as the new unit still fits.
            while current and sum(n for _, n in current) > min(OVERLAP_TOKENS, limit - size):
                current.pop(0)
        current.append((unit, size))
    if current:
        pieces.append("".join(u for u, _ in current).strip())
    return [p for p in pieces if p]


def units(text: str, limit: int) -> list[tuple[str, int]]:
    """Sentences and lines, each with its trailing whitespace. Oversized ones are cut."""
    result = []
    for unit in re.findall(r".+?(?:[.!?]\s+|\n+|$)", text, re.S):
        spans = token_spans(unit)
        starts = [0] + [spans[i][0] for i in range(limit, len(spans), limit)] + [len(unit)]
        for n, (a, b) in enumerate(zip(starts, starts[1:])):
            result.append((unit[a:b], min(limit, len(spans) - n * limit)))
    return result
