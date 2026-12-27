"""The lint rules, one pure function per rule, and the registry that runs them."""

from __future__ import annotations

import re
import statistics
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from functools import cached_property
from itertools import pairwise
from typing import Literal

from chunkvet import structure
from chunkvet.loader import Chunk
from chunkvet.tokens import TokenCounter

Severity = Literal["error", "warning"]

DEFAULT_MIN_TOKENS = 20
DEFAULT_MAX_TOKENS = 512
OVERLAP_SEARCH_LIMIT = 2000
# Neighbouring chunks often share a few characters by chance ("|" between table rows, a repeated
# letter). Shorter matches than this are not treated as intentional overlap.
MIN_REAL_OVERLAP = 8

# Includes the ellipsis and the full-width CJK full stop, exclamation mark, question mark and colon.
_TERMINAL = ".!?:\u2026\u3002\uff01\uff1f\uff1a"
_CLOSERS = "\"'`)]}*_\u201d\u2019\u00bb\u300d\u300f\uff09"
_OPENERS = "\"'([*_\u201c\u2018\u00ab"
_HTML_TAG_END = re.compile(r"<[^<>]+>$")
_RULE_LINE = re.compile(r"^\s*([-*_=~^])(?:\s*\1){2,}\s*$")


class RuleSelectionError(Exception):
    """An unknown rule code was given, or no rule is left to run."""


@dataclass(frozen=True)
class Finding:
    code: str
    severity: Severity
    chunk: Chunk
    message: str
    next_chunk: Chunk | None = None


@dataclass(frozen=True)
class ChunkView:
    """A chunk with the facts the rules share."""

    chunk: Chunk
    tokens: int
    lines: list[str]
    fences: structure.FenceScan
    overlap: int  # characters shared with the previous chunk of the same source

    @property
    def is_empty(self) -> bool:
        return not self.chunk.text.strip()

    @cached_property
    def tables(self) -> list[structure.TableRun]:
        return structure.find_tables(self.lines, self.fences.in_code)


@dataclass(frozen=True)
class LintContext:
    sources: list[list[ChunkView]]
    min_tokens: int
    max_tokens: int

    @property
    def views(self) -> list[ChunkView]:
        """Every chunk in input order."""
        views = [view for views in self.sources for view in views]
        return sorted(views, key=lambda view: view.chunk.position)

    @property
    def boundaries(self) -> Iterator[tuple[ChunkView, ChunkView]]:
        for views in self.sources:
            yield from pairwise(views)


Check = Callable[[LintContext], Iterator[Finding]]


@dataclass(frozen=True)
class Rule:
    code: str
    name: str
    severity: Severity
    check: Check


def find_overlap(previous: str, following: str) -> int:
    """Length of the longest suffix of ``previous`` that is a prefix of ``following``.

    Whitespace at the cut is ignored because many splitters strip their chunks.
    """
    tail = previous.rstrip()[-OVERLAP_SEARCH_LIMIT:]
    head = following.strip()[:OVERLAP_SEARCH_LIMIT]
    for size in range(min(len(tail), len(head)), 0, -1):
        if tail.endswith(head[:size]):
            return size
    return 0


