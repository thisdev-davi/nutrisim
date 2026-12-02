# Arquitetura do NutriSim

## Princípio

**A IA representa o comportamento do paciente, e o motor determinístico calcula a fisiologia.**

Modelos de linguagem conversam bem, mas produzem números plausíveis e inventados quando a tarefa é "simular o resultado de uma dieta". Por isso o LLM fica restrito ao que o paciente diria, faria ou omitiria. Composição dos alimentos, gasto energético, adequação e projeção de peso vêm da TACO e de equações publicadas. Essa separação reduz o risco de alucinação e torna o cálculo testável. As justificativas estão em [ADR-001](decisoes.md).

## Componentes

```mermaid
flowchart LR
    U["Estudante<br/>(celular ou computador)"] --> F["Frontend<br/>Next.js + Tailwind"]
    F -->|"REST + streaming (SSE)"| A["API FastAPI<br/>rotas por etapa, login (JWT),<br/>limite por usuário"]
    A --> L["Cliente LLM<br/>Gemini Flash"]
    A --> M["Motor determinístico<br/>sem IA"]
    A --> D[("PostgreSQL (Neon)<br/>TACO, usuários, sessões,<br/>mensagens, uso do LLM")]
    M --> D
    L -.->|"function calling: busca na TACO"| D
    C["content/<br/>rubricas e roteiros"] --> L
    subgraph EV["evals/ (fora do caminho do usuário)"]
        R["Runner"] --> ES["Estudante simulado"]
        R --> J["Juiz<br/>Gemini"]
    end
    R --> L
```

## Etapas × componentes

A tabela abaixo espelha as raias da [Figura 1 do relatório](relatorios/fluxo.png).

| Etapa | Estudante | IA (LLM) | Motor determinístico | Resultado |
|---|---|---|---|---|
| 1. Caso | escolhe perfil e dificuldade | gera a ficha oculta (JSON validado) | – | caso criado; a ficha fica só no backend |
| 2. Anamnese | conduz a entrevista em tempo real | interpreta o paciente a partir da ficha | – | histórico da conversa |
| 3. Plano alimentar | monta o plano com busca na TACO | – | calcula nutrientes e GET e confere as restrições | plano com composição e alertas |
| 4. Cenários | – | define a adesão realista (JSON) e as substituições | projeta peso e adequação: ideal × real | gráficos por cenário |
| 5. Retorno e feedback | conversa com o paciente no retorno e recebe o feedback | relata as dificuldades do cenário no retorno e escolhe o nível de cada critério da rubrica | – (pontos, nota e % de informações descobertas saem de contas do backend) | feedback com nota por critério, pontos fortes e lacunas |
| Histórico | acompanha a evolução da nota entre sessões | – | – | lista de sessões e evolução da nota |

## Regras de fronteira

Estas regras valem para todo o código. O revisor de PR confere cada uma delas.

1. **O motor não chama o LLM**, e o LLM **nunca produz números fisiológicos** (energia, nutrientes, GET, peso).
2. **A IA só escolhe alimentos que existem na TACO**, via *function calling*. Quem calcula o efeito desses alimentos é o motor.
3. **O prompt do paciente contém apenas o que o paciente conhece.** O gabarito da avaliação fica em outra chamada, a única que o recebe, de modo que uma injeção de prompt bem-sucedida não revela a correção. As informações que o paciente esconde só entram no prompt depois que o gatilho delas é acionado ([ADR-009](decisoes.md)).
4. **Toda saída estruturada do LLM passa pelo Pydantic.** Uma resposta inválida gera nova tentativa automática.
5. **A ficha oculta nunca vai para o frontend.**
6. **As chaves de API ficam só no backend**, e o modelo é definido por variável de ambiente.
7. **Doenças entram só como restrições verificáveis** (por exemplo, limite de sódio), nunca como desfechos simulados.
8. **Toda projeção aparece com a limitação do modelo** ao lado.
9. **A nota da rubrica sai do backend.** O LLM escolhe só o nível de cada critério; pontos, nota e percentuais são contas do código ([ADR-010](decisoes.md)).
10. **Cada estudante só acessa as próprias sessões.** A sessão de outro responde 404, e as rotas que chamam o LLM têm limite por usuário ([ADR-008](decisoes.md), [ADR-011](decisoes.md)).

## Chamadas ao LLM

O LLM é usado em seis tarefas do produto, cada uma com seu prompt versionado em `backend/app/llm/prompts/`. O nome do modelo vem de variável de ambiente (`LLM_MODELO`). O eval tem ainda o estudante simulado e o juiz, em modelos próprios.

