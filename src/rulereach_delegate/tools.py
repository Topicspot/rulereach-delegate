"""The documented tool filters that narrow a subagent's tool pool.

Two filters apply, in this order (sub-agents, "Available tools"):

1. A short list is removed from every subagent, even when the ``tools`` field names it.
2. A subagent running in the background, which is the default, keeps every MCP tool but only
   a fixed list of built-in tools.

Both lists are copied from the documentation, not guessed, and the version they were read
from is recorded in ``DOC_READ``.
"""

from __future__ import annotations

from dataclasses import dataclass

DOC_READ = "2026-08-26"

#: Removed from every subagent, whatever the ``tools`` field says.
ALWAYS_REMOVED: frozenset[str] = frozenset(
    {
        "AskUserQuestion",
        "EndConversation",
        "EnterPlanMode",
        "ScheduleWakeup",
        "TaskOutput",
        "WaitForMcpServers",
        "Workflow",
    }
)

#: Removed unless the subagent's ``permissionMode`` is ``plan``.
PLAN_ONLY: frozenset[str] = frozenset({"ExitPlanMode"})

#: Removed only for a subagent at the subagent depth limit, so it is reported as a note.
DEPTH_LIMITED: frozenset[str] = frozenset({"Agent"})

#: The built-in tools a background subagent keeps.
BACKGROUND_KEEPS: frozenset[str] = frozenset(
    {
        "Read",
        "Grep",
        "Glob",
        "Bash",
        "PowerShell",
        "Edit",
        "Write",
        "NotebookEdit",
        "WebFetch",
        "WebSearch",
        "TodoWrite",
        "Skill",
        "ToolSearch",
        "EnterWorktree",
        "ExitWorktree",
        "Monitor",
        "TaskStop",
        "SendMessage",
        "Artifact",
    }
)

#: Built-in tools a foreground subagent can keep. Anything outside this set and outside the
#: removal lists is treated as an MCP tool, which both filters leave alone.
BUILT_IN: frozenset[str] = (
    BACKGROUND_KEEPS
    | ALWAYS_REMOVED
    | PLAN_ONLY
    | DEPTH_LIMITED
    | frozenset(
        {
            "BashOutput",
            "KillShell",
            "ListAgents",
            "ListMcpResources",
            "MultiEdit",
            "NotebookRead",
            "ReadMcpResource",
            "SlashCommand",
            "TaskCreate",
            "TaskGet",
            "TaskList",
            "TaskUpdate",
            "CronCreate",
            "CronDelete",
            "CronList",
        }
    )
)


@dataclass(frozen=True)
class Resolution:
    """What survives the filters for one declared tool list."""

    kept: tuple[str, ...]
    dropped_always: tuple[str, ...]
    dropped_background: tuple[str, ...]
    depth_limited: tuple[str, ...]

    @property
    def empty(self) -> bool:
        return not self.kept


def is_mcp(name: str) -> bool:
    """MCP tool names are namespaced (``mcp__server__tool``) or simply unknown built-ins."""
    return name.startswith("mcp__") or name not in BUILT_IN


def resolve(declared: list[str], *, background: bool, plan_mode: bool) -> Resolution:
    """Apply the documented filters to a declared ``tools`` list."""
    kept: list[str] = []
    dropped_always: list[str] = []
    dropped_background: list[str] = []
    depth_limited: list[str] = []
    for name in declared:
        if name in ALWAYS_REMOVED or (name in PLAN_ONLY and not plan_mode):
            dropped_always.append(name)
            continue
        if name in DEPTH_LIMITED:
            depth_limited.append(name)
            kept.append(name)
            continue
        if background and not is_mcp(name) and name not in BACKGROUND_KEEPS:
            dropped_background.append(name)
            continue
        kept.append(name)
    return Resolution(
        kept=tuple(kept),
        dropped_always=tuple(dropped_always),
        dropped_background=tuple(dropped_background),
        depth_limited=tuple(depth_limited),
    )
