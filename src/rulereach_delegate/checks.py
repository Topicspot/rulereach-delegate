"""The checks. One function per check, each returning findings for the whole repository."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable

from .discovery import split_list
from .model import (
    DOC_FIELDS,
    DOC_FORK,
    DOC_PRELOAD,
    DOC_SKIPPED,
    DOC_STARTUP,
    DOC_TOOLS,
    DOC_ZERO_TOOLS,
    Definition,
    Finding,
    Kind,
    Repo,
    Scope,
    Severity,
)
from .startup import NO_MEMORY_AGENTS, Startup, agent_names, compose
from .tools import BACKGROUND_KEEPS, is_mcp

AGENT_FIELDS = frozenset(
    {
        "name",
        "description",
        "tools",
        "disallowedTools",
        "model",
        "permissionMode",
        "maxTurns",
        "skills",
        "mcpServers",
        "hooks",
        "memory",
        "background",
        "effort",
        "isolation",
        "color",
        "initialPrompt",
    }
)

MODEL_ALIASES = frozenset({"sonnet", "opus", "haiku", "fable", "inherit"})

#: Fields that belong to a skill, not to a subagent. Writing one here is a real mistake,
#: while an extra key a repository uses for its own catalogue is only noise.
SKILL_FIELDS = frozenset(
    {
        "allowed-tools",
        "disallowed-tools",
        "context",
        "agent",
        "disable-model-invocation",
        "argument-hint",
        "license",
        "compatibility",
    }
)

_WORD = "[A-Za-z0-9][A-Za-z0-9._-]*"


def _finding(
    check: str,
    severity: Severity,
    definition: Definition,
    message: str,
    hint: str,
    doc: str,
) -> Finding:
    return Finding(
        check=check,
        severity=severity,
        relpath=definition.relpath,
        subject=definition.label,
        message=message,
        hint=hint,
        doc=doc,
    )


def not_loaded(repo: Repo) -> list[Finding]:
    """Frontmatter problems that make Claude Code skip the file without saying so."""
    findings: list[Finding] = []
    for definition in repo.definitions:
        if definition.kind is not Kind.AGENT_FILE:
            continue
        plugin = definition.scope is Scope.PLUGIN
        if not definition.parsed:
            # A plugin subagent with unparsable frontmatter still loads, under its filename.
            findings.append(
                _finding(
                    "not-loaded",
                    Severity.WARNING if plugin else Severity.ERROR,
                    definition,
                    f"frontmatter does not parse: {definition.parse_error}",
                    "fix the YAML; a plugin agent then loads under its filename, a project "
                    "agent is skipped entirely and only says so in the debug log",
                    DOC_SKIPPED,
                )
            )
            continue
        name = definition.name
        if not name:
            findings.append(
                _finding(
                    "not-loaded",
                    Severity.WARNING if plugin else Severity.ERROR,
                    definition,
                    "no name in the frontmatter, so the file is treated as documentation",
                    "add a name field, or move the file out of the agents directory if it "
                    "really is documentation",
                    DOC_SKIPPED,
                )
            )
            continue
        if ":" in name or name.startswith("-"):
            findings.append(
                _finding(
                    "not-loaded",
                    Severity.ERROR,
                    definition,
                    f"name {name!r} starts with a hyphen or contains a colon, "
                    "so the file is skipped",
                    "use lowercase letters and hyphens; a colon is reserved for "
                    "plugin-scoped identifiers",
                    DOC_SKIPPED,
                )
            )
        if not str(definition.frontmatter.get("description") or "").strip():
            findings.append(
                _finding(
                    "not-loaded",
                    Severity.ERROR,
                    definition,
                    "a name but no description, so the file is skipped",
                    "add a description saying when Claude should delegate to this agent",
                    DOC_SKIPPED,
                )
            )
    return findings


def unknown_fields(repo: Repo) -> list[Finding]:
    """Fields that look like configuration but are not read from an agent file."""
    findings: list[Finding] = []
    for definition in repo.definitions:
        if definition.kind is not Kind.AGENT_FILE or not definition.parsed:
            continue
        for key in sorted(definition.frontmatter):
            if key in AGENT_FIELDS:
                continue
            hint = "remove it, or keep it if another tool of yours reads it"
            severity = Severity.NOTE
            near_miss = _near_miss(key)
            if key in SKILL_FIELDS:
                severity = Severity.WARNING
                hint = (
                    f"{key} is a skill field, not a subagent field; "
                    "use tools and disallowedTools here"
                )
            elif near_miss:
                severity = Severity.WARNING
                hint = f"did you mean {near_miss}?"
            findings.append(
                _finding(
                    "unknown-field",
                    severity,
                    definition,
                    f"{key!r} is not a documented subagent field, so it is ignored",
                    hint,
                    DOC_FIELDS,
                )
            )
    return findings


def _near_miss(key: str) -> str | None:
    """A documented field this key differs from only in case or in a trailing letter."""
    lowered = key.lower().rstrip("s")
    for field in AGENT_FIELDS:
        if field == key:
            continue
        if field.lower().rstrip("s") == lowered:
            return field
    return None


def _mentions_skill(body: str, name: str) -> bool:
    """True when the body names a skill *as a skill*.

    A bare match is not enough: repositories name binaries, directories and slash commands
    after their skills. The word "skill" has to appear beside the name on the same line, which
    is how an author writes an instruction to use one.
    """
    pattern = re.escape(name)
    window = r"[^\n]{0,40}?"
    return bool(
        re.search(rf"(?i)skill{window}(?<![\w-]){pattern}(?![\w-])", body)
        or re.search(rf"(?i)(?<![\w-]){pattern}(?![\w-]){window}skill", body)
    )


def _tool_findings(definition: Definition, startup: Startup) -> list[Finding]:
    resolution = startup.resolution
    if resolution is None:
        return []
    findings: list[Finding] = []
    if resolution.dropped_always:
        names = ", ".join(resolution.dropped_always)
        findings.append(
            _finding(
                "tools-removed",
                Severity.WARNING,
                definition,
                f"{names} is removed from every subagent, even when listed in tools",
                "drop it from the list; for ExitPlanMode, set permissionMode: plan instead",
                DOC_TOOLS,
            )
        )
    if resolution.dropped_background:
        names = ", ".join(resolution.dropped_background)
        findings.append(
            _finding(
                "tools-background-removed",
                Severity.WARNING,
                definition,
                f"{names} is dropped for a background subagent, which is the default, "
                "and the removal reports no error",
                "keep the agent in the foreground for this work, or drop the tool from the "
                "list so the definition says what the agent really gets",
                DOC_TOOLS,
            )
        )
    if resolution.empty:
        findings.append(
            _finding(
                "tools-zero",
                Severity.ERROR,
                definition,
                "no entry in tools survives the documented filters, so the agent fails to launch",
                "list tools the agent can actually keep, such as "
                + ", ".join(sorted(BACKGROUND_KEEPS)[:4]),
                DOC_ZERO_TOOLS,
            )
        )
    denied = set(split_list(definition.frontmatter.get("disallowedTools")))
    both = sorted(denied.intersection(startup.declared_tools))
    if both:
        findings.append(
            _finding(
                "tools-denied-conflict",
                Severity.NOTE,
                definition,
                f"{', '.join(both)} appears in tools and in disallowedTools, so it is denied",
                "remove it from one of the two lists",
                DOC_FIELDS,
            )
        )
    return findings


def _skill_findings(repo: Repo, definition: Definition, startup: Startup) -> list[Finding]:
    findings: list[Finding] = []
    for name in startup.preloaded_skills:
        skill = repo.skill(name)
        if skill is None:
            findings.append(
                _finding(
                    "skill-missing",
                    Severity.WARNING,
                    definition,
                    f"skills lists {name!r}, which is not a skill in this repository",
                    "check the name, or keep it if the skill is installed at user scope; a "
                    "missing skill is skipped with only a debug-log warning",
                    DOC_PRELOAD,
                )
            )
            continue
        if not skill.model_invocable:
            findings.append(
                _finding(
                    "skill-not-preloadable",
                    Severity.ERROR,
                    definition,
                    f"skills lists {name!r}, which sets disable-model-invocation: true "
                    "and cannot be preloaded",
                    "drop it from skills, or remove disable-model-invocation from the skill",
                    DOC_PRELOAD,
                )
            )
    if definition.kind is not Kind.AGENT_FILE:
        return findings
    can_invoke = (
        not startup.declared_tools or "Skill" in startup.declared_tools
    ) and "Skill" not in split_list(definition.frontmatter.get("disallowedTools"))
    for skill in repo.skills:
        name = skill.name
        if name in startup.preloaded_skills or len(name) < 4 or "-" not in name:
            continue
        if not _mentions_skill(definition.body, name):
            continue
        if can_invoke:
            findings.append(
                _finding(
                    "skill-not-preloaded",
                    Severity.NOTE,
                    definition,
                    f"the prompt mentions the {name!r} skill, which is not in skills, "
                    "so the agent starts without its content",
                    f"add {name} to the skills field to inject the full content at startup, "
                    "or leave it to the Skill tool if a lookup is enough",
                    DOC_PRELOAD,
                )
            )
        else:
            findings.append(
                _finding(
                    "skill-unreachable",
                    Severity.ERROR,
                    definition,
                    f"the prompt mentions the {name!r} skill, but it is not preloaded and "
                    "the agent has no Skill tool",
                    f"add {name} to the skills field, or add Skill to tools",
                    DOC_PRELOAD,
                )
            )
    return findings


def _fork_findings(repo: Repo, definition: Definition, startup: Startup) -> list[Finding]:
    findings: list[Finding] = []
    if definition.kind is not Kind.FORKING_SKILL:
        return findings
    if not startup.agent_resolves:
        known = ", ".join(sorted(agent_names(repo))[:6])
        findings.append(
            _finding(
                "fork-agent-unresolved",
                Severity.ERROR,
                definition,
                f"agent: {startup.agent_type!r} does not resolve to a known agent type, "
                "so the fork runs on a general-purpose agent with a wider tool pool",
                f"name an agent that exists, such as one of: {known}",
                DOC_FORK,
            )
        )
    if startup.agent_type in NO_MEMORY_AGENTS and repo.directives:
        prohibitions = sum(1 for directive in repo.directives if directive.prohibition)
        findings.append(
            _finding(
                "fork-skips-memory",
                Severity.WARNING,
                definition,
                f"agent: {startup.agent_type} skips the CLAUDE.md hierarchy, so "
                f"{len(repo.directives)} instruction line(s) in it, "
                f"{prohibitions} of them prohibitions, do not reach this fork",
                "restate the rules this task depends on inside the skill, or fork into an "
                "agent that loads CLAUDE.md",
                DOC_STARTUP,
            )
        )
    if startup.background:
        outside = [
            name
            for name in _allowed_tool_names(definition)
            if not is_mcp(name) and name not in BACKGROUND_KEEPS
        ]
        if outside:
            findings.append(
                _finding(
                    "fork-background-tools",
                    Severity.WARNING,
                    definition,
                    f"{', '.join(sorted(set(outside)))} is pre-approved in allowed-tools but "
                    "is not in a background subagent's tool set, and a fork runs in the "
                    "background by default",
                    "set background: false to keep the full tool set",
                    DOC_FORK,
                )
            )
    return findings


def _allowed_tool_names(definition: Definition) -> list[str]:
    """Tool names from a skill's ``allowed-tools``, without the Bash(...) argument patterns."""
    names: list[str] = []
    for entry in split_list(definition.frontmatter.get("allowed-tools")):
        match = re.match(rf"^({_WORD})", entry)
        if match:
            names.append(match.group(1))
    return names


