from __future__ import annotations

import pytest

import chunkvet
from chunkvet import lint_chunks
from chunkvet.rules import RULES, RuleSelectionError, find_overlap, select_rules
from chunkvet.splitter import split_text

HEADER = "| Plan | Price |\n| :--- | ----: |\n"


def run(code: str, *chunks: str, **options: int) -> list[tuple[object, object]]:
    """Run one rule and return ``(chunk, next_chunk)`` pairs."""
    report = lint_chunks(chunks, select=[code], **options)  # type: ignore[arg-type]
    return [(f["chunk"], f.get("next_chunk")) for f in report["findings"]]


# CV001


@pytest.mark.parametrize(
    "chunks",
    [
        (HEADER + "| Free | 0 |", "| Pro | 29 |\n| Team | 99 |\n\nPrices exclude tax."),
        (HEADER.replace("\n", "\r\n") + "| Free | 0 |\r\n", "| Pro | 29 |\r\n"),
        ("| Plan | Price |", "| :--- | ----: |\n| Free | 0 |"),
        (HEADER + "| Free | 0 |\n| Pro |", "29 |\n| Team | 99 |"),
        ("Plan | Price\n--- | ---\nFree | 0", "Pro | 29\nTeam | 99"),
        (HEADER + "| Größe | 東京 |", "| Überblick | 大阪 |"),
        (HEADER + "| Free plan | 0 |\n| Pro plan | 29 |", "| Pro plan | 29 |\n| Team | 99 |"),
    ],
)
def test_split_table(chunks: tuple[str, ...]) -> None:
    assert run("CV001", *chunks) == [(0, 1)]


def test_table_over_three_chunks_is_reported_once_per_cut() -> None:
    rows = "| Pro | 29 |\n| Team | 99 |"
    assert run("CV001", HEADER + "| Free | 0 |", rows, rows + "\n\nEnd.") == [(0, 1), (1, 2)]


def test_table_rows_without_header() -> None:
    assert run("CV001", "Prices:\n\n| Pro | 29 |\n| Team | 99 |\n\nEnd.") == [(0, None)]


@pytest.mark.parametrize(
    "chunks",
    [
        (HEADER + "| Free | 0 |", "Prices exclude tax."),
        # Splitters that repeat the header keep every chunk readable.
        (HEADER + "| Free | 0 |", HEADER + "| Pro | 29 |"),
        ("Use a | b to pipe.", "Or c | d instead."),
        ("The norm |x| is", "|y| is the other norm."),
        ("```\n| a | b |", "| c | d |\n```"),
        ("+---+---+\n| a | b |\n+---+---+\n| c | d |\n+---+---+",),
        ("| line block\n| in reStructuredText",),
        (HEADER,),
        ("",),
    ],
)
def test_intact_table(chunks: tuple[str, ...]) -> None:
    assert run("CV001", *chunks) == []


# CV002


@pytest.mark.parametrize("fence", ["```", "~~~", "````"])
def test_split_code_fence(fence: str) -> None:
    chunks = (f"Run:\n\n{fence}python\ndef f():", f"    return 1\n{fence}\n\nDone.")
    assert run("CV002", *chunks) == [(0, 1), (1, None)]


def test_split_code_fence_even_count() -> None:
    middle = "    return 1\n```\n\nThen:\n\n```python\ndef g():"
    chunks = ("```python\ndef f():", middle, "    return 2\n```")
    assert run("CV002", *chunks) == [(0, 1), (1, 2), (2, None)]


def test_middle_of_a_long_block_is_not_reported() -> None:
    assert run("CV002", "```\none", "two", "three\n```") == [(0, 1), (2, None)]


def test_unclosed_fence_in_a_single_chunk() -> None:
    assert run("CV002", "```\r\ncode") == [(0, None)]


@pytest.mark.parametrize(
    "chunks",
    [
        ("```python\nx = 1\n```", "```python\ny = 2\n```"),
        ("````md\n```python\nx\n```\n````",),
        ("~~~\n```\n~~~",),
        ("Use ```x``` inline.",),
        ("Title\n~~~~~\n\nreStructuredText body.",),
        ("```\r\nx\r\n```\r\n",),
    ],
)
def test_balanced_code_fence(chunks: tuple[str, ...]) -> None:
    assert run("CV002", *chunks) == []


