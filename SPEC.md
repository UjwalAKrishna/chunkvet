# chunkvet — product specification

## 1. Problem and scope
Teams spend hours tuning vector databases, embeddings and rerankers when many bad RAG answers have a simpler cause:
the text splitter wrecked the document before it was embedded. It cut a Markdown table in half, left a `## Header`
at the bottom of one chunk while its paragraph went to the next, or split a code block mid-function. People find
this by printing chunks in a notebook or by debugging bad answers in production.
`chunkvet` is a zero-config CLI that checks chunks for structural damage before you pay to embed them.

One sharp problem: **lint chunks for broken structure and fail CI when the splitter damaged the docs.**

Out of scope: embedding, retrieval evaluation, fixing or re-splitting chunks, LLM calls, PDF or HTML parsing,
plugins, config files, a web service.

## 2. Stack
- Python `>=3.10`, **standard library only**. No runtime dependencies.
- Optional extra `chunkvet[tiktoken]` enables exact token counts with `--tokenizer tiktoken`.
- Packaging: `pyproject.toml` with `hatchling`; `src/` layout; console script `chunkvet`.
- Dev extras (`pip install -e ".[dev]"`): `ruff`, `mypy`, `pytest`, `build`.
- Commands: `ruff check .`, `ruff format --check .`, `mypy src` (strict), `pytest`, `python -m build`.

## 3. User flow
```
uvx chunkvet chunks.jsonl                 # lint chunks you already produced
uvx chunkvet ./docs --chunk-size 800      # preview what a naive splitter does to your docs
uvx chunkvet chunks.jsonl --json          # machine-readable report for CI
```

## 4. CLI contract
`chunkvet <path> [flags]`

### Input modes (chosen from the path)
1. **Chunks file** (`.jsonl`, or `.json` holding an array): one object per chunk, in split order.
   Text key auto-detected from `text`, `content`, `page_content`, `chunk`, `body` (override with `--text-key`).
   Source document from `source`, `metadata.source`, `doc_id`, `document_id` (override with `--source-key`);
   boundary rules only compare neighbouring chunks of the same source. Optional `id` used in reports,
   else the zero-based index. A bare JSON string per line is also accepted.
2. **Documents** (a directory, or a `.md`, `.mdx`, `.markdown`, `.txt`, `.rst` file): chunkvet splits each file
   itself with a built-in recursive character splitter (separators `\n\n`, `\n`, `. `, ` `, then hard cut),
   controlled by `--chunk-size` (default 1000 characters) and `--chunk-overlap` (default 100), then lints the
   result. Directory scans skip hidden directories, `node_modules`, `__pycache__` and `venv`. This shows what a typical size-based splitter does to these documents.

### Flags
| Flag | Meaning |
| :-- | :-- |
| `--text-key`, `--source-key` | Override key detection in chunks mode. |
| `--chunk-size`, `--chunk-overlap` | Splitter settings in documents mode. |
| `--min-tokens <n>` | Tiny-chunk threshold, default 20. |
| `--max-tokens <n>` | Oversize threshold, default 512. |
| `--tokenizer <heuristic\|tiktoken>` | Default `heuristic`. `tiktoken` needs the optional extra, else exit 2 with the install hint. |
| `--select <codes>`, `--ignore <codes>` | Comma-separated rule codes to run or skip. |
| `--fail-on <error\|warning\|never>` | Exit 1 threshold, default `error`. |
| `--top <n>` | Number of worst boundaries to preview, default 5. |
| `--json` | JSON report to stdout, nothing else. |
| `--no-color` | Disable ANSI colour. Also honour `NO_COLOR` and non-TTY stdout. `FORCE_COLOR=1` keeps colour when stdout is not a TTY. |
| `-h, --help`, `--version` | Usual meaning. |

Exit codes: `0` clean under `--fail-on`, `1` findings at or above the threshold, `2` usage or input error
(missing path, unreadable or invalid JSONL with the line number, no text key found, no chunks).

