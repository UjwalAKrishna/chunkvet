"""Load chunks from a chunks file, from documents on disk, or from Python objects."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

from chunkvet.splitter import split_text

TEXT_KEYS = ("text", "content", "page_content", "chunk", "body")
SOURCE_KEYS = ("source", "metadata.source", "doc_id", "document_id")
CHUNK_SUFFIXES = frozenset({".jsonl", ".json"})
DOCUMENT_SUFFIXES = frozenset({".md", ".mdx", ".markdown", ".txt", ".rst"})
SKIPPED_DIRECTORIES = frozenset({"node_modules", "__pycache__", "venv"})


class LoadError(Exception):
    """The input cannot be read as chunks or documents."""


@dataclass(frozen=True)
class Chunk:
    """One chunk of text. ``ref`` is the id used in reports, ``position`` the input order."""

    text: str
    source: str
    ref: str | int
    position: int


def load_path(
    path: Path,
    *,
    text_key: str | None = None,
    source_key: str | None = None,
    chunk_size: int = 1000,
    chunk_overlap: int = 100,
) -> list[Chunk]:
    """Load chunks from ``path``, choosing the input mode from its type and suffix."""
    if not path.exists():
        raise LoadError(f"path not found: {path}")
    suffix = path.suffix.lower()
    if path.is_dir() or suffix in DOCUMENT_SUFFIXES:
        chunks = _load_documents(path, chunk_size, chunk_overlap)
    elif suffix in CHUNK_SUFFIXES:
        records = _read_jsonl(path) if suffix == ".jsonl" else _read_json_array(path)
        chunks = chunks_from_records(
            records, text_key=text_key, source_key=source_key, default_source=path.as_posix()
        )
    else:
        supported = ", ".join(sorted(CHUNK_SUFFIXES | DOCUMENT_SUFFIXES))
        raise LoadError(f"unsupported file type: {path} (expected a directory or {supported})")
    if not chunks:
        raise LoadError(f"no chunks found in {path}")
    return chunks


def chunks_from_records(
    records: Iterable[tuple[str, object]],
    *,
    text_key: str | None = None,
    source_key: str | None = None,
    default_source: str,
) -> list[Chunk]:
    """Build chunks from ``(location, record)`` pairs. The location is used in error messages."""
    chunks: list[Chunk] = []
    for position, (location, record) in enumerate(records):
        if isinstance(record, str):
            chunks.append(Chunk(record, default_source, position, position))
            continue
        if not isinstance(record, Mapping):
            raise LoadError(f"{location}: expected an object or a string")
        text = _find_text(record, text_key, location)
        source = _find_source(record, source_key, location) or default_source
        chunks.append(Chunk(text, source, _find_id(record, position), position))
    return chunks


def _find_text(record: Mapping[object, object], key: str | None, location: str) -> str:
    keys = TEXT_KEYS if key is None else (key,)
    for candidate in keys:
        value = _lookup(record, candidate)
        if isinstance(value, str):
            return value
    expected = ", ".join(keys)
    hint = " (set one with --text-key)" if key is None else ""
    raise LoadError(f"{location}: no text key found, looked for a string in: {expected}{hint}")


def _find_source(record: Mapping[object, object], key: str | None, location: str) -> str | None:
    for candidate in SOURCE_KEYS if key is None else (key,):
        value = _lookup(record, candidate)
        if isinstance(value, (str, int)) and value != "":
            return str(value)
    if key is not None:
        raise LoadError(f"{location}: source key {key!r} not found")
    return None


def _find_id(record: Mapping[object, object], position: int) -> str | int:
    value = record.get("id")
    if isinstance(value, (str, int)) and not isinstance(value, bool) and value != "":
        return value
    return position


def _lookup(record: Mapping[object, object], key: str) -> object:
    """Read ``key`` from the record, trying the literal key first and then a dotted path."""
    if key in record:
        return record[key]
    value: object = record
    for part in key.split("."):
        if not isinstance(value, Mapping):
            return None
        value = value.get(part)
    return value


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise LoadError(f"{path}: not valid UTF-8 (byte {exc.start})") from exc
    except OSError as exc:
        raise LoadError(f"cannot read {path}: {exc.strerror or exc}") from exc


def _read_jsonl(path: Path) -> Iterator[tuple[str, object]]:
    # Not str.splitlines(): it also splits on characters such as U+2028 that are legal in JSON.
    for number, line in enumerate(_read_text(path).split("\n"), start=1):
        if line.strip():
            location = f"{path}, line {number}"
            yield location, _parse_json(line, location)


def _read_json_array(path: Path) -> Iterator[tuple[str, object]]:
    data = _parse_json(_read_text(path), str(path))
    if not isinstance(data, list):
        raise LoadError(f"{path}: expected a JSON array of chunks")
    for index, record in enumerate(data):
        yield f"{path}, item {index}", record


def _parse_json(text: str, location: str) -> object:
    try:
        value: object = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LoadError(f"{location}: invalid JSON: {exc.msg}") from exc
    except (ValueError, RecursionError) as exc:
        raise LoadError(f"{location}: invalid JSON: {exc}") from exc
    return value


def _load_documents(path: Path, chunk_size: int, chunk_overlap: int) -> list[Chunk]:
    files = _find_documents(path) if path.is_dir() else [path]
    if not files:
        supported = ", ".join(sorted(DOCUMENT_SUFFIXES))
        raise LoadError(f"no documents found in {path} (looked for {supported})")
    chunks: list[Chunk] = []
    for file in files:
        pieces = split_text(_read_text(file), chunk_size, chunk_overlap)
        for index, text in enumerate(pieces):
            chunks.append(Chunk(text, file.as_posix(), index, len(chunks)))
    return chunks


def _find_documents(root: Path) -> list[Path]:
    """Find documents below ``root``, skipping hidden and dependency directories."""
    found: list[Path] = []
    for directory, names, files in os.walk(root):
        names[:] = [n for n in names if not n.startswith(".") and n not in SKIPPED_DIRECTORIES]
        found.extend(
            Path(directory, name)
            for name in files
            if Path(name).suffix.lower() in DOCUMENT_SUFFIXES
        )
    return sorted(found, key=lambda file: file.as_posix())
