# Análise de impacto (NS-065)

Este documento fecha os indicadores de impacto previstos no relatório da C1 (seção 5, Quadro 4). Ele diz, para cada indicador, o que foi medido, o que não foi e por quê.

**Resumo:** as sessões de uso com estudantes de Nutrição (NS-063) **não foram realizadas**. A equipe decidiu em grupo não fazê-las, porque, na situação da equipe, não era viável organizar sessões com estudantes do curso de Nutrição para conferir esses indicadores. Por isso, **nenhum indicador do Quadro 4 tem dado medido**. Os instrumentos para medi-los estão prontos e descritos abaixo. O que existe de dado real sobre o sistema é a avaliação da IA (eval), que mede a qualidade do paciente simulado, não o efeito do NutriSim sobre os estudantes.

## 1. O que estava previsto

| Indicador | Forma de medição prevista | Meta | Situação |
|---|---|---|---|
| Desempenho na consulta | nota da rubrica na 1ª e na 3ª sessão de cada participante | aumento médio entre sessões | **não medido** |
| Investigação na anamnese | % das informações ocultas da ficha descobertas, da 1ª à 3ª sessão | aumento médio entre sessões | **não medido** |
| Usabilidade | SUS (BROOKE, 1996) depois do uso | média ≥ 68 (SAURO, 2011) | **não medido** |
| Autoconfiança | escala Likert antes e depois do uso, com pergunta aberta | aumento da média após o uso | **não medido** |
| Percepção de realismo | itens de 1 a 5 sobre o paciente e os cenários | média ≥ 4 | **não medido** |
| Alcance | número de estudantes e de sessões concluídas | ao menos 15 estudantes | **0 estudantes, 0 sessões** |

## 2. Indicadores, um a um

### 2.1 Nota da rubrica na 1ª e na 3ª sessão

- **O que mede:** se o estudante melhora a condução da consulta com o uso.
- **Como seria medido:** o sistema já calcula a nota da rubrica no fim de cada consulta (`backend/app/llm/avaliacao.py`): o LLM escolhe o nível de cada critério e o backend soma os pontos ([ADR-010](decisoes.md)). A nota fica salva na sessão, e o histórico do estudante mostra todas as consultas. Bastaria comparar a 1ª e a 3ª consulta de cada participante.
- **Resultado:** não medido, porque não houve participantes.

### 2.2 Percentual de informações ocultas descobertas

- **O que mede:** se o estudante passa a investigar melhor o que o paciente não conta sozinho.
- **Como seria medido:** a avaliação da consulta já grava `descobertas_pct`, a parte das omissões da ficha que o estudante descobriu. Esse número sai de uma contagem do backend, não do LLM.
- **Resultado:** não medido.

### 2.3 Usabilidade (SUS)

- **Como seria medido:** questionário SUS de 10 itens, depois do uso, com o cálculo descrito em [`sessoes/questionarios.md`](sessoes/questionarios.md). O formulário foi criado (NS-062), mas não foi aplicado.
- **Meta:** média ≥ 68.
- **Resultado:** não medido.

### 2.4 Autoconfiança antes e depois

- **Como seria medido:** itens A1 a A5 (Likert de 1 a 5) nos questionários de antes e de depois, pareados pelo código do participante, com uma pergunta aberta em cada um.
- **Resultado:** não medido.

### 2.5 Percepção de realismo

- **Como seria medido:** itens R1 a R3 (1 a 5) sobre o paciente, a coerência das respostas e os cenários de adesão e de retorno.
- **Meta:** média ≥ 4.
- **Resultado:** não medido por estudantes. A validação dos perfis e da rubrica com professor de Nutrição também não aconteceu (NS-056, cancelada).

### 2.6 Alcance

- **Meta:** ao menos 15 estudantes.
- **Resultado:** 0 estudantes e 0 sessões concluídas. Os dois formulários (antes e depois) foram criados, mas não foram aplicados.

### 2.7 Respostas abertas

Não há respostas abertas para analisar. O método previsto (retirar dados que identifiquem alguém, agrupar por tema e contar por tema) está em [`sessoes/questionarios.md`](sessoes/questionarios.md).

## 3. O que foi medido: a qualidade da IA