### Rules
| Code | Name | Severity | Detects |
| :-- | :-- | :-- | :-- |
| CV001 | split-table | error | A Markdown table continues across a chunk boundary (chunk ends in a table row and the next starts with one, without its own header), or a chunk contains table rows without the header and separator rows (at least two rows with both outer pipes). |
| CV002 | split-code-fence | error | A chunk leaves a fenced code block (``` or ~~~) open, or starts inside one opened in an earlier chunk. Fence state is carried between chunks of the same source. |
| CV003 | orphan-heading | error | A chunk ends with a heading (`#` or underlined) that has no body after it, or consists only of headings. A heading repeated by overlap at the start of the next chunk is not reported. |
| CV004 | mid-sentence | warning | A chunk ends without terminal punctuation or structure and the next chunk of the same source continues in lower case. Skipped inside code fences, tables and lists. |
| CV005 | tiny-chunk | warning | Fewer tokens than `--min-tokens`. |
| CV006 | oversize-chunk | error | More tokens than `--max-tokens` (likely truncated by the embedding model). |
| CV007 | overlap-anomaly | warning | Overlap with the previous chunk is more than 50% of the chunk, or is zero while the median overlap for that source is above zero (not reported where a new section starts, or for empty or identical chunks). |
| CV008 | empty-or-duplicate | warning | Whitespace-only chunk, or exact duplicate of an earlier chunk. |

Overlap is the longest suffix of chunk N that is a prefix of chunk N+1, ignoring whitespace at the cut (cap the search
at 2000 characters). Matches shorter than 8 characters are treated as no overlap.
Heuristic token count: `max(ceil(chars / 4), number of whitespace-separated words * 4 // 3)`. Document it as an estimate.

### Human output
1. Header line: source count, chunk count, token min / median / max.
2. Summary table: rule code, name, severity, count.
3. "Worst boundaries" (up to `--top`), ranked errors first: the last lines of chunk N, a visible cut marker line,
   the first lines of chunk N+1, with the rule code and source. Tables and code are shown verbatim so the damage is obvious.
4. Final line: `7 errors, 12 warnings in 240 chunks` (or a clean message).

### JSON output (`--json`)
```json
{
  "version": 1,
  "summary": { "sources": 3, "chunks": 240, "errors": 7, "warnings": 12,
               "tokens": { "min": 9, "median": 212, "max": 911, "tokenizer": "heuristic" } },
  "rules": [ { "code": "CV001", "name": "split-table", "severity": "error", "count": 4 } ],
  "findings": [ { "code": "CV001", "severity": "error", "source": "docs/pricing.md",
                  "chunk": 17, "next_chunk": 18, "message": "table continues across the boundary" } ]
}
```
`next_chunk` is present only for boundary findings. Findings are ordered by source, then chunk.

## 5. Folder structure
```
src/chunkvet/__init__.py    version
src/chunkvet/__main__.py    python -m chunkvet
src/chunkvet/cli.py         argparse, exit codes, wiring
src/chunkvet/loader.py      chunks-file and documents loading, key detection
src/chunkvet/splitter.py    built-in recursive character splitter (pure)
src/chunkvet/tokens.py      heuristic and optional tiktoken counters
src/chunkvet/rules.py       one function per rule (pure), rule registry
src/chunkvet/structure.py   line-level Markdown helpers used by the rules (pure)
src/chunkvet/report.py      human and JSON rendering (pure)
tests/                      one test module per source module, each rule with a positive and a negative case,
                            CLI smoke tests on examples/
examples/docs/              a few Markdown files with tables, code blocks and headings
examples/chunks.jsonl       chunks with known damage (used by tests, demo and docs)
action.yml                  composite GitHub Action
.pre-commit-hooks.yaml
website/  scripts/demo/  assets/  MARKETING/
```

## 6. Integration points
- `uvx chunkvet <path>`, `pipx run chunkvet <path>`, or `pip install chunkvet`.
- Library use: `from chunkvet import lint_chunks` returning the same structure as the JSON report (three-line snippet in README).
- **GitHub Action**: `action.yml` (composite) with inputs `path`, `args` (default empty), `version` (default latest);
  installs with pip and runs the CLI. For running on docs changes.
- **pre-commit**: `id: chunkvet`, `language: python`.

## 7. Release channels
| Channel | Install | Publish mechanism |
| :-- | :-- | :-- |
| PyPI | `uvx chunkvet` / `pip install chunkvet` | `release.yml` on `v*` tag, PyPI trusted publishing (OIDC) |
| GitHub Actions Marketplace | `uses: UjwalAKrishna/chunkvet@v1` | Manual "publish to Marketplace" tick on the GitHub Release (documented) |
| GitHub Releases | changelog, sdist and wheel attached | `release.yml` |

`pyproject.toml`: name `chunkvet`, version `1.0.0`, description, classifiers, 12-15 keywords, project URLs
(Homepage `https://chunkvet.pages.dev`, Repository, Issues, Changelog).

## 8. Website and hosting
- Target: **Cloudflare Pages**, project name `chunkvet`, URL `https://chunkvet.pages.dev`.
- `website/` is plain HTML, CSS and vanilla JS. No framework, no build step, no external fonts or scripts.
- `wrangler.toml` at repo root with `pages_build_output_dir = "website"`; `website/_headers` for cache and security headers.
- Deploy: `npx wrangler pages deploy website --project-name chunkvet`.
- Interactive demo: an in-page terminal that replays real CLI output captured from `examples/` into
  `website/demo-data.json` (scenario picker: chunks file, documents mode, `--json`).

## 9. Demo media
`scripts/demo/` holds a capture script (runs the real CLI on `examples/`), a terminal player page and a Playwright
recorder. Outputs: `assets/demo.mp4` (1920x1080, H.264, 30-60 s, under 10 MB), `assets/demo.gif` (under 5 MB),
`assets/og-preview.png` (1280x640).

## 10. Definition of done
Ruff, mypy strict, pytest and `python -m build` pass locally and in CI, which tests Python 3.10 to 3.13 on Linux
and Python 3.13 on macOS and Windows; `chunkvet examples/chunks.jsonl` prints the expected report and exits 1; every item in sections
4-9 exists.
