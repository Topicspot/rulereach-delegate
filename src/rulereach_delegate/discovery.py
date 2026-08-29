"""Find subagent definitions, skills and memory files in a repository.

Discovery is pattern based: the tree is walked once, the usual dependency directories are
skipped, and only the paths Claude Code reads are opened.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from .model import Definition, Directive, Kind, Memory, Repo, Scope, Skill

SKIP_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "node_modules",
        "dist",
        "build",
        "target",
        "vendor",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        "site-packages",
    }
)

MAX_IMPORT_HOPS = 4

_FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)
_FENCE = re.compile(r"^\s*(```|~~~)")
_IMPORT = re.compile(r"(?<![\w`])@([^\s`\]\)\(<>\"']+)")
_BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_PROHIBITION = re.compile(
    r"\b(never|must not|must never|do not|don't|dont|no longer|avoid|forbidden|"
    r"under no circumstances)\b",
    re.IGNORECASE,
)
_REQUIREMENT = re.compile(
    r"\b(always|must|required|mandatory|only use|instead of|use .{1,40} not )\b",
    re.IGNORECASE,
)


def parse_frontmatter(text: str) -> tuple[dict[str, object], str, str]:
    """Split frontmatter from the body.

    Returns the mapping, the body, and a parse error. An unparsable block is reported rather
    than guessed at: Claude Code skips such a file, so the error is the finding.
    """
    match = _FRONTMATTER.match(text)
    if match is None:
        return {}, text, ""
    block, body = match.group(1), text[match.end() :]
    try:
        loaded: Any = yaml.safe_load(block)
    except yaml.YAMLError as error:
        return {}, body, str(error).splitlines()[0]
    if loaded is None:
        return {}, body, ""
    if not isinstance(loaded, dict):
        return {}, body, "frontmatter is not a mapping"
    return {str(key): value for key, value in loaded.items()}, body, ""


def split_list(value: object) -> list[str]:
    """Read a field the tools accept as a list or as a separated string."""
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [part for part in re.split(r"[,\s]+", str(value).strip()) if part]


def find_imports(body: str) -> list[str]:
    """Collect ``@path`` imports, skipping code spans and fenced blocks."""
    imports: list[str] = []
    in_fence = False
    for line in body.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        without_spans = re.sub(r"`[^`]*`", "", line)
        for match in _IMPORT.finditer(without_spans):
            target = match.group(1).rstrip(".,;:").split("#", 1)[0]
            if target and not target.startswith(("http://", "https://")):
                imports.append(target)
    return imports


def directives(relpath: str, body: str) -> list[Directive]:
    """Pull instruction-shaped lines out of a memory file.

    Only lines carrying an explicit modal word count. Prose and headings are left alone: the
    point is to quantify what an agent without CLAUDE.md misses, not to grade writing style.
    """
    found: list[Directive] = []
    in_fence = False
    for number, raw in enumerate(body.splitlines(), start=1):
        if _FENCE.match(raw):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        line = _BULLET.sub("", raw).strip()
        if not line or line.startswith(("#", ">", "|", "<!--")):
            continue
        prohibition = bool(_PROHIBITION.search(line))
        if not prohibition and not _REQUIREMENT.search(line):
            continue
        found.append(Directive(relpath=relpath, line=number, text=line, prohibition=prohibition))
    return found


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _matches(pattern: str, relpath: str) -> bool:
    return Path(relpath).match(pattern) or Path(relpath).as_posix().startswith(pattern.rstrip("*/"))


def _skipped(root: Path, path: Path, exclude: list[str]) -> bool:
    relative = path.relative_to(root)
    if any(part in SKIP_DIRS for part in relative.parts):
        return True
    return any(_matches(pattern, relative.as_posix()) for pattern in exclude)


def _relpath(path: Path, root: Path, scope: Scope) -> str:
    if scope is Scope.USER:
        return f"user:{path.as_posix()}"
    return path.relative_to(root).as_posix()


def _plugin_roots(root: Path, exclude: list[str]) -> list[Path]:
    return [
        manifest.parent.parent
        for manifest in sorted(root.rglob(".claude-plugin/plugin.json"))
        if not _skipped(root, manifest, exclude)
    ]


def _definition(path: Path, root: Path, scope: Scope) -> Definition:
    frontmatter, body, error = parse_frontmatter(_read(path))
    return Definition(
        path=path,
        relpath=_relpath(path, root, scope),
        kind=Kind.AGENT_FILE,
        scope=scope,
        frontmatter=frontmatter,
        body=body,
        parsed=not error,
        parse_error=error,
    )


def _skill(path: Path, root: Path, scope: Scope) -> Skill:
    frontmatter, body, _ = parse_frontmatter(_read(path))
    return Skill(
        path=path,
        relpath=path.relative_to(root).as_posix(),
        scope=scope,
        frontmatter=frontmatter,
        body=body,
    )


def _memory(path: Path, root: Path) -> Memory:
    body = _read(path)
    relpath = path.relative_to(root).as_posix()
    return Memory(path=path, relpath=relpath, body=body, directives=directives(relpath, body))


def _memory_files(root: Path, exclude: list[str]) -> list[Memory]:
    """Collect the CLAUDE.md hierarchy, project rules, and the files they import."""
    found: dict[str, Memory] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or _skipped(root, path, exclude):
            continue
        relpath = path.relative_to(root).as_posix()
        name = path.name
        is_rule = "/.claude/rules/" in f"/{relpath}" and path.suffix == ".md"
        # ``.claude/CLAUDE.md`` is covered by the file name, wherever it sits in the tree.
        if name in {"CLAUDE.md", "CLAUDE.local.md"} or is_rule:
            found[relpath] = _memory(path, root)

    frontier = list(found.values())
    for _ in range(MAX_IMPORT_HOPS):
        nxt: list[Memory] = []
        for memory in frontier:
            for target in find_imports(memory.body):
                candidate = (memory.path.parent / target).resolve()
                if not candidate.is_file():
                    continue
                try:
                    relpath = candidate.relative_to(root).as_posix()
                except ValueError:
                    continue  # an import from outside the repository, such as $HOME
                if relpath in found or _skipped(root, candidate, exclude):
                    continue
                imported = _memory(candidate, root)
                found[relpath] = imported
                nxt.append(imported)
        if not nxt:
            break
        frontier = nxt
    return [found[key] for key in sorted(found)]


def scan(
    root: Path,
    exclude: list[str] | None = None,
    agents_dirs: list[Path] | None = None,
) -> Repo:
    """Walk ``root`` once and collect definitions, skills and memory files."""
    root = root.resolve()
    excluded = list(exclude or [])
    definitions: list[Definition] = []
    skills: list[Skill] = []

    plugins = _plugin_roots(root, excluded)

    def scope_of(path: Path) -> Scope:
        return Scope.PLUGIN if any(plugin in path.parents for plugin in plugins) else Scope.PROJECT

    for path in sorted(root.rglob("*.md")):
        if not path.is_file() or _skipped(root, path, excluded):
            continue
        parent = path.parent.relative_to(root).as_posix()
        parts = parent.split("/")
        in_project_agents = ".claude" in parts and "agents" in parts
        in_plugin_agents = parts[-1] == "agents" and any(
            plugin in path.parents for plugin in plugins
        )
        if in_project_agents or in_plugin_agents:
            definitions.append(_definition(path, root, scope_of(path)))
            continue
        if path.name == "SKILL.md":
            skills.append(_skill(path, root, scope_of(path)))

    known_definitions = {definition.path.resolve() for definition in definitions}
    for agents_dir in agents_dirs or []:
        agents_root = agents_dir.expanduser().resolve()
        if not agents_root.is_dir():
            continue
        for path in sorted(agents_root.rglob("*.md")):
            resolved = path.resolve()
            if (
                path.is_file()
                and resolved not in known_definitions
                and not _skipped(agents_root, path, excluded)
            ):
                definitions.append(_definition(resolved, root, Scope.USER))
                known_definitions.add(resolved)

    for skill in skills:
        if skill.forks:
            definitions.append(
                Definition(
                    path=skill.path,
                    relpath=skill.relpath,
                    kind=Kind.FORKING_SKILL,
                    scope=skill.scope,
                    frontmatter=skill.frontmatter,
                    body=skill.body,
                )
            )

    return Repo(
        root=root,
        definitions=sorted(definitions, key=lambda item: item.relpath),
        skills=sorted(skills, key=lambda item: item.relpath),
        memory=_memory_files(root, excluded),
    )
