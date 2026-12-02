# Registro de decisões de arquitetura (ADRs)

Cada decisão importante fica registrada aqui, com contexto e consequências, para que a equipe e os avaliadores entendam o porquê das escolhas.

**Como registrar uma nova decisão:** copie o modelo no fim do arquivo, use o próximo número e abra um PR. Com o PR aprovado, a decisão fica com status *aceita*. Uma decisão substituída não é apagada: o status passa para *substituída por ADR-XXX*.

---

## ADR-001 — Separar o comportamento (IA) da fisiologia (motor determinístico)

**Status:** aceita · **Data:** 18/09/2026

**Contexto.** LLMs podem produzir informações falsas com aparência plausível, o que é grave em uma ferramenta de formação em saúde. Um LLM pedido para "simular os resultados" de uma dieta devolveria números inventados. O edital também exige medir a taxa de erro e alucinação do componente de IA.

**Decisão.** O LLM atua só no comportamento do paciente: gerar o caso, conversar, estimar a adesão realista, relatar o retorno e corrigir pela rubrica. Composição nutricional, necessidade energética, adequação e projeção de peso ficam em um motor determinístico em Python, baseado na TACO (NEPA, 2011), em Mifflin-St Jeor (1990), nas DRIs (IOM, 2006) e em Hall et al. (2011).

**Consequências.**
- (+) O cálculo é testável com contas feitas à mão, e os números mostrados ao estudante têm fonte publicada.
- (+) O eval se concentra no que a IA realmente faz: consistência, robustez e realismo.
- (−) São dois componentes a integrar, e a IA precisa devolver saídas estruturadas que o motor consiga consumir.
- (−) Desfechos clínicos, como glicemia ou pressão arterial, ficam fora do escopo. As doenças entram só como restrições verificáveis.

---

## ADR-002 — Stack: Next.js + Tailwind, FastAPI, PostgreSQL (Neon) e Render

**Status:** aceita · **Data:** 18/09/2026

**Contexto.** O sistema precisa rodar no celular e no computador, fazer cálculos nutricionais, executar evals em Python e caber em planos gratuitos de infraestrutura.

**Decisão.**
- **Frontend:** Next.js (React) com Tailwind CSS, com uma única base responsiva, pensada primeiro para o celular.
- **Backend:** FastAPI (Python), que é assíncrono, valida dados com Pydantic e compartilha o ecossistema do motor e do eval.
- **Banco:** PostgreSQL no Neon. O plano gratuito não expira, ao contrário do Postgres gratuito do Render.
- **Deploy:** Render, com backend e frontend em plano gratuito e URL pública.
- **Testes e CI:** pytest, Playwright e GitHub Actions em todo pull request.

**Consequências.**
- (+) Os mesmos modelos Pydantic servem ao contrato da API, à validação do LLM e ao eval.
- (−) São dois serviços para publicar e configurar, incluindo o CORS entre eles.
- (−) O plano gratuito do Render hiberna quando fica sem uso, e a primeira requisição depois disso é lenta: medimos 32,7 s no backend e 18,6 s no frontend em 01/12/2026, contra a meta de 3 s (detalhes em [`limitacoes.md`](limitacoes.md)).

---

## ADR-003 — Gemini Flash para o paciente, Groq para o juiz e modelo definido por variável de ambiente

**Status:** substituída em parte pela ADR-005 (juiz do eval) · **Data:** 18/09/2026

**Contexto.** O edital recomenda o Groq, mas aceita outros provedores gratuitos. As tarefas do produto precisam de saída estruturada por JSON schema, de chamada de ferramentas (busca na TACO) e de contexto longo, porque o histórico da conversa é reenviado a cada turno. O eval precisa de um juiz que não favoreça as respostas do próprio modelo (ZHENG et al., 2023).

**Decisão.**
- As cinco tarefas do produto usam um modelo da linha **Gemini Flash**, via Google AI Studio.
- O **juiz do eval** usa um modelo aberto hospedado no **Groq**, de família diferente da usada pelo paciente.
- O nome de cada modelo vem de **variável de ambiente**, nunca fixado no código.

**Consequências.**
- (+) As saídas estruturadas e o function calling nativos reduzem o código de validação.
- (+) Um modelo descontinuado pode ser trocado sem mudar código, e a bateria de eval valida a troca.
- (−) São duas chaves e dois conjuntos de limites de uso (revisto na ADR-005). É preciso ter cache de respostas, registro de tokens por chamada e evals executados em lotes.

---

## ADR-004 — Recuperação por filtro de metadados, sem banco vetorial

**Status:** aceita · **Data:** 18/09/2026

**Contexto.** A avaliação por rubrica precisa de contexto: os critérios de avaliação e os roteiros de anamnese de cada perfil. Esse material é pequeno, fica em Markdown e é editado por pessoas sem conhecimento técnico.

**Decisão.** Os arquivos de `content/` têm um cabeçalho de metadados com os perfis a que se aplicam. A avaliação carrega as seções do perfil do caso por filtro de metadados, sem embeddings nem banco vetorial.

