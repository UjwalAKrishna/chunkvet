# Distribution plan

## Repository metadata

Description (under 160 characters):

> Lint RAG chunks before you embed them: split Markdown tables, broken code fences, orphaned headings and more. Python CLI, no dependencies.

Topics: `rag`, `retrieval-augmented-generation`, `chunking`, `text-splitter`, `linter`, `embeddings`, `llm`,
`vector-database`, `markdown`, `nlp`, `data-quality`, `python`, `cli`, `developer-tools`, `github-actions`,
`pre-commit-hook`, `static-analysis`.

```sh
gh repo edit UjwalAKrishna/chunkvet --description "Lint RAG chunks before you embed them: split Markdown tables, broken code fences, orphaned headings and more. Python CLI, no dependencies." --homepage "https://chunkvet.pages.dev" --add-topic rag,retrieval-augmented-generation,chunking,text-splitter,linter,embeddings,llm,vector-database,markdown,nlp,data-quality,python,cli,developer-tools,github-actions,pre-commit-hook,static-analysis
```

## Publish checklist

Follow the order. PyPI comes before the Action is usable, because the Action installs from PyPI.

### 0. One-time setup

- [ ] Make the repository public (Settings > General > Danger zone). The images in the README, the links on the
      site, the Marketplace and `pre-commit` users all need this.
- [ ] Turn on two-factor authentication for the GitHub account.
- [ ] Create the GitHub environment `pypi` (Settings > Environments > New environment), or run
      `gh api -X PUT repos/UjwalAKrishna/chunkvet/environments/pypi`. Optionally add yourself as a required
      reviewer so that each upload waits for approval.
- [ ] On pypi.org, under Account > Publishing, add a pending trusted publisher:
      PyPI project name `chunkvet`, owner `UjwalAKrishna`, repository `chunkvet`, workflow `release.yml`,
      environment `pypi`. A pending publisher does not reserve the name, so tag soon after.
- [ ] Check that the name is still free: `https://pypi.org/project/chunkvet/` should not exist.

### 1. Release to main and tag

- [ ] Create a release branch and open a pull request into `main`:

```sh
git checkout develop && git pull
git checkout -b release/v1.0.0
git push -u origin release/v1.0.0
gh pr create --base main --title "chore(release): v1.0.0" --body "Release 1.0.0."
gh pr checks --watch
gh pr merge --merge --delete-branch
```

- [ ] Tag the merge commit on `main`:

```sh
git checkout main && git pull
git tag -a v1.0.0 -m "v1.0.0"
git push origin v1.0.0
gh run watch
```

`release.yml` checks that the tag is on `main` and matches the version in `pyproject.toml`, builds, publishes to
PyPI, creates the GitHub release with the sdist and wheel, and moves the `v1` tag.

### 2. PyPI

- [ ] Open `https://pypi.org/project/chunkvet/` and check that the description, images and links render.
- [ ] In a clean environment run `pipx run chunkvet --version` and `uvx chunkvet --version`.
- [ ] Run the quickstart from the README.

Keywords (set in `pyproject.toml`): rag, chunking, text splitter, linter, embeddings, llm, vector database,
retrieval augmented generation, markdown, tokens, ci, command line, documentation, quality, chunks.

### 3. GitHub Releases

- [ ] Edit the generated notes of `v1.0.0`: what the tool checks, the install command, the known limitations.
- [ ] Confirm that the sdist and wheel are attached.

### 4. GitHub Marketplace

- [ ] Open the `v1.0.0` release, choose Edit, and tick "Publish this Action to the GitHub Marketplace". Accept the
      Marketplace agreement if asked.
- [ ] Categories: Code quality (primary), Testing (secondary).
- [ ] The listing takes its name (`chunkvet`), icon and colour from `action.yml`. GitHub's documentation says the
      repository should hold only the metadata file, code and files the action needs; if the checkbox is not
      available, read the message shown on the release page.
- [ ] Test `uses: UjwalAKrishna/chunkvet@v1` in a scratch repository.

Search terms to keep in the release notes and README: RAG, chunking, text splitter, Markdown lint, embeddings, CI.

### 5. Cloudflare Pages

- [ ] Deploy from a checkout of `main`:

```sh
npx wrangler login
npx wrangler pages project create chunkvet --production-branch main --force
npx wrangler pages deploy website --project-name chunkvet --branch main
```

- [ ] Check the URL that wrangler prints. If `chunkvet.pages.dev` is taken, Cloudflare assigns a different
      subdomain; then update the URL in `website/index.html`, `website/robots.txt`, `website/sitemap.xml`,
      `README.md`, `pyproject.toml` and the repository homepage.
- [ ] Open the site, play the video and the replay, and check the browser console.
- [ ] Check the social card by pasting the URL into a post draft.

### 6. Social preview image

- [ ] Repository Settings > General > Social preview > Edit, and upload `assets/og-preview.png` (1280x640).

### 7. Announce

Use `launch-pack.md`. Post only after `uvx chunkvet` works from PyPI and the site is live.
