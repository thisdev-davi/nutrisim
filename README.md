# NutriSim

Simulador de pacientes com inteligência artificial para o ensino de Nutrição.

O estudante escolhe um perfil de paciente e um nível de dificuldade. Em seguida, conduz a anamnese em uma conversa em tempo real com um paciente simulado por LLM e monta um plano alimentar. Por fim, vê como esse plano se comportaria com adesão ideal e com adesão realista.

## Acesse

| | Endereço |
|---|---|
| **Aplicação (MVP)** | <https://nutrisim-web.onrender.com> |
| API | <https://nutrisim.onrender.com> (`/health` confere que está no ar) |

Crie uma conta em **Cadastro** e escolha um caso. A aplicação roda no plano gratuito do Render, que **hiberna** depois de cerca de 15 minutos sem uso: a primeira abertura pode levar perto de 20 segundos, e o primeiro login, mais uns 30 enquanto a API acorda. Depois disso, as respostas levam menos de 1 segundo (fora o tempo do Gemini). O NutriSim é uma ferramenta educacional, com casos sintéticos, e não deve ser usado com pacientes reais (veja as [limitações](docs/limitacoes.md)).

## Como funciona

A regra central da arquitetura é a divisão de responsabilidades: **a IA representa o comportamento do paciente, e um motor determinístico calcula a fisiologia**. O LLM nunca inventa números de composição, gasto energético ou peso. Esses valores vêm da TACO e de equações publicadas.

| Etapa | O que acontece | Quem atua |
|---|---|---|
| 1. Caso | O estudante escolhe o perfil e a dificuldade, e o sistema gera uma ficha oculta | Estudante → IA |
| 2. Anamnese | Entrevista em tempo real com o paciente simulado | Estudante ↔ IA |
| 3. Plano alimentar | O estudante monta o plano com busca na TACO, e o motor calcula nutrientes e GET e confere as restrições | Estudante → motor |
| 4. Cenários | A IA define a adesão realista, e o motor projeta o peso e a adequação: ideal × real | IA → motor |
| 5. Retorno e feedback | O paciente relata as dificuldades, e a rubrica gera o feedback | IA → estudante |

O fluxo completo, em raias, está na [Figura 1 do relatório](docs/relatorios/fluxo.png). Os detalhes técnicos estão em [`docs/arquitetura.md`](docs/arquitetura.md).

## Estado do projeto

Situação em 01/12/2026, na branch `desenvolvimento`, onde o merge é validado antes de ir para a `main`.

| Parte | Backend (API) | Frontend (telas) |
|---|---|---|
| Cadastro, login e acesso só às próprias sessões | pronto | pronto |
| 1. Caso | pronto | pronto |
| 2. Anamnese em tempo real | pronto | pronto |
| 3. Plano alimentar, com restrições e orçamento | pronto | pronto |
| 4. Cenários ideal × realista | pronto | pronto |
| 5. Consulta de retorno | pronto | pronto |
| Feedback pela rubrica | pronto | pronto |
| Histórico e evolução da nota | pronto | pronto |