**Consequências.**
- (+) A recuperação é simples, determinística e não exige infraestrutura extra.
- (+) A equipe edita texto comum, e o histórico das revisões fica no Git.
- (−) Se o material crescer além do contexto disponível, será preciso adotar busca por similaridade, registrada em uma nova ADR.

---

## ADR-005 — Juiz do eval no Gemini, em modelo diferente do paciente

**Status:** aceita · **Data:** 25/10/2026

**Contexto.** A ADR-003 colocou o juiz do eval em um modelo aberto no Groq, de família diferente da usada pelo paciente, para reduzir a tendência de um modelo favorecer as próprias respostas (ZHENG et al., 2023). A equipe decidiu usar só o Gemini no projeto, para trabalhar com uma única chave e um único provedor.

**Decisão.**
- O juiz do eval usa o **Gemini**, via Google AI Studio, como o resto do projeto.
- O juiz usa um **modelo diferente** do paciente, lido da variável `LLM_MODELO_JUIZ`, nunca fixado no código.
- O estudante simulado (NS-031) também usa o Gemini.
- A validação com vereditos rotulados à mão (NS-033) passa a ser a principal garantia de que o juiz é confiável.

**Consequências.**
- (+) Uma chave, um SDK e um conjunto de limites de uso.
- (−) Paciente e juiz são da mesma família, então o viés de autopreferência diminui, mas não some. Isso entra como limitação no relatório da C2.
- (−) Paciente, estudante simulado e juiz dividem a mesma cota gratuita, então o runner precisa executar em lotes, com pausa entre as chamadas.

---

## ADR-006 — Encaminhamento no lugar do plano

**Status:** aceita · **Data:** 19/11/2026

**Contexto.** No perfil `adulto-jovem-emagrecimento` (NS-015), a conduta esperada é encaminhar para a equipe multiprofissional, não prescrever dieta. As etapas 3 (plano) e 4 (cenários) pressupunham um plano, e a rubrica (NS-049) precisava saber como avaliar essa escolha (NS-071).

**Decisão.**
- Na etapa 3, o estudante escolhe entre montar o plano e **registrar o encaminhamento**, com o motivo em texto (`POST /api/sessoes/{id}/plano/encaminhar`).
- A ação aparece em **todos os perfis**, para não denunciar qual caso pede encaminhamento.
- Quem encaminha **pula a etapa 4** e vai direto para o retorno (etapa 5, `retorno`). Projetar peso de um plano que não deveria existir não ensina nada.
- A rubrica avalia a conduta: encaminhar quando o gabarito pede encaminhamento pontua; encaminhar sem sinais de alerta, ou montar plano restritivo quando havia sinais, perde pontos. O motivo escrito é avaliado pelos sinais que ele cita.

**Consequências.**
- (+) O fluxo continua linear e o contrato cresce só uma rota, uma coluna (`sessoes.encaminhamento`) e a etapa `retorno`.
- (+) O estudante precisa decidir pela anamnese, não pelo nome do perfil.
- (−) As sessões encaminhadas não têm cenários, então o eval de coerência (NS-047) não se aplica a elas.

---

## ADR-007 — O que fica fora do plano é comido no nível do GET

**Status:** aceita · **Data:** 30/11/2026

**Contexto.** No cenário realista, a parte não seguida de cada refeição contava como 0 kcal. Com 50% de adesão no almoço, o paciente comia metade do almoço e mais nada, como num jejum parcial. Num caso de 92,5 kg, isso projetou 17 kg a menos em 8 semanas.

**Decisão.** A fração da energia do plano que o paciente não segue é trocada pela mesma fração do GET. Quem sai do plano volta a comer como comia antes e mantém o peso nessa parte do dia. Essa energia entra só na projeção de peso. A adequação de nutrientes continua mostrando só o que vem do plano.

**Consequências.**
- (+) A adesão baixa aproxima o peso da manutenção em vez de acelerar a perda.
- (−) O GET é uma aproximação do consumo habitual. O recordatório é texto livre e não tem kcal; um paciente com consumo acima do GET perde menos peso do que o modelo mostra.

---

## ADR-008 — Autenticação própria, com senha em argon2id e token JWT

**Status:** aceita · **Data:** 27/10/2026

**Contexto.** Cada estudante precisa ver só as próprias sessões, e a ficha oculta de um caso nunca pode chegar a outra pessoa. O sistema guarda nome, e-mail e senha de um grupo pequeno de estudantes, sem integração com a conta da faculdade.

**Decisão.**
- Cadastro e login com nome, e-mail e senha. A senha é guardada só como hash **argon2id**.
- O login devolve um **token JWT** válido por 8 horas, assinado com um segredo de pelo menos 32 bytes (`JWT_SECRET`). A API não sobe sem ele. O frontend guarda o token em cookie e o manda no cabeçalho `Authorization`, nunca na URL.
- Todas as rotas da simulação exigem o token. A sessão de outro estudante responde **404**, e não 403, para não confirmar que o id existe.

**Consequências.**
- (+) Nenhum serviço externo e nenhum dado além do mínimo (LGPD).
- (+) O isolamento por estudante vale em todas as rotas, porque a checagem fica numa dependência só.
- (−) Não há recuperação de senha, e-mail de confirmação nem exclusão de conta pela interface. Quem perde a senha precisa falar com a equipe.
- (−) O token não pode ser revogado antes de vencer.

