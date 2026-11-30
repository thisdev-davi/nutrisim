# 2026-11-30 — Governança de IA

- **Autor:** Arthur Pomarolli
- **Ferramenta e modelo:** Claude Code (Anthropic)
- **Card:** NS-057
- **Tarefa:** escrever o `docs/governanca.md` com os quatro eixos de IA responsável do edital, a partir da seção 4.7 do relatório da C1 e do que o código faz hoje.

## Prompt

Mensagens do autor, copiadas sem alteração.

> faça o docs/governanca.md cobrindo os quatro eixos obrigatórios do edital, Privacidade e LGPD: dados coletados, base legal, minimização e anonimização, Segurança: riscos de prompt injection e de uso indevido, com as mitigações adotadas, Ética e viés: limitações do modelo, diversidade dos perfis e cuidados na comunicação dos resultados, Custo e sustentabilidade: tokens por consulta medidos, número de chamadas e limites do plano gratuito

Depois de ler a primeira versão, sobre a regra de apagar as contas dos participantes no fim da disciplina:

> então não exclua, pode manter os dados

## Resultado

A IA leu o card, a seção 4.7 do relatório da C1, o código do backend (banco, autenticação, cliente do LLM, anamnese, cenários) e os resultados do eval em `evals/resultados/`, e escreveu `docs/governanca.md`. Os tokens por consulta foram calculados a partir dos arquivos de resultado da rodada 1 (27/10) e do eval dos cenários (19/11). A estimativa de uma consulta completa está marcada como estimativa no documento.

Na primeira versão, a IA propôs apagar as contas dos participantes no fim da disciplina. Essa regra não existia no projeto e foi retirada a pedido do autor: os dados das contas ficam na base de produção, e só o arquivo anonimizado circula fora dela.

## Revisão humana

Revisei o que foi produzido com o auxílio da IA. Decidi manter os dados guardados de forma anonimizada, como permite a LGPD, em vez de excluí-los, e fiz essa alteração no documento.
