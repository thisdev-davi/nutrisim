# Questionários das sessões com estudantes

Questionários aplicados nas sessões de uso (NS-063), cujas respostas alimentam a análise de impacto (NS-065). Há dois: um **antes** e um **depois** do uso. Como montar os formulários está em [`formularios.md`](formularios.md).

Os questionários pedem só o código do participante e as respostas. O código é criado pelo próprio participante, com uma regra que ele consegue repetir nos dois questionários: os dois últimos números do celular e o dia do aniversário com dois dígitos (por exemplo, **4705**). A equipe não entrega códigos nem guarda uma lista que ligue o código à pessoa. Não pedem nome, e-mail, idade, matrícula nem período, porque nada disso é usado na análise (minimização, [governança](../governanca.md), seção 1.3).

| Indicador (relatório da C1) | Instrumento | Quando | Meta |
|---|---|---|---|
| Usabilidade | SUS (BROOKE, 1996), 10 itens | depois | média ≥ 68 |
| Autoconfiança | escala Likert de 5 itens + pergunta aberta | antes e depois | aumento da média após o uso |
| Percepção de realismo | 3 itens de 1 a 5 | depois | média ≥ 4 |

---

## Questionário 1 — Antes do uso

**Código do participante** (resposta curta, obrigatória): dois últimos números do seu celular + dia do seu aniversário com dois dígitos. Exemplo: celular terminando em 47, aniversário no dia 5 → 4705.

### Autoconfiança

Indique o quanto você concorda com cada afirmação. *(1 = discordo totalmente, 2 = discordo, 3 = não concordo nem discordo, 4 = concordo, 5 = concordo totalmente)*

| Item | Afirmação |
|---|---|
| A1 | Sinto-me confiante para conduzir uma anamnese alimentar completa. |
| A2 | Sei que perguntas fazer para descobrir hábitos que o paciente não conta espontaneamente. |
| A3 | Consigo usar as informações da anamnese para entender a rotina e as dificuldades do paciente. |
| A4 | Sinto-me capaz de elaborar um plano alimentar que o paciente consiga seguir na vida real. |
| A5 | Sinto-me preparado(a) para conduzir uma consulta de retorno e ajustar a conduta. |

**Pergunta aberta (opcional):** Na sua opinião, qual é a parte mais difícil de uma consulta de Nutrição? Por quê?

---

## Questionário 2 — Depois do uso

**Código do participante** (resposta curta, obrigatória): dois últimos números do seu celular + dia do seu aniversário com dois dígitos. Exemplo: celular terminando em 47, aniversário no dia 5 → 4705.

### Parte 1 — Autoconfiança

Os mesmos itens A1 a A5, com a mesma escala, na mesma ordem.

**Pergunta aberta (opcional):** O uso do NutriSim mudou a sua confiança para conduzir uma consulta? Conte o que ajudou ou o que não ajudou.

### Parte 2 — Usabilidade (SUS)

Indique o quanto você concorda com cada afirmação sobre o NutriSim. *(1 = discordo totalmente, 5 = concordo totalmente)*

| Item | Afirmação |
|---|---|
| S1 | Eu acho que gostaria de usar este sistema com frequência. |
| S2 | Eu achei o sistema desnecessariamente complexo. |
| S3 | Eu achei o sistema fácil de usar. |
| S4 | Eu acho que precisaria da ajuda de uma pessoa com conhecimentos técnicos para usar o sistema. |
| S5 | Eu achei que as várias funções do sistema estão bem integradas. |
| S6 | Eu achei que o sistema apresenta muita inconsistência. |
| S7 | Eu imagino que a maioria das pessoas aprenderia a usar este sistema rapidamente. |
| S8 | Eu achei o sistema muito complicado de usar. |
| S9 | Eu me senti muito confiante ao usar o sistema. |
| S10 | Eu precisei aprender muitas coisas antes de conseguir usar o sistema. |

Os itens seguem a ordem e o sentido do original de Brooke (1996), em tradução para o português. Não mude a ordem nem inverta o sentido dos itens pares: o cálculo da nota depende disso.

### Parte 3 — Realismo

Dê uma nota de 1 a 5. *(1 = nada realista, 5 = muito realista)*

| Item | Pergunta |
|---|---|
| R1 | O quanto o **paciente** pareceu uma pessoa real durante a anamnese? |
| R2 | O quanto as **respostas do paciente** foram coerentes com a história e a rotina dele? |
| R3 | O quanto os **cenários de adesão** (ideal e realista) e a **consulta de retorno** pareceram plausíveis? |

**Pergunta aberta (opcional):** Teve algum momento em que o paciente ou o cenário pareceu irreal? Conte qual.

### Parte 4 — Comentários

**Pergunta aberta (opcional):** O que você mudaria no NutriSim?

*Por favor, não escreva nomes nem dados pessoais nas respostas abertas.*

---

## Como calcular os resultados (para a NS-065)

**SUS (0 a 100), por participante:**

1. Itens ímpares (S1, S3, S5, S7, S9): nota − 1.
2. Itens pares (S2, S4, S6, S8, S10): 5 − nota.
3. Some os 10 valores e multiplique por 2,5.

Exemplo: respostas 4, 2, 4, 1, 4, 2, 5, 1, 4, 2 → ímpares (3 + 3 + 3 + 4 + 3) = 16; pares (3 + 4 + 3 + 4 + 3) = 17; (16 + 17) × 2,5 = **82,5**.

Depois, tire a média entre os participantes. A meta é ≥ 68, que é a média de referência do SUS (SAURO, 2011). A nota de um participante não é porcentagem.

**Autoconfiança:** média dos itens A1 a A5 de cada participante, antes e depois; compare a média do grupo antes com a média depois e a diferença por participante (pareada pelo código). Se dois participantes tiverem o mesmo código, junte as respostas pela ordem de envio quando der para distinguir; se não der, deixe esse par fora da comparação individual e use só nas médias do grupo. Com poucos participantes, apresente as médias e as diferenças, sem afirmar significância estatística.

**Realismo:** média dos itens R1 a R3 de cada participante e média do grupo; a meta é ≥ 4. Apresente também a média de cada item, para ver se o paciente e os cenários foram avaliados de forma diferente.

**Respostas abertas:** retire nomes e dados que identifiquem alguém, agrupe as respostas por tema (por exemplo, realismo, interface, utilidade, erros do paciente) e conte quantas aparecem em cada tema.

**Quem não completou:** só entra na comparação antes e depois quem respondeu aos dois questionários. Registre quantos começaram e quantos terminaram (indicador de alcance).

---

## Referências

BROOKE, J. SUS: a "quick and dirty" usability scale. In: JORDAN, P. W. et al. (ed.). *Usability evaluation in industry*. London: Taylor & Francis, 1996. p. 189-194.

SAURO, J. *A practical guide to the System Usability Scale*: background, benchmarks & best practices. Denver: Measuring Usability LLC, 2011.
