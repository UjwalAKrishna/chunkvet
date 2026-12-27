from __future__ import annotations

import json

import pytest

from chunkvet.loader import Chunk
from chunkvet.report import LintResult, lint, render_human, render_json
from chunkvet.rules import build_context, select_rules
from chunkvet.tokens import heuristic_count


def result(*texts: str, select: list[str] | None = None) -> LintResult:
    chunks = [Chunk(text, "docs/a.md", index, index) for index, text in enumerate(texts)]
    return lint(build_context(chunks, heuristic_count), select_rules(select), "heuristic")


TABLE = ("| a | b |\n| - | - |\n| 1 | 2 |", "| 3 | 4 |\n| 5 | 6 |")


def test_json_report() -> None:
    report = json.loads(render_json(result(*TABLE, select=["CV001"])))
    assert report == {
        "version": 1,
        "summary": {
            "sources": 1,
            "chunks": 2,
            "errors": 1,
            "warnings": 0,
            "tokens": {"min": 13, "median": 16, "max": 20, "tokenizer": "heuristic"},
        },
        "rules": [{"code": "CV001", "name": "split-table", "severity": "error", "count": 1}],
        "findings": [
            {
                "code": "CV001",
                "severity": "error",
                "source": "docs/a.md",
                "chunk": 0,
                "next_chunk": 1,
                "message": "table continues across the boundary",
            }
        ],
    }


def test_human_report_shows_the_cut() -> None:
    lines = render_human(result(*TABLE, select=["CV001"])).splitlines()
    marker = next(i for i, line in enumerate(lines) if "8<" in line)
    assert lines[marker - 1].strip() == "| 1 | 2 |"
    assert lines[marker + 1].strip() == "| 3 | 4 |"
    assert lines[-1] == "1 error, 0 warnings in 2 chunks"


def test_errors_rank_first_and_top_limits_the_preview() -> None:
    long_text = "A complete sentence that is long enough to stand on its own in this test. " * 2
    lint_result = result("The server restarts when the", "file changes. " + long_text, *TABLE)
    report = render_human(lint_result, top=1)
    assert "Worst boundaries (1 of 2)" in report
    assert "table continues" in report
    assert "sentence continues" not in report
    assert "Worst boundaries" not in render_human(lint_result, top=0)


def test_clean_report() -> None:
    text = "A complete sentence that is long enough to stand on its own in this small test case."
    assert render_human(result(text)).endswith("No problems found in 1 chunk")


@pytest.mark.parametrize("width", [60, 100])
def test_lines_fit_the_width(width: int) -> None:
    lint_result = result("start " + "word " * 80 + "tail", "lower " + "word " * 80 + "end.")
    lines = render_human(lint_result, width=width).splitlines()
    assert max(map(len, lines)) <= max(width, len(lines[0]))
    assert any(line.endswith("word tail") for line in lines)


def test_repeated_characters_are_noted() -> None:
    report = render_human(result("It is ready when the light", "when the light turns green."))
    assert "(14 characters repeated)" in report


def test_colour_and_control_characters() -> None:
    lint_result = result("Escape \x1b[31mred when the", "file changes.")
    assert "\x1b" not in render_human(lint_result)
    colored = render_human(lint_result, color=True)
    assert "\x1b[1m" in colored
    assert "\x1b[31m" not in colored
