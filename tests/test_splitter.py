from __future__ import annotations

import pytest

from chunkvet.splitter import split_text


def test_short_text_is_one_chunk() -> None:
    assert split_text("  hello world\n") == ["hello world"]


@pytest.mark.parametrize("text", ["", " \n\n\t "])
def test_blank_text_has_no_chunks(text: str) -> None:
    assert split_text(text) == []


def test_prefers_paragraph_breaks() -> None:
    first, second = "a" * 30, "b" * 30
    assert split_text(f"{first}\n\n{second}", 40, 0) == [first, second]


def test_falls_back_to_lines_sentences_and_words() -> None:
    assert split_text("aaaa aaaa\nbbbb bbbb", 12, 0) == ["aaaa aaaa", "bbbb bbbb"]
    assert split_text("One two. Three four.", 12, 0) == ["One two.", "Three four."]
    assert split_text("alpha beta gamma", 11, 0) == ["alpha beta", "gamma"]


def test_hard_cut_with_overlap() -> None:
    assert split_text("abcdefghij", 4, 1) == ["abcd", "defg", "ghij"]


def test_overlap_repeats_whole_pieces() -> None:
    assert split_text("one two three four", 10, 5) == ["one two", "two three", "four"]


@pytest.mark.parametrize("size", [1, 7, 50, 333])
def test_no_chunk_exceeds_the_size_and_no_word_is_lost(size: int) -> None:
    text = "Some words here. Größe matters, 東京 too.\n\n" * 20 + "x" * 400
    chunks = split_text(text, size, 0)
    assert max(map(len, chunks)) <= size
    assert "".join("".join(chunks).split()) == "".join(text.split())


@pytest.mark.parametrize(("size", "overlap"), [(0, 0), (10, 10), (10, -1)])
def test_invalid_settings(size: int, overlap: int) -> None:
    with pytest.raises(ValueError):
        split_text("text", size, overlap)
