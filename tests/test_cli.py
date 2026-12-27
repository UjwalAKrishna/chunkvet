from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from chunkvet import __version__, lint_chunks
from chunkvet.cli import main
from chunkvet.rules import RULES

ROOT = Path(__file__).resolve().parent.parent
CHUNKS = str(ROOT / "examples" / "chunks.jsonl")
DOCS = str(ROOT / "examples" / "docs")


@pytest.fixture
def clean(tmp_path: Path) -> str:
    path = tmp_path / "clean.md"
    path.write_text("A short document with enough words in it. " * 3, encoding="utf-8")
    return str(path)


def run_json(capsys: pytest.CaptureFixture[str], *args: str) -> dict[str, object]:
    main([*args, "--json"])
    report: dict[str, object] = json.loads(capsys.readouterr().out)
    return report


def test_example_chunks_trigger_every_rule(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([CHUNKS]) == 1
    output = capsys.readouterr().out
    assert "\x1b[" not in output
    assert output.endswith("5 errors, 7 warnings in 17 chunks\n")
    report = run_json(capsys, CHUNKS)
    rules = report["rules"]
    assert isinstance(rules, list)
    assert [rule["code"] for rule in rules if rule["count"]] == [rule.code for rule in RULES]


def test_json_key_set(capsys: pytest.CaptureFixture[str]) -> None:
    report = run_json(capsys, CHUNKS)
    assert list(report) == ["version", "summary", "rules", "findings"]
    summary, rules, findings = report["summary"], report["rules"], report["findings"]
    assert isinstance(summary, dict)
    assert isinstance(rules, list)
    assert isinstance(findings, list)
    assert list(summary) == ["sources", "chunks", "errors", "warnings", "tokens"]
    assert list(summary["tokens"]) == ["min", "median", "max", "tokenizer"]
    assert {tuple(rule) for rule in rules} == {("code", "name", "severity", "count")}
    base = ("code", "severity", "source", "chunk")
    assert {tuple(finding) for finding in findings} == {
        (*base, "message"),
        (*base, "next_chunk", "message"),
    }


def test_library_matches_the_cli(capsys: pytest.CaptureFixture[str]) -> None:
    lines = Path(CHUNKS).read_text(encoding="utf-8").splitlines()
    assert lint_chunks(json.loads(line) for line in lines) == run_json(capsys, CHUNKS)


def test_documents_mode(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([DOCS, "--chunk-size", "400"]) == 1
    output = capsys.readouterr().out
    assert "3 sources" in output
    assert "CV001 split-table" in output
    assert "CV002 split-code-fence" in output


def test_clean_input(clean: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([clean, "--fail-on", "warning"]) == 0
    assert "No problems found" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("args", "code"),
    [
        (["--select", "CV001"], 1),
        (["--select", "cv004,CV005"], 0),
        (["--select", "CV004", "--fail-on", "warning"], 1),
        (["--ignore", "CV001,CV002,CV003,CV006"], 0),
        (["--fail-on", "never"], 0),
        (["--fail-on", "warning"], 1),
    ],
)
def test_selection_and_threshold(args: list[str], code: int) -> None:
    assert main([CHUNKS, *args]) == code


def test_input_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad.jsonl"
    bad.write_text('"ok"\n{', encoding="utf-8")
    assert main([str(bad), "--json"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "line 2: invalid JSON" in captured.err
    assert main([str(tmp_path / "missing")]) == 2
    assert main([CHUNKS, "--select", "CV999"]) == 2


@pytest.mark.parametrize(
    "args",
    [
        [],
        [CHUNKS, "--top", "-1"],
        [CHUNKS, "--max-tokens", "x"],
        [CHUNKS, "--fail-on", "info"],
        [CHUNKS, "--ignore", ","],
        [DOCS, "--chunk-size", "0"],
        [DOCS, "--chunk-size", "50"],
    ],
)
def test_usage_errors(args: list[str]) -> None:
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 2


def test_missing_tiktoken(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setitem(sys.modules, "tiktoken", None)
    assert main([CHUNKS, "--tokenizer", "tiktoken"]) == 2
    assert "pip install 'chunkvet[tiktoken]'" in capsys.readouterr().err


def test_colour_switches(monkeypatch: pytest.MonkeyPatch) -> None:
    class Terminal(io.StringIO):
        def isatty(self) -> bool:
            return True

    def output(*args: str) -> str:
        stream = Terminal()
        monkeypatch.setattr(sys, "stdout", stream)
        main([CHUNKS, *args])
        return stream.getvalue()

    monkeypatch.delenv("NO_COLOR", raising=False)
    assert "\x1b[" in output()
    assert "\x1b[" not in output("--no-color")
    monkeypatch.setenv("NO_COLOR", "1")
    assert "\x1b[" not in output()


def test_force_color(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    def output(*args: str) -> str:
        main([CHUNKS, *args])
        return capsys.readouterr().out

    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("FORCE_COLOR", "1")
    assert "\x1b[" in output()
    assert "\x1b[" not in output("--no-color")
    assert "\x1b[" not in output("--json")
    monkeypatch.setenv("NO_COLOR", "1")
    assert "\x1b[" not in output()
    monkeypatch.delenv("NO_COLOR")
    monkeypatch.setenv("FORCE_COLOR", "0")
    assert "\x1b[" not in output()


def test_module_entry_point() -> None:
    command = [sys.executable, "-m", "chunkvet", "--version"]
    done = subprocess.run(command, capture_output=True, text=True, check=True)
    assert done.stdout.strip() == f"chunkvet {__version__}"


def test_legacy_console_encoding(tmp_path: Path) -> None:
    path = tmp_path / "chunks.jsonl"
    path.write_text('"Der Server startet, wenn 東京"\n"überprüft ist \\ud800."\n', encoding="utf-8")
    code = "import sys; from chunkvet.cli import main; sys.exit(main(sys.argv[1:]))"
    done = subprocess.run(
        [sys.executable, "-X", "utf8=0", "-c", code, str(path), "--fail-on", "never"],
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},
        check=True,
    )
    assert "東京" in done.stdout.decode("utf-8")
