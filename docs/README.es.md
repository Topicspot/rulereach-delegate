# rulereach-delegate

[English](../README.md) · [Русский](README.ru.md) · [简体中文](README.zh-CN.md) · **Español** · [Português](README.pt-BR.md)

[![PyPI](https://img.shields.io/pypi/v/rulereach-delegate?style=flat-square&label=pypi&color=3775A9)](https://pypi.org/project/rulereach-delegate/)
[![Python](https://img.shields.io/pypi/pyversions/rulereach-delegate?style=flat-square&color=4B8BBE)](https://pypi.org/project/rulereach-delegate/)
[![CI](https://github.com/Topicspot/rulereach-delegate/actions/workflows/ci.yml/badge.svg)](https://github.com/Topicspot/rulereach-delegate/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)](https://github.com/Topicspot/rulereach-delegate/blob/main/LICENSE)

La definición de un subagente es una promesa: este prompt, estas herramientas, estas skills.
Claude Code cumple una parte y reescribe el resto en silencio. Un subagente en segundo plano,
que es el modo por defecto, conserva solo una lista fija de herramientas integradas, así que
`BashOutput` en tu campo `tools` desaparece sin ningún error. Si ninguna entrada de `tools`
sobrevive a los filtros, el subagente no llega a arrancar. Una skill mencionada en el prompt
pero ausente del campo `skills` no está en el contexto al inicio. Una skill con
`agent: Explore` no ve `CLAUDE.md`. Un `agent:` que no se resuelve cae en un agente
general-purpose con más herramientas de las que pediste.

`rulereach-delegate` lee `.claude/agents/`, los directorios `agents/` de los plugins y cada
`SKILL.md` del repositorio, aplica las reglas documentadas de arranque y de filtrado de
herramientas, e informa de lo que se pierde al delegar. Funciona sin red y cita la página de
documentación detrás de cada hallazgo.

## Instalación

```bash
pipx install rulereach-delegate     # o: uv tool install rulereach-delegate
```

No envía nada a ninguna parte: lee archivos y termina. Sin claves de API, sin llamadas de red.

## Uso

```bash
rulereach-delegate check                  # informa de lo que pierde la delegación, exit 1 con errores
rulereach-delegate check --strict         # exit 1 también con avisos y notas
rulereach-delegate list                   # todos los subagentes y las skills que hacen fork
rulereach-delegate explain code-reviewer  # con qué arranca realmente ese agente
```

Añade `--json` a cualquier comando.

## Qué comprueba

Catorce comprobaciones: archivos de agente que Claude Code omite en silencio (sin `name`, sin
`description`, YAML que no parsea, dos puntos en el nombre); herramientas que eliminan los dos
filtros documentados, hasta el caso de la lista vacía y el agente que no arranca; el campo
`skills`, incluidas las skills que no se pueden precargar; skills con fork cuyo `agent:` no se
resuelve, que pierden `CLAUDE.md` o que dependen de herramientas fuera del conjunto de segundo
plano.

Un error significa que la definición no hace lo que dice: el agente no carga, no arranca o
pierde una capacidad que nombra. Un aviso significa que recibe menos de lo prometido. Una nota
es un comportamiento que conviene conocer y no un defecto.

## En CI

```yaml
- name: rulereach-delegate
  run: uvx rulereach-delegate check
```

La documentación completa está en el [README en inglés](../README.md), y las frases de la
documentación en las que se basa cada comprobación están en
[docs/semantics.md](semantics.md).
