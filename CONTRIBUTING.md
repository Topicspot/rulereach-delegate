# Contributing

Thanks for taking the time. Small, focused pull requests are the easiest to merge.

## Setup

```bash
uv sync --extra dev
uv run python -m pytest -q
```

`bash scripts/check.sh` runs the full gate: ruff, mypy in strict mode, pytest, vulture,
pip-audit, markdownlint, the tool on itself, and, when they are installed, gitleaks and
lychee. CI runs a subset of the same commands, so a green local gate means a green CI.

## Adding a check

1. Find the sentence in the Claude Code documentation that defines the behaviour, and add it
   to `docs/semantics.md` with the date you read it. A check without a source does not land:
   guessing a runtime rule is how a linter starts lying.
2. Add a directory tree under `tests/fixtures/broken/` that triggers it, and make sure
   `tests/fixtures/clean/` stays clean.
3. Write the finding so it says what the definition loses, not how the file is written.
   Message, one-line fix, documentation URL.
4. Run the tool over a few large public collections of subagents before you open the pull
   request. A check that fires on prose is worse than no check.

## Reporting a false positive

Open an issue with the smallest agent or skill file that reproduces it and the command you
ran. False positives are treated as bugs, not as opinions.
