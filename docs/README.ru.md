# rulereach-delegate

[English](../README.md) · **Русский** · [简体中文](README.zh-CN.md) · [Español](README.es.md) · [Português](README.pt-BR.md)

[![PyPI](https://img.shields.io/pypi/v/rulereach-delegate?style=flat-square&label=pypi&color=3775A9)](https://pypi.org/project/rulereach-delegate/)
[![Python](https://img.shields.io/pypi/pyversions/rulereach-delegate?style=flat-square&color=4B8BBE)](https://pypi.org/project/rulereach-delegate/)
[![CI](https://github.com/Topicspot/rulereach-delegate/actions/workflows/ci.yml/badge.svg)](https://github.com/Topicspot/rulereach-delegate/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)](https://github.com/Topicspot/rulereach-delegate/blob/main/LICENSE)

Определение субагента — это обещание: вот промпт, вот инструменты, вот скиллы. Часть обещания
Claude Code выполняет, остальное молча переписывает. Фоновый субагент (а фон — режим по
умолчанию) оставляет себе только фиксированный набор встроенных инструментов, поэтому
`BashOutput` из вашего списка `tools` пропадает без ошибки. Список `tools`, который не пережил
фильтры целиком, приводит к тому, что агент вообще не запускается. Скилл, названный в промпте,
но отсутствующий в поле `skills`, не попадает в контекст на старте. Скилл с `agent: Explore`
не видит `CLAUDE.md`. Нерезолвящийся `agent:` откатывается на general-purpose агента с более
широким набором инструментов, чем вы просили.

`rulereach-delegate` читает `.claude/agents/`, каталоги `agents/` в плагинах и все `SKILL.md`
в репозитории, применяет документированные правила старта и фильтры инструментов и показывает,
что теряется при делегировании. Работает офлайн, каждая находка ссылается на страницу
документации.

## Установка

```bash
pipx install rulereach-delegate     # или: uv tool install rulereach-delegate
```

Никуда ничего не отправляется: инструмент читает файлы и завершается. Ни ключей, ни сети.

## Использование

```bash
rulereach-delegate check                  # что теряется при делегировании, exit 1 при ошибках
rulereach-delegate check --strict         # exit 1 также на предупреждениях и заметках
rulereach-delegate list                   # все субагенты и форкающие скиллы
rulereach-delegate explain code-reviewer  # с чем именно стартует этот агент
```

Флаг `--json` есть у всех команд.

## Что проверяется

Четырнадцать проверок: файлы агентов, которые Claude Code молча пропускает (нет `name`, нет
`description`, невалидный YAML, двоеточие в имени); инструменты, вырезаемые двумя
документированными фильтрами, вплоть до пустого списка и незапускающегося агента; поля
`skills`, включая скиллы, которые нельзя предзагрузить; форкающие скиллы с недостижимым
`agent:`, потерей `CLAUDE.md` и инструментами вне фонового набора.

Ошибка означает, что определение не делает того, что написано: агент не загружается, не
стартует или теряет заявленную возможность. Предупреждение — что он молча получает меньше
обещанного. Заметка — поведение, которое стоит знать, но это не дефект.

## В CI

```yaml
- name: rulereach-delegate
  run: uvx rulereach-delegate check
```

Полная документация — в [английском README](../README.md), а предложения из документации, на
которых построена каждая проверка, — в [docs/semantics.md](semantics.md).
