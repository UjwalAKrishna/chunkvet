"""Summarise lint results and render them as JSON or as a human-readable report."""

from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypedDict

from chunkvet import structure
from chunkvet.loader import Chunk
from chunkvet.rules import (
    MIN_REAL_OVERLAP,
    Finding,
    LintContext,
    Rule,
    Severity,
    find_overlap,
    run_rules,
)

PREVIEW_LINES = 4
DEFAULT_WIDTH = 100
_INDENT = " " * 7
# Chunk text is untrusted: escape sequences in it must not reach the terminal.
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


class TokenSummary(TypedDict):
    min: int
    median: int
    max: int
    tokenizer: str


class Summary(TypedDict):
    sources: int
    chunks: int
    errors: int
    warnings: int
    tokens: TokenSummary


class RuleCount(TypedDict):
    code: str
    name: str
    severity: Severity
    count: int


class FindingBase(TypedDict):
    code: str
    severity: Severity
    source: str
    chunk: str | int


class FindingEntry(FindingBase, total=False):
    next_chunk: str | int


class ReportedFinding(FindingEntry):
    message: str


class Report(TypedDict):
    version: int
    summary: Summary
    rules: list[RuleCount]
    findings: list[ReportedFinding]


@dataclass(frozen=True)
class LintResult:
    """Findings of one run with the numbers every output format needs."""

    summary: Summary
    rules: list[RuleCount]
    findings: list[Finding]


def lint(context: LintContext, rules: Sequence[Rule], tokenizer: str) -> LintResult:
    """Run ``rules`` on ``context`` and summarise the outcome."""
    findings = run_rules(context, rules)
    tokens = [view.tokens for view in context.views] or [0]
    severities = Counter(finding.severity for finding in findings)
    counts = Counter(finding.code for finding in findings)
    summary: Summary = {
        "sources": len(context.sources),
        "chunks": len(context.views),
        "errors": severities["error"],
        "warnings": severities["warning"],
        "tokens": {
            "min": min(tokens),
            "median": int(statistics.median(tokens)),
            "max": max(tokens),
            "tokenizer": tokenizer,
        },
    }
    rule_counts: list[RuleCount] = [
        {"code": r.code, "name": r.name, "severity": r.severity, "count": counts[r.code]}
        for r in rules
    ]
    return LintResult(summary, rule_counts, findings)


def build_report(result: LintResult) -> Report:
    """The documented JSON structure as plain Python data."""
    return {
        "version": 1,
        "summary": result.summary,
        "rules": result.rules,
        "findings": [_finding_entry(finding) for finding in result.findings],
    }


def _finding_entry(finding: Finding) -> ReportedFinding:
    base: FindingEntry = {
        "code": finding.code,
        "severity": finding.severity,
        "source": finding.chunk.source,
        "chunk": finding.chunk.ref,
    }
    if finding.next_chunk is not None:
        base["next_chunk"] = finding.next_chunk.ref
    return {**base, "message": finding.message}


def render_json(result: LintResult) -> str:
    # ASCII output survives any console or pipe encoding.
    return json.dumps(build_report(result), indent=2)


@dataclass(frozen=True)
class Style:
    """ANSI styling that turns into plain text when colour is off."""

    color: bool

    def _wrap(self, code: str, text: str) -> str:
        return f"\x1b[{code}m{text}\x1b[0m" if self.color else text

    def bold(self, text: str) -> str:
        return self._wrap("1", text)

    def dim(self, text: str) -> str:
        return self._wrap("2", text)

    def good(self, text: str) -> str:
        return self._wrap("32", text)

    def cut(self, text: str) -> str:
        return self._wrap("36", text)

    def severity(self, severity: Severity, text: str) -> str:
        return self._wrap("1;31" if severity == "error" else "33", text)


@dataclass(frozen=True)
class Boundary:
    """Two neighbouring chunks and every finding on the cut between them."""

    chunk: Chunk
    next_chunk: Chunk
    findings: list[Finding]

    @property
    def rank(self) -> tuple[int, int, str]:
        """Sort key: most errors first, then most warnings, then rule code."""
        errors = sum(finding.severity == "error" for finding in self.findings)
        return -errors, errors - len(self.findings), self.findings[0].code