def test_overlap_that_starts_inside_a_block() -> None:
    chunks = ("```python\nvalue = compute()\n```", "value = compute()\n```\n\nText.")
    assert run("CV002", *chunks) == [(1, None)]


# CV003


@pytest.mark.parametrize(
    "chunks",
    [
        ("Intro text.\n\n## Refunds", "Refunds take five days."),
        ("Intro text.\r\n\r\n## Refunds\r\n", "Refunds take five days."),
        ("# Guide\n\n## Refunds", "Refunds take five days."),
        ("Intro text.\n\nRefunds\n-------", "Refunds take five days."),
        ("Intro.\n\n## 返金について", "返金には五日かかります。"),
    ],
)
def test_orphan_heading(chunks: tuple[str, ...]) -> None:
    assert run("CV003", *chunks) == [(0, 1)]


def test_only_headings_in_a_single_chunk() -> None:
    report = lint_chunks(["# Guide\n\n## Setup"], select=["CV003"])
    assert report["findings"][0]["message"] == "chunk holds only headings"
    assert "next_chunk" not in report["findings"][0]


@pytest.mark.parametrize(
    "chunks",
    [
        ("## Refunds\n\nRefunds take five days.", "## Returns\n\nSend it back."),
        ("```sh\nls\n# list files", "pwd\n```"),
        # The middle chunk holds no fence, but it is still code.
        ("```sh\nls", "cd x\n# list files", "pwd\n```"),
        ("Tagged #release", "Next."),
        ("Text.\n\n---", "More."),
        # Overlap repeats the heading together with its body.
        ("Intro text.\n\n## Refund policy", "## Refund policy\n\nRefunds take five days."),
        ("",),
    ],
)
def test_heading_with_body(chunks: tuple[str, ...]) -> None:
    assert run("CV003", *chunks) == []


# CV004


@pytest.mark.parametrize(
    "chunks",
    [
        ("The server restarts when the", "configuration file changes."),
        ("The server restarts when the \r\n", "configuration file changes."),
        ("The server is config", "ured by a file."),
        ("Das Gerät startet, sobald die", "überprüfte Datei geladen ist."),
        ("Restart the server when the", "Restart the server when the file changes."),
        ("See the *migration", "guide* for details."),
    ],
)
def test_mid_sentence(chunks: tuple[str, ...]) -> None:
    assert run("CV004", *chunks) == [(0, 1)]


@pytest.mark.parametrize(
    "chunks",
    [
        ("It restarts.", "configuration is optional."),
        ('He said "stop."', "then he left."),
        ("It restarts (**always**.)", "npm is required."),
        ("Really\u2026", "yes."),
        ("これは文です。", "abc"),
        ("The server restarts when the", "Configuration file changes."),
        ("- first item\n- second item", "third item"),
        ("- first item that\n  wraps over lines", "and goes on"),
        ("```\nfoo", "bar\n```"),
        ("```\nfoo", "bar", "baz\n```"),
        (HEADER + "| Free | 0 |", "next | 1 |"),
        ("Intro.\n\n## setup", "run the installer."),
        ("Some text\n\n", "npm install comes next."),
        ("<Tabs>", "text in a tab."),
        ("Text without a stop", "Text without a stop\n\nnpm comes next."),
        ("single chunk without a stop",),
        ("", ""),
    ],
)
def test_complete_sentence(chunks: tuple[str, ...]) -> None:
    assert run("CV004", *chunks) == []


# CV005 and CV006


def test_tiny_chunk() -> None:
    assert run("CV005", "Too short.", "word " * 40) == [(0, None)]
    assert run("CV005", "Too short.", min_tokens=3) == []
    assert run("CV005", "  \n") == []


def test_tiny_chunk_boundary_is_exclusive() -> None:
    assert run("CV005", "x" * 80) == []
    assert run("CV005", "x" * 76) == [(0, None)]


def test_oversize_chunk() -> None:
    assert run("CV006", "x" * 2049) == [(0, None)]
    assert run("CV006", "x" * 2048) == []
    assert run("CV006", "x" * 2049, max_tokens=513) == []


# CV007


def overlapping(size: int) -> list[str]:
    words = [f"word{n:03d}" for n in range(60)]
    return [" ".join(words[start : start + 10 + size]) for start in (0, 10, 20, 30)]


