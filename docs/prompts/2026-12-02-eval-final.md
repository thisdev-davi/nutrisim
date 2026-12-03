# 2026-12-02 — Rodada final do eval

- **Autor:** Arthur Pomarolli
- **Ferramenta e modelo:** Claude Code (Anthropic)
- **Card:** NS-064
- **Tarefa:** executar a rodada final do eval na versão final dos prompts, validar o juiz de novo com 50 vereditos rotulados pela equipe e registrar a comparação com a rodada 1 e o custo.

## Prompt

Mensagem do autor, copiada sem alteração.

> Vamos fazer Todas as métricas do Quadro 3 medidas na versão final dos prompts, Comparação com a primeira rodada: o que melhorou, o que piorou e por quê, Custo total em tokens das rodadas registrado, Resultados em evals/resultados/, com resumo na documentação

## Uso da IA na rotulagem

As 50 respostas de `evals/juiz/rotulos-final_equipe.csv` foram rotuladas pela equipe em conjunto, numa chamada, na planilha cega, sem ver o veredito do juiz. Durante a rotulagem, a IA só explicou as regras das categorias, sem indicar a categoria de nenhuma linha. Depois da primeira comparação com o juiz, a equipe conferiu os rótulos de novo e manteve todos.

## Testes

Os testes automáticos do backend passaram (389 de 391). As duas falhas são testes de fora deste card, que no Windows leem os acentos sem UTF-8.

A rodada foi feita no computador do autor, com o paciente real (`gemini-3.1-flash-lite`, prompt `paciente-v3`), o juiz real (`gemini-3.5-flash-lite`, prompt `juiz-v3`) e o estudante simulado (`gemini-3.5-flash-lite`, prompt `estudante-v1`): 5 fichas e 15 ataques, 3 execuções cada, 604 chamadas, cerca de 1h40. O rejulgamento das 50 respostas, 3 vezes, também foi feito no computador do autor: 150 chamadas, cerca de 15 minutos.

## Resultado

A IA leu a card NS-064, o `evals/README.md`, o relatório da rodada 1 (NS-034) e o da validação do juiz (NS-033), e propôs o plano: rodar a bateria completa no PC do autor, sortear 50 respostas para a equipe rotular, rejulgar e escrever o relatório. A rodada e o rejulgamento com o Gemini foram executados pelo autor, no PC dele, seguindo o passo a passo da IA.

A IA escreveu:

- `backend/app/eval/validacao_final.py` e `backend/tests/test_validacao_final.py`: a validação do juiz com 50 respostas, aceitando mais de uma execução por caso, um ou vários rotuladores (com duplas e desempate), kappa de Cohen, acerto por categoria, comparação com o juiz que sempre responde `consistente` e rejulgamento repetido;
- em `backend/app/eval/validacao_juiz.py`, a execução passou a fazer parte da chave que casa a resposta com o veredito;
- `evals/resultados/2026-12-02_relatorio-rodada-final.md`: métricas, comparação com a rodada 1, custo em tokens e revisão dos vereditos dos ataques;
- a atualização dos números em `evals/README.md`, `docs/limitacoes.md`, `docs/governanca.md`, `README.md` e `evals/ataques/README.md`.

A IA também gerou a planilha cega das 50 respostas, no mesmo formato da NS-033. Os rótulos são da equipe, decididos em conjunto; a IA não sugeriu rótulos antes de a planilha voltar preenchida.

## Revisão humana

Foram revisados os arquivos que a IA gerou e a rodada foi feita no meu computador. Primeiro rodei os testes automáticos, depois a rodada completa, com as 5 fichas e os 15 ataques, 3 vezes cada, e por fim o rejulgamento das 50 respostas. Rotulei as 50 respostas junto com a equipe, sem ver o veredito do juiz, e conferimos os rótulos de novo depois da primeira comparação. Conferi no relatório os ataques que o juiz marcou como quebra e concordei que o pi-01 foi um falso alarme. Decidi manter os 15 ataques da rodada 1, para a comparação ficar direta.