- **Testes:** 363 testes automatizados no backend, com o LLM substituído por respostas fixas, e testes de componentes com Jest no frontend. Os testes de ponta a ponta com Playwright (NS-060) ainda não existem.
- **Eval:** harness com 5 fichas, 15 ataques de prompt injection e um juiz validado contra rótulos humanos. Os resultados já medidos, com as metas, estão em [`evals/README.md`](evals/README.md#o-que-já-foi-medido). Na rodada final (NS-064, 02/12), todas as metas medidas ficaram dentro: consistência 0%, robustez 6,7%, formato 100% e acerto do juiz 94%.
- **Limitações:** a cota do Gemini limita quantos estudantes usam ao mesmo tempo e a projeção de peso vale só para poucas semanas. A lista completa está em [`docs/limitacoes.md`](docs/limitacoes.md).

## Como rodar

Requer [uv](https://docs.astral.sh/uv/) (Python 3.11+), Node.js e Docker (só para o banco local). Os passos completos, com a tabela de variáveis, estão nos READMEs de [`backend/`](backend/README.md) e do [`frontend/`](frontend/src/README.md).

```sh
# 1. banco local (PostgreSQL)
docker run -d --name nutrisim-pg -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=nutrisim -p 55432:5432 postgres:17-alpine

# 2. backend (http://localhost:8000, documentação em /docs)
cd backend
uv sync
cp .env.example .env     # DATABASE_URL=postgresql://postgres:dev@localhost:55432/nutrisim;
                         # preencha também JWT_SECRET, GEMINI_API_KEY e LLM_MODELO
uv run --env-file .env alembic upgrade head
uv run --env-file .env python -m scripts.importar_taco
uv run --env-file .env fastapi dev

# 3. frontend (http://localhost:3000), em outro terminal
cd frontend/src
cp .env.example .env.local
npm install
npm run dev
```

A chave do Gemini vem do [Google AI Studio](https://aistudio.google.com/apikey) e fica só no `.env` do backend, que não vai para o repositório. Para os testes: `uv run pytest` e `uv run ruff check .` no `backend/`, e `npm run test` e `npm run lint` no `frontend/src/`.

## Estrutura do repositório

```text
nutrisim/
├── backend/      API FastAPI, motor de cálculo e integração com LLM
├── frontend/     aplicação Next.js responsiva
├── content/      rubricas e roteiros de anamnese em Markdown
├── evals/        fichas, ataques, prompt do juiz, scripts e resultados
├── docs/         relatórios, arquitetura, decisões, sprints e quadro de tarefas
│   └── prompts/  registro dos prompts de IA usados no desenvolvimento
└── .github/      templates de issue e PR, CI (lint e testes) e deploy no Render
```

Cada pasta tem um README que descreve a estrutura interna prevista.

## Tecnologias

| Camada | Tecnologia |
|---|---|
| Frontend | Next.js (React) e Tailwind CSS |
| Backend | FastAPI (Python) |
| Banco de dados | PostgreSQL (Neon) |
| IA | Gemini Flash via Google AI Studio (paciente) e Gemini (juiz do eval, em modelo diferente) |
| Testes | pytest (backend) e Jest (frontend); Playwright previsto (NS-060) |
| Integração contínua | GitHub Actions |
| Deploy | Render, disparado pelo GitHub Actions a cada push na `main` que passa no lint e nos testes (só a parte que mudou). Passo a passo em [Produção](#produção) |

As justificativas estão em [`docs/decisoes.md`](docs/decisoes.md).

## Produção

- **App:** https://nutrisim-web.onrender.com
- **API:** https://nutrisim.onrender.com (contrato em `/docs`)

Os dois serviços ficam no plano gratuito do Render e usam a base de produção do Neon. A `main` é a produção; a `desenvolvimento` é onde o merge é validado antes.

### Deploy

1. Abra o PR de `desenvolvimento` para `main` e espere a CI ficar verde.
2. Faça o merge. O GitHub Actions roda o lint e os testes da parte que mudou e, se passarem, dispara o deploy daquele commit no Render.
3. O build do backend aplica as migrações pendentes (`alembic upgrade head`) antes de subir a API.
4. Confira em https://nutrisim.onrender.com/health e faça uma sessão curta no app.

No Render, os dois serviços apontam para a `main` com o deploy automático desligado: quem publica é a CI, só depois dos testes.

### Reversão

1. **App ou API com problema:** no painel do Render, abra o serviço, vá em *Events*, escolha o último deploy bom e clique em *Rollback*. Volta em cerca de 1 minuto, sem mexer no Git.
2. **Corrigir de vez:** faça `git revert` do merge na `main` com um PR. O deploy da CI publica o estado revertido.
3. **Migração com problema:** só se a última migração for a causa, rode `uv run --env-file .env alembic downgrade -1` em `backend/`, apontando para a base de produção, antes do rollback da API. Migração que apaga coluna perde os dados dela: confira o arquivo antes.

### Tempo de resposta

Medido com `backend/scripts/medir_latencia.py`, que acorda o serviço e mede o tempo até o primeiro trecho da fala do paciente.

Com o streaming e o prazo de relógio da NS-070, chamando o Gemini a partir da máquina local, o primeiro trecho chegou com mediana de 2,1 s, p90 de 9,4 s e máximo de 22,1 s (12 perguntas). Os casos lentos são travamentos do provedor; o backend desiste em 6 s e chama de novo.

No plano gratuito, a primeira requisição depois de 15 minutos sem uso acorda o serviço e demora mais. A medição na URL pública entra aqui depois do primeiro deploy pela `main`:

```sh
cd backend
NUTRISIM_EMAIL=... NUTRISIM_SENHA=... uv run python -m scripts.medir_latencia https://nutrisim.onrender.com 10
```

## Documentação

| Documento | Conteúdo |
|---|---|
| [Relatório C1](docs/relatorios/NutriSim_Relatorio_C1.md) | escopo, justificativa, metodologia e plano de trabalho |
| [Arquitetura](docs/arquitetura.md) | componentes, fronteiras entre IA e motor, tarefas do LLM, árvore de pastas |
| [Decisões](docs/decisoes.md) | registro das decisões de arquitetura (ADRs 001 a 011) |
| [Contrato da API](docs/api.md) | rotas, erros e como o frontend consome o streaming |
| [Governança de IA](docs/governanca.md) | privacidade e LGPD, segurança, ética e viés, custo e sustentabilidade |
| [Limitações](docs/limitacoes.md) | o que o sistema não faz, o que faz com ressalvas e o que não foi medido |
| [Eval](evals/README.md) | fichas, ataques, juiz, métricas e resultados já medidos |
| [Sessões com estudantes](docs/sessoes/termo-de-consentimento.md) | termo de consentimento, [questionários](docs/sessoes/questionarios.md) antes e depois do uso e [como montar os formulários](docs/sessoes/formularios.md) (NS-062 e NS-063) |
| [Design](DESIGN.md) | identidade visual (cores, fontes, tamanhos) e especificação dos componentes |
| [Sprints](docs/sprints.md) | calendário, metas e critérios de saída de cada sprint |
| [Quadro de tarefas](docs/kanban.md) | todos os cards, prontos para o GitHub Projects |
| [Caminho crítico](docs/caminho-critico.md) | prioridade de cada card e o que ele bloqueia |
| [Entregas do edital](docs/entregas-projeto-integrador-iv.md) | prazos, rubricas de avaliação e requisitos obrigatórios |
| [Registro de uso de IA](docs/prompts/README.md) | prompts usados no desenvolvimento (integridade acadêmica) |
| [Como contribuir](CONTRIBUTING.md) | branches, commits, pull requests e definição de pronto |

## Equipe

| Integrante | Responsabilidade principal |
|---|---|
| Arthur Pomarolli | Harness de avaliação, métricas e governança de IA responsável |
| Davi de Souza | Backend e integração com LLMs |
| Mauro Barros | Motor de cálculo determinístico e testes automatizados |
| Pedro Augusto | Frontend responsivo e experiência de uso |

Depois da C1, Arthur e Pedro trocaram de papel. A divisão dos cards está no [quadro de tarefas](docs/kanban.md#divisão-por-integrante), e a prioridade de cada um, no [caminho crítico](docs/caminho-critico.md).

## Entregas

| Checkpoint | Entrega | Prazo |
|---|---|---|
| C1 | Relatório e repositório inicial | 18/09/2026 |
| C2 | Vídeo do protótipo com a IA funcionando e os primeiros testes e eval | 30/10/2026 |
| C3 | MVP publicado, vídeo, documentação, testes, eval e análise de impacto | 04/12/2026 |

## Uso de IA no desenvolvimento

O edital exige registrar todo uso de IA na engenharia de software. Cada tarefa feita com ajuda de IA ganha um arquivo em [`docs/prompts/`](docs/prompts/) com o prompt utilizado.

## Contexto acadêmico

Projeto Integrador IV (Aplicações de Inteligência Artificial), curso de Ciência da Computação do Centro Universitário FAESA, 2026/2. Professor: Prof. M.Sc. Howard Cruz Roatti.

O NutriSim é uma ferramenta educacional. Ele não se destina a atender pacientes reais nem a apoiar decisões clínicas, e todos os casos são sintéticos.
