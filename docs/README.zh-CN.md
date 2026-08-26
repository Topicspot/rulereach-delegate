# rulereach-delegate

[English](../README.md) · [Русский](README.ru.md) · **简体中文** · [Español](README.es.md) · [Português](README.pt-BR.md)

[![PyPI](https://img.shields.io/pypi/v/rulereach-delegate?style=flat-square&label=pypi&color=3775A9)](https://pypi.org/project/rulereach-delegate/)
[![Python](https://img.shields.io/pypi/pyversions/rulereach-delegate?style=flat-square&color=4B8BBE)](https://pypi.org/project/rulereach-delegate/)
[![CI](https://github.com/Topicspot/rulereach-delegate/actions/workflows/ci.yml/badge.svg)](https://github.com/Topicspot/rulereach-delegate/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)](https://github.com/Topicspot/rulereach-delegate/blob/main/LICENSE)

子代理（subagent）的定义是一份承诺：这段提示词、这些工具、这些技能。Claude Code 只兑现其中一部分，
其余的会被悄悄改写。后台子代理是默认形态，它只保留一组固定的内置工具，所以你写在 `tools` 里的
`BashOutput` 会被丢弃且不报错。如果 `tools` 中没有任何一项能通过过滤，子代理会直接启动失败。
提示词里提到、却没有写进 `skills` 字段的技能，启动时并不在上下文中。使用 `agent: Explore` 的
技能完全看不到 `CLAUDE.md`。无法解析的 `agent:` 会回退到 general-purpose 代理，其工具范围比你
指定的更宽。

`rulereach-delegate` 读取 `.claude/agents/`、插件的 `agents/` 目录以及仓库中的每个 `SKILL.md`，
套用官方文档中的启动组成与工具过滤规则，报告委派过程中丢失了什么。完全离线运行，每条结果都附带
对应的文档链接。

## 安装

```bash
pipx install rulereach-delegate     # 或者：uv tool install rulereach-delegate
```

不会发送任何数据：读取文件后即退出。无需 API key，无网络请求。

## 使用

```bash
rulereach-delegate check                  # 报告委派丢失的内容，出现 error 时退出码为 1
rulereach-delegate check --strict         # warning 与 note 也返回 1
rulereach-delegate list                   # 列出全部子代理与 fork 型技能
rulereach-delegate explain code-reviewer  # 该代理启动时到底拿到了什么
```

所有命令都支持 `--json`。

## 检查内容

共十四项检查：Claude Code 会静默跳过的代理文件（缺少 `name`、缺少 `description`、YAML 无法解析、
名称含冒号）；两个文档化过滤器移除的工具，直至列表清空导致代理无法启动；`skills` 字段，包括无法
预加载的技能；fork 型技能中无法解析的 `agent:`、丢失的 `CLAUDE.md`，以及不在后台工具集中的工具。

error 表示定义无法实现它所声明的内容：代理不加载、不启动，或失去它写明的能力。warning 表示它
悄悄得到的比文件承诺的少。note 是值得知道、但并非缺陷的行为。

## 在 CI 中

```yaml
- name: rulereach-delegate
  run: uvx rulereach-delegate check
```

完整文档见[英文 README](../README.md)；每项检查所依据的文档原句收录在
[docs/semantics.md](semantics.md)。
