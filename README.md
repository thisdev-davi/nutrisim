# NutriSim

Simulador de pacientes com inteligência artificial para o ensino de Nutrição.

O estudante escolhe um perfil de paciente e um nível de dificuldade. Em seguida, conduz a anamnese em uma conversa em tempo real com um paciente simulado por LLM e monta um plano alimentar. Por fim, vê como esse plano se comportaria com adesão ideal e com adesão realista.

> **Fase atual:** planejamento (Checkpoint 1). O repositório ainda não tem código de aplicação. A organização do trabalho está em [`docs/`](docs/).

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

## Estrutura do repositório

```text
nutrisim/
├── backend/      API FastAPI, motor de cálculo e integração com LLM
├── frontend/     aplicação Next.js responsiva
├── content/      rubricas e roteiros de anamnese em Markdown
├── evals/        fichas, ataques, prompt do juiz, scripts e resultados
├── docs/         relatórios, arquitetura, decisões, sprints e quadro de tarefas
│   └── prompts/  registro dos prompts de IA usados no desenvolvimento
└── .github/      templates de issue e PR (e, a partir da Sprint 1, a CI)
```

Cada pasta tem um README que descreve a estrutura interna prevista.

## Tecnologias

| Camada | Tecnologia |
|---|---|
| Frontend | Next.js (React) e Tailwind CSS |
| Backend | FastAPI (Python) |
| Banco de dados | PostgreSQL (Neon) |
| IA | Gemini Flash via Google AI Studio (paciente) e Gemini (juiz do eval, em modelo diferente) |
| Testes | pytest e Playwright |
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
| [Arquitetura](docs/arquitetura.md) | componentes, fronteiras entre IA e motor, árvore de pastas |
| [Decisões](docs/decisoes.md) | registro das decisões de arquitetura (ADRs) |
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
