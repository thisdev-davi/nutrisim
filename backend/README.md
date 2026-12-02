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
| `LLM_MODELO` | modelo do Gemini usado pelo produto (por exemplo, `gemini-3.1-flash-lite`); nunca fixado no código | – |
| `LLM_MODELO_JUIZ` | modelo do Gemini usado só pelo juiz do eval; precisa ser diferente de `LLM_MODELO` (ADR-005); nunca fixado no código | – |
| `LLM_MODELO_ESTUDANTE` | modelo do Gemini do estudante simulado do eval (`--estudante llm`); vazia, usa o `LLM_MODELO_JUIZ` | – |
| `LIMITE_LLM_POR_MINUTO` | pedidos por minuto, por estudante, nas rotas que chamam o LLM; acima disso a API responde `429` (NS-059) | 6 |
| `LLM_FALSO` | `1` troca o Gemini por respostas fixas (`app/llm/falso.py`), só para o e2e (NS-060); nunca em produção | – |

## Contrato da API

O contrato com o frontend é o OpenAPI gerado pelo código (`/docs`). As rotas ficam sob `/api`. O `POST /api/sessoes` gera o caso com o LLM e salva a sessão no banco (NS-019). O paciente responde com o LLM (prompt em `app/llm/prompts/paciente-v3.md`), em streaming: a fala chega em vários trechos e só é gravada depois do último (NS-070) e cada pergunta e resposta fica na tabela `mensagens` (NS-020). Antes da resposta, uma chamada com `gatilhos-v1.md` decide quais omissões a conversa já acionou, e só essas entram no prompt do paciente (NS-073). No cenário realista (NS-046), o LLM (prompt em `app/llm/prompts/cenario-v1.md`) estima só a adesão por refeição e as trocas, escolhendo os substitutos pela ferramenta de busca na TACO; composição, adequação e peso saem do motor. Na consulta de retorno (NS-050), o mesmo paciente responde pela mesma rota de mensagens com o prompt `retorno-v2.md`, que recebe a anamnese e, em palavras e sem números, a adesão e as trocas do cenário realista (ou o motivo do encaminhamento); cada fala é gravada com a etapa em que foi dita (`anamnese` ou `retorno`). Ao encerrar o retorno (NS-051), um prompt separado (`avaliacao-v1.md`), o único que vê o gabarito da ficha, corrige a consulta pela rubrica de `content/`, filtrada pelo perfil do caso. O LLM escolhe só o nível de cada critério; pontos, nota e o percentual de informações descobertas saem do backend, e a sessão passa para a etapa `feedback`.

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
- **Gatilhos:** a medição do acerto da etapa de gatilhos está em `docs/governanca.md` (seção 4.4) e se repete com `uv run --env-file .env python -m app.eval.gatilhos --modelos <modelo>`.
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

## Deploy

O backend roda no Render (URL pública: <https://nutrisim.onrender.com>, com `GET /health` para conferir) e o banco, no Neon. O frontend é outro serviço (<https://nutrisim-web.onrender.com>).

**Como o deploy dispara.** O workflow `.github/workflows/backend.yml` roda o lint e os testes a cada push e pull request. Só quando o push é na `main` **e** o lint e os testes passam, o job `deploy` chama a API do Render para publicar o commit testado. Ele só roda quando mudam `backend/`, `content/` ou o próprio workflow (a avaliação lê `content/` em tempo de execução). O segredo `RENDER_API_KEY` fica nos *secrets* do GitHub, nunca no repositório.

**Variáveis no Render.** As mesmas da tabela acima, configuradas no painel do serviço: `DATABASE_URL`, `JWT_SECRET`, `GEMINI_API_KEY`, `LLM_MODELO`, `FRONTEND_URL` (a URL do frontend, que o CORS libera) e, se quiser, `LIMITE_LLM_POR_MINUTO`. Use um `JWT_SECRET` diferente do de desenvolvimento.

**Migrações.** O workflow publica o código, mas não aplica migrations. Confira o comando de início do serviço no painel do Render: se ele não rodar `alembic upgrade head`, aplique a migration nova no banco do Neon (`uv run --env-file .env alembic upgrade head`, com o `DATABASE_URL` de produção) **antes** de a versão que depende dela entrar no ar.

**Como reverter.** No painel do Render, abra o serviço, vá em *Events* ou *Deploys* e use *Rollback* no último deploy bom. Se a versão ruim já tiver aplicado uma migration, reverta o banco com `alembic downgrade -1` só depois de conferir que a versão anterior do código não depende da coluna nova.

**Hibernação.** No plano gratuito, o Render dorme o serviço depois de cerca de 15 minutos sem requisições. Medido em 01/12/2026, a primeira chamada ao backend depois disso levou **32,7 s** (contra cerca de 0,21 s com o serviço acordado), e o frontend levou 18,6 s para carregar. Para a demonstração, abra `/health` e o `/login` alguns minutos antes. Os números e o método estão em [`docs/limitacoes.md`](../docs/limitacoes.md).

## Estrutura

```text
backend/
├── pyproject.toml          dependências e ferramentas (uv, pytest, ruff)
├── .env.example            nomes das variáveis de ambiente, sem valores
├── app/
│   ├── main.py             aplicação, CORS e registro das rotas
│   ├── limite.py           limite de pedidos por usuário nas rotas que chamam o LLM
│   ├── seguranca.py        hash de senha (argon2id) e token JWT
│   ├── api/                rotas REST por etapa: auth, caso, anamnese e retorno,
│   │                       plano, cenarios, feedback, historico e alimentos
│   ├── schemas/            modelos Pydantic: contrato da API e ficha oculta
│   ├── db/                 modelos do banco e migrações (Alembic)
│   ├── llm/                cliente do LLM (validação, nova tentativa, cache, tokens),
│   │   │                   cenário, retorno, avaliação e recuperação da rubrica
│   │   └── prompts/        prompts versionados do produto (caso, gatilhos, paciente,
│   │                       cenário, retorno e avaliação)
│   ├── motor/              cálculo determinístico, SEM IA:
│   │                       composição, energia, adequação, restrições, preços, projeção
│   └── eval/               runner, estudante simulado, juiz, coerência e gatilhos
├── scripts/                importar_taco.py e tokens_por_sessao.py
├── data/
│   ├── precos.csv          preço aproximado por 100 g, com fonte e data por linha
│   └── taco/               TACO original (fonte NEPA/UNICAMP)
└── tests/                  pytest; o LLM é trocado por respostas fixas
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
