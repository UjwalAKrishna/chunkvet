# chunkvet

Lint text chunks for broken structure, such as split tables, code fences and orphaned headings, before you embed them.

## Install

```
pip install chunkvet
```

## Usage

```
chunkvet chunks.jsonl                 # lint chunks you already produced
chunkvet ./docs --chunk-size 800      # preview what a naive splitter does to your docs
chunkvet chunks.jsonl --json          # machine-readable report for CI
```
