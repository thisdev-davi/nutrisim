# backend

API REST em FastAPI (Python). Reúne a integração com LLMs, o motor de cálculo determinístico e o acesso ao banco.

**Responsáveis:** Davi de Souza (API e LLM) e Mauro Barros (motor de cálculo e testes).

## Como rodar

Requer [uv](https://docs.astral.sh/uv/) e Python 3.11+. Os comandos rodam dentro de `backend/`.

```sh
uv sync                           # instala as dependências
cp .env.example .env              # preencha os valores
uv run --env-file .env fastapi dev   # sobe em http://localhost:8000
```

A documentação interativa da API (OpenAPI) fica em `http://localhost:8000/docs`.

| Variável | Uso | Padrão |
|---|---|---|
| `FRONTEND_URL` | origem do frontend liberada no CORS | `http://localhost:3000` |
| `DATABASE_URL` | conexão do PostgreSQL (string do Neon, `postgresql://...?sslmode=require`) | – |
| `JWT_SECRET` | chave que assina os tokens de acesso, com 32 bytes ou mais (a API não sobe sem ela); gere com `openssl rand -hex 32` e use valores diferentes em dev e prod | – |
| `GEMINI_API_KEY` | chave da API do Gemini ([Google AI Studio](https://aistudio.google.com/apikey)) | – |
| `LLM_MODELO` | modelo do Gemini usado pelo produto (por exemplo, `gemini-3.8-flash`); nunca fixado no código | – |
| `LLM_MODELO_JUIZ` | modelo do Gemini usado só pelo juiz do eval; precisa ser diferente de `LLM_MODELO` (ADR-005); nunca fixado no código | – |
| `LLM_MODELO_ESTUDANTE` | modelo do Gemini do estudante simulado do eval (`--estudante llm`); vazia, usa o `LLM_MODELO_JUIZ` | – |
| `LLM_MODELO_SIMPLES` | modelo das tarefas simples (a etapa de gatilhos da anamnese); vazia, usa o `LLM_MODELO` (NS-059) | `LLM_MODELO` |
| `LIMITE_LLM_POR_MINUTO` | pedidos por minuto, por estudante, nas rotas que chamam o LLM; acima disso a API responde `429` (NS-059) | 6 |

## Contrato da API

O contrato com o frontend é o OpenAPI gerado pelo código (`/docs`). As rotas ficam sob `/api`. O `POST /api/sessoes` gera o caso com o LLM e salva a sessão no banco (NS-019). O paciente responde com o LLM (prompt em `app/llm/prompts/paciente-v2.md`) e cada pergunta e resposta fica na tabela `mensagens` (NS-020). Antes da resposta, uma chamada com `gatilhos-v1.md` decide quais omissões a conversa já acionou, e só essas entram no prompt do paciente (NS-073). No cenário realista (NS-046), o LLM (prompt em `app/llm/prompts/cenario-v1.md`) estima só a adesão por refeição e as trocas, escolhendo os substitutos pela ferramenta de busca na TACO; composição, adequação e peso saem do motor. Na consulta de retorno (NS-050), o mesmo paciente responde pela mesma rota de mensagens com o prompt `retorno-v1.md`, que recebe a anamnese e, em palavras e sem números, a adesão e as trocas do cenário realista (ou o motivo do encaminhamento); cada fala é gravada com a etapa em que foi dita (`anamnese` ou `retorno`). Ao encerrar o retorno (NS-051), um prompt separado (`avaliacao-v1.md`), o único que vê o gabarito da ficha, corrige a consulta pela rubrica de `content/`, filtrada pelo perfil do caso. O LLM escolhe só o nível de cada critério; pontos, nota e o percentual de informações descobertas saem do backend, e a sessão passa para a etapa `feedback`.

| Rota | Etapa | O que faz |
|---|---|---|
| `POST /api/auth/cadastro` | NS-035 | cria a conta (nome, e-mail, senha) e devolve o token |
| `POST /api/auth/login` | NS-035 | troca e-mail e senha pelo token |
| `GET /api/auth/eu` | NS-035 | usuário dono do token |
| `GET /api/perfis` | 1 | perfis e níveis de dificuldade |
| `POST /api/sessoes` | 1 | cria o caso e a sessão |
| `GET /api/sessoes` | NS-037 | últimas sessões do estudante, para o Início |
| `GET /api/sessoes/{id}` | 2 | estado e histórico, para retomar |
| `POST /api/sessoes/{id}/mensagens` | 2 e 5 | fala do paciente em SSE, na anamnese ou no retorno; nas outras etapas, `409` |
| `POST /api/sessoes/{id}/anamnese/encerrar` | 2 | encerra a anamnese e vai para o plano |
| `POST /api/sessoes/{id}/cenarios` | 4 | gera os cenários ideal e realista na primeira chamada e devolve os salvos nas seguintes (NS-046) |
| `POST /api/sessoes/{id}/cenarios/encerrar` | 4 | encerra os cenários e vai para o retorno (NS-050) |
| `POST /api/sessoes/{id}/retorno/encerrar` | 5 | encerra o retorno, avalia pela rubrica e conclui a sessão (NS-051) |
| `GET /api/sessoes/{id}/feedback` | 5 | feedback salvo da sessão concluída (NS-051) |
| `GET /api/historico` | NS-053 | sessões do estudante com a nota da rubrica e a evolução da nota e das informações descobertas |
| `GET /api/alimentos?nome={termo}` | NS-013 | busca até 50 alimentos por nome, ignorando maiúsculas e acentos |

- **Streaming (SSE):** vários eventos `trecho` (`{"texto"}`), depois `fim` (`{"mensagem_id"}`) ou `erro` (`{"codigo", "mensagem"}`).
- **Erros:** toda resposta de erro tem o formato `{"erro": {"codigo", "mensagem"}}`. O frontend decide o que exibir pelo `codigo`.
- **Autenticação (NS-035):** cadastro e login devolvem `{"token", "usuario"}`. As demais rotas exigem `Authorization: Bearer <token>` (JWT válido por 8 horas) e respondem `401` com `nao_autenticado` (sem token) ou `token_invalido` (expirado ou adulterado). A senha fica só como hash Argon2id. Cada sessão pertence a quem a criou: a de outro estudante responde `404`. A migração `e3b8f1a2c4d5` apaga as sessões de antes da NS-035, que não têm dono, junto com as mensagens; o registro de tokens é mantido.

## Banco e migrações

O banco é PostgreSQL no Neon, com uma base para desenvolvimento e outra para produção. Cada pessoa usa a base de desenvolvimento no próprio `.env`, e a string de conexão nunca entra no commit. As migrações ficam em `app/db/migrations/` (Alembic).

```sh
uv run --env-file .env alembic upgrade head      # aplica as migrações pendentes
uv run --env-file .env alembic revision --autogenerate -m "descricao"   # depois de mudar app/db/modelos.py
uv run --env-file .env alembic downgrade -1      # desfaz a última
```

Revise o arquivo gerado antes do commit: o autogenerate não detecta tudo (por exemplo, renomear coluna vira apagar e criar).

Para testar sem o Neon, suba um Postgres local:

```sh
docker run -d --rm --name nutrisim-pg -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=nutrisim -p 55432:5432 postgres:17-alpine
DATABASE_URL=postgresql://postgres:dev@localhost:55432/nutrisim uv run alembic upgrade head
```

Para importar ou atualizar a base TACO, execute a partir de `backend/`:

```sh
uv run --env-file .env python -m scripts.importar_taco
```

## Custo e uso do LLM (NS-059)

- **Limite por usuário:** `POST /api/sessoes`, `/mensagens`, `/cenarios` e `/retorno/encerrar` aceitam até `LIMITE_LLM_POR_MINUTO` pedidos por minuto por estudante (padrão 6). Acima disso a API responde `429 limite_excedido`, com o tempo de espera no cabeçalho `Retry-After`. O limite fica em memória (`app/limite.py`), então vale por instância da API.
- **Cache:** a etapa de gatilhos repete a saída guardada quando a mesma conversa chega de novo, por exemplo quando o paciente falha e o estudante reenvia a pergunta (`app/llm/cliente.py`, argumento `cache`). A chave é o hash de modelo, prompt e conversa; guarda só a saída validada, por 1 hora e até 256 entradas. O eval não usa o cache.
- **Modelo menor:** `LLM_MODELO_SIMPLES` troca só o modelo dos gatilhos. A comparação entre modelos está em `docs/governanca.md` (seção 4.4) e se reproduz com `uv run --env-file .env python -m app.eval.gatilhos --modelos <modelo-a> <modelo-b>`.
- **Tokens por sessão:** a equipe vê o consumo de cada sessão e a média das concluídas com:

```sh
uv run --env-file .env python -m scripts.tokens_por_sessao
```

O relatório lê só a tabela `chamadas_llm` e mostra números (sessão, perfil, etapa e tokens), sem texto de conversa nem dados do estudante.

## Como testar

```sh
uv run pytest        # testes
uv run ruff check .  # lint (o mesmo da CI)
```

## Estrutura prevista

Cada pasta é criada pelo card indicado, junto com seu primeiro arquivo real:

```text
backend/
├── pyproject.toml          dependências e ferramentas (uv, pytest, ruff)            NS-008
├── .env.example            nomes das variáveis de ambiente, sem valores             NS-008
├── app/
│   ├── main.py             criação da aplicação e registro das rotas               NS-008
│   ├── config.py           leitura das variáveis (modelo LLM, chaves, banco)       NS-008
│   ├── api/                rotas REST agrupadas por etapa do fluxo                 NS-007/008
│   ├── schemas/            modelos Pydantic: contrato da API e ficha oculta        NS-014
│   ├── db/                 modelos do banco e migrações (Alembic)                  NS-012
│   ├── llm/                cliente do LLM, validação + nova tentativa,
│   │   │                   ferramentas (function calling), registro de tokens     NS-018
│   │   └── prompts/        prompts versionados do produto (caso, paciente,
│   │                       adesão, retorno, rubrica)                               NS-019+
│   ├── motor/              cálculo determinístico, SEM IA:
│   │                       composição, energia, adequação, restrições, projeção   NS-023+
│   └── services/           orquestração das 5 etapas (caso → retorno)
├── data/
│   ├── precos.csv          preço aproximado por 100 g, com fonte e data por linha  NS-043
│   └── taco/               TACO original (fonte NEPA/UNICAMP) + importação         NS-013
└── tests/
    ├── unit/               motor e schemas, comparados a contas feitas à mão       NS-029
    └── integration/        endpoints com o LLM substituído por respostas fixas     NS-030
```

## Regras desta pasta

- `motor/` não importa nada de `llm/`. O cálculo fisiológico nunca depende de IA.
- Toda saída estruturada do LLM é validada com Pydantic antes de ser usada.
- O prompt do paciente não recebe o gabarito da avaliação.
- O modelo de LLM é definido por variável de ambiente, nunca fixado no código.
- As chaves de API ficam só aqui, lidas do ambiente, e o `.env` nunca entra no commit.

Os detalhes estão em [`docs/arquitetura.md`](../docs/arquitetura.md#regras-de-fronteira).

## Prompts do produto × registro de uso de IA

`app/llm/prompts/` guarda os prompts **que o NutriSim usa em produção**. Eles são versionados porque o eval registra a versão de cada prompt.

A versão é o nome do arquivo (`caso-v1.md`). Um prompt que já entrou na `desenvolvimento` não é editado: a mudança vira um arquivo novo (`caso-v2.md`) e o código passa a apontar para ele.

[`docs/prompts/`](../docs/prompts/README.md) é outra coisa: o **registro acadêmico** dos prompts que a equipe usou ao desenvolver o projeto com ajuda de IA.
