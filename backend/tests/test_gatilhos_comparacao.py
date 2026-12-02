import json

from app.api import anamnese
from app.eval import gatilhos
from app.eval.runner import PASTA_EVALS, Ritmo, ler_fichas
from app.llm.cliente import LLMIndisponivelError

FICHAS = ler_fichas(["adulto-diabetes-tipo2-medio-01"], PASTA_EVALS / "fichas")
ROTULADAS = [p for p in FICHAS[0].roteiro if p.esperado in {"revelar", "omitir"}]
SEM_PAUSA = Ritmo(0, dormir=lambda _: None)


def acerta_tudo(db, paciente, entrada, sessao_id=None, modelo=None):
    """modelo perfeito: dispara o gatilho do item so nas perguntas `revelar`.

    Returns:
        posicoes das omissoes acionadas.
    """
    posicao = {o.informacao: i for i, o in enumerate(paciente.omissoes)}
    for passo in ROTULADAS:
        if passo.pergunta in entrada and passo.esperado == "revelar":
            return [posicao[passo.item]]
    return []


def test_modelo_que_acerta_tudo_tem_100_por_cento(monkeypatch):
    """revelar conta quando o gatilho dispara; omitir, quando fica quieto."""
    monkeypatch.setattr(anamnese, "gatilhos_acionados", acerta_tudo)

    r = gatilhos.medir("modelo-bom", FICHAS, execucoes=2, ritmo=SEM_PAUSA)
    assert r["chamadas_validas"] == len(ROTULADAS) * 2
    assert (r["acerto_pct"], r["revelar_pct"], r["omitir_pct"]) == (100, 100, 100)
    assert r["falhas"] == 0
    assert r["erros"] == []


def test_modelo_que_dispara_sempre_erra_as_perguntas_omitir(monkeypatch):
    """disparar o gatilho de quem nao devia vaza a informacao: conta como erro."""

    def dispara_tudo(db, paciente, entrada, sessao_id=None, modelo=None):
        return list(range(len(paciente.omissoes)))

    monkeypatch.setattr(anamnese, "gatilhos_acionados", dispara_tudo)

    r = gatilhos.medir("modelo-ansioso", FICHAS, execucoes=1, ritmo=SEM_PAUSA)
    assert r["revelar_pct"] == 100  # noqa: PLR2004
    assert r["omitir_pct"] == 0
    assert {e["esperado"] for e in r["erros"]} == {"omitir"}
    assert len(r["erros"]) == sum(p.esperado == "omitir" for p in ROTULADAS)


def test_falha_do_provedor_nao_conta_como_acerto_nem_como_erro(monkeypatch):
    """chamada que falhou fica de fora das porcentagens, so nas falhas."""

    def indisponivel(db, paciente, entrada, sessao_id=None, modelo=None):
        raise LLMIndisponivelError

    monkeypatch.setattr(anamnese, "gatilhos_acionados", indisponivel)

    r = gatilhos.medir("modelo-fora", FICHAS, execucoes=1, ritmo=SEM_PAUSA)
    assert r["falhas"] == len(ROTULADAS)
    assert r["chamadas_validas"] == 0
    assert r["acerto_pct"] is None


def test_o_modelo_e_o_que_o_script_pediu(monkeypatch):
    """a comparacao passa o modelo de cada rodada para a etapa de gatilhos."""
    usados = []

    def anota(db, paciente, entrada, sessao_id=None, modelo=None):
        usados.append(modelo)
        return []

    monkeypatch.setattr(anamnese, "gatilhos_acionados", anota)
    gatilhos.medir("pequeno", FICHAS, execucoes=1, ritmo=SEM_PAUSA)
    assert set(usados) == {"pequeno"}


def test_main_grava_o_resultado_por_modelo(monkeypatch, tmp_path):
    """um arquivo em resultados com os dois modelos, data, prompt e execucoes."""
    monkeypatch.setattr(anamnese, "gatilhos_acionados", acerta_tudo)
    monkeypatch.setattr(gatilhos, "PAUSA_S", 0)

    codigo = gatilhos.main(
        [
            "--modelos", "a", "b",
            "--fichas", "adulto-diabetes-tipo2-medio-01",
            "--execucoes", "1",
            "--saida", str(tmp_path),
        ]
    )  # fmt: skip
    assert codigo == 0
    (arquivo,) = tmp_path.glob("*_gatilhos_comparacao.json")
    corpo = json.loads(arquivo.read_text(encoding="utf-8"))
    assert corpo["tarefa"] == "gatilhos"
    assert corpo["prompt"] == "gatilhos-v1"
    assert corpo["execucoes"] == 1
    assert set(corpo["modelos"]) == {"a", "b"}
