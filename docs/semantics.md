# Semantics

Every check is built on a sentence from the Claude Code documentation, not on a blog post and
not on inference. This file records those sentences and the date they were read, so a check
can be re-verified when the product changes.

All pages below were read on **2026-08-26**.

## What a subagent starts with

Source: [sub-agents, "What loads at startup"](https://code.claude.com/docs/en/sub-agents#what-loads-at-startup)

- "Each subagent starts with a fresh, isolated context window. It doesn't see your
  conversation history, the skills you've already invoked, or the files Claude has already
  read."
- The initial context of a non-fork subagent contains its own system prompt, the delegation
  message, "every level of the CLAUDE.md hierarchy the main conversation loads", a git status
  snapshot, the full content of any skill named in the `skills` field, and the sibling roster.
- "Explore and Plan are the only subagents that omit CLAUDE.md and git status. There is no
  frontmatter field or per-agent setting to change which agents skip them."
- Never reaches a non-fork subagent: the output style, the main conversation's auto memory.

This is what `explain` prints and what `fork-skips-memory` is based on. Note the direction of
the last two points: custom subagents *do* receive `CLAUDE.md` and `.claude/rules/`, so a
check claiming otherwise would be wrong.

## The two tool filters

Source: [sub-agents, "Available tools"](https://code.claude.com/docs/en/sub-agents#available-tools)

- The first filter removes these from every subagent, "even when listed in the `tools` field":
  `AskUserQuestion`, `EndConversation`, `EnterPlanMode`, `ScheduleWakeup`, `TaskOutput`,
  `WaitForMcpServers`, `Workflow`; `ExitPlanMode` unless the subagent's `permissionMode` is
  `plan`; `Agent` when the subagent is at the depth limit.
- The second filter applies to background subagents, "which is the default". A background
  subagent keeps every MCP tool but only these built-ins: `Read`, `Grep`, `Glob`, `Bash`,
  `PowerShell`, `Edit`, `Write`, `NotebookEdit`, `WebFetch`, `WebSearch`, `TodoWrite`,
  `Skill`, `ToolSearch`, `EnterWorktree`, `ExitWorktree`, `Monitor`, `TaskStop`,
  `SendMessage`, `Artifact`.
- "The removal reports no error unless it leaves the `tools` list resolving to nothing."
- Conversation forks skip both filters. A skill with `context: fork` is not a conversation
  fork: [skills](https://code.claude.com/docs/en/skills#run-skills-in-a-subagent) states that
  "the skill's subagent is a regular agent type, so the exemption for subagents that fork the
  conversation doesn't cover it."

Checks: `tools-removed`, `tools-background-removed`, `tools-zero`, `fork-background-tools`.

Background is treated as the default because the same page says so, and because
[foreground or background](https://code.claude.com/docs/en/sub-agents#run-subagents-in-foreground-or-background)
adds that with fork mode on, which is the default in an interactive session, "Claude Code runs
the subagent in the background, forks and non-fork subagents alike, and Claude can't ask for
the foreground".

## Files Claude Code skips

Source: [sub-agents, "Subagent files Claude Code skips"](https://code.claude.com/docs/en/sub-agents#subagent-files-claude-code-skips)

A file in an `agents` directory is skipped, without a word in the session, when it has no
`name`, a `name` that starts with `-` or contains `:`, a `name` but no `description`, or
frontmatter that does not parse. "A plugin subagent whose frontmatter has no `name` or doesn't
parse still loads, under its filename", which is why those two cases are warnings rather than
errors for plugin agents.

Check: `not-loaded`. The YAML verdict comes from PyYAML. Where this check fires on real
repositories, the same blocks were also rejected by the two common Node parsers, `js-yaml` and
`yaml`, which is the evidence that the file really is invalid rather than merely unusual.

## Frontmatter fields

Source: [sub-agents, "Supported frontmatter fields"](https://code.claude.com/docs/en/sub-agents#supported-frontmatter-fields)

The documented set is `name`, `description`, `tools`, `disallowedTools`, `model`,
`permissionMode`, `maxTurns`, `skills`, `mcpServers`, `hooks`, `memory`, `background`,
`effort`, `isolation`, `color`, `initialPrompt`. Anything else is ignored. `model` accepts
`sonnet`, `opus`, `haiku`, `fable`, `inherit`, or a full model ID.

Checks: `unknown-field`, `model-unknown`. An unknown key is only a note, because repositories
legitimately carry keys their own catalogue reads. It becomes a warning when the key belongs
to a skill, such as `allowed-tools`, or differs from a documented field only in case, since
both mean the author expected Claude Code to act on it.

## Preloaded skills

Source: [sub-agents, "Preload skills into subagents"](https://code.claude.com/docs/en/sub-agents#preload-skills-into-subagents)

- The `skills` field injects the full content of each listed skill at startup. Without it, a
  subagent can still discover skills through the `Skill` tool during execution.
- "To prevent a subagent from invoking skills entirely, omit `Skill` from the `tools` list or
  add it to `disallowedTools`."
- "You can't preload skills that set `disable-model-invocation: true`."
- "If a listed skill is missing or disabled ... Claude Code skips it and logs a warning to the
  debug log."

Checks: `skill-missing`, `skill-not-preloadable`, `skill-not-preloaded`, `skill-unreachable`.
A prompt is only treated as naming a skill when the word "skill" appears beside the name on
the same line. Repositories name binaries, directories and slash commands after their skills,
and a bare name match turns those into false reports.

## Forking skills

Source: [skills, "Run skills in a subagent"](https://code.claude.com/docs/en/skills#run-skills-in-a-subagent)
and [skills, "Frontmatter reference"](https://code.claude.com/docs/en/skills#frontmatter-reference)

- `context: fork` runs the skill in a subagent; `agent` picks the agent type; `background`
  defaults to `true` and `background: false` waits for the result in the same turn.
- "The built-in Explore and Plan agents skip CLAUDE.md and git status ... so a forked skill
  using `agent: Explore` sees only the SKILL.md content and the agent's own system prompt."
- "If your skill's steps depend on a tool outside that set, set `background: false` to keep
  the full tool set."

Checks: `fork-skips-memory`, `fork-background-tools`, `fork-agent-unresolved`.

The consequence of an unresolved `agent` value is reported from
[claude-code#83133](https://github.com/anthropics/claude-code/issues/83133), open since
2026-08-01, where a plugin skill's unresolvable `agent:` silently forked a `general-purpose`
agent with a wider toolset than the restricted agent that was named. The documentation defines
the field but not the fallback, so the issue is cited rather than a docs page.
