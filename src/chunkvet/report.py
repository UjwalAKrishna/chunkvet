"""Build the report data from lint results."""

from __future__ import annotations

import statistics
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypedDict

from chunkvet.rules import Finding, LintContext, Rule, Severity, run_rules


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
