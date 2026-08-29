"""Command line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, checks, report
from .config import Config
from .config import load as load_config
from .discovery import scan
from .model import Finding, Severity
from .startup import compose

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2

DESCRIPTION = (
    "Audit what reaches a Claude Code subagent: which instructions, skills and tools "
    "survive delegation, and which the documented filters drop without an error."
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rulereach-delegate", description=DESCRIPTION)
    parser.add_argument("--version", action="version", version=f"rulereach-delegate {__version__}")
    sub = parser.add_subparsers(dest="command")

    check = sub.add_parser("check", help="report what delegation silently loses")
    check.add_argument("path", nargs="?", default=".", help="repository root (default: .)")
    _add_agent_dir_args(check)
    check.add_argument("--json", action="store_true", help="machine-readable output")
    check.add_argument(
        "--strict",
        action="store_true",
        default=None,
        help="exit 1 on warnings and notes too",
    )
    check.add_argument(
        "--no-strict",
        dest="strict",
        action="store_false",
        help="ignore strict = true from the configuration file",
    )
    check.add_argument(
        "--exclude",
        action="append",
        metavar="GLOB",
        help="skip paths matching this glob, such as test fixtures (repeatable)",
    )
    check.add_argument(
        "--check",
        action="append",
        metavar="ID",
        dest="only",
        help="report only this check, by id (repeatable)",
    )

    listing = sub.add_parser("list", help="list subagents and forking skills")
    listing.add_argument("path", nargs="?", default=".")
    _add_agent_dir_args(listing)
    listing.add_argument("--json", action="store_true")
    listing.add_argument("--exclude", action="append", metavar="GLOB")

    explain = sub.add_parser("explain", help="show what one subagent starts with")
    explain.add_argument("name", help="subagent name, or the path of its definition")
    explain.add_argument("--path", default=".", help="repository root (default: .)")
    _add_agent_dir_args(explain)
    explain.add_argument("--json", action="store_true")
    explain.add_argument("--exclude", action="append", metavar="GLOB")
    return parser


def _add_agent_dir_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--include-user",
        action="store_true",
        help="also read subagents from ~/.claude/agents",
    )
    parser.add_argument(
        "--agents-dir",
        action="append",
        metavar="PATH",
        help="also read subagents from PATH (repeatable)",
    )


def _root(path: str) -> Path:
    root = Path(path)
    if not root.is_dir():
        print(f"rulereach-delegate: not a directory: {path}", file=sys.stderr)
        raise SystemExit(EXIT_USAGE)
    return root


def _settings(args: argparse.Namespace) -> tuple[Path, Config]:
    root = _root(args.path)
    return root, load_config(root)


def _excludes(args: argparse.Namespace, config: Config) -> list[str] | None:
    return args.exclude if args.exclude else config.exclude


def _agents_dirs(args: argparse.Namespace) -> list[Path] | None:
    dirs = [Path(path) for path in args.agents_dir or []]
    if args.include_user:
        dirs.append(Path.home() / ".claude" / "agents")
    return dirs or None


def _repo_findings(findings: list[Finding]) -> list[Finding]:
    return [finding for finding in findings if not finding.relpath.startswith("user:")]


def _check(args: argparse.Namespace) -> int:
    root, config = _settings(args)
    strict = args.strict if args.strict is not None else bool(config.strict)
    repo = scan(root, _excludes(args, config), _agents_dirs(args))
    findings = checks.run(repo, args.only)
    print(report.as_json(findings=findings) if args.json else report.format_findings(findings))
    exit_findings = _repo_findings(findings)
    if any(finding.severity is Severity.ERROR for finding in exit_findings):
        return EXIT_FINDINGS
    if strict and exit_findings:
        return EXIT_FINDINGS
    return EXIT_OK


def _list(args: argparse.Namespace) -> int:
    root, config = _settings(args)
    repo = scan(root, _excludes(args, config), _agents_dirs(args))
    print(report.as_json(repo=repo) if args.json else report.format_inventory(repo))
    return EXIT_OK


def _explain(args: argparse.Namespace) -> int:
    root, config = _settings(args)
    repo = scan(root, _excludes(args, config), _agents_dirs(args))
    wanted = args.name
    matches = [
        definition
        for definition in repo.definitions
        if definition.label == wanted or definition.relpath == wanted
    ]
    if not matches:
        known = ", ".join(sorted(definition.label for definition in repo.definitions))
        print(
            f"rulereach-delegate: no subagent or forking skill named {wanted!r}"
            + (f". Known: {known}" if known else " in this repository."),
            file=sys.stderr,
        )
        return EXIT_USAGE
    startup = compose(repo, matches[0])
    if args.json:
        print(report.as_json(repo=None, startup=startup))
    else:
        print(report.format_explain(repo, startup))
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "check":
        return _check(args)
    if args.command == "list":
        return _list(args)
    if args.command == "explain":
        return _explain(args)
    parser.print_help()
    return EXIT_USAGE


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
