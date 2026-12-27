<p align="center">
  <img src="https://github.com/UjwalAKrishna/chunkvet/raw/main/assets/logo.svg" alt="chunkvet logo" width="330">
</p>

# chunkvet

Lint your RAG chunks for split tables, broken code fences and orphaned headings before you pay to embed them.

[![CI](https://github.com/UjwalAKrishna/chunkvet/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/UjwalAKrishna/chunkvet/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/chunkvet)](https://pypi.org/project/chunkvet/)
[![PyPI downloads](https://img.shields.io/pypi/dm/chunkvet)](https://pypi.org/project/chunkvet/)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue)](https://github.com/UjwalAKrishna/chunkvet/blob/main/LICENSE)
[![Live demo](https://img.shields.io/badge/live%20demo-chunkvet.pages.dev-f59e0b)](https://chunkvet.pages.dev)

```sh
uvx chunkvet <path>
```

[![chunkvet reporting a split table and a split code block](https://github.com/UjwalAKrishna/chunkvet/raw/main/assets/demo.gif)](https://github.com/UjwalAKrishna/chunkvet/blob/main/assets/demo.mp4)

Social preview image: [assets/og-preview.png](assets/og-preview.png)

Website with an interactive terminal replay: <https://chunkvet.pages.dev>

When a RAG system answers badly, the cause is often the text splitter rather than the vector database: it cut a
table in half, left a heading at the bottom of one chunk while its paragraph went to the next, or split a code
block mid-function. chunkvet reads your chunks, reports that damage and exits with a non-zero code so CI can
stop it. It makes no LLM calls and has no runtime dependencies.

## Quickstart

Run it on the sample chunks in this repository, which contain deliberate damage:

```sh
git clone https://github.com/UjwalAKrishna/chunkvet
cd chunkvet
uvx chunkvet examples/chunks.jsonl --top 1
```

`pipx run chunkvet` works the same way, as does `pip install chunkvet` followed by `chunkvet`. To install from
the clone instead of PyPI, run `pip install .`.

```text
chunkvet  5 sources, 17 chunks  estimated tokens: min 1 / median 41 / max 580

  RULE   NAME                SEVERITY  COUNT
  CV001  split-table         error         1
  CV002  split-code-fence    error         2
  CV003  orphan-heading      error         1
  CV004  mid-sentence        warning       1
  CV005  tiny-chunk          warning       1
  CV006  oversize-chunk      error         1
  CV007  overlap-anomaly     warning       3
  CV008  empty-or-duplicate  warning       2

Worst boundaries (1 of 6)

   1.  docs/pricing.md
       CV001 split-table  table continues across the boundary

       | Plan | Seats | Requests per day | Price |
       | :--- | ----: | ---------------: | ----: |
       | Free | 1 | 1,000 | $0 |
       | Starter | 5 | 50,000 | $19 |
       -- 8< -- chunk 10 ends, chunk 11 starts -----------------------------------------------------
       | Team | 25 | 500,000 | $99 |
       | Business | 100 | 5,000,000 | $399 |
       | Enterprise | Unlimited | Custom | Contact us |

5 errors, 7 warnings in 17 chunks
```

Then point it at your own chunks, or at a folder of documents:

```sh
uvx chunkvet chunks.jsonl                 # lint chunks you already produced
uvx chunkvet ./docs --chunk-size 800      # preview what a simple splitter does to your docs
uvx chunkvet chunks.jsonl --json          # machine-readable report for CI
```

## Rules

| Code | Name | Severity | What it catches |
| :-- | :-- | :-- | :-- |
| CV001 | split-table | error | A table continues across a chunk boundary, or a chunk has table rows without their header and separator. |
| CV002 | split-code-fence | error | A chunk leaves a fenced code block open, or starts inside one opened in an earlier chunk. |
| CV003 | orphan-heading | error | A chunk ends with a heading whose text is elsewhere, or holds only headings. |
| CV004 | mid-sentence | warning | A chunk ends without punctuation and the next chunk of the same source carries on in lower case. Code, tables and lists are skipped. |
| CV005 | tiny-chunk | warning | Fewer tokens than `--min-tokens`. |
| CV006 | oversize-chunk | error | More tokens than `--max-tokens`, so the embedding model is likely to truncate it. |
| CV007 | overlap-anomaly | warning | More than half of a chunk repeats the one before, or there is no overlap where the source usually has some. |
| CV008 | empty-or-duplicate | warning | A whitespace-only chunk, or an exact copy of an earlier chunk. |

For CV007, shared runs shorter than 8 characters do not count as overlap, and missing overlap is not reported
where the next chunk starts a new section with a heading.

## Input formats

The input mode is chosen from the path.

### Chunks files

A `.jsonl` file with one chunk per line, or a `.json` file holding an array, in split order:

```json
{"id": 10, "source": "docs/pricing.md", "text": "| Plan | Price |\n| :--- | ----: |\n| Free | $0 |"}
{"id": 11, "source": "docs/pricing.md", "text": "| Team | $99 |"}
```

| Field | Keys looked for | Notes |
| :-- | :-- | :-- |
| Text | `text`, `content`, `page_content`, `chunk`, `body` | Override with `--text-key`. |
| Source document | `source`, `metadata.source`, `doc_id`, `document_id` | Override with `--source-key`. Boundary rules compare only neighbouring chunks of the same source. Without one, the file is one source. |
| Id | `id` | Optional. Reports use the zero-based index otherwise. |

A bare JSON string is also accepted as a chunk.

### Documents

A directory, or a single `.md`, `.mdx`, `.markdown`, `.txt` or `.rst` file. chunkvet splits each file with its
own recursive character splitter (paragraphs, then lines, sentences and words, then a hard cut) using
`--chunk-size` and `--chunk-overlap` in characters, then lints the result. Directory scans skip hidden
directories, `node_modules`, `__pycache__` and `venv`.

## Flags

| Flag | Default | Meaning |
| :-- | :-- | :-- |
| `--text-key KEY` | auto | Key that holds the chunk text (chunks files). |
| `--source-key KEY` | auto | Key that names the source document (chunks files). |
| `--chunk-size N` | 1000 | Characters per chunk (documents). |
| `--chunk-overlap N` | 100 | Characters shared by neighbouring chunks (documents). Must be smaller than the chunk size. |
| `--min-tokens N` | 20 | Report chunks below this size. |
| `--max-tokens N` | 512 | Report chunks above this size. |
| `--tokenizer heuristic\|tiktoken` | `heuristic` | `tiktoken` needs `pip install 'chunkvet[tiktoken]'`. |
| `--select CODES` | all | Run only these comma-separated rule codes. |
| `--ignore CODES` | none | Skip these rule codes. |
| `--fail-on error\|warning\|never` | `error` | Lowest severity that makes the exit code 1. |
| `--top N` | 5 | Number of worst boundaries to preview. |
| `--json` | off | Print a JSON report and nothing else. |
| `--no-color` | off | Disable ANSI colour. `NO_COLOR` and non-terminal output do the same; `FORCE_COLOR=1` keeps colour. |
| `--version`, `-h`, `--help` | | Print the version or the help text. |

## Exit codes

| Code | Meaning |
| :-- | :-- |
| 0 | No findings at or above `--fail-on`. |
| 1 | At least one finding at or above `--fail-on`. |
| 2 | Usage or input error: missing path, unsupported file type, invalid JSON (with the line number), no text key, no chunks, unknown rule code or unavailable tokenizer. |

## JSON output

`--json` prints one object. This is an excerpt of the report for `examples/chunks.jsonl`, with the `rules` and
`findings` lists shortened to one entry each:

```json
{
  "version": 1,
  "summary": {
    "sources": 5,
    "chunks": 17,
    "errors": 5,
    "warnings": 7,
    "tokens": { "min": 1, "median": 41, "max": 580, "tokenizer": "heuristic" }
  },
  "rules": [
    { "code": "CV001", "name": "split-table", "severity": "error", "count": 1 }
  ],
  "findings": [
    {
      "code": "CV001",
      "severity": "error",
      "source": "docs/pricing.md",
      "chunk": 10,
      "next_chunk": 11,
      "message": "table continues across the boundary"
    }
  ]
}
```

`next_chunk` is present only for findings about a boundary. Findings are ordered by source, then chunk.

## Integrations

### GitHub Action

```yaml
name: Chunk lint
on:
  pull_request:
    paths: ["docs/**"]

jobs:
  chunkvet:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: UjwalAKrishna/chunkvet@v1
        with:
          path: docs
          args: --chunk-size 800
```

| Input | Required | Default | Meaning |
| :-- | :-- | :-- | :-- |
| `path` | yes | | Chunks file, document or directory to lint. |
| `args` | no | empty | Extra flags, separated by spaces. |
| `version` | no | `latest` | chunkvet version to install from PyPI. |

### pre-commit

```yaml
repos:
  - repo: https://github.com/UjwalAKrishna/chunkvet
    rev: v1.0.0
    hooks:
      - id: chunkvet
        args: [docs/]
```

`args` names the path to lint. The hook runs when a `.jsonl`, `.json`, `.md`, `.mdx`, `.markdown`, `.txt` or
`.rst` file is staged, and lints that whole path rather than only the staged files.

### Python library

```python
from chunkvet import lint_chunks

report = lint_chunks([{"text": "## Refunds", "source": "faq.md"}])
print(report["summary"]["errors"], [f["code"] for f in report["findings"]])  # 1 ['CV003', 'CV005']
```

`lint_chunks` takes strings or mappings in split order and returns the same structure as `--json`. It accepts
`text_key`, `source_key`, `min_tokens`, `max_tokens`, `tokenizer`, `select` and `ignore`.

## Deploy the site

The site in `website/` is static, with no build step. `wrangler.toml` points Cloudflare Pages at it:

```sh
npx wrangler login
npx wrangler pages project create chunkvet --production-branch main --force   # first time only
npx wrangler pages deploy website --project-name chunkvet --branch main
```

Cloudflare's "Deploy to Cloudflare" button supports Workers projects only, not Pages, so this repository does not
include one. To deploy a fork from the dashboard, create a Pages project connected to the repository, leave the
build command empty and set the output directory to `website`.

## Tech stack

- Python 3.10 or newer, standard library only; `tiktoken` as an optional extra
- hatchling for packaging; ruff, mypy (strict) and pytest for checks; GitHub Actions for CI and releases
- Plain HTML, CSS and JavaScript on Cloudflare Pages for the site
- Node, Playwright and ffmpeg to regenerate the demo media ([scripts/demo](https://github.com/UjwalAKrishna/chunkvet/tree/main/scripts/demo))

## Limitations

- Token counts are estimates by default: `max(ceil(characters / 4), words * 4 // 3)`. Real counts depend on your
  embedding model's tokenizer. `--tokenizer tiktoken` counts with `cl100k_base`, which may still differ from it.
- The structure rules are Markdown-centric: pipe and grid tables, backtick and tilde fences, `#` and underlined
  headings. HTML tables and PDF layout are not understood.
- The built-in splitter is a baseline for previewing size-based splitting. It is not a copy of any library's
  splitter; to check your own pipeline, export its chunks to JSONL.
- CV004 is a heuristic. It needs the next chunk to start in lower case, so it misses sentences that resume with a
  capital letter and does not fire for scripts without letter case.
- "Worst boundaries" previews only findings about a boundary. Others, such as oversize or duplicate chunks, are
  counted in the table and listed in `--json`.
- chunkvet reports damage. It does not fix or re-split chunks, and it does not measure retrieval quality.

## Roadmap

Ideas under consideration, not commitments:

- GitHub annotations or SARIF output, so findings show up on pull requests
- Detection of split HTML tables
- A preview for findings that concern a single chunk

## Contributing

Bug reports with a chunk that was flagged wrongly, or missed, are especially useful. See
[CONTRIBUTING.md](https://github.com/UjwalAKrishna/chunkvet/blob/main/CONTRIBUTING.md) for setup and conventions,
[SECURITY.md](https://github.com/UjwalAKrishna/chunkvet/blob/main/SECURITY.md) for security reports and the
[code of conduct](https://github.com/UjwalAKrishna/chunkvet/blob/main/CODE_OF_CONDUCT.md).

## Licence

[MIT](https://github.com/UjwalAKrishna/chunkvet/blob/main/LICENSE)
