# frontend

Aplicação web em Next.js (React) com Tailwind CSS, pensada primeiro para o celular e adaptada ao computador.

**Responsável:** Pedro Augusto.

## Estrutura

Comandos a partir de `frontend/src/` (é onde fica o `package.json`).

```text
frontend/src/
├── app/                        rotas (App Router)
│   ├── (auth)/login, cadastro  entrada e criação de conta (RF01)
│   └── (app)/                  área logada
│       ├── page.tsx            início: sessão para continuar e sessões recentes
│       ├── caso/novo/          escolha de perfil e dificuldade (RF02)
│       ├── historico/          sessões anteriores e evolução da nota (RF11)
│       └── sessoes/[id]/       uma página que mostra a etapa salva da sessão
│           ├── _anamnese/      chat em tempo real, anotações e encerramento (RF04); o retorno reaproveita o chat
│           ├── _plano/         montagem do plano com busca na TACO (RF05, RF06)
│           ├── _cenarios/      ideal × realista, gráficos de peso e adequação
│           └── _feedback/      nota por critério, pontos fortes, lacunas e informações não descobertas (RF10)
├── components/
│   ├── ui/                     botão, campo, alerta, etapas, barra lateral, tema
│   └── providers/              autenticação e cache de consultas
├── lib/                        cliente da API, leitor do streaming (SSE) e ambiente
├── schemas/                    validação dos formulários (zod)
└── proxy.ts                    redireciona para /login quem está sem token
```

**Estado.** Estão prontas as telas de login e cadastro, início, escolha do caso, anamnese, plano, cenários, retorno e feedback (NS-052) e histórico e evolução (NS-054). Os testes de ponta a ponta com Playwright (NS-060) ainda não existem. A API de todas as etapas está pronta ([`docs/api.md`](../../docs/api.md)).

## Requisitos que valem para toda tela

- **Responsividade:** tem que funcionar a partir de 360 px de largura.
- **Acessibilidade:** contraste adequado, navegação por teclado, rótulos para leitores de tela.
- **Desempenho percebido:** a resposta do paciente aparece em streaming, e toda espera mostra um estado de carregamento.
- **Sem IA no navegador:** o frontend só conversa com o backend e nunca chama o provedor de LLM.
- **Projeções com aviso:** gráficos de peso e adequação sempre exibem a limitação do modelo.

## Como rodar

Requer Node.js. O backend precisa estar no ar (ou use a API publicada).

```sh
cd frontend/src
cp .env.example .env.local     # aponte NEXT_PUBLIC_BACK_END_API para o backend
npm install
npm run dev                    # sobe em http://localhost:3000
```

- `NEXT_PUBLIC_BACK_END_API` é a única variável do frontend e é pública por definição (vai para o navegador): coloque só a URL da API, nunca chaves. Sem ela, usa `http://localhost:8000`.
- Sem login, as telas do app redirecionam para `/login`. Crie a conta em `/cadastro`; o token fica no cookie `nutrisim_token`.
- **Produção:** o frontend publicado está em <https://nutrisim-web.onrender.com>, apontando para a API em <https://nutrisim.onrender.com>.

## Como testar

```sh
npm run lint     # análise estática (o mesmo da CI)
npm run test     # testes de componentes com Jest e Testing Library
npm run build    # confere que o build de produção compila
npm run e2e      # fluxo inteiro no navegador (Playwright), em desktop e em 360 px
```

O `e2e` sobe sozinho o backend (porta 8010, com `LLM_FALSO=1`, sem chamar o Gemini) e o front (porta 3010). Ele só precisa de um `DATABASE_URL` com as migrações e a TACO aplicadas, de preferência um banco descartável, porque cada execução cria um usuário de teste. Na primeira vez, rode `npx playwright install chromium`.
