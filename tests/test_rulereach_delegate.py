"""Tests. Every expectation names the documented behaviour it stands for."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rulereach_delegate import checks, report
from rulereach_delegate.cli import main
from rulereach_delegate.config import load as load_config
from rulereach_delegate.discovery import directives, find_imports, scan, split_list
from rulereach_delegate.model import Kind, Scope, Severity
from rulereach_delegate.startup import compose
from rulereach_delegate.tools import resolve

FIXTURES = Path(__file__).parent / "fixtures"
CLEAN = FIXTURES / "clean"
BROKEN = FIXTURES / "broken"


def checks_for(root: Path, relpath: str) -> set[str]:
    repo = scan(root)
    return {finding.check for finding in checks.run(repo) if finding.relpath == relpath}


def test_scan_finds_agents_skills_and_memory() -> None:
    repo = scan(BROKEN)
    kinds = {definition.relpath: definition.kind for definition in repo.definitions}
    assert kinds[".claude/agents/narrowed.md"] is Kind.AGENT_FILE
    assert kinds[".claude/skills/deep-research/SKILL.md"] is Kind.FORKING_SKILL
    assert {skill.name for skill in repo.skills} == {"deep-research", "legacy-helper"}
    # The CLAUDE.md hierarchy: the file itself, the rule directory, and the imported file.
    assert {memory.relpath for memory in repo.memory} == {
        "CLAUDE.md",
        ".claude/rules/testing.md",
        "docs/style.md",
    }


def test_clean_repository_has_no_findings() -> None:
    assert checks.run(scan(CLEAN)) == []


def test_imports_skip_code_spans_and_fences() -> None:
    body = "@docs/real.md\n`@docs/span.md`\n```\n@docs/fence.md\n```\n"
    assert find_imports(body) == ["docs/real.md"]


def test_directives_take_modal_lines_only() -> None:
    found = directives("CLAUDE.md", "# Title\nWe like tests.\nNever commit secrets.\n")
    assert [item.text for item in found] == ["Never commit secrets."]
    assert found[0].prohibition is True
    assert found[0].line == 3


def test_split_list_accepts_both_documented_shapes() -> None:
    assert split_list("Read, Grep Glob") == ["Read", "Grep", "Glob"]
    assert split_list(["Read", "Grep"]) == ["Read", "Grep"]
    assert split_list(None) == []


def test_first_filter_removes_tools_from_every_subagent() -> None:
    resolution = resolve(["Read", "AskUserQuestion"], background=False, plan_mode=False)
    assert resolution.kept == ("Read",)
    assert resolution.dropped_always == ("AskUserQuestion",)


def test_exit_plan_mode_survives_only_in_plan_permission_mode() -> None:
    assert resolve(["ExitPlanMode"], background=False, plan_mode=True).kept == ("ExitPlanMode",)
    assert resolve(["ExitPlanMode"], background=False, plan_mode=False).empty is True


def test_second_filter_applies_to_background_subagents_only() -> None:
    declared = ["Read", "BashOutput", "mcp__github__list_issues"]
    background = resolve(declared, background=True, plan_mode=False)
    foreground = resolve(declared, background=False, plan_mode=False)
    assert background.dropped_background == ("BashOutput",)
    # MCP tools survive both filters.
    assert "mcp__github__list_issues" in background.kept
    assert foreground.dropped_background == ()


def test_zero_tools_is_an_error() -> None:
    assert "tools-zero" in checks_for(BROKEN, ".claude/agents/zero-tools.md")


def test_unparsable_and_undescribed_agent_files_are_reported() -> None:
    assert checks_for(BROKEN, ".claude/agents/unparsable.md") == {"not-loaded"}
    assert checks_for(BROKEN, ".claude/agents/no-description.md") == {"not-loaded"}


def test_agent_file_flags_skill_fields_and_unknown_models() -> None:
    found = checks_for(BROKEN, ".claude/agents/narrowed.md")
    assert {"unknown-field", "model-unknown", "tools-denied-conflict"} <= found


def test_unreachable_skill_is_an_error_without_the_skill_tool() -> None:
    assert "skill-unreachable" in checks_for(BROKEN, ".claude/agents/narrowed.md")


def test_fork_into_explore_reports_the_memory_gap() -> None:
    found = checks_for(BROKEN, ".claude/skills/deep-research/SKILL.md")
    assert {"fork-skips-memory", "fork-background-tools"} <= found


def test_unresolved_fork_agent_is_an_error() -> None:
    assert "fork-agent-unresolved" in checks_for(BROKEN, ".claude/skills/legacy-helper/SKILL.md")


def test_unresolved_fork_agent_loses_the_declared_tool_list() -> None:
    repo = scan(BROKEN)
    unresolved = next(
        definition
        for definition in repo.definitions
        if definition.relpath == ".claude/skills/legacy-helper/SKILL.md"
    )
    startup = compose(repo, unresolved)
    assert startup.agent_resolves is False
    # The fallback agent inherits the wider pool instead of a restricted list.
    assert startup.inherits_tools is True


def test_fork_into_a_project_agent_resolves(tmp_path: Path) -> None:
    (tmp_path / ".claude/agents").mkdir(parents=True)
    (tmp_path / ".claude/agents/migrator.md").write_text(
        "---\nname: migrator\ndescription: Migrates modules\ntools: Read, Edit\n---\n\nMigrate.\n",
        encoding="utf-8",
    )
    (tmp_path / ".claude/skills/mig").mkdir(parents=True)
    (tmp_path / ".claude/skills/mig/SKILL.md").write_text(
        "---\nname: mig\ndescription: Run a migration\n"
        "context: fork\nagent: migrator\n---\n\nGo.\n",
        encoding="utf-8",
    )
    repo = scan(tmp_path)
    forking = next(
        definition for definition in repo.definitions if definition.kind is Kind.FORKING_SKILL
    )
    startup = compose(repo, forking)
    assert startup.agent_resolves is True
    assert startup.loads_memory is True
    assert startup.resolution is not None
    assert startup.resolution.kept == ("Read", "Edit")


def test_plugin_agent_without_a_name_is_a_warning_not_an_error(tmp_path: Path) -> None:
    plugin = tmp_path / "plugins" / "demo"
    (plugin / ".claude-plugin").mkdir(parents=True)
    (plugin / ".claude-plugin/plugin.json").write_text('{"name": "demo"}', encoding="utf-8")
    (plugin / "agents").mkdir()
    (plugin / "agents/helper.md").write_text("---\ndescription: Helps\n---\n\nHelp.\n", "utf-8")
    findings = checks.run(scan(tmp_path))
    assert [finding.severity for finding in findings] == [Severity.WARNING]


def test_scan_can_include_user_agents(tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    agents = tmp_path / "home" / ".claude" / "agents"
    agents.mkdir(parents=True)
    (agents / "daily.md").write_text(
        "---\nname: daily\ndescription: Checks daily work\ntools: Read\n---\n\nCheck.\n",
        encoding="utf-8",
    )

    repo = scan(repo_root, agents_dirs=[agents])
    definition = repo.definitions[0]
    assert definition.scope is Scope.USER
    assert definition.relpath.startswith("user:")
    assert definition.name == "daily"


def test_user_agent_findings_do_not_drive_check_exit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    agents = tmp_path / "home" / ".claude" / "agents"
    agents.mkdir(parents=True)
    (agents / "broken.md").write_text(
        "---\nname: broken\n---\n\nMissing description.\n",
        encoding="utf-8",
    )

    assert main(["check", str(repo), "--agents-dir", str(agents)]) == 0
    assert "user:" in capsys.readouterr().out


def test_explain_can_use_agent_dir(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    agents = tmp_path / "home" / ".claude" / "agents"
    agents.mkdir(parents=True)
    (agents / "reader.md").write_text(
        "---\nname: reader\ndescription: Reads files\ntools: Read\n---\n\nRead.\n",
        encoding="utf-8",
    )

    assert main(["explain", "reader", "--path", str(repo), "--agents-dir", str(agents)]) == 0
    assert "reader" in capsys.readouterr().out


def test_exclude_keeps_fixtures_out_of_a_self_scan() -> None:
    assert checks.run(scan(FIXTURES.parent.parent, ["tests/fixtures/**"])) == []


def test_check_filter_selects_one_check() -> None:
    findings = checks.run(scan(BROKEN), ["tools-zero"])
    assert {finding.check for finding in findings} == {"tools-zero"}


def test_config_file_is_read(tmp_path: Path) -> None:
    (tmp_path / ".rulereach-delegate.toml").write_text(
        'exclude = ["vendor/**"]\nstrict = true\n', encoding="utf-8"
    )
    config = load_config(tmp_path)
    assert config.exclude == ["vendor/**"]
    assert config.strict is True


def test_cli_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", str(CLEAN)]) == 0
    assert main(["check", str(BROKEN)]) == 1
    assert main(["check", str(CLEAN), "--strict"]) == 0
    assert main(["list", str(BROKEN)]) == 0
    assert main(["explain", "reviewer", "--path", str(CLEAN)]) == 0
    assert main(["explain", "nope", "--path", str(CLEAN)]) == 2
    assert main([]) == 2
    capsys.readouterr()


def test_cli_strict_turns_warnings_into_a_failure(tmp_path: Path) -> None:
    (tmp_path / ".claude/agents").mkdir(parents=True)
    (tmp_path / ".claude/agents/note.md").write_text(
        "---\nname: note\ndescription: Reads\ntools: Read\ncolour: red\n---\n\nRead.\n",
        encoding="utf-8",
    )
    assert main(["check", str(tmp_path)]) == 0
    assert main(["check", str(tmp_path), "--strict"]) == 1


def test_json_output_is_machine_readable(capsys: pytest.CaptureFixture[str]) -> None:
    main(["check", str(BROKEN), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["counts"]["error"] >= 1
    assert {"check", "severity", "path", "message", "hint", "doc"} <= set(payload["findings"][0])

    main(["list", str(BROKEN), "--json"])
    listing = json.loads(capsys.readouterr().out)
    forks = [item for item in listing["definitions"] if item["kind"] == "forking skill"]
    assert any(item["loads_claude_md"] is False for item in forks)

    main(["explain", "deep-research", "--path", str(BROKEN), "--json"])
    explained = json.loads(capsys.readouterr().out)
    assert explained["definition"]["agent_type"] == "Explore"


def test_explain_lists_what_does_not_reach_the_agent() -> None:
    repo = scan(BROKEN)
    forking = next(
        definition
        for definition in repo.definitions
        if definition.relpath == ".claude/skills/deep-research/SKILL.md"
    )
    text = report.format_explain(repo, compose(repo, forking))
    assert "Does not reach it:" in text
    assert "the CLAUDE.md hierarchy" in text


def test_empty_repository_says_so(tmp_path: Path) -> None:
    repo = scan(tmp_path)
    assert "no subagent definitions" in report.format_inventory(repo)
    assert checks.run(repo) == []
