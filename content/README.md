# content

Material didático que o NutriSim usa para avaliar as consultas: **rubricas** de avaliação e **roteiros** de anamnese. Tudo em Markdown, para que a equipe revise e edite sem conhecimento técnico.

**Responsável:** Arthur Pomarolli.

## Estrutura

```text
content/
├── perfis.md                 perfis do MVP e níveis de dificuldade                NS-015
├── rubricas/                 critérios de correção da consulta (100 pontos)       NS-049
│   ├── consulta.md           anamnese e escolha da conduta, todos os perfis (60)
│   ├── plano.md              plano alimentar, perfis com conduta "plano" (40)
│   └── encaminhamento.md     encaminhamento, perfil com conduta "encaminhamento" (40)
└── roteiros/                 o que uma boa anamnese investiga                     NS-049
    ├── geral.md              temas de todos os perfis
    └── <perfil>.md           temas e perguntas de cada perfil
```

A soma é sempre 100: `consulta.md` mais o arquivo da conduta que o **gabarito** pede.

## Formato dos arquivos

Cada arquivo começa com um cabeçalho de metadados (front matter). O sistema usa esse cabeçalho para escolher quais trechos carregar em cada caso:

```markdown
---
tipo: rubrica            # rubrica | roteiro | perfis
perfis: [adulto-hipertensao, adulto-diabetes]
versao: 1
---

# Rubrica: adulto com hipertensão

## Investigação do consumo de sódio
...
```

## Como o sistema usa este material

A avaliação por rubrica (NS-051) carrega as seções cujo `perfis` inclui o perfil do caso e as envia ao prompt de correção. É uma recuperação por **filtro de metadados**, sem banco vetorial, porque o volume de material é pequeno (ver ADR-004 em [`docs/decisoes.md`](../docs/decisoes.md)).

## O que o código lê, e o que não pode mudar

A avaliação por rubrica (NS-051) lê estes arquivos em tempo de execução, então uma edição vale na próxima publicação. Três regras mantêm o cálculo da nota funcionando:

- **Título de critério:** cada critério é uma seção no formato `## 4. Nome do critério (peso 15)`. A nota usa o número, o nome e o peso lidos do título. Mudar um peso muda a nota sem tocar no código; quebrar o formato do título tira o critério da avaliação.
- **Numeração:** os critérios somam 100 pontos entre `consulta.md` (1 a 5) e `plano.md` ou `encaminhamento.md` (6 a 9). O critério **4 (informações omitidas descobertas)** é calculado pelo sistema, que conta as omissões que o paciente revelou; o texto dele só orienta quem lê a rubrica.
- **Perfis:** a lista `perfis` do cabeçalho decide quais arquivos entram em cada caso. Um perfil que não está em nenhum arquivo de rubrica não tem avaliação.

## Como editar

1. Abrir o arquivo no GitHub e clicar no ícone de lápis (*Edit this file*).
2. Alterar o texto e atualizar `versao`.
3. Salvar em *Commit changes* e escolher "Create a new branch and start a pull request".

A equipe revisa o PR e integra a mudança.
