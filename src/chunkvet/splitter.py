"""Built-in recursive character splitter, a stand-in for a typical size-based splitter."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterator

SEPARATORS = ("\n\n", "\n", ". ", " ")


def split_text(text: str, chunk_size: int = 1000, chunk_overlap: int = 100) -> list[str]:
    """Split ``text`` into stripped chunks of at most ``chunk_size`` characters.

    Overlap is built from whole pieces (paragraphs, lines, sentences or words), so it is at most
    ``chunk_overlap`` characters and is zero when the last piece is longer than that. This matches
    how common recursive splitters behave.
    """
    if chunk_size < 1:
        raise ValueError("chunk size must be at least 1")
    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("chunk overlap must be at least 0 and smaller than the chunk size")

    chunks: list[str] = []
    window: deque[str] = deque()
    length = 0
    for piece in _pieces(text, chunk_size, SEPARATORS):
        if length + len(piece) > chunk_size:
            chunks.append("".join(window).strip())
            while window and (length > chunk_overlap or length + len(piece) > chunk_size):
                length -= len(window.popleft())
        window.append(piece)
        length += len(piece)
    chunks.append("".join(window).strip())
    return [chunk for chunk in chunks if chunk]


def _pieces(text: str, chunk_size: int, separators: tuple[str, ...]) -> Iterator[str]:
    """Yield pieces no longer than ``chunk_size`` that concatenate back to ``text``."""
    if len(text) <= chunk_size:
        if text:
            yield text
        return
    if not separators:
        # Hard cut: single characters let the caller fill chunks and overlap exactly.
        yield from text
        return
    separator, *rest = separators
    parts = text.split(separator)
    for position, part in enumerate(parts):
        piece = part if position == len(parts) - 1 else part + separator
        yield from _pieces(piece, chunk_size, tuple(rest))
