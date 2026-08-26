# rulereach-delegate

A CLI that audits what reaches a Claude Code subagent. Python, PyYAML is the only runtime
dependency.

## Commands

- `uv sync --extra dev` to set up.
- `bash scripts/check.sh` is the full gate and must pass before a commit.
- `uv run python -m pytest -q` for tests alone.

## Conventions

- Every check cites the documentation sentence that defines the behaviour, recorded in
  `docs/semantics.md` with the date it was read. Never guess a runtime rule.
- Findings say what a definition loses at delegation, not how the file is written.
- Fixtures under `tests/fixtures/` are real directory trees; add a case there for every new
  check, and keep `tests/fixtures/clean/` free of findings.
- A heuristic that fires on prose is a bug. Check new heuristics against large public
  collections of subagents before shipping them.
- Keep functions small and typed; mypy runs in strict mode.
