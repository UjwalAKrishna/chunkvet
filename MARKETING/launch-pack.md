# Launch pack

Text in square brackets is for you to fill in or delete. Post nothing until `uvx chunkvet` works from PyPI and
the site is live.

## Product Hunt

Tagline (under 60 characters):

> Lint your RAG chunks before you embed them

Description:

> chunkvet is an open-source Python CLI that checks RAG chunks for split Markdown tables, broken code fences,
> orphaned headings, mid-sentence cuts and odd sizes, then fails CI before you pay to embed them. No LLM calls,
> no runtime dependencies.

First comment (maker story):

> Hi all. When a RAG answer is wrong, it is tempting to tune the embedding model, the vector database or the
> reranker. Sometimes the problem is earlier and much simpler: the splitter cut a pricing table in half, or left a
> heading in one chunk and its paragraph in the next.
>
> [your own experience here]
>
> The usual way to find this is to print chunks in a notebook and read them. chunkvet does that reading for you.
> It runs eight structural rules over your chunks (or over your documents, split by a simple built-in splitter),
> shows the worst cuts, and sets an exit code so CI can block a bad change.
>
> Choices I made on purpose: standard library only, no model calls, and rules you can read in one file. Token
> counts are estimates unless you install the tiktoken extra, and the structure rules are Markdown-centric.
>
> If it flags something that is fine, or misses damage in your chunks, I would like to see the example.

Gallery captions:

1. The report: eight rules, counted by severity, for a set of chunks.
2. A pricing table split between chunk 10 and chunk 11, shown at the cut.
3. A Python function cut in the middle of a code block.
4. Point it at a docs folder to preview what size-based splitting does to it.
5. A JSON report and exit code for CI.

## Hacker News

Title:

> Show HN: chunkvet - a linter for RAG chunks (split tables, broken code fences)

URL: `https://github.com/UjwalAKrishna/chunkvet`

First comment:

> chunkvet is a stdlib-only Python CLI that looks for structural damage in chunks before they are embedded.
>
> Input is either JSONL/JSON chunks you already produced, or a folder of Markdown/text files that it splits with
> its own recursive character splitter. The rules are line-level, not a full Markdown parser: table runs, fence
> state, headings at the end of a chunk, sentence continuation, size limits, suffix/prefix overlap and duplicates.
>
> Two details that took care. Fence state is carried from one chunk to the next, so a chunk that closes one block
> and opens another is caught even though it holds an even number of fences. And overlapping splitters repeat
> text, so the rules look past the repeated part: a heading that overlap copied into the next chunk, above its
> body, is not reported.
>
> Limits: token counts are estimated unless you use the tiktoken extra, HTML tables are not detected, and the
> mid-sentence rule is a heuristic that needs the next chunk to start in lower case.
>
> [your own reason for building it]
>
> I would like to hear which kinds of damage you see that these eight rules miss.

## Reddit

Read each subreddit's rules on self-promotion before posting, and answer comments.

### r/Rag

Check r/Rag's self-promotion rules first.

Title: Check your chunks for split tables and broken code blocks before embedding

> Before changing embedding models, it is worth reading what the splitter actually produced. Things to look for:
> table rows that lost their header, a code fence opened in one chunk and closed in another, a heading at the end
> of a chunk, and very small or very large chunks.
>
> I wrote a small open-source CLI that checks for these: `uvx chunkvet chunks.jsonl`. It reads JSONL with `text`
> or `page_content` and a source key, so exporting from most pipelines is a short loop. It makes no model calls.
>
> [your own example of a broken chunk here]
>
> What other kinds of chunk damage have you run into? https://github.com/UjwalAKrishna/chunkvet

### r/Python

Check r/Python's self-promotion rules first, including its required format for project posts.

Title: chunkvet: a stdlib-only linter for text chunks

