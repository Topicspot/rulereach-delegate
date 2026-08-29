# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## Unreleased

- Add `--include-user` and repeatable `--agents-dir` options so `check`, `list`, and
  `explain` can inspect user-scope agent directories without letting those findings change
  the repository exit code.

## [0.1.1] - 2026-08-26

First release published to PyPI. No functional changes: the `0.1.0` tag was built
before the PyPI trusted publisher existed, so the upload never happened.

## [0.1.0] - 2026-08-26

First release.

### Added

- `check`: fourteen checks over `.claude/agents/`, plugin `agents/` directories and forking
  skills, covering files Claude Code skips, the two documented tool filters, preloaded skills
  and `context: fork` targets. Exit code 1 on errors, `--strict` to fail on warnings too.
- `list`: every subagent and forking skill, with the agent type it runs as, whether it loads
  the `CLAUDE.md` hierarchy, and how many tools survive the filters.
- `explain`: the documented startup composition of one subagent, split into what reaches it
  and what does not.
- `--json` on every command, `--exclude` for fixture directories, `--check` to run one check.
- Configuration through `[tool.rulereach-delegate]` in `pyproject.toml` or
  `.rulereach-delegate.toml`.
- `docs/semantics.md`: the documentation sentences every check is built on, with the date they
  were read.

[0.1.0]: https://github.com/Topicspot/rulereach-delegate/releases/tag/v0.1.0
