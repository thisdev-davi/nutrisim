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
- (−) O plano gratuito do Render hiberna quando fica sem uso, e o atraso da primeira requisição precisa ser medido e documentado (NS-058).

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

**Contexto.** A avaliação por rubrica precisa de contexto: os critérios do curso de Nutrição e os roteiros de anamnese de cada perfil. Esse material é pequeno, fica em Markdown e é revisado por professores sem conhecimento técnico.

**Decisão.** Os arquivos de `content/` têm um cabeçalho de metadados com os perfis a que se aplicam. A avaliação carrega as seções do perfil do caso por filtro de metadados, sem embeddings nem banco vetorial.

**Consequências.**
- (+) A recuperação é simples, determinística e não exige infraestrutura extra.
- (+) Os professores editam texto comum, e o histórico das revisões fica no Git.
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
