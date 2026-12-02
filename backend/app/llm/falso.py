# llm falso para o e2e (NS-060): LLM_FALSO=1 troca o gemini por respostas fixas
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

# ponytail: reusa a ficha dos testes; so existe no repositorio, nao na imagem
FICHA = Path(__file__).parents[2] / "tests" / "ficha_exemplo.json"
FALA = "Oi, tudo bem? Pode perguntar o que precisar."


def _avaliacao(instrucao: str) -> dict:
    # todo criterio e toda omissao pedidos, senao o avaliacao.py tenta de novo
    resto, numeros = instrucao.rsplit("## Critérios a devolver", 1)
    ficha = json.loads(resto.rsplit("## Ficha oculta do caso", 1)[1])
    return {
        "criterios": [
            {"criterio": int(n), "nivel": "adequado", "justificativa": "Simulado."}
            for n in numeros.split(",")
        ],
        "descobertas": [
            {"indice": i, "descoberta": False}
            for i in range(len(ficha["paciente"]["omissoes"]))
        ],
        "pontos_fortes": ["Acolheu bem o paciente."],
        "lacunas": ["Explorar mais a rotina alimentar."],
    }


def _estimativa(historico: list) -> dict:
    # uma adesao por refeicao do plano e nenhuma troca: dispensa a busca na taco
    plano = json.loads(historico[0]["content"][0]["text"])["plano"]
    return {
        "adesao": [{"refeicao": r["refeicao"], "adesao": 0.8} for r in plano],
        "trocas": [],
    }


def _criar(**pedido: Any) -> Any:  # noqa: ANN401
    """resposta fixa conforme o schema pedido, no formato do sdk.

    Returns:
        resposta, ou os eventos quando e stream.

    Raises:
        ValueError: schema sem resposta falsa (tarefas do eval).
    """
    if pedido.get("stream"):  # fala do paciente em streaming (NS-070)
        texto = SimpleNamespace(text=FALA)
        fim = SimpleNamespace(usage=None)
        # gerador porque o cliente fecha o stream com close()
        return (
            e
            for e in (
                SimpleNamespace(event_type="content.delta", delta=texto),
                SimpleNamespace(event_type="interaction.completed", interaction=fim),
            )
        )
    schema = pedido["response_format"]["schema"]["title"]
    match schema:
        case "Ficha":
            saida = FICHA.read_text(encoding="utf-8")
        case "Gatilhos":
            saida = json.dumps({"acionados": []})
        case "Fala":
            saida = json.dumps({"texto": FALA})
        case "Saida":
            saida = json.dumps(_avaliacao(pedido["system_instruction"]))
        case "Estimativa":
            saida = json.dumps(_estimativa(pedido["input"]))
        case _:
            raise ValueError(f"llm falso: sem resposta para {schema}")
    return SimpleNamespace(output_text=saida, usage=None, steps=None)


# imita o genai.Client no que o cliente.py e o cenario.py usam
CLIENTE = SimpleNamespace(interactions=SimpleNamespace(create=_criar))