> **What my project does:** reads text chunks from JSONL/JSON, or splits Markdown files itself, and reports
> structural damage such as split tables, unclosed code fences and orphaned headings. Exit codes make it usable
> in CI and pre-commit. There is also `lint_chunks()` for use from Python.
>
> **Target audience:** people who build retrieval pipelines and want a check between splitting and embedding.
>
> **Comparison:** splitter libraries produce chunks; chunkvet checks the chunks they produced. It is not an
> evaluation framework and does not score retrieval.
>
> Design notes: no runtime dependencies, strict mypy, rules as pure functions.
> https://github.com/UjwalAKrishna/chunkvet

### r/LocalLLaMA

Check r/LocalLLaMA's self-promotion rules first.

Title: An offline check for RAG chunk damage, no LLM involved

> If you run retrieval locally, bad chunks still reach the model. chunkvet is a small CLI that reads your chunks
> and flags split tables, broken code blocks, orphaned headings and oversize chunks that the embedding model
> would be likely to truncate. It runs offline with the default tokenizer and has no dependencies.
>
> Set `--max-tokens` to your embedding model's limit. The default token count is an estimate, so leave a margin.
>
> https://github.com/UjwalAKrishna/chunkvet

## X thread

1. Before you embed your documents, look at what your text splitter did to them. A table cut in half is still
   valid text, so nothing fails. #RAG #LLM
2. chunkvet is a small open-source linter for chunks. `uvx chunkvet chunks.jsonl` #Python
3. It catches split tables, broken code fences, orphaned headings, mid-sentence cuts, tiny and oversize chunks,
   overlap anomalies and duplicates. [attach assets/demo.mp4]
4. No chunks yet? Point it at a docs folder and it shows what size-based splitting does:
   `uvx chunkvet ./docs --chunk-size 800`
5. Exit code 1 on errors, `--json` for scripts, a GitHub Action and a pre-commit hook. No LLM calls, no runtime
   dependencies. #OpenSource #DevTools
6. Code and demo: https://github.com/UjwalAKrishna/chunkvet and https://chunkvet.pages.dev
   Tell me what it gets wrong.

## LinkedIn

> A wrong answer from a RAG system can start long before the model: in the step that cuts documents into chunks.
>
> A table loses its header. A code example is split in two. A heading ends up in a different chunk from the text
> under it. Nothing raises an error, and the chunks are embedded anyway.
>
> [your own experience here]
>
> I built chunkvet, a small open-source Python CLI that checks for this damage and fails CI when it finds it.
> No model calls and no dependencies: just structural rules you can read.
>
> https://github.com/UjwalAKrishna/chunkvet
>
> #RAG #LLM #Python #OpenSource #DeveloperTools

## Directories

All free to list at the time of writing as far as known. Verify before submitting: that the site still accepts
submissions, what its rules are and whether the free tier still exists.

| Directory | Notes | Status |
| :-- | :-- | :-- |
| Terminal Trove | Directory of terminal tools | verify before submitting |
| Console.dev | Developer tool newsletter, takes suggestions | verify before submitting |
| DevHunt | Launch board for developer tools | verify before submitting |
| LibHunt | Open-source project index | verify before submitting |
| AlternativeTo | Software directory | verify before submitting |
| SaaSHub | Software directory | verify before submitting |
| Uneed | Launch directory with a free queue | verify before submitting |
| Peerlist Launchpad | Weekly project launches | verify before submitting |
| PyCoder's Weekly | Python newsletter, takes link submissions | verify before submitting |
| Python Weekly | Python newsletter | verify before submitting |

## Awesome lists

Read each list's contribution guide first. Several expect a project to have been public for a while or to have
some adoption, so send these some weeks after launch.

| List | Section | Status |
| :-- | :-- | :-- |
| `Danielskry/Awesome-RAG` | Chunking | verify before submitting |
| `tensorchord/Awesome-LLMOps` | Data > Data Management | verify before submitting |
| `analysis-tools-dev/static-analysis` | Markdown tools (has its own inclusion criteria) | verify before submitting |
| `caramelomartins/awesome-linters` | Markdown (little recent activity) | verify before submitting |
| `sdras/awesome-actions` | Community Resources > Utility (little recent activity) | verify before submitting |

Suggested entry:

> [chunkvet](https://github.com/UjwalAKrishna/chunkvet) - Lints RAG chunks for split tables, broken code fences
> and orphaned headings before they are embedded.
