"""Command line interface."""

from __future__ import annotations

import argparse
import io
import os
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path

from chunkvet import __version__
from chunkvet.loader import LoadError, load_path
from chunkvet.report import DEFAULT_WIDTH, LintResult, lint, render_human, render_json
from chunkvet.rules import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_MIN_TOKENS,
    RuleSelectionError,
    build_context,
    select_rules,
)
from chunkvet.tokens import TOKENIZERS, TokenizerError, get_counter

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2
MIN_WIDTH = 60


def main(argv: Sequence[str] | None = None) -> int:
    """Run chunkvet and return the exit code."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.chunk_overlap >= args.chunk_size:
        parser.error("--chunk-overlap must be smaller than --chunk-size")
    try:
        rules = select_rules(args.select, args.ignore)
        counter = get_counter(args.tokenizer)
        chunks = load_path(
            args.path,
            text_key=args.text_key,
            source_key=args.source_key,
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap,
        )
    except (LoadError, RuleSelectionError, TokenizerError) as exc:
        print(f"chunkvet: error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    context = build_context(chunks, counter, args.min_tokens, args.max_tokens)
    result = lint(context, rules, args.tokenizer)
    if args.json:
        output = render_json(result)
    else:
        color = _use_color(args.no_color)
        output = render_human(result, top=args.top, color=color, width=_terminal_width())
    _print(output)
    return _exit_code(result, args.fail_on)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chunkvet",
        description="Lint text chunks for broken structure before you embed them.",
        epilog="Exit codes: 0 clean, 1 findings at or above --fail-on, 2 usage or input error.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "path",
        type=Path,
        help="chunks file (.jsonl, .json), document (.md, .mdx, .markdown, .txt, .rst) "
        "or directory of documents",
    )
    chunks = parser.add_argument_group("chunks files")
    chunks.add_argument("--text-key", metavar="KEY", help="key that holds the chunk text")
    chunks.add_argument("--source-key", metavar="KEY", help="key that names the source document")

    documents = parser.add_argument_group("documents")
    documents.add_argument(
        "--chunk-size",
        type=_positive,
        default=1000,
        metavar="N",
        help="characters per chunk (default: %(default)s)",
    )
    documents.add_argument(
        "--chunk-overlap",
        type=_non_negative,
        default=100,
        metavar="N",
        help="characters shared by neighbouring chunks (default: %(default)s)",
    )

    rules = parser.add_argument_group("rules")
    rules.add_argument(
        "--min-tokens",
        type=_non_negative,
        default=DEFAULT_MIN_TOKENS,
        metavar="N",
        help="report chunks below this size (default: %(default)s)",
    )
    rules.add_argument(
        "--max-tokens",
        type=_positive,
        default=DEFAULT_MAX_TOKENS,
        metavar="N",
        help="report chunks above this size (default: %(default)s)",
    )
    rules.add_argument(
        "--tokenizer",
        choices=TOKENIZERS,
        default="heuristic",
        help="heuristic is an estimate, tiktoken is exact and needs chunkvet[tiktoken] "
        "(default: %(default)s)",
    )
    rules.add_argument("--select", type=_codes, metavar="CODES", help="run only these rule codes")
    rules.add_argument("--ignore", type=_codes, metavar="CODES", help="skip these rule codes")

    output = parser.add_argument_group("output")
    output.add_argument(
        "--fail-on",
        choices=("error", "warning", "never"),
        default="error",
        help="lowest severity that makes the exit code 1 (default: %(default)s)",
    )
    output.add_argument(
        "--top",
        type=_non_negative,
        default=5,
        metavar="N",
        help="number of worst boundaries to preview (default: %(default)s)",
    )
    output.add_argument("--json", action="store_true", help="print a JSON report")
    output.add_argument("--no-color", action="store_true", help="disable ANSI colour")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _non_negative(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a whole number, got {value!r}") from None
    if number < 0:
        raise argparse.ArgumentTypeError("must not be negative")
    return number


def _positive(value: str) -> int:
    number = _non_negative(value)
    if number == 0:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def _codes(value: str) -> list[str]:
    codes = [code.strip() for code in value.split(",") if code.strip()]
    if not codes:
        raise argparse.ArgumentTypeError("expected comma-separated rule codes")
    return codes


def _exit_code(result: LintResult, fail_on: str) -> int:
    failing = {
        "error": result.summary["errors"],
        "warning": result.summary["errors"] + result.summary["warnings"],
        "never": 0,
    }
    return EXIT_FINDINGS if failing[fail_on] else EXIT_OK


def _use_color(disabled: bool) -> bool:
    if disabled or os.environ.get("NO_COLOR"):
        return False
    forced = os.environ.get("FORCE_COLOR", "0") not in ("", "0")
    if not forced and not sys.stdout.isatty():
        return False
    if sys.platform == "win32":
        os.system("")  # switches on ANSI escape handling in older Windows consoles
    return True


def _terminal_width() -> int:
    columns = shutil.get_terminal_size((DEFAULT_WIDTH, 24)).columns
    return max(MIN_WIDTH, min(columns, DEFAULT_WIDTH))


def _print(output: str) -> None:
    # Chunk text can hold any character, while a Windows pipe may default to a legacy code page.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        print(output, flush=True)
    except BrokenPipeError:
        # The reader (such as `head`) closed early. Point stdout at devnull so that the
        # interpreter does not fail again when it flushes at exit.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
