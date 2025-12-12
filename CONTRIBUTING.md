# Contributing

Thanks for helping improve No-git! This project values deterministic behavior, clear tests, and drift-free documentation.

## How to contribute
- Open an issue describing the change you want to make.
- Create a branch using `codex/<task-slug>`.
- Run `python -m nogit fix` then `python -m nogit verify` before opening a PR.
- Keep changes focused; add or update tests for new behavior.

## Development workflow
- Install deps: `pip install -r requirements.txt`
- Run tests: `python -m pytest -q`
- Use `python -m nogit guide` for quick status and next steps.

## Code style
- Prefer clarity over cleverness.
- Keep outputs deterministic (UTC, stable ordering).
- Avoid introducing extra dependencies.

## Pull requests
- Include a brief summary of what/why.
- Note any risks and how you tested.
- Expect CI to run `nogit verify` and fail on drift.
