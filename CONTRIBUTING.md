# Contributing to chunkvet

Thanks for your interest in chunkvet. This document covers local setup, the checks every change must pass,
how to add a rule, and the branch and commit conventions.

## Setup

Python 3.10 or newer is required.

```sh
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Checks

Run these before opening a pull request. All of them must pass.

```sh
ruff check .
ruff format --check .
mypy src
pytest
python -m build
```

CI runs the same commands, with tests on Python 3.10 to 3.13 on Linux and on Python 3.13 on macOS and Windows.

## Adding a rule

Rules live in `src/chunkvet/rules.py`. Each rule is one pure function that takes the parsed chunks and returns
findings, and is registered in the rule registry in the same module.

1. Add the function, with a docstring that states what it detects and its default severity.
2. Register it in the rule registry.
3. Add tests in `tests/test_rules.py`: one positive case (input that must produce the finding) and one negative
   case (similar input that must not).
4. Update the rules table in `SPEC.md` only if the behaviour is part of the agreed contract. Behaviour changes
   need a discussion in an issue first.

## Branches and commits

- Branch from `develop`. Branch names use one of the prefixes `feat/`, `fix/`, `core/`, `docs/`, `chore/` or
  `refactor/`, followed by a short kebab-case description, for example `fix/table-boundary-detection`.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/): `<type>(<scope>): <summary>`, for
  example `feat(rules): add overlap anomaly check`. Use the imperative mood, lower case, and no trailing full stop.
- Keep each commit to one point. Several small commits are easier to review than one large one.

## Pull requests

- Open pull requests against `develop`, not `main`.
- Describe the change in a short summary, list the changes, and state the commands you ran and their results.
- Keep unrelated changes out of the same pull request.

## Reporting issues

Use the issue templates. For security problems, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## Code of conduct

Participation in this project is governed by the [Code of Conduct](CODE_OF_CONDUCT.md).
