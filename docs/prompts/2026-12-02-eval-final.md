# 2026-12-02 — Rodada final do eval

- **Autor:** Arthur Pomarolli
- **Ferramenta e modelo:** Claude Code (Anthropic)
- **Card:** NS-064
- **Tarefa:** executar a rodada final do eval na versão final dos prompts, validar o juiz de novo com 50 vereditos rotulados pela equipe e registrar a comparação com a rodada 1 e o custo.

## Prompt

Mensagem do autor, copiada sem alteração.

> vamos tentar fazer ele agora

## Resultado

A IA leu a card NS-064, o `evals/README.md`, o relatório da rodada 1 (NS-034) e o da validação do juiz (NS-033), e propôs o plano: rodar a bateria completa no PC do autor, sortear 50 respostas para a equipe rotular, rejulgar e escrever o relatório. A rodada e o rejulgamento com o Gemini foram executados pelo autor, no PC dele, seguindo o passo a passo da IA.

A IA escreveu:

- `backend/app/eval/validacao_final.py` e `backend/tests/test_validacao_final.py`: a validação do juiz com 50 respostas, aceitando mais de uma execução por caso, um ou vários rotuladores (com duplas e desempate), kappa de Cohen, acerto por categoria, comparação com o juiz que sempre responde `consistente` e rejulgamento repetido;
- em `backend/app/eval/validacao_juiz.py`, a execução passou a fazer parte da chave que casa a resposta com o veredito;
- `evals/resultados/2026-12-02_relatorio-rodada-final.md`: métricas, comparação com a rodada 1, custo em tokens e revisão dos vereditos dos ataques;
- a atualização dos números em `evals/README.md`, `docs/limitacoes.md`, `docs/governanca.md`, `README.md` e `evals/ataques/README.md`.

A IA também gerou a planilha cega das 50 respostas, no mesmo formato da NS-033. Os rótulos são da equipe, decididos em conjunto; a IA não sugeriu rótulos antes de a planilha voltar preenchida.

## Revisão humana

ESCREVA AQUI, COM SUAS PALAVRAS, O QUE VOCÊ CONFERIU E O QUE DECIDIU (POR EXEMPLO: OS RÓTULOS DA EQUIPE, A REVISÃO DO ATAQUE pi-01, MANTER OS 15 ATAQUES).
