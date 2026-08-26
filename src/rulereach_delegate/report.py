"""Terminal and JSON output."""

from __future__ import annotations

import json
from collections.abc import Iterable

from .model import Finding, Repo, Severity
from .startup import Startup, compose
from .tools import BACKGROUND_KEEPS

MARK = {Severity.ERROR: "x", Severity.WARNING: "!", Severity.NOTE: "-"}
PREFIX = "rulereach-delegate:"


def format_findings(findings: list[Finding]) -> str:
    """Group findings by file, one line each, with the fix and the source of truth."""
    if not findings:
        return f"{PREFIX} every delegation keeps what its definition promises."
    lines: list[str] = []
    current = ""
    for finding in findings:
        if finding.relpath != current:
            current = finding.relpath
            lines.append(current)
        lines.append(f"  {MARK[finding.severity]} {finding.check} {finding.message}")
        lines.append(f"      fix: {finding.hint}")
        lines.append(f"      docs: {finding.doc}")
    lines.append("")
    lines.append(summary(findings))
    return "\n".join(lines)


def summary(findings: Iterable[Finding]) -> str:
    counts = dict.fromkeys(Severity, 0)
    for finding in findings:
        counts[finding.severity] += 1
    return (
        f"{PREFIX} {counts[Severity.ERROR]} error(s), "
        f"{counts[Severity.WARNING]} warning(s), {counts[Severity.NOTE]} note(s)"
    )


def _memory_column(startup: Startup) -> str:
    return "CLAUDE.md" if startup.loads_memory else "no CLAUDE.md"


def _tools_column(startup: Startup) -> str:
    resolution = startup.resolution
    if resolution is None:
        return "inherits tools"
    dropped = len(resolution.dropped_always) + len(resolution.dropped_background)
    text = f"{len(resolution.kept)} tool(s)"
    return f"{text}, {dropped} dropped" if dropped else text


def format_inventory(repo: Repo) -> str:
    """One line per definition: what it is, whether it loads memory, what tools survive."""
    if not repo.definitions:
        return f"{PREFIX} no subagent definitions and no forking skills found."
    rows = [(definition, compose(repo, definition)) for definition in repo.definitions]
    width = max(len(definition.relpath) for definition, _ in rows)
    lines = []
    for definition, startup in rows:
        skills = (
            f", {len(startup.preloaded_skills)} preloaded skill(s)"
            if (startup.preloaded_skills)
            else ""
        )
        lines.append(
            f"{definition.relpath.ljust(width)}  {definition.kind.value:<14} "
            f"{startup.agent_type:<20} {_memory_column(startup):<12} "
            f"{_tools_column(startup)}{skills}"
        )
    return "\n".join(lines)


def format_explain(repo: Repo, startup: Startup) -> str:
    """Spell out the documented startup composition for one definition."""
    definition = startup.definition
    lines = [f"{definition.label} ({definition.relpath}, {definition.kind.value})", ""]
    lines.append("Reaches it at startup:")
    lines.append(
        "  - its own system prompt: "
        + (
            "the skill content, injected as the task"
            if definition.kind.value == "forking skill"
            else "the markdown body of this file"
        )
    )
    if startup.loads_memory:
        if repo.memory:
            for memory in repo.memory:
                lines.append(f"  - {memory.relpath} ({len(memory.directives)} instruction line(s))")
        else:
            lines.append("  - the CLAUDE.md hierarchy, which is empty in this repository")
        lines.append("  - git status snapshot from the start of the parent session")
    for name in startup.preloaded_skills:
        found = repo.skill(name)
        where = found.relpath if found else "not found in this repository"
        lines.append(f"  - preloaded skill {name} ({where})")
    lines.append("")
    lines.append("Does not reach it:")
    if not startup.loads_memory:
        prohibitions = sum(1 for directive in repo.directives if directive.prohibition)
        lines.append(
            f"  - the CLAUDE.md hierarchy: {len(repo.directives)} instruction line(s), "
            f"{prohibitions} of them prohibitions, and the git status snapshot"
        )
    lines.append("  - the parent conversation history and the files already read")
    lines.append("  - skills invoked in the parent session, unless named in the skills field")
    lines.append("  - the output style and the parent's auto memory")
    resolution = startup.resolution
    lines.append("")
    if resolution is None:
        lines.append("Tools: inherits every tool available to subagents.")
    else:
        lines.append(f"Tools kept: {', '.join(resolution.kept) or 'none'}")
        if resolution.dropped_always:
            lines.append(
                "Tools removed from every subagent: " + ", ".join(resolution.dropped_always)
            )
        if resolution.dropped_background:
            lines.append(
                "Tools removed in the background: " + ", ".join(resolution.dropped_background)
            )
        if resolution.depth_limited:
            lines.append(
                "Tools removed at the subagent depth limit: " + ", ".join(resolution.depth_limited)
            )
    lines.append(
        "Runs in the "
        + ("background (the default)" if startup.background else "foreground")
        + "; a background subagent keeps only a fixed set of built-in tools, "
        + f"{len(BACKGROUND_KEEPS)} of them, plus every MCP tool."
    )
    return "\n".join(lines)


def as_json(
    *,
    findings: list[Finding] | None = None,
    repo: Repo | None = None,
    startup: Startup | None = None,
) -> str:
    payload: dict[str, object] = {}
    if findings is not None:
        counts = dict.fromkeys((severity.value for severity in Severity), 0)
        for finding in findings:
            counts[finding.severity.value] += 1
        payload["findings"] = [finding.as_dict() for finding in findings]
        payload["counts"] = counts
    if repo is not None:
        payload["definitions"] = [
            _definition_payload(repo, compose(repo, definition)) for definition in repo.definitions
        ]
        payload["memory"] = [
            {
                "path": memory.relpath,
                "directives": len(memory.directives),
                "prohibitions": sum(1 for item in memory.directives if item.prohibition),
            }
            for memory in repo.memory
        ]
    if startup is not None:
        payload["definition"] = _definition_payload(repo, startup)
    return json.dumps(payload, indent=2, sort_keys=True)


def _definition_payload(repo: Repo | None, startup: Startup) -> dict[str, object]:
    resolution = startup.resolution
    payload: dict[str, object] = {
        "path": startup.definition.relpath,
        "name": startup.definition.label,
        "kind": startup.definition.kind.value,
        "scope": startup.definition.scope.value,
        "agent_type": startup.agent_type,
        "agent_resolves": startup.agent_resolves,
        "loads_claude_md": startup.loads_memory,
        "background": startup.background,
        "preloaded_skills": list(startup.preloaded_skills),
        "inherits_tools": startup.inherits_tools,
    }
    if resolution is not None:
        payload["tools"] = {
            "kept": list(resolution.kept),
            "dropped_always": list(resolution.dropped_always),
            "dropped_background": list(resolution.dropped_background),
            "depth_limited": list(resolution.depth_limited),
        }
    if repo is not None and not startup.loads_memory:
        payload["missing_directives"] = len(repo.directives)
    return payload
