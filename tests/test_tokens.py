from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from chunkvet.tokens import TokenizerError, get_counter, heuristic_count


@pytest.mark.parametrize(
    ("text", "expected"),
    [("", 0), ("abcd", 1), ("abcde", 2), ("a b c d e f", 8), ("x" * 400, 100)],
)
def test_heuristic_count(text: str, expected: int) -> None:
    assert heuristic_count(text) == expected


def test_unknown_tokenizer() -> None:
    with pytest.raises(TokenizerError, match="unknown tokenizer"):
        get_counter("nope")


def test_missing_tiktoken_names_the_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "tiktoken", None)
    with pytest.raises(TokenizerError, match=r"chunkvet\[tiktoken\]"):
        get_counter("tiktoken")


def test_tiktoken_counter_allows_special_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    def encode(text: str, disallowed_special: tuple[str, ...]) -> list[str]:
        assert disallowed_special == ()
        return text.split()

    fake = SimpleNamespace(get_encoding=lambda name: SimpleNamespace(encode=encode))
    monkeypatch.setitem(sys.modules, "tiktoken", fake)
    assert get_counter("tiktoken")("one <|endoftext|> three") == 3


def test_tiktoken_download_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(name: str) -> None:
        raise ConnectionError("offline")

    monkeypatch.setitem(sys.modules, "tiktoken", SimpleNamespace(get_encoding=fail))
    with pytest.raises(TokenizerError, match="offline"):
        get_counter("tiktoken")
