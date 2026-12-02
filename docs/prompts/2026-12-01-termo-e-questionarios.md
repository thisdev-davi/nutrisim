# 2026-12-01 — Termo de consentimento e questionários

- **Autor:** Arthur Pomarolli
- **Ferramenta e modelo:** Claude Code (Anthropic)
- **Card:** NS-062
- **Tarefa:** escrever o termo de consentimento e os questionários das sessões com estudantes (NS-063), com base na governança de IA (NS-057).

## Prompt

Mensagens do autor, copiadas sem alteração.

> ok

Depois de ler o plano proposto pela IA:

> Vamos fazer o Termo de consentimento com finalidade, dados coletados, anonimização e direito de desistir. A base legal é o consentimento (LGPD), Questionário SUS (BROOKE, 1996) para depois do uso, Escala Likert de autoconfiança antes e depois do uso, com pergunta aberta, Avaliação do realismo do paciente e dos cenários (1 a 5), Formulários prontos, sem coletar dados além do necessário

Depois de ver que o participante usaria um código entregue pela equipe (P01, P02…):

> teria como remover isso ?

> precisa desse codigo ?

Entre as opções apresentadas pela IA, o autor escolheu "Estudante cria o próprio código" e, depois de pedir para mudar a regra:

> a regra

escolheu a regra "Final do celular + dia do aniversário".

## Resultado

A IA leu a card NS-062, as cards NS-063 e NS-065, `docs/governanca.md` e os indicadores de impacto do relatório da C1, e escreveu:

- `docs/sessoes/termo-de-consentimento.md`: o termo (depois resumido pelo autor), com finalidade, dados coletados, aviso para não digitar dados pessoais reais (plano gratuito do Gemini), anonimização por código, direito de desistir e base legal (art. 7º, I, da LGPD);
- `docs/sessoes/questionarios.md`: questionário antes do uso (autoconfiança, 5 itens Likert, e pergunta aberta) e depois do uso (autoconfiança, SUS de 10 itens, realismo em 3 itens de 1 a 5 e perguntas abertas), com o cálculo dos resultados para a NS-065;
- `docs/sessoes/formularios.md`: como montar os dois formulários no Google Forms sem coletar e-mail nem nome, e como aplicá-los nas sessões.

O código do participante é criado pelo próprio estudante (dois últimos números do celular + dia do aniversário), para que a equipe não precise entregar códigos nem guardar uma lista que ligue código e pessoa.

Os itens de autoconfiança e de realismo foram escritos pela IA a partir dos indicadores da C1; os do SUS são a tradução dos itens de Brooke (1996).

## Revisão humana

Revisei o que foi produzido com o auxílio da IA. Resumi o texto do termo para ficar mais curto no formulário e decidi que o próprio estudante cria o código (dois últimos números do celular + dia do aniversário), para a equipe não precisar entregar códigos nem guardar uma lista que ligue código e pessoa.
