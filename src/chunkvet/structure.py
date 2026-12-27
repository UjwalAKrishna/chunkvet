"""Line-level Markdown structure helpers used by the rules. Everything here is pure."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import NamedTuple

_NEWLINE = re.compile(r"\r\n|\r|\n")
# Fences may be indented inside list items, quoted, or sit right after a list marker.
_FENCE = re.compile(r"^[\s>]*(?:(?:[-*+]|\d+[.)])\s+)?(`{3,}|~{3,})(.*)$")
_ATX_HEADING = re.compile(r"^ {0,3}#{1,6}[ \t]+\S")
_UNDERLINE = re.compile(r"^(=|-|~|\^)\1{2,}$")
_LIST_ITEM = re.compile(r"^\s*(?:>\s*)*(?:[-*+]|\d+[.)])\s+")
_SEPARATOR_ROW = re.compile(r"^\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?$")
_GRID_BORDER = re.compile(r"^\+(?:[-=:]+\+)+$")


class Fence(NamedTuple):
    """An open fenced code block."""

    char: str
    length: int


class FenceScan(NamedTuple):
    """Fence state of one chunk."""

    in_code: list[bool]
    start: Fence | None
    end: Fence | None
    markers: int


class TableRun(NamedTuple):
    """Consecutive table lines, ``start`` to ``end`` inclusive."""

    start: int
    end: int
    has_header: bool
    outer_pipes: bool


def split_lines(text: str) -> list[str]:
    """Split on LF, CRLF and CR only, so other Unicode separators stay inside a line."""
    return _NEWLINE.split(text)


def scan_fences(lines: Sequence[str], start: Fence | None = None) -> FenceScan:
    """Track fenced code through ``lines``, following CommonMark open and close rules.

    ``start`` is the fence left open by the preceding chunk. If the first marker that could close
    it carries an info string (such as ```` ```python ````) it can only be an opening fence, so the
    carried state was wrong (a stray fence in the document) and the scan restarts outside code.
    """
    in_code: list[bool] = []
    fence = start
    markers = 0
    for index, line in enumerate(lines):
        match = _FENCE.match(line)
        if match is None:
            in_code.append(fence is not None)
            continue
        run, info = match.group(1), match.group(2).strip()
        if fence is not None:
            in_code.append(True)
            if run[0] != fence.char or len(run) < fence.length:
                continue
            if info:
                if start is not None and markers == 0:
                    return scan_fences(lines)
                continue
            fence = None
            markers += 1
        elif (run[0] == "`" and "`" in info) or _is_title_underline(lines, index, run, info):
            in_code.append(False)
        else:
            in_code.append(True)
            fence = Fence(run[0], len(run))
            markers += 1
    return FenceScan(in_code, start, fence, markers)


def _is_title_underline(lines: Sequence[str], index: int, run: str, info: str) -> bool:
    """reStructuredText underlines titles with runs of ~ or ` that look like bare fences."""
    if info or len(run) < 4 or index == 0:
        return False
    title = lines[index - 1].strip()
    return 0 < len(title) <= len(run)


def is_list_item(line: str) -> bool:
    return _LIST_ITEM.match(line) is not None


def first_content_line(lines: Sequence[str]) -> int | None:
    """Index of the first line that is not blank."""
    return next((i for i, line in enumerate(lines) if line.strip()), None)


def last_content_line(lines: Sequence[str]) -> int | None:
    """Index of the last line that is not blank."""
    return next((i for i in reversed(range(len(lines))) if lines[i].strip()), None)


def heading_at_end(lines: Sequence[str], in_code: Sequence[bool]) -> int | None:
    """Index of the first line of a heading that ends the chunk, or None."""
    last = last_content_line(lines)
    if last is None or in_code[last]:
        return None
    if _ATX_HEADING.match(lines[last]):
        return last
    underline = lines[last].strip()
    if last == 0 or in_code[last - 1] or not _UNDERLINE.match(underline):
        return None
    title = lines[last - 1].strip()
    if not title or is_list_item(title) or "|" in title or _UNDERLINE.match(title):
        return None
    # A multi-line block above the dashes is front matter or a paragraph before a rule.
    # An underline above the title is a reStructuredText overline.
    if last >= 2:
        above = lines[last - 2].strip()
        if above and above != underline:
            return None
        if above == "---":
            return None
    if underline[0] in "~^" and len(underline) < len(title):
        return None
    return last - 1


def starts_with_heading(lines: Sequence[str]) -> bool:
    first = first_content_line(lines)
    return first is not None and _ATX_HEADING.match(lines[first]) is not None


def only_headings(lines: Sequence[str], in_code: Sequence[bool]) -> bool:
    """True when every line that is not blank belongs to a heading."""
    remaining = list(lines)
    while last_content_line(remaining) is not None:
        start = heading_at_end(remaining, in_code)
        if start is None:
            return False
        remaining = remaining[:start]
    return True


def _unquote(line: str) -> str:
    return line.lstrip("> \t").rstrip()


def _is_row(line: str) -> bool:
    return line.startswith("|") and line.count("|") >= 2


def _is_separator(line: str) -> bool:
    return "|" in line and _SEPARATOR_ROW.match(line) is not None


def _is_grid_border(line: str) -> bool:
    return _GRID_BORDER.match(line) is not None


def find_tables(lines: Sequence[str], in_code: Sequence[bool]) -> list[TableRun]:
    """Find runs of table lines outside code.

    Tables without outer pipes are recognised only next to a separator row, because a lone pipe in
    prose is common. Grid tables (``+---+`` borders) count as having a header.
    """
    rows = ["" if code else _unquote(line) for line, code in zip(lines, in_code, strict=True)]
    tables: list[TableRun] = []
    index = 0
    while index < len(rows):
        row = rows[index]
        below = rows[index + 1] if index + 1 < len(rows) else ""
        bare = not row.startswith("|") and (
            _is_separator(row) or ("|" in row and _is_separator(below))
        )
        if not (bare or _is_row(row) or _is_grid_border(row)):
            index += 1
            continue
        end = index
        while end + 1 < len(rows) and _continues_table(rows[end + 1], bare):
            end += 1
        run = rows[index : end + 1]
        has_header = any(map(_is_separator, run[1:])) or any(map(_is_grid_border, run))
        tables.append(TableRun(index, end, has_header, not bare))
        index = end + 1
    return tables


def _continues_table(row: str, bare: bool) -> bool:
    # A row cut before its second pipe still starts with one, so one leading pipe is enough here.
    return row.startswith("|") or _is_grid_border(row) or (bare and "|" in row)


def is_row_fragment(line: str) -> bool:
    """True for the tail of a table row that was cut in the middle, such as ``ro | 29 |``."""
    row = _unquote(line)
    return row.endswith("|") and not row.startswith("|")


def has_pipe(line: str) -> bool:
    return "|" in line


def is_closed_row(line: str) -> bool:
    """True for a row with both outer pipes."""
    row = _unquote(line)
    return _is_row(row) and row.endswith("|")