def _model_findings(definition: Definition) -> list[Finding]:
    if definition.kind is not Kind.AGENT_FILE:
        return []
    raw = definition.frontmatter.get("model")
    if raw is None:
        return []
    value = str(raw).strip()
    if value in MODEL_ALIASES or re.match(r"^claude-[a-z0-9.\-]+$", value):
        return []
    return [
        _finding(
            "model-unknown",
            Severity.NOTE,
            definition,
            f"model {value!r} is neither an alias nor a full model ID",
            "use sonnet, opus, haiku, fable, inherit, or a full model ID such as claude-opus-5",
            DOC_FIELDS,
        )
    ]


def per_definition(repo: Repo) -> list[Finding]:
    """Checks that need the resolved startup picture for one definition."""
    findings: list[Finding] = []
    for definition in repo.definitions:
        startup = compose(repo, definition)
        findings.extend(_tool_findings(definition, startup))
        findings.extend(_skill_findings(repo, definition, startup))
        findings.extend(_fork_findings(repo, definition, startup))
        findings.extend(_model_findings(definition))
    return findings


CHECKS: tuple[Callable[[Repo], list[Finding]], ...] = (
    not_loaded,
    unknown_fields,
    per_definition,
)


def run(repo: Repo, only: Iterable[str] | None = None) -> list[Finding]:
    """Run every check and sort the findings by file, then severity."""
    wanted = set(only or ())
    findings = [finding for check in CHECKS for finding in check(repo)]
    if wanted:
        findings = [finding for finding in findings if finding.check in wanted]
    order = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.NOTE: 2}
    return sorted(findings, key=lambda item: (item.relpath, order[item.severity], item.check))
