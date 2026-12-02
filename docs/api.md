# Contrato da API

O contrato vivo é o OpenAPI gerado pelo código: rode o backend e abra `http://localhost:8000/docs`. Lá ficam as rotas, os corpos e as respostas de cada endpoint (resumo no [`backend/README.md`](../backend/README.md#contrato-da-api)). Este arquivo cobre o que o OpenAPI não mostra: **como o frontend consome o stream do paciente** e **como exibe cada erro**.

Card: NS-007. Todas as etapas têm rota e contrato: caso e anamnese ([logo abaixo](#fluxo-das-etapas-1-e-2)), plano e cenários ([etapas 3 e 4](#etapas-3-e-4-plano-e-cenários)), retorno ([etapa 5](#etapa-5-consulta-de-retorno)), feedback da rubrica ([feedback](#feedback-por-rubrica)) e histórico ([histórico](#histórico-e-evolução)). As telas do retorno, do feedback e do histórico (NS-052 e NS-054) consomem essas rotas.

**Em produção:** a API está em `https://nutrisim.onrender.com` (`GET /health` confere que está no ar) e o frontend, em `https://nutrisim-web.onrender.com`. O CORS libera só a origem do frontend.

## Regras gerais

- Todas as rotas ficam sob `/api`. A URL do backend vem de variável de ambiente. Como as chamadas rodam no navegador, no Next.js ela precisa do prefixo `NEXT_PUBLIC_` (`NEXT_PUBLIC_BACK_END_API`, padrão `http://localhost:8000`).
- **A ficha oculta nunca sai do backend.** O front só recebe o que o estudante pode ver do paciente (`nome`, `idade`, `queixa_principal`) e o histórico da conversa.
- **Autenticação (NS-035):** `POST /api/auth/cadastro` e `POST /api/auth/login` devolvem `{"token", "usuario"}`. A senha do cadastro tem de 8 a 128 caracteres, com pelo menos um número e um caractere especial; o login aceita senhas criadas antes dessa regra. Todas as outras rotas sob `/api` exigem `Authorization: Bearer <token>`. Sem token, a resposta é `401` com `nao_autenticado`; com token expirado (8 horas) ou inválido, `401` com `token_invalido`, e o front volta para o login. Login errado é `401` com `credenciais_invalidas`, e e-mail já cadastrado é `409` com `email_em_uso`. A sessão de outro estudante responde `404`.
- **LLM:** o `POST /api/sessoes` gera o caso e salva a sessão no banco (NS-019). O paciente responde com o LLM e o histórico fica salvo por sessão (NS-020). A fala chega em vários `trecho`, assim que o LLM escreve (NS-070), e só é gravada depois do último. As rotas que chamam o LLM (`POST /sessoes`, `/mensagens`, `/cenarios` e `/retorno/encerrar`) têm limite de pedidos por minuto por estudante ([`limite_excedido`](#como-exibir-cada-erro), NS-059).

## Fluxo das etapas 1 e 2

1. `GET /api/perfis` monta a tela de seleção (NS-021).
2. `POST /api/sessoes` cria o caso. Guarde o `id` da sessão na URL da página (por exemplo, `/sessoes/{id}`) para poder retomar.
3. Ao abrir ou recarregar a anamnese (NS-022), `GET /api/sessoes/{id}` devolve o paciente e as `mensagens` já trocadas.
4. Cada pergunta é um `POST /api/sessoes/{id}/mensagens`, e a fala do paciente chega em streaming.
5. `POST /api/sessoes/{id}/anamnese/encerrar` devolve `{"etapa": "plano"}`.

O histórico fica no backend. O front não precisa reenviá-lo a cada turno: ele manda só a pergunta nova.

A tela de Início (NS-037) usa `GET /api/sessoes`, que devolve as 6 últimas sessões do estudante, da mais nova para a mais antiga. Cada item traz `id`, `etapa`, `perfil` (o nome legível, por exemplo "Adulto com hipertensão"), `dificuldade`, `paciente` e `criada_em`, mas não traz as falas.

## Como consumir o stream do paciente

A rota de mensagens é `POST` com resposta em Server-Sent Events. O `EventSource` do navegador só faz `GET`, então a leitura é feita com `fetch` e `ReadableStream`, sem biblioteca:

```ts
type Erro = { codigo: string; mensagem: string };

export async function enviarMensagem(
  sessaoId: string,
  texto: string,
  aoTrecho: (texto: string) => void,
): Promise<string> {
  const resp = await fetch(`${API_URL}/api/sessoes/${sessaoId}/mensagens`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ texto }),
  });
  // 401, 404 e 422 chegam antes de o stream abrir, como JSON comum
  if (!resp.ok) throw ((await resp.json()) as { erro: Erro }).erro;

  const leitor = resp.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await leitor.read();
    if (done) throw { codigo: "stream_interrompido", mensagem: "A conexão caiu. Tente de novo." };
    buffer += value;
    const blocos = buffer.split("\n\n");
    buffer = blocos.pop()!; // bloco incompleto fica para a próxima leitura
    for (const bloco of blocos) {
      const evento = bloco.match(/^event: (.*)$/m)?.[1];
      const dados = bloco.match(/^data: (.*)$/m)?.[1];
      if (!dados) continue; // ": ping" de keep-alive
      if (evento === "trecho") aoTrecho(JSON.parse(dados).texto);
      if (evento === "fim") return JSON.parse(dados).mensagem_id;
      if (evento === "erro") throw JSON.parse(dados) as Erro;
    }
  }
}
```

Eventos, nesta ordem:

| Evento | `data` | O que o front faz |
|---|---|---|
| `trecho` (vários) | `{"texto"}` | concatena o texto na bolha do paciente |
| `fim` | `{"mensagem_id"}` | a fala está completa e salva no histórico |
| `erro` | `{"codigo", "mensagem"}` | descarta o texto parcial e mostra o erro |

O stream termina sempre em `fim` ou em `erro`. Se a conexão fechar sem nenhum dos dois, trate como erro (`stream_interrompido` no exemplo). Linhas `: ping` são keep-alive enviados quando o paciente demora e devem ser ignoradas.

Acessibilidade (NS-022): anuncie a fala na região `aria-live` só no `fim`, com o texto completo. Anunciar cada `trecho` faz o leitor de tela ler palavra por palavra.

## Como exibir cada erro

Toda resposta de erro, fora do stream, tem o formato `{"erro": {"codigo", "mensagem"}}`. Dentro do stream, o evento `erro` traz o mesmo `{"codigo", "mensagem"}`. O front decide o que fazer pelo `codigo` e mostra a `mensagem` ao estudante.

| `codigo` | Status | Quando | O que o front exibe |
|---|---|---|---|
| `sessao_nao_encontrada` | 404 | o id da URL não existe | a mensagem e um botão para começar um novo caso |
| `perfil_invalido` | 422 | perfil escolhido não existe mais | a mensagem e recarrega a lista de perfis |
| `dados_invalidos` | 422 | corpo fora do contrato (por exemplo, mensagem vazia ou acima de 2.000 caracteres) | bloqueie no formulário antes de enviar. Se chegar mesmo assim, é bug do front |
| `caso_nao_gerado` | 503 | o LLM não devolveu uma ficha válida ou estava indisponível (sobrecarga, fora do ar) ao criar a sessão | a mensagem e um botão "Tentar de novo", reenviando o mesmo perfil e dificuldade |
| `erro_interno` | 500 | falha inesperada no backend | a mensagem e um botão "Tentar de novo" |
| `limite_excedido` | 429 | o estudante passou do limite de pedidos por minuto nas rotas que chamam o LLM (`POST /sessoes`, `/mensagens`, `/cenarios` e `/retorno/encerrar`); o cabeçalho `Retry-After` traz os segundos até liberar | a mensagem, o botão de enviar desabilitado até o fim da espera e "Tentar de novo" depois. Vale também antes do stream: chega como JSON comum, e não como evento `erro` |
| `http_<status>` | outro | rota ou método inexistente | é bug do front: mensagem genérica |
| `paciente_indisponivel` | – (evento `erro`) | o LLM estava indisponível ou não devolveu uma fala válida. A pergunta não é salva | a mensagem e "Tentar de novo", reenviando a mesma pergunta |
| `stream_interrompido` | – | gerado pelo front quando a conexão cai. Se ela caiu no meio da fala, nada foi gravado; se caiu entre a gravação e o `fim`, a pergunta e a fala já estão salvas | a mensagem e "Tentar de novo", reenviando a mesma pergunta. Se ela já for a última pergunta salva, o backend devolve a fala gravada em `trecho` e `fim`, sem gerar outra nem duplicar o turno |

## Etapas 3 e 4: plano e cenários

Contrato combinado antes da implementação (NS-041, NS-044, NS-045 e NS-046). Os modelos estão em `backend/app/schemas/api.py`. Enquanto as rotas não existem, o front monta o mock a partir deles.

**Regra de fronteira:** o front manda só ids da TACO e gramas. Todo número da resposta (composição, GET, adequação, custo, peso) sai do motor. O LLM estima só a adesão e as substituições (NS-046).

| Rota | Corpo | Resposta | Card |
|---|---|---|---|
| `GET /api/sessoes/{id}/plano` | – | `Plano` | NS-041 |
| `PUT /api/sessoes/{id}/plano` | `NovoPlano` | `Plano` | NS-041 |
| `POST /api/sessoes/{id}/plano/encerrar` | – | `EtapaAtual` com `{"etapa": "cenarios"}` | NS-041 |
| `POST /api/sessoes/{id}/plano/encaminhar` | `NovoEncaminhamento` | `EtapaAtual` com `{"etapa": "retorno"}` | NS-041 (NS-071) |
| `POST /api/sessoes/{id}/cenarios` | – | `Cenarios` | NS-046 |
| `POST /api/sessoes/{id}/cenarios/encerrar` | – | `EtapaAtual` com `{"etapa": "retorno"}` | NS-050 |

1. Ao encerrar a anamnese, a sessão passa para a etapa `plano`.
2. A tela do plano (NS-042) manda o **plano inteiro** num `PUT` a cada mudança, com debounce de uns 400 ms, e redesenha a tela com a resposta: totais, adequação, GET, violações e custo. Não existe rota por item.
3. Cada `Violacao` traz `refeicao` e `alimento_id` quando um item causa o problema. Use os dois para mostrar o alerta junto do item. Quando os dois vêm `null`, a violação vale para o dia todo (por exemplo, o orçamento).
4. `sem_preco` não vazio quer dizer que o `custo_diario_reais` está incompleto. Mostre isso junto do custo.
5. `POST .../plano/encerrar` trava o plano. Depois dele, o `PUT` responde `409`.
6. **Encaminhar no lugar do plano (NS-071, [ADR-006](decisoes.md#adr-006--encaminhamento-no-lugar-do-plano)).** A tela do plano oferece, em **todos os perfis**, a ação "Encaminhar o paciente", com um campo de texto para o motivo (de 1 a 2.000 caracteres). `POST .../plano/encaminhar` grava o motivo e leva a sessão direto para a etapa `retorno`, sem cenários. Só vale na etapa `plano`; nas outras, responde `409 etapa_invalida`. Um plano salvo antes fica guardado, mas não é avaliado.
7. `POST .../cenarios` gera os dois cenários na primeira chamada e devolve o mesmo resultado nas próximas, sem chamar o LLM de novo. Pode demorar alguns segundos, então mostre carregamento. Os gráficos (NS-048) usam `peso` de cada cenário, e o `aviso` fica sempre visível.

Erros novos (o formato é o mesmo de [Como exibir cada erro](#como-exibir-cada-erro)):

| `codigo` | Status | Quando | O que o front exibe |
|---|---|---|---|
| `etapa_invalida` | 409 | a rota não vale para a etapa atual da sessão (por exemplo, `PUT` depois de encerrar o plano) | recarrega a sessão e vai para a etapa certa |
| `plano_nao_encontrado` | 404 | `GET` do plano ou encerramento antes do primeiro `PUT` | a tela do plano vazia, sem erro |
| `alimento_invalido` | 422 | algum `alimento_id` não existe na TACO | é bug do front, porque os ids vêm da busca: mensagem genérica |
| `cenario_nao_gerado` | 503 | o LLM não devolveu uma estimativa válida ou estava indisponível | a mensagem e "Tentar de novo" |
| `cenario_nao_encontrado` | 404 | `POST .../cenarios/encerrar` antes de gerar os cenários | gera os cenários (`POST .../cenarios`) e tenta de novo |

## Etapa 5: consulta de retorno

Card: NS-050. A sessão chega à etapa `retorno` por `POST .../cenarios/encerrar` (só na etapa `cenarios` e depois de gerar os cenários) ou pelo encaminhamento (NS-071).

1. A conversa usa a **mesma rota** da anamnese, `POST /api/sessoes/{id}/mensagens`, com o mesmo stream, o mesmo reenvio e os mesmos erros. O paciente relata as dificuldades coerentes com o cenário realista: as refeições que seguiu pouco, as trocas e o motivo delas. Se a sessão foi encaminhada, ele conta como foi seguir o encaminhamento.
2. A rota de mensagens só aceita perguntas nas etapas `anamnese` e `retorno`. Nas outras, responde `409 etapa_invalida` antes de abrir o stream.
3. Cada item de `mensagens` no `GET /api/sessoes/{id}` traz `etapa` (`anamnese` ou `retorno`). A tela de retorno (NS-052) mostra só as falas com `etapa: "retorno"`; o histórico completo continua disponível para o feedback.
4. O paciente lembra da anamnese, e uma informação revelada nela continua revelada no retorno. Os números do motor (peso, adequação, percentual de adesão) não chegam ao paciente: ele fala em palavras ("segui poucas vezes", "a balança quase não mudou").

## Feedback por rubrica

Card: NS-051. O estudante encerra o retorno, e a sessão passa para a etapa `feedback` (sessão concluída).

| Rota | Corpo | Resposta | Card |
|---|---|---|---|
| `POST /api/sessoes/{id}/retorno/encerrar` | – | `Avaliacao` | NS-051 |
| `GET /api/sessoes/{id}/feedback` | – | `Avaliacao` | NS-051 |

1. `POST .../retorno/encerrar` só vale na etapa `retorno`. Na primeira chamada avalia a consulta (alguns segundos, então mostre carregamento) e grava o resultado; nas seguintes devolve o salvo, sem chamar o LLM. Fora do retorno, responde `409 etapa_invalida`.
2. Depois de encerrado, `/mensagens` responde `409`: o paciente não conversa mais.
3. `GET .../feedback` reabre o feedback de uma sessão concluída. Antes da avaliação, responde `404 avaliacao_nao_encontrada`.
4. A etapa `feedback` indica sessão concluída. A tela inicial e o histórico (NS-053) usam esse estado; a `nota` também fica disponível em `sessoes.avaliacao`.
5. A `Avaliacao` traz:
   - `nota` (0 a 100) e `criterios`, com `nivel`, `pontos`, `peso` e `justificativa` de cada um;
   - `pontos_fortes` e `lacunas`;
   - `descobertas` e `nao_descobertas`: as informações ocultas da ficha, com o trecho em que o paciente revelou;
   - `descobertas_pct`: o percentual de informações descobertas, `null` se o caso não tinha nenhuma;
   - `conduta_esperada` e `conduta_escolhida`: `plano` ou `encaminhamento`.
6. **Quem calcula o quê:** o LLM só escolhe o nível de cada critério e acha as informações reveladas. Os pontos (peso × fração do nível), a nota, o percentual e o nível do critério 4 (informações omitidas) saem das contas do backend. Os critérios e os pesos vêm dos arquivos de `content/rubricas/`.
7. Sessão encaminhada (ADR-006): a avaliação usa a rubrica do perfil do caso, como em qualquer sessão, e recebe como conduta o encaminhamento e o motivo, sem plano nem cenários.

| `codigo` | Status | Quando | O que o front exibe |
|---|---|---|---|
| `avaliacao_nao_gerada` | 503 | o LLM não devolveu uma avaliação completa ou estava indisponível; a sessão continua no retorno | a mensagem e "Tentar de novo" |
| `avaliacao_nao_encontrada` | 404 | `GET .../feedback` antes de encerrar o retorno | volta para a tela de retorno |

## Histórico e evolução

Card: NS-053. Alimenta a tela de histórico e o gráfico de evolução do estudante (RF11).

| Rota | Corpo | Resposta | Card |
|---|---|---|---|
| `GET /api/historico` | – | `Historico` | NS-053 |

1. A resposta tem duas listas:
   - `sessoes`: todas as sessões do estudante, da **mais nova para a mais antiga**. Cada item traz `id`, `etapa`, `perfil` (nome legível), `dificuldade`, `criada_em`, `concluida`, `nota` e `descobertas_pct`.
   - `evolucao`: só as sessões **já avaliadas**, da **mais antiga para a mais nova**, prontas para o gráfico. Cada ponto traz `numero` (1 é a primeira sessão avaliada), `sessao_id`, `criada_em`, `nota` e `descobertas_pct`.
2. `concluida` é verdadeiro quando a sessão está na etapa `feedback`. Enquanto a sessão não for avaliada, `nota` e `descobertas_pct` vêm `null`, e ela não entra na `evolucao`.
3. `descobertas_pct` também fica `null` na sessão avaliada cujo caso não tinha informação oculta. A `nota` entra na `evolucao` mesmo assim.
4. A rota devolve só o resumo: data, perfil, dificuldade e as duas notas. O detalhe de cada sessão fica em `GET /api/sessoes/{id}/feedback`, e a conversa em `GET /api/sessoes/{id}`.
5. Cada estudante vê só o próprio histórico, e a sessão de outro nunca aparece. Estudante sem sessões recebe `{"sessoes": [], "evolucao": []}`, com `200`.
6. Diferente do `GET /api/sessoes` da tela de Início, que devolve só as 6 últimas, esta rota devolve todas.

## Busca de alimentos

`GET /api/alimentos?nome={termo}` busca até 50 alimentos da base TACO. O
parâmetro `nome` é obrigatório e aceita de 1 a 100 caracteres. A comparação
ignora maiúsculas, minúsculas e acentos; espaços nas extremidades são
removidos. Um termo que contenha apenas espaços retorna `200 []`.

Exemplo:

```http
GET /api/alimentos?nome=oleo
```

A resposta é uma lista de objetos com `id`, `nome`, `categoria_id`, `kcal`,
`proteina`, `carboidratos`, `lipidios`, `fibra_alimentar`, `sodio` e
`gordura_saturada`. Campos sem dado, como a gordura saturada de um alimento
sem registro de ácidos graxos, aparecem como `null`.

Caracteres `%` e `_` são tratados literalmente no termo de busca, e não como
coringas. A rota usa a extensão PostgreSQL `unaccent`, habilitada pela
migração do backend.