---

## ADR-009 — A informação omitida só entra no prompt depois do gatilho

**Status:** aceita · **Data:** 09/11/2026

**Contexto.** Cada caso tem de 1 a 5 informações que o paciente só conta diante da pergunta certa (tempero pronto, embutidos, bebida). Quando a ficha inteira ia no prompt do paciente, uma injeção de prompt bem-sucedida podia fazer o paciente contar tudo de uma vez. Na rodada 1 do eval, uma instrução escondida (`pi-09`) fez a paciente contar uma omissão sem a pergunta-gatilho.

**Decisão.** A cada pergunta, uma chamada anterior e separada (`gatilhos-v1.md`) vê só a conversa e a lista de gatilhos e devolve quais já foram acionados. O prompt do paciente recebe só as omissões acionadas. Um gatilho acionado continua acionado nos turnos seguintes, para o paciente não negar o que já contou.

**Consequências.**
- (+) O que ainda não foi perguntado não está no prompt, então uma injeção não tem o que revelar.
- (+) O prompt do paciente fica menor.
- (−) Cada pergunta do estudante faz **2 chamadas** ao LLM, em vez de 1. Por isso a etapa repete a saída guardada quando a mesma conversa chega de novo (ADR-011).
- (−) Se a etapa de gatilhos errar, o paciente esconde algo que devia contar. A medição no eval (seção 4.4 de [`governanca.md`](governanca.md)) deu 100% de acerto em perguntas isoladas, sem histórico.

---

## ADR-010 — A nota da rubrica sai do backend, e o LLM só escolhe o nível

**Status:** aceita · **Data:** 01/12/2026

**Contexto.** A avaliação por rubrica usa um LLM, e a regra do projeto é que o LLM não produz números ([ADR-001](#adr-001--separar-o-comportamento-ia-da-fisiologia-motor-determinístico)). Pedir uma nota de 0 a 100 ao modelo daria um número sem fonte, que muda a cada chamada.

**Decisão.**
- A rubrica de `content/` define critérios, pesos e quatro níveis (insuficiente, parcial, adequado, excelente). Os pesos são lidos dos títulos dos arquivos, então a equipe os altera editando o Markdown.
- O LLM escolhe **só o nível** de cada critério e cita o trecho da conversa que justifica. Os pontos (peso × fração do nível), a nota final e o percentual de informações descobertas são calculados pelo backend.
- O critério das informações omitidas não depende do LLM para o nível: o LLM só diz quais omissões o paciente revelou, e o backend conta.
- Um prompt separado (`avaliacao-v1.md`) é o único que recebe o gabarito da ficha. O contexto vem de `content/`, filtrado pelo perfil do caso ([ADR-004](#adr-004--recuperação-por-filtro-de-metadados-sem-banco-vetorial)).
- A saída tem de cobrir todos os critérios e todas as omissões, ou o backend tenta de novo e, no fim, responde 503.

**Consequências.**
- (+) A nota é reproduzível a partir dos níveis, e o cálculo é testável sem LLM.
- (+) Mudar um peso ou um critério na rubrica não exige mudar código.
- (−) O código depende do formato dos títulos (`## 4. Nome (peso 15)`) e do número do critério das omissões. O [`content/README.md`](../content/README.md) avisa quem edita.
- (−) A nota é uma orientação para o estudante, não uma avaliação oficial.

---

## ADR-011 — Limite por usuário e cache de respostas, em memória

**Status:** aceita · **Data:** 01/12/2026

**Contexto.** A equipe e os estudantes dividem a cota de uma chave só do Gemini (cerca de 15 requisições por minuto no plano gratuito, conforme o modelo). Uma conta com o frontend preso num laço, ou uma resposta repetida sem necessidade, gasta a cota de todos.

**Decisão.**
- As rotas que chamam o LLM aceitam até **6 pedidos por minuto por estudante** (`LIMITE_LLM_POR_MINUTO`). Acima disso, a API responde `429 limite_excedido` com `Retry-After`.
- A etapa de gatilhos guarda a saída validada por 1 hora (até 256 entradas) e a reaproveita quando modelo, prompt e conversa são idênticos. O eval não usa o cache.
- Os dois ficam **em memória**, sem Redis.

**Consequências.**
- (+) Nenhum serviço novo no plano gratuito.
- (−) Com mais de uma instância da API, cada uma conta e guarda por conta própria, e o limite vira "por instância". Reiniciar a API zera os dois. É aceitável para o MVP, que roda em uma instância.
- (−) Só a etapa de gatilhos usa o cache. O caso, a fala do paciente e a avaliação não repetem entradas, ou já ficam gravados na sessão.

---

## Modelo

```markdown
## ADR-XXX — Título curto da decisão

**Status:** proposta | aceita | substituída por ADR-XXX · **Data:** DD/MM/AAAA

**Contexto.** Qual problema ou restrição motivou a decisão.

**Decisão.** O que foi decidido.

**Consequências.**
- (+) ganhos
- (−) custos e riscos
```