| Tarefa | Prompt | Entrada | Saída | Controle | Card |
|---|---|---|---|---|---|
| Geração de caso | `caso-v1` | perfil e dificuldade | ficha oculta (JSON) | schema Pydantic; restrições e conduta vêm do perfil, não do LLM | NS-019 |
| Gatilhos | `gatilhos-v1` | conversa + gatilhos das omissões | números dos gatilhos acionados | schema; acerto medido no eval | NS-073 |
| Paciente simulado | `paciente-v2` | ficha sem gabarito, só com as omissões acionadas + histórico | texto em streaming | eval de consistência e robustez | NS-020 |
| Adesão realista | `cenario-v1` | plano e perfil | adesão por refeição + substituições (JSON), com ferramenta de busca na TACO | schema + regras de coerência | NS-046 |
| Consulta de retorno | `retorno-v1` | ficha sem gabarito + anamnese + o que o cenário realista mostra, em palavras e sem números | texto em streaming | mesmas proteções do paciente | NS-050 |
| Avaliação por rubrica | `avaliacao-v1` | conversa + conduta + gabarito + trechos de `content/` | nível por critério, omissões reveladas, pontos fortes e lacunas (JSON) | schema + todos os critérios e omissões presentes; nota calculada no backend | NS-051 |

A recuperação de contexto da rubrica é feita por filtro de metadados, sem banco vetorial ([ADR-004](decisoes.md)).

## Segurança e custo na arquitetura

- **Acesso.** Cadastro e login com senha em argon2id; token JWT de 8 horas; rotas protegidas por uma dependência única ([ADR-008](decisoes.md)).
- **Limite e cache.** Até 6 pedidos por minuto por estudante nas rotas que chamam o LLM, e cache da etapa de gatilhos, ambos em memória ([ADR-011](decisoes.md)).
- **Tokens.** Cada chamada ao LLM grava tarefa, modelo, tentativa e tokens em `chamadas_llm`. O relatório `scripts/tokens_por_sessao.py` consolida por sessão.
- **Segredos.** Chaves só no backend, em variável de ambiente. Um teste da CI reprova o PR que trouxer chave, token ou `.env` ([governança, seção 2.4](governanca.md#24-limite-de-uso-e-revisão-de-segredos-ns-059)).

## Árvore de pastas

A estrutura de primeiro nível segue a seção 6.3 do relatório. O README de cada pasta detalha a estrutura interna.

```text
nutrisim/
├── backend/                     README: ../backend/README.md
│   ├── app/
│   │   ├── main.py              aplicação, CORS e registro das rotas
│   │   ├── limite.py            limite de pedidos por usuário
│   │   ├── seguranca.py         hash de senha e token JWT
│   │   ├── api/                 rotas por etapa: auth, caso, anamnese (e retorno),
│   │   │                        plano, cenarios, feedback, historico, alimentos
│   │   ├── schemas/             Pydantic: contrato da API e ficha oculta
│   │   ├── db/                  modelos e migrações (Alembic)
│   │   ├── llm/                 cliente (validação, nova tentativa, cache, tokens),
│   │   │   │                    cenário, retorno, avaliação e recuperação da rubrica
│   │   │   └── prompts/         prompts versionados do produto
│   │   ├── motor/               cálculo determinístico, sem IA
│   │   └── eval/                runner, estudante simulado, juiz, coerência e gatilhos
│   ├── scripts/                 importação da TACO e relatório de tokens por sessão
│   ├── data/                    TACO original e tabela de preços
│   └── tests/                   pytest, com o LLM substituído por respostas fixas
├── frontend/                    README: ../frontend/src/README.md
│   └── src/{app,components,lib,schemas}/
├── content/{rubricas,roteiros}/ material de Nutrição, lido em tempo de execução pela avaliação
├── evals/                       fichas, ataques, estudante, juiz e resultados
├── docs/
│   ├── relatorios/              relatórios dos checkpoints
│   └── prompts/                 registro de uso de IA no desenvolvimento
└── .github/                     templates e workflows de CI e de deploy
```

Os nomes seguem esta convenção: camadas técnicas em inglês (`api`, `db`, `llm`) e domínio em português (`motor`, `rubricas`, `roteiros`), com o mesmo vocabulário do relatório.

### Duas pastas de "prompts"

| Pasta | O que guarda | Por quê |
|---|---|---|
| `backend/app/llm/prompts/` | os prompts **que o NutriSim usa** para gerar casos, simular o paciente etc. | são parte do produto; o eval registra a versão de cada um |
| `docs/prompts/` | os prompts **que a equipe usou para desenvolver** o projeto com ajuda de IA | exigência de integridade acadêmica do edital |

## Contrato da API

O contrato entre frontend e backend (rotas, schemas, formato do streaming e erros) está em [`api.md`](api.md) e, em forma navegável, no OpenAPI gerado pelo código (`/docs`).

## Deploy

Backend e frontend são dois serviços no Render, com URL pública, e o banco fica no Neon. A CI roda o lint e os testes de cada parte e, só se passarem, dispara o deploy a cada push na `desenvolvimento` que mexe nela (`.github/workflows/`). O backend lê `content/` em tempo de execução, então uma mudança ali também publica. O passo a passo e a reversão estão no [README do backend](../backend/README.md#deploy).

## Limitações conhecidas

As limitações da simulação, da IA, da infraestrutura e do que ainda não existe estão reunidas em [`limitacoes.md`](limitacoes.md).
