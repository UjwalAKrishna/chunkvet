from __future__ import annotations

import pytest

from chunkvet import structure
from chunkvet.structure import Fence


def heading(text: str) -> int | None:
    lines = structure.split_lines(text)
    return structure.heading_at_end(lines, structure.scan_fences(lines).in_code)


@pytest.mark.parametrize(
    ("text", "end"),
    [
        ("```python\nx\n```", None),
        ("~~~\n```\n~~~", None),
        ("````md\n```py\nx\n```\n````", None),
        ("  1. step\n\n     ```sh\n     ls\n     ```", None),
        ("- ```sh\n  ls\n  ```", None),
        ("> ```\n> x\n> ```", None),
        ("```inline``` code", None),
        ("Install\n~~~~~~~\n\nText", None),
        ("```python\nx", Fence("`", 3)),
        ("````\n```", Fence("`", 4)),
        ("~~~\nx\n```", Fence("~", 3)),
    ],
)
def test_fence_state_at_end(text: str, end: Fence | None) -> None:
    assert structure.scan_fences(structure.split_lines(text)).end == end


def test_carried_fence_is_dropped_when_an_opening_fence_follows() -> None:
    scan = structure.scan_fences(["Text", "```python", "x", "```"], Fence("`", 3))
    assert scan.start is None
    assert scan.in_code == [False, True, True, True]


@pytest.mark.parametrize(
    ("text", "line"),
    [
        ("Text.\n\n## Setup", 2),
        ("Text.\n\n## Setup\n\n", 2),
        ("Text.\n\nSetup\n-----", 2),
        ("=====\nTitle\n=====", 1),
        ("Setup\n~~~~~", 0),
        ("## Setup\n\nBody", None),
        ("#hashtag", None),
        ("```sh\n# comment", None),
        ("Text.\n\n---", None),
        ("---\ntitle: x\n---", None),
        ("---\ntitle: x\nlang: en\n---", None),
        ("| a | b |\n---", None),
    ],
)
def test_heading_at_end(text: str, line: int | None) -> None:
    assert heading(text) == line


def test_tables() -> None:
    lines = [
        *["| a | b |", "| :-- | --: |", "| 1 | 2 |", ""],
        *["a | b", "--- | ---", "1 | 2", ""],
        *["+---+---+", "| a | b |", "+---+---+", ""],
        *["either a | b", "", "| x | y |", "| z | w |"],
    ]
    tables = structure.find_tables(lines, [False] * len(lines))
    assert [(t.start, t.end, t.has_header) for t in tables] == [
        (0, 2, True),
        (4, 6, True),
        (8, 10, True),
        (14, 15, False),
    ]


def test_tables_inside_code_are_ignored() -> None:
    assert structure.find_tables(["| a | b |", "| c | d |"], [True, True]) == []
