from __future__ import annotations

import json
from pathlib import Path

import pytest

from chunkvet.loader import Chunk, LoadError, load_path


def write(path: Path, *records: object) -> Path:
    path.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    return path


@pytest.mark.parametrize("key", ["text", "content", "page_content", "chunk", "body"])
def test_text_key_detection(tmp_path: Path, key: str) -> None:
    [chunk] = load_path(write(tmp_path / "c.jsonl", {key: "hello"}))
    assert chunk.text == "hello"


@pytest.mark.parametrize(
    "record",
    [{"source": "a.md"}, {"metadata": {"source": "a.md"}}, {"doc_id": "a.md"}],
)
def test_source_detection(tmp_path: Path, record: dict[str, object]) -> None:
    [chunk] = load_path(write(tmp_path / "c.jsonl", {"text": "x", **record}))
    assert chunk.source == "a.md"


def test_ids_strings_and_defaults(tmp_path: Path) -> None:
    path = write(tmp_path / "c.jsonl", {"text": "a", "id": "n-1"}, "bare", {"text": "c", "id": 9})
    source = path.as_posix()
    assert load_path(path) == [
        Chunk("a", source, "n-1", 0),
        Chunk("bare", source, 1, 1),
        Chunk("c", source, 9, 2),
    ]


def test_key_overrides_accept_dotted_paths(tmp_path: Path) -> None:
    path = write(tmp_path / "c.jsonl", {"node": {"raw": "x"}, "metadata": {"file": "f.md"}})
    [chunk] = load_path(path, text_key="node.raw", source_key="metadata.file")
    assert (chunk.text, chunk.source) == ("x", "f.md")


def test_json_array_with_bom(tmp_path: Path) -> None:
    path = tmp_path / "c.json"
    path.write_text(json.dumps([{"text": "a"}, "b"]), encoding="utf-8-sig")
    assert [c.text for c in load_path(path)] == ["a", "b"]


def test_jsonl_with_crlf_blank_lines_and_line_separators(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    path.write_bytes('"a\u2028b"\r\n\r\n"c"\r\n'.encode())
    assert [c.text for c in load_path(path)] == ["a\u2028b", "c"]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ('"ok"\n{bad', "line 2: invalid JSON"),
        ('"ok"\n42', "line 2: expected an object or a string"),
        ('{"title": "x"}', "line 1: no text key found"),
        ('{"text": null}', "line 1: no text key found"),
        ("\n", "no chunks found"),
    ],
)
def test_bad_jsonl(tmp_path: Path, content: str, message: str) -> None:
    path = tmp_path / "c.jsonl"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(LoadError, match=message):
        load_path(path)


def test_other_input_errors(tmp_path: Path) -> None:
    with pytest.raises(LoadError, match="path not found"):
        load_path(tmp_path / "missing.jsonl")
    (tmp_path / "a.pdf").write_bytes(b"x")
    with pytest.raises(LoadError, match="unsupported file type"):
        load_path(tmp_path / "a.pdf")
    with pytest.raises(LoadError, match="no documents found"):
        load_path(tmp_path)
    (tmp_path / "latin.md").write_bytes(b"caf\xe9")
    with pytest.raises(LoadError, match="not valid UTF-8"):
        load_path(tmp_path)
    (tmp_path / "o.json").write_text("{}", encoding="utf-8")
    with pytest.raises(LoadError, match="expected a JSON array"):
        load_path(tmp_path / "o.json")
    with pytest.raises(LoadError, match="source key 'nope' not found"):
        load_path(write(tmp_path / "c.jsonl", {"text": "x"}), source_key="nope")


def test_documents_directory(tmp_path: Path) -> None:
    (tmp_path / "b.md").write_bytes("\ufeff# Title\r\n\r\nBody.".encode())
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "x.TXT").write_text("one two three", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "skip.md").write_text("no", encoding="utf-8")
    (tmp_path / "skip.py").write_text("no", encoding="utf-8")
    root = tmp_path.as_posix()
    assert load_path(tmp_path, chunk_size=20, chunk_overlap=0) == [
        Chunk("one two three", f"{root}/a/x.TXT", 0, 0),
        Chunk("# Title\n\nBody.", f"{root}/b.md", 0, 1),
    ]
