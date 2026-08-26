"""Data model: the definitions found on disk and the problems found in them.

Every rule this package applies comes from the Claude Code documentation, and every finding
carries the URL of the page that defines the behaviour.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

DOC_STARTUP = "https://code.claude.com/docs/en/sub-agents#what-loads-at-startup"
DOC_TOOLS = "https://code.claude.com/docs/en/sub-agents#available-tools"
DOC_SKIPPED = "https://code.claude.com/docs/en/sub-agents#subagent-files-claude-code-skips"
DOC_FIELDS = "https://code.claude.com/docs/en/sub-agents#supported-frontmatter-fields"
DOC_PRELOAD = "https://code.claude.com/docs/en/sub-agents#preload-skills-into-subagents"
DOC_ZERO_TOOLS = "https://code.claude.com/docs/en/errors#agent-would-be-spawned-with-zero-tools"
DOC_FORK = "https://code.claude.com/docs/en/skills#run-skills-in-a-subagent"
DOC_SKILL_FIELDS = "https://code.claude.com/docs/en/skills#frontmatter-reference"
DOC_MEMORY = "https://code.claude.com/docs/en/memory#how-claude-md-files-load"


class Kind(str, Enum):
    """Where a definition comes from."""

    AGENT_FILE = "agent"
    FORKING_SKILL = "forking skill"


class Scope(str, Enum):
    """Which directory the definition was found in."""

    PROJECT = "project"
    USER = "user"
    PLUGIN = "plugin"


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    NOTE = "note"


@dataclass
class Definition:
    """One subagent definition, or one skill that forks into a subagent."""

    path: Path
    relpath: str
    kind: Kind
    scope: Scope
    frontmatter: dict[str, object]
    body: str
    parsed: bool = True
    parse_error: str = ""

    @property
    def name(self) -> str:
        value = self.frontmatter.get("name")
        return str(value).strip() if isinstance(value, str) else ""

    @property
    def label(self) -> str:
        """A stable display name: the declared name, or the file stem."""
        return self.name or self.path.stem


@dataclass
class Skill:
    """One SKILL.md, whether it forks or not."""

    path: Path
    relpath: str
    scope: Scope
    frontmatter: dict[str, object]
    body: str

    @property
    def name(self) -> str:
        value = self.frontmatter.get("name")
        if isinstance(value, str) and value.strip():
            return value.strip()
        return self.path.parent.name

    @property
    def forks(self) -> bool:
        return str(self.frontmatter.get("context", "")).strip() == "fork"

    @property
    def model_invocable(self) -> bool:
        return self.frontmatter.get("disable-model-invocation") is not True


@dataclass
class Memory:
    """One file of the CLAUDE.md hierarchy: CLAUDE.md, an import, or a project rule."""

    path: Path
    relpath: str
    body: str
    directives: list[Directive] = field(default_factory=list)


@dataclass(frozen=True)
class Directive:
    """A line of a memory file that reads as an instruction rather than as prose."""

    relpath: str
    line: int
    text: str
    prohibition: bool


@dataclass
class Repo:
    """Everything one scan found."""

    root: Path
    definitions: list[Definition]
    skills: list[Skill]
    memory: list[Memory]

    @property
    def directives(self) -> list[Directive]:
        return [directive for memory in self.memory for directive in memory.directives]

    def skill(self, name: str) -> Skill | None:
        for skill in self.skills:
            if skill.name == name:
                return skill
        return None


@dataclass(frozen=True)
class Finding:
    """One problem, tied to a definition and to the documentation that defines it."""

    check: str
    severity: Severity
    relpath: str
    subject: str
    message: str
    hint: str
    doc: str

    def as_dict(self) -> dict[str, str]:
        return {
            "check": self.check,
            "severity": self.severity.value,
            "path": self.relpath,
            "subject": self.subject,
            "message": self.message,
            "hint": self.hint,
            "doc": self.doc,
        }