def build_context(
    chunks: Iterable[Chunk],
    counter: TokenCounter,
    min_tokens: int = DEFAULT_MIN_TOKENS,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> LintContext:
    """Group chunks by source, keeping input order, and work out the facts the rules share."""
    by_source: dict[str, list[Chunk]] = {}
    for chunk in chunks:
        by_source.setdefault(chunk.source, []).append(chunk)
    sources = [_view_source(group, counter) for group in by_source.values()]
    return LintContext(sources, min_tokens, max_tokens)


def _view_source(chunks: Sequence[Chunk], counter: TokenCounter) -> list[ChunkView]:
    views: list[ChunkView] = []
    for chunk in chunks:
        overlap = 0
        open_fence: structure.Fence | None = None
        if views:
            previous = views[-1]
            overlap = find_overlap(previous.chunk.text, chunk.text)
            open_fence = _fence_at_start(previous, overlap)
        lines = structure.split_lines(chunk.text)
        fences = structure.scan_fences(lines, open_fence)
        views.append(ChunkView(chunk, counter(chunk.text), lines, fences, overlap))
    return views


def _fence_at_start(previous: ChunkView, overlap: int) -> structure.Fence | None:
    """Fence open where the next chunk starts, which is before the end of the previous chunk
    when the two overlap."""
    if overlap < MIN_REAL_OVERLAP:
        return previous.fences.end
    text = previous.chunk.text.rstrip()
    lines = structure.split_lines(text[: len(text) - overlap])
    return structure.scan_fences(lines, previous.fences.start).end


def check_split_table(context: LintContext) -> Iterator[Finding]:
    for views in context.sources:
        continued = False
        for index, view in enumerate(views):
            following = views[index + 1] if index + 1 < len(views) else None
            first = structure.first_content_line(view.lines) or 0
            for table in view.tables:
                # The cut was already reported on the previous chunk. The first line may be the
                # tail of a cut row, which puts the first whole row on the second line.
                if continued and table.start <= first + 1:
                    continue
                # One stray line with pipes is not enough evidence for a table.
                rows = view.lines[table.start : table.end + 1]
                closed = sum(map(structure.is_closed_row, rows))
                if not table.has_header and closed >= 2:
                    message = "table rows without a header and separator row"
                    yield Finding("CV001", "error", view.chunk, message)
                    break
            continued = following is not None and _table_continues(view, following)
            if following is not None and continued:
                message = "table continues across the boundary"
                yield Finding("CV001", "error", view.chunk, message, following.chunk)


def _table_continues(view: ChunkView, following: ChunkView) -> bool:
    last = structure.last_content_line(view.lines)
    first = structure.first_content_line(following.lines)
    if last is None or first is None or following.fences.in_code[first]:
        return False
    if not view.tables or view.tables[-1].end != last:
        return False
    leading = next((table for table in following.tables if table.start == first), None)
    if leading is not None:
        # A next chunk with its own header row is a new table, or a splitter that repeats headers.
        return not leading.has_header
    line = following.lines[first]
    if view.tables[-1].outer_pipes:
        return structure.is_row_fragment(line)
    return structure.has_pipe(line)


def check_split_code_fence(context: LintContext) -> Iterator[Finding]:
    # State is carried between chunks, so a chunk that closes one block and opens another is
    # reported although it holds an even number of fences. A chunk from the middle of a long block
    # holds no fence at all and is not reported: the chunks that open and close the block are.
    for views in context.sources:
        for index, view in enumerate(views):
            fences = view.fences
            if not fences.markers or (fences.start is None and fences.end is None):
                continue
            if fences.end is None:
                message = "chunk starts inside a code block opened in an earlier chunk"
                yield Finding("CV002", "error", view.chunk, message)
            elif index + 1 < len(views):
                message = "code block is still open at the end of the chunk"
                yield Finding("CV002", "error", view.chunk, message, views[index + 1].chunk)
            else:
                yield Finding("CV002", "error", view.chunk, "code block is never closed")


def check_orphan_heading(context: LintContext) -> Iterator[Finding]:
    for views in context.sources:
        for index, view in enumerate(views):
            start = structure.heading_at_end(view.lines, view.fences.in_code)
            if start is None:
                continue
            following = views[index + 1] if index + 1 < len(views) else None
            if structure.only_headings(view.lines, view.fences.in_code):
                message = "chunk holds only headings"
            elif following is not None and _repeats_heading(view, start, following):
                # Overlap copied the heading into the next chunk, where it does have its body.
                continue
            else:
                message = "heading is separated from the text it describes"
            next_chunk = following.chunk if following is not None else None
            yield Finding("CV003", "error", view.chunk, message, next_chunk)


def _repeats_heading(view: ChunkView, start: int, following: ChunkView) -> bool:
    heading = "\n".join(view.lines[start:]).strip()
    shared = "\n".join(structure.split_lines(following.chunk.text.strip()[: following.overlap]))
    return shared.endswith(heading) and following.overlap < len(following.chunk.text.strip())


def check_mid_sentence(context: LintContext) -> Iterator[Finding]:
    for view, following in context.boundaries:
        if _ends_open(view) and _continues_in_lower_case(view, following):
            message = "sentence continues in the next chunk"
            yield Finding("CV004", "warning", view.chunk, message, following.chunk)


def _ends_open(view: ChunkView) -> bool:
    """True when the chunk ends in prose without terminal punctuation."""
    last = structure.last_content_line(view.lines)
    if last is None or view.fences.end is not None or view.fences.in_code[last]:
        return False
    line = view.lines[last].rstrip()
    if line.startswith(("    ", "\t")) or _RULE_LINE.match(line) or _HTML_TAG_END.search(line):
        return False
    if structure.heading_at_end(view.lines, view.fences.in_code) is not None:
        return False
    if view.tables and view.tables[-1].end == last:
        return False
    # A wrapped list item has its marker on an earlier line of the same block.
    block = last
    while block > 0 and view.lines[block - 1].strip():
        block -= 1
    if any(map(structure.is_list_item, view.lines[block : last + 1])):
        return False
    return not line.rstrip(_CLOSERS).endswith(tuple(_TERMINAL))


def _continues_in_lower_case(view: ChunkView, following: ChunkView) -> bool:
    # With overlap the next chunk starts before the cut, so look at the text after the overlap.
    overlap = following.overlap if following.overlap >= MIN_REAL_OVERLAP else 0
    text = following.chunk.text
    rest = text.strip()[overlap:] if overlap else text
    if _is_blank(structure.split_lines(rest)[:2]) or _is_blank(view.lines[-2:]):
        return False  # a paragraph break at the cut
    return rest.lstrip().lstrip(_OPENERS)[:1].islower()


def _is_blank(lines: Sequence[str]) -> bool:
    return len(lines) == 2 and not any(line.strip() for line in lines)


def check_tiny_chunk(context: LintContext) -> Iterator[Finding]:
    for view in context.views:
        # Whitespace-only chunks are reported by CV008.
        if view.tokens < context.min_tokens and not view.is_empty:
            message = f"{view.tokens} tokens, below the minimum of {context.min_tokens}"
            yield Finding("CV005", "warning", view.chunk, message)


def check_oversize_chunk(context: LintContext) -> Iterator[Finding]:
    for view in context.views:
        if view.tokens > context.max_tokens:
            message = f"{view.tokens} tokens, above the maximum of {context.max_tokens}"
            yield Finding("CV006", "error", view.chunk, message)


def check_overlap_anomaly(context: LintContext) -> Iterator[Finding]:
    for views in context.sources:
        overlaps = [v.overlap if v.overlap >= MIN_REAL_OVERLAP else 0 for v in views[1:]]
        # The low median is above zero only when more than half of the boundaries overlap, so a
        # source with two boundaries does not get a "usual" overlap from a single one.
        usual = statistics.median_low(overlaps) if overlaps else 0
        for previous, view in pairwise(views):
            if view.is_empty or previous.is_empty or view.chunk.text == previous.chunk.text:
                continue  # reported by CV008
            size = len(view.chunk.text.strip())
            if view.overlap >= MIN_REAL_OVERLAP and view.overlap * 2 > size:
                share = view.overlap * 100 // size
                message = f"{share}% of the next chunk repeats this one"
            elif view.overlap == 0 and usual > 0 and not structure.starts_with_heading(view.lines):
                # Splitters build overlap from whole paragraphs or lines, so none is expected
                # where a new section starts.
                message = f"no overlap, while the median for this source is {usual} characters"
            else:
                continue
            yield Finding("CV007", "warning", previous.chunk, message, view.chunk)


def check_empty_or_duplicate(context: LintContext) -> Iterator[Finding]:
    seen: dict[str, Chunk] = {}
    for view in context.views:
        chunk = view.chunk
        if view.is_empty:
            yield Finding("CV008", "warning", chunk, "chunk is empty")
            continue
        original = seen.setdefault(chunk.text, chunk)
        if original is not chunk:
            where = f" of {original.source}" if original.source != chunk.source else ""
            message = f"exact duplicate of chunk {original.ref}{where}"
            yield Finding("CV008", "warning", chunk, message)


RULES: tuple[Rule, ...] = (
    Rule("CV001", "split-table", "error", check_split_table),
    Rule("CV002", "split-code-fence", "error", check_split_code_fence),
    Rule("CV003", "orphan-heading", "error", check_orphan_heading),
    Rule("CV004", "mid-sentence", "warning", check_mid_sentence),
    Rule("CV005", "tiny-chunk", "warning", check_tiny_chunk),
    Rule("CV006", "oversize-chunk", "error", check_oversize_chunk),
    Rule("CV007", "overlap-anomaly", "warning", check_overlap_anomaly),
    Rule("CV008", "empty-or-duplicate", "warning", check_empty_or_duplicate),
)


def select_rules(
    select: Iterable[str] | None = None, ignore: Iterable[str] | None = None
) -> list[Rule]:
    """Rules left after applying ``select`` and then ``ignore``. Codes are case-insensitive."""
    selected = None if select is None else {code.upper() for code in select}
    ignored = set() if ignore is None else {code.upper() for code in ignore}
    known = {rule.code for rule in RULES}
    unknown = sorted(((selected or set()) | ignored) - known)
    if unknown:
        raise RuleSelectionError(f"unknown rule code: {', '.join(unknown)}")
    rules = [
        rule
        for rule in RULES
        if (selected is None or rule.code in selected) and rule.code not in ignored
    ]
    if not rules:
        raise RuleSelectionError("no rules left to run")
    return rules


def run_rules(context: LintContext, rules: Iterable[Rule]) -> list[Finding]:
    """Run ``rules`` and return the findings ordered by source, chunk and rule code."""
    findings = [finding for rule in rules for finding in rule.check(context)]
    return sorted(findings, key=lambda f: (f.chunk.source, f.chunk.position, f.code))
