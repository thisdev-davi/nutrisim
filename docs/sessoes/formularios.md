# Como montar e aplicar os formulários

Guia para montar no Google Forms o termo ([`termo-de-consentimento.md`](termo-de-consentimento.md)) e os questionários ([`questionarios.md`](questionarios.md)) e aplicá-los nas sessões (NS-063). São **dois formulários**: "NutriSim — Antes do uso" e "NutriSim — Depois do uso".

## Configurações dos dois formulários

Em **Configurações › Respostas**:

- **Coletar endereços de e-mail:** *Não coletar*.
- **Limitar a 1 resposta:** desligado (essa opção obriga a pessoa a entrar com a conta do Google, e o formulário passa a saber quem respondeu).
- **Permitir edição após o envio:** desligado.

Em **Configurações › Apresentação**: desligue "Mostrar link para enviar outra resposta". Não use a opção de teste (questionário com nota).

Não adicione perguntas de nome, e-mail, idade, matrícula ou período. Se surgir a vontade de pedir algum dado a mais, primeiro confira se ele é usado na análise da NS-065; se não for, ele não entra.

## Formulário 1 — Antes do uso

1. **Seção 1 — Termo de consentimento.** Cole o texto do termo (entre as duas linhas horizontais, sem a pergunta final) em um bloco de título e descrição. Depois, uma pergunta de **múltipla escolha obrigatória**: "Li e entendi as informações acima, tive a oportunidade de tirar dúvidas e:" com as opções "Concordo em participar" e "Não concordo em participar". Em "Ir para a seção com base na resposta", "Não concordo" vai para "Enviar formulário" e "Concordo" vai para a seção 2.
2. **Seção 2 — Código e autoconfiança.**
   - "Código do participante": resposta curta, obrigatória. Descrição: "Crie o seu código: os dois últimos números do seu celular + o dia do seu aniversário com dois dígitos. Exemplo: celular terminando em 47, aniversário no dia 5 → 4705. Use o mesmo código no formulário de depois." Validação por expressão regular `^[0-9]{4}$` (texto de erro: "Use 4 números, por exemplo 4705").
   - Itens A1 a A5: uma pergunta **Grade de múltipla escolha**, linhas A1 a A5 e colunas de 1 a 5, com "Exigir uma resposta em cada linha". Na descrição, ponha a legenda da escala.
   - Pergunta aberta: parágrafo, opcional.

Quem escolhe "Não concordo" envia só essa resposta, sem código; ela não identifica ninguém e não entra na análise.

## Formulário 2 — Depois do uso

1. **Seção 1:** código do participante (mesma validação) e autoconfiança (a mesma grade A1 a A5, com o mesmo texto e a mesma ordem do formulário 1) + pergunta aberta.
2. **Seção 2 — SUS:** grade de múltipla escolha, linhas S1 a S10 **na ordem do questionário** e colunas de 1 a 5, com resposta obrigatória em cada linha. Desligue "Embaralhar ordem das linhas".
3. **Seção 3 — Realismo:** grade R1 a R3, colunas de 1 a 5, obrigatória + pergunta aberta opcional.
4. **Seção 4 — Comentários:** pergunta aberta opcional, com o aviso para não escrever nomes nem dados pessoais.

## Na sessão

1. Explique que cada participante cria o próprio código (dois últimos números do celular + dia do aniversário) e usa o mesmo código nos dois formulários. A equipe não entrega códigos nem anota quem é quem.
2. Lembre que o código é só para juntar o antes e o depois; ninguém precisa dizer o código em voz alta.
3. O participante abre o formulário 1, lê o termo e responde. **Só cria a conta e começa as consultas quem marcou "Concordo".** O registro do consentimento é essa resposta, com o código e a data e a hora que o Google Forms grava.
4. O participante faz pelo menos três consultas no NutriSim.
5. No fim, o participante responde ao formulário 2.
6. Se alguém desistir, peça o código que a pessoa criou e retire as respostas dela da planilha antes da análise; as consultas são retiradas pela conta.

## Depois das sessões

1. Em cada formulário, **Respostas › Ver no Planilhas** e baixe em CSV.
2. Junte as respostas pelo código. Antes de qualquer arquivo entrar no repositório, confira se não há nomes ou dados pessoais nas respostas abertas.
3. Os arquivos brutos dos formulários ficam só com a equipe; no repositório entra apenas o arquivo anonimizado ([governança](../governanca.md), seção 1.4).