def render_human(
    result: LintResult, *, top: int = 5, color: bool = False, width: int = DEFAULT_WIDTH
) -> str:
    """Render the terminal report. Decoration is ASCII so it reads the same on every console."""
    style = Style(color)
    sections = [_render_header(result.summary, style), _render_rules(result.rules, style)]
    boundaries = _worst_boundaries(result.findings)
    shown = boundaries[:top]
    if shown:
        names = {rule["code"]: rule["name"] for rule in result.rules}
        title = f"{style.bold('Worst boundaries')} ({len(shown)} of {len(boundaries)})"
        previews = [
            _render_boundary(number, boundary, names, style, width)
            for number, boundary in enumerate(shown, start=1)
        ]
        sections.append("\n\n".join([title, *previews]))
    sections.append(_render_total(result.summary, style))
    return "\n\n".join(sections)


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _render_header(summary: Summary, style: Style) -> str:
    tokens = summary["tokens"]
    label = "estimated tokens" if tokens["tokenizer"] == "heuristic" else "tokens"
    sizes = f"{label}: min {tokens['min']} / median {tokens['median']} / max {tokens['max']}"
    counts = f"{_count(summary['sources'], 'source')}, {_count(summary['chunks'], 'chunk')}"
    return f"{style.bold('chunkvet')}  {counts}  {style.dim(sizes)}"


def _render_rules(rules: Sequence[RuleCount], style: Style) -> str:
    name_width = max(len(rule["name"]) for rule in rules)
    rows = [style.dim(f"  {'RULE':<5}  {'NAME':<{name_width}}  {'SEVERITY':<8}  {'COUNT':>5}")]
    for rule in rules:
        severity = f"{rule['severity']:<8}"
        start, end = f"  {rule['code']:<5}  {rule['name']:<{name_width}}  ", f"  {rule['count']:>5}"
        if rule["count"]:
            rows.append(start + style.severity(rule["severity"], severity) + style.bold(end))
        else:
            rows.append(style.dim(start + severity + end))
    return "\n".join(rows)


def _worst_boundaries(findings: Sequence[Finding]) -> list[Boundary]:
    boundaries: dict[tuple[str, int], Boundary] = {}
    for finding in findings:
        if finding.next_chunk is None:
            continue
        key = (finding.chunk.source, finding.chunk.position)
        boundary = Boundary(finding.chunk, finding.next_chunk, [])
        boundaries.setdefault(key, boundary).findings.append(finding)
    return sorted(boundaries.values(), key=lambda boundary: boundary.rank)


def _render_boundary(
    number: int, boundary: Boundary, names: dict[str, str], style: Style, width: int
) -> str:
    chunk, next_chunk = boundary.chunk, boundary.next_chunk
    room = width - len(_INDENT)
    output = [f"  {number:>2}.  {style.bold(_fit(chunk.source, room))}"]
    for finding in boundary.findings:
        label = f"{finding.code} {names[finding.code]}"
        message = _fit(finding.message, room - len(label) - 2)
        output.append(f"{_INDENT}{style.severity(finding.severity, label)}  {message}")
    overlap = find_overlap(chunk.text, next_chunk.text)
    shared = f"({overlap} characters repeated) " if overlap >= MIN_REAL_OVERLAP else ""
    marker = f"-- 8< -- chunk {chunk.ref} ends, chunk {next_chunk.ref} starts {shared}"
    before = _trim_blank(_trim_blank(structure.split_lines(chunk.text))[-PREVIEW_LINES:])
    after = _trim_blank(_trim_blank(structure.split_lines(next_chunk.text))[:PREVIEW_LINES])
    preview = [_fit(line, room) for line in before[:-1]]
    preview.extend(_fit_end(line, room) for line in before[-1:])
    preview.append(style.cut(_fit(marker, room).ljust(room, "-")))
    preview.extend(_fit(line, room) for line in after)
    output.append("")
    output.extend(f"{_INDENT}{line}".rstrip() for line in preview)
    return "\n".join(output)


def _trim_blank(lines: list[str]) -> list[str]:
    """Drop the blank lines at either end."""
    first, last = structure.first_content_line(lines), structure.last_content_line(lines)
    return [] if first is None or last is None else lines[first : last + 1]


def _clean(text: str) -> str:
    return _CONTROL.sub("?", text.expandtabs(4))


def _fit(text: str, width: int) -> str:
    text = _clean(text)
    return text if len(text) <= width else text[: max(width - 3, 0)] + "..."


def _fit_end(text: str, width: int) -> str:
    """Shorten the line before a cut. Prose keeps its end, which is where the damage shows."""
    text = _clean(text)
    if len(text) <= width or text.startswith("|"):
        return _fit(text, width)
    return "..." + text[len(text) - width + 3 :]


def _render_total(summary: Summary, style: Style) -> str:
    chunks = _count(summary["chunks"], "chunk")
    if not summary["errors"] and not summary["warnings"]:
        return style.good(f"No problems found in {chunks}")
    errors = _count(summary["errors"], "error")
    warnings = _count(summary["warnings"], "warning")
    if summary["errors"]:
        errors = style.severity("error", errors)
    if summary["warnings"]:
        warnings = style.severity("warning", warnings)
    return f"{errors}, {warnings} in {chunks}"
