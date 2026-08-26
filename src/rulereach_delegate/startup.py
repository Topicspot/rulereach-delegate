"""What a subagent's context contains when it starts.

The composition follows the documented list under "What loads at startup": the agent's own
system prompt, the delegation message, the CLAUDE.md hierarchy, git status, and any preloaded
skills. Explore and Plan are the only agents that omit CLAUDE.md and git status, and there is
no setting that changes which agents skip them.
"""

from __future__ import annotations

from dataclasses import dataclass

from .discovery import split_list
from .model import Definition, Kind, Repo
from .tools import Resolution, resolve

#: Built-in agent types that can be named in a skill's ``agent`` field.
BUILT_IN_AGENTS: frozenset[str] = frozenset(
    {
        "Explore",
        "Plan",
        "general-purpose",
        "claude",
        "statusline-setup",
        "claude-code-guide",
    }
)

#: The two built-in agents that skip the CLAUDE.md hierarchy and git status.
NO_MEMORY_AGENTS: frozenset[str] = frozenset({"Explore", "Plan"})


@dataclass(frozen=True)
class Startup:
    """The resolved startup picture for one definition."""

    definition: Definition
    agent_type: str
    agent_resolves: bool
    loads_memory: bool
    background: bool
    plan_mode: bool
    declared_tools: tuple[str, ...]
    preloaded_skills: tuple[str, ...]
    resolution: Resolution | None

    @property
    def inherits_tools(self) -> bool:
        return not self.declared_tools


def agent_names(repo: Repo) -> set[str]:
    """Every agent type a skill may reference: built-ins plus the repository's own agents."""
    names = set(BUILT_IN_AGENTS)
    for definition in repo.definitions:
        if definition.kind is Kind.AGENT_FILE and definition.name:
            names.add(definition.name)
    return names


def _fork_background(frontmatter: dict[str, object]) -> bool:
    """A forked skill runs in the background unless it sets ``background: false``."""
    return frontmatter.get("background") is not False


def compose(repo: Repo, definition: Definition) -> Startup:
    """Resolve what reaches ``definition`` at startup."""
    frontmatter = definition.frontmatter
    if definition.kind is Kind.FORKING_SKILL:
        agent_type = str(frontmatter.get("agent") or "claude").strip()
        resolves = agent_type in agent_names(repo)
        target = next(
            (
                item
                for item in repo.definitions
                if item.kind is Kind.AGENT_FILE and item.name == agent_type
            ),
            None,
        )
        declared = tuple(split_list(target.frontmatter.get("tools"))) if target else ()
        plan_mode = (
            bool(target)
            and str(target.frontmatter.get("permissionMode", "") if target else "") == "plan"
        )
        # An unresolved agent type falls back to a general-purpose agent, which carries the
        # wider inherited tool pool rather than the restricted list the author asked for.
        if not resolves:
            declared = ()
        background = _fork_background(frontmatter)
        loads_memory = agent_type not in NO_MEMORY_AGENTS
        preloaded = tuple(split_list(target.frontmatter.get("skills"))) if target else ()
    else:
        agent_type = definition.label
        resolves = True
        declared = tuple(split_list(frontmatter.get("tools")))
        plan_mode = str(frontmatter.get("permissionMode", "")) == "plan"
        background = frontmatter.get("background") is not False
        loads_memory = True
        preloaded = tuple(split_list(frontmatter.get("skills")))

    denied = set(split_list(frontmatter.get("disallowedTools")))
    kept = [name for name in declared if name not in denied]
    resolution = resolve(kept, background=background, plan_mode=plan_mode) if declared else None
    return Startup(
        definition=definition,
        agent_type=agent_type,
        agent_resolves=resolves,
        loads_memory=loads_memory,
        background=background,
        plan_mode=plan_mode,
        declared_tools=declared,
        preloaded_skills=preloaded,
        resolution=resolution,
    )