def test_overlap_above_half() -> None:
    assert run("CV007", *overlapping(12)) == [(0, 1), (1, 2), (2, 3)]


def test_missing_overlap() -> None:
    assert run("CV007", *overlapping(3), "Unrelated closing text.") == [(3, 4)]


@pytest.mark.parametrize(
    "chunks",
    [
        overlapping(3),
        [*overlapping(3), "## New section\n\nUnrelated text."],
        ["First chunk.", "Second chunk.", "Third chunk."],
        # One overlapping boundary out of two does not make overlap the norm.
        ["alpha beta gamma delta", "gamma delta epsilon zeta eta theta", "Other text."],
        ["| a | b |", "|"],
        ["Same text here.", "Same text here."],
        ["Only one."],
        ["", "", ""],
    ],
)
def test_normal_overlap(chunks: list[str]) -> None:
    assert run("CV007", *chunks) == []


@pytest.mark.parametrize(
    ("previous", "following", "size"),
    [
        ("one two three", "two three four", 9),
        ("one two \n", " two three", 3),
        ("abc", "xyz", 0),
        ("", "abc", 0),
        ("x" * 3000, "x" * 3000, 2000),
    ],
)
def test_find_overlap(previous: str, following: str, size: int) -> None:
    assert find_overlap(previous, following) == size


# CV008


def test_empty_and_duplicate() -> None:
    assert run("CV008", "Text.", " \r\n\t", "Other.", "Text.") == [(1, None), (3, None)]


def test_duplicate_in_another_source() -> None:
    chunks = [{"text": "Same.", "source": "z.md"}, {"text": "Same.", "source": "a.md"}]
    [finding] = lint_chunks(chunks, select=["CV008"])["findings"]
    assert finding["source"] == "a.md"
    assert finding["message"] == "exact duplicate of chunk 0 of z.md"


def test_distinct_chunks() -> None:
    assert run("CV008", "Text.", "text.", "Text. ") == []


# Engine


def test_boundaries_stay_inside_a_source() -> None:
    chunks = [
        {"text": "The server restarts when the", "source": "a.md"},
        {"text": "configuration changes.", "source": "b.md"},
    ]
    assert lint_chunks(chunks, select=["CV004"])["findings"] == []


def test_interleaved_sources_are_grouped() -> None:
    chunks = [
        {"text": "The server restarts when the", "source": "a.md"},
        {"text": "Other text.", "source": "b.md"},
        {"text": "configuration changes.", "source": "a.md"},
    ]
    [finding] = lint_chunks(chunks, select=["CV004"])["findings"]
    assert (finding["chunk"], finding.get("next_chunk")) == (0, 2)


def test_findings_are_ordered_by_source_then_chunk() -> None:
    chunks = [{"text": "x", "source": s} for s in ("b", "a", "b", "a")]
    found = lint_chunks(chunks, select=["CV005", "CV008"])["findings"]
    assert [(f["source"], f["chunk"], f["code"]) for f in found] == [
        ("a", 1, "CV005"),
        ("a", 1, "CV008"),
        ("a", 3, "CV005"),
        ("a", 3, "CV008"),
        ("b", 0, "CV005"),
        ("b", 2, "CV005"),
        ("b", 2, "CV008"),
    ]


def test_empty_input() -> None:
    report = lint_chunks([])
    assert report["findings"] == []
    assert report["summary"]["chunks"] == 0


def test_select_rules() -> None:
    assert [r.code for r in select_rules()] == [r.code for r in RULES]
    assert [r.code for r in select_rules(["cv002", "CV001"], ["CV002"])] == ["CV001"]
    with pytest.raises(RuleSelectionError, match="CV999"):
        select_rules(["CV999"])
    with pytest.raises(RuleSelectionError, match="no rules left"):
        select_rules(["CV001"], ["CV001"])


def test_clean_prose_from_the_builtin_splitter_has_no_errors() -> None:
    paragraph = "The service reads its settings at startup. It checks each value. It then runs.\n\n"
    chunks = split_text(paragraph * 40, 500, 100)
    assert lint_chunks(chunks, ignore=["CV007", "CV008"])["findings"] == []


def test_version_matches_the_package_metadata() -> None:
    from importlib.metadata import version

    assert version("chunkvet") == chunkvet.__version__
