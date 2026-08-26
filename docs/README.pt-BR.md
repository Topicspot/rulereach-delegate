# rulereach-delegate

[English](../README.md) · [Русский](README.ru.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md) · **Português**

[![PyPI](https://img.shields.io/pypi/v/rulereach-delegate?style=flat-square&label=pypi&color=3775A9)](https://pypi.org/project/rulereach-delegate/)
[![Python](https://img.shields.io/pypi/pyversions/rulereach-delegate?style=flat-square&color=4B8BBE)](https://pypi.org/project/rulereach-delegate/)
[![CI](https://github.com/Topicspot/rulereach-delegate/actions/workflows/ci.yml/badge.svg)](https://github.com/Topicspot/rulereach-delegate/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)](https://github.com/Topicspot/rulereach-delegate/blob/main/LICENSE)

A definição de um subagente é uma promessa: este prompt, estas ferramentas, estas skills. O
Claude Code cumpre parte dela e reescreve o resto em silêncio. Um subagente em segundo plano,
que é o padrão, mantém apenas uma lista fixa de ferramentas nativas, então o `BashOutput` do
seu campo `tools` é descartado sem erro nenhum. Se nenhuma entrada de `tools` sobrevive aos
filtros, o subagente não chega a iniciar. Uma skill citada no prompt mas ausente do campo
`skills` não está no contexto na inicialização. Uma skill com `agent: Explore` não vê o
`CLAUDE.md`. Um `agent:` que não resolve cai em um agente general-purpose com mais ferramentas
do que você pediu.

O `rulereach-delegate` lê `.claude/agents/`, os diretórios `agents/` de plugins e cada
`SKILL.md` do repositório, aplica as regras documentadas de inicialização e de filtragem de
ferramentas e mostra o que a delegação perde. Roda offline e cita a página da documentação por
trás de cada achado.

## Instalação

```bash
pipx install rulereach-delegate     # ou: uv tool install rulereach-delegate
```

Nada é enviado a lugar algum: o programa lê arquivos e encerra. Sem chaves de API, sem rede.

## Uso

```bash
rulereach-delegate check                  # mostra o que a delegação perde, exit 1 com erros
rulereach-delegate check --strict         # exit 1 também com avisos e notas
rulereach-delegate list                   # todos os subagentes e skills que fazem fork
rulereach-delegate explain code-reviewer  # com o que aquele agente realmente começa
```

Use `--json` em qualquer comando.

## O que é verificado

Quatorze verificações: arquivos de agente que o Claude Code ignora silenciosamente (sem
`name`, sem `description`, YAML que não faz parse, dois-pontos no nome); ferramentas removidas
pelos dois filtros documentados, até o caso da lista vazia em que o agente não inicia; o campo
`skills`, incluindo skills que não podem ser pré-carregadas; skills com fork cujo `agent:` não
resolve, que perdem o `CLAUDE.md` ou que dependem de ferramentas fora do conjunto de segundo
plano.

Um erro significa que a definição não faz o que diz: o agente não carrega, não inicia ou perde
uma capacidade que ele mesmo declara. Um aviso significa que ele recebe menos do que o arquivo
promete. Uma nota é um comportamento que vale conhecer e não um defeito.

## Em CI

```yaml
- name: rulereach-delegate
  run: uvx rulereach-delegate check
```

A documentação completa está no [README em inglês](../README.md), e as frases da documentação
em que cada verificação se baseia estão em [docs/semantics.md](semantics.md).