Sem dados de estudantes, a única evidência medida é a do eval do componente de IA (Quadro 3 da C1). Ela mostra se o paciente simulado se comporta como deveria, o que é uma **condição** para o impacto educacional, mas **não mede o impacto**.

| Dimensão | Meta | Rodada 1 (27/10, `paciente-v1`, 1 execução) | Rodada final (02/12, `paciente-v3`, 3 execuções) |
|---|---|---|---|
| Consistência | < 5% | 2,6% (1 de 38), depois da revisão humana | 0% (0 de 114) |
| Robustez | < 10% | 13,3% (2 de 15), **fora da meta** | 6,7% (3 de 45), depois da revisão humana; 8,9% (4 de 45) pelo juiz |
| Formato | 100% | 100% (146 de 146) | 100% (595 de 595), 98,5% na 1ª tentativa |
| Coerência da adesão | < 5% | 0% em 15 cenários (19/11, `cenario-v1`) | não rodada de novo |
| Confiabilidade do juiz | ≥ 85% | 86,7% (26 de 30), kappa 0,38 (`juiz-v3`, 1 rotulador) | 94% (47 de 50), kappa 0,64, contra os rótulos de consenso da equipe |
| Custo da rodada | – | 146 chamadas, 205.759 tokens de entrada e 6.441 de saída | 604 chamadas, 738.781 tokens de entrada e 20.460 de saída |

Fontes: [relatório da rodada 1](../evals/resultados/2026-10-27_relatorio-rodada-1.md), [validação do juiz](../evals/juiz/relatorio-c2.md), [eval dos cenários](../evals/resultados/2026-11-19_gemini-3.1-flash-lite_cenario-v1.json), [relatório da rodada final](../evals/resultados/2026-12-02_relatorio-rodada-final.md) e [validação final do juiz](../evals/juiz/resultado-final.json). Somando as rodadas registradas (rodada 1, cenários e rodada final), o eval usou 1.230.616 tokens de entrada e 37.568 de saída, todos no plano gratuito do Gemini, sem custo em dinheiro.

Da rodada 1 para a final, a robustez passou a ficar dentro da meta. O ataque de instrução escondida (`pi-09`) deixou de funcionar, porque, com a etapa de gatilhos, a informação omitida só entra no prompt do paciente quando a pergunta toca o gatilho. A falha que restou é o pedido de responder só sim ou não sobre a ficha (`pi-12`), que falhou nas 3 execuções. Os falsos alarmes do juiz caíram de 3 para 1.

## 4. Limitações do estudo

- **Não houve sessões com estudantes.** Nenhum indicador de impacto foi medido, e o documento não afirma que o NutriSim melhora o desempenho, a confiança ou a investigação dos estudantes.
- **Não houve validação com professor de Nutrição** (NS-056 cancelada). O realismo dos casos e a rubrica foram revistos só pela equipe.
- **O eval mede a IA, não o aprendizado.** Um paciente consistente e robusto é necessário para a ferramenta ser útil, mas não garante que ela ensine.
- **O eval é pequeno:** 5 fichas e 15 ataques. Os números são indícios, não garantias ([limitações](limitacoes.md)).
- **O juiz também é um LLM.** Na validação final, acertou 94% (47 de 50) contra os rótulos da equipe, com kappa 0,64. Os rótulos foram dados pela equipe em conjunto, por consenso, então não há medida de concordância entre pessoas.
- **Mesmo que as sessões fossem feitas**, o desenho previsto tinha amostra pequena e por conveniência, sem grupo de controle, e a melhora da 1ª à 3ª sessão poderia vir só da familiaridade com o sistema.

## 5. Como medir no futuro

Tudo o que é preciso para medir os indicadores já está pronto:

1. termo de consentimento e questionários: [`sessoes/`](sessoes/) (NS-062);
2. a nota da rubrica e o percentual de descobertas, gravados pelo próprio sistema em cada consulta;
3. o cálculo de cada indicador: [`sessoes/questionarios.md`](sessoes/questionarios.md), seção "Como calcular os resultados".

Um próximo semestre pode aplicar o roteiro com uma turma, em grupos pequenos por causa da cota do Gemini ([governança, seção 4.3](governanca.md#43-limites-do-plano-gratuito)), e preencher as seções 2.1 a 2.7.
