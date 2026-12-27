"""Token counters: a dependency-free estimate and an optional exact count."""

from __future__ import annotations

import math
from collections.abc import Callable

TokenCounter = Callable[[str], int]

TOKENIZERS = ("heuristic", "tiktoken")
TIKTOKEN_ENCODING = "cl100k_base"


class TokenizerError(Exception):
    """The requested tokenizer cannot be used."""


def heuristic_count(text: str) -> int:
    """Estimate the token count of ``text``. This is an approximation, not an exact count."""
    return max(math.ceil(len(text) / 4), len(text.split()) * 4 // 3)


def _tiktoken_counter() -> TokenCounter:
    try:
        import tiktoken
    except ImportError as exc:
        raise TokenizerError(
            "the tiktoken tokenizer needs an optional extra: pip install 'chunkvet[tiktoken]'"
        ) from exc
    try:
        encoding = tiktoken.get_encoding(TIKTOKEN_ENCODING)
    except OSError as exc:  # tiktoken downloads the encoding on first use
        raise TokenizerError(f"cannot load the tiktoken encoding: {exc}") from exc

    def count(text: str) -> int:
        return len(encoding.encode(text, disallowed_special=()))

    return count


def get_counter(name: str) -> TokenCounter:
    """Return the token counter called ``name``."""
    if name == "heuristic":
        return heuristic_count
    if name == "tiktoken":
        return _tiktoken_counter()
    raise TokenizerError(f"unknown tokenizer {name!r}, expected one of: {', '.join(TOKENIZERS)}")
