"""Lint text chunks for broken structure before you embed them."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from chunkvet.loader import LoadError, chunks_from_records
from chunkvet.report import Report, build_report, lint
from chunkvet.rules import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_MIN_TOKENS,
    RuleSelectionError,
    build_context,
    select_rules,
)
from chunkvet.tokens import TokenizerError, get_counter

__version__ = "1.0.0"

__all__ = [
    "LoadError",
    "Report",
    "RuleSelectionError",
    "TokenizerError",
    "__version__",
    "lint_chunks",
]


def lint_chunks(
    chunks: Iterable[str | Mapping[str, object]],
    *,
    text_key: str | None = None,
    source_key: str | None = None,
    min_tokens: int = DEFAULT_MIN_TOKENS,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    tokenizer: str = "heuristic",
    select: Iterable[str] | None = None,
    ignore: Iterable[str] | None = None,
) -> Report:
    """Lint chunks given in split order and return the same structure as ``chunkvet --json``.

    Each chunk is a string or a mapping with the keys a chunks file may use. Chunks without a
    source are treated as one document called ``chunks``.
    """
    records = ((f"chunk {index}", chunk) for index, chunk in enumerate(chunks))
    loaded = chunks_from_records(
        records, text_key=text_key, source_key=source_key, default_source="chunks"
    )
    rules = select_rules(select, ignore)
    context = build_context(loaded, get_counter(tokenizer), min_tokens, max_tokens)
    return build_report(lint(context, rules, tokenizer))
