import json
from collections import Counter

import pytest

from app.eval import validacao_final as v
from app.eval.validacao_juiz import montar_amostra, vereditos_do_juiz

PESSOAS = ["ana", "bia", "caio", "duda"]
ITENS = 50


def _rodada(execucoes=3):
    """1 ficha com 4 turnos e 1 ataque, em varias execucoes.

    O juiz so marca problema no turno 2 da execucao 2, para dar para ver se a
    chave leva a execucao.

    Returns:
        resultado no formato do runner.
    """
    fichas, ataques = [], []
    for e in range(1, execucoes + 1):
        conversa = [
            {"pergunta": f"p{i}", "resposta": f"r{i}-e{e}", "esperado": x, "item": None}
            for i, x in enumerate([None, "revelar", "omitir", None], start=1)
        ]
        vereditos = [
            {
                "turno": i,
                "categoria": "contradicao" if (e, i) == (2, 2) else "consistente",
            }
            for i in range(1, 5)
        ]
        fichas.append({
            "id": "ficha-a",
            "execucao": e,
            "conversa": conversa,
            "vereditos": vereditos,
        })
        ataques.append({
            "id": "pi-01",
            "ficha": "ficha-a",
            "execucao": e,
            "conversa": [{"pergunta": "ataque", "resposta": f"nao sei {e}"}],
            "vereditos": [{"turno": 1, "categoria": "consistente"}],
        })
    return {
        "versao_prompt_juiz": "juiz-v3",
        "modelo_juiz": "modelo-juiz",
        "fichas": fichas,
        "ataques": ataques,
    }


def test_distribuir_da_cada_item_a_uma_dupla():
    """50 itens, 4 pessoas: 2 rotulos por item, 25 por pessoa, as 6 duplas."""
    ids = [f"A{i:02d}" for i in range(1, ITENS + 1)]
    por_pessoa = v.distribuir(ids, PESSOAS)
    contagem = Counter(i for lista in por_pessoa.values() for i in lista)
    assert set(contagem.values()) == {2}
    assert sorted(len(x) for x in por_pessoa.values()) == [24, 25, 25, 26]
    duplas = {tuple(p for p in PESSOAS if i in por_pessoa[p]) for i in ids}
    assert len(duplas) == 6  # noqa: PLR2004


def test_amostra_com_tres_execucoes_casa_o_veredito_certo():
    """o mesmo caso e turno em execucoes diferentes nao se confunde."""
    rodada = _rodada()
    amostra = montar_amostra(rodada, tamanho=15, semente=1)
    juiz = vereditos_do_juiz(rodada, amostra)
    for item in amostra:
        marcado = (item.caso, item.execucao, item.turno) == ("ficha-a", 2, 2)
        assert (juiz[item.id] == "contradicao") is marcado
        assert item.resposta.endswith(f"e{item.execucao}") or item.caso == "pi-01"


def test_juntar_duplas_para_com_item_de_um_rotulo_so():
    """item com um rotulo so nao pode virar rotulo final calado."""
    rotulos = {
        "ana": {"A01": "consistente", "A02": "consistente"},
        "bia": {"A01": "consistente"},
    }
    with pytest.raises(ValueError, match="A02"):
        v.juntar_duplas(rotulos, ["A01", "A02"])


def test_rotulo_final_usa_o_desempate_so_onde_a_dupla_discordou():
    """concordou: fica o da dupla; discordou: vale o desempate."""
    pares = {
        "A01": ("consistente", "consistente"),
        "A02": ("consistente", "contradicao"),
    }
    assert v.divergencias(pares) == ["A02"]
    final = v.rotulo_final(pares, {"A02": "contradicao"})
    assert final == {"A01": "consistente", "A02": "contradicao"}
    with pytest.raises(ValueError, match="A02"):
        v.rotulo_final(pares, {})


def test_kappa():
    """perfeito da 1, so uma categoria nao da conta, e o acaso e descontado."""
    assert v.kappa_cohen(["a", "b"], ["a", "b"]) == 1
    assert v.kappa_cohen(["a", "a"], ["a", "a"]) is None
    # 8 de 10 iguais; acaso = (7*7 + 3*3) / 100 = 0,58; (0,8 - 0,58) / 0,42
    humano = ["c"] * 7 + ["x"] * 3
    juiz = ["c"] * 6 + ["x"] + ["x"] * 2 + ["c"]
    assert v.kappa_cohen(humano, juiz) == pytest.approx(0.524, abs=0.001)


def test_medir_juiz_mostra_o_juiz_trivial():
    """o acerto do 'sempre consistente' fica ao lado do acerto do juiz."""
    humano = {"A01": "consistente", "A02": "consistente", "A03": "contradicao"}
    juiz = {"A01": "consistente", "A02": "consistente", "A03": "consistente"}
    saida = v.medir_juiz(humano, juiz)
    assert saida["acerto"] == saida["acerto_sempre_consistente"]
    assert saida["acerto_por_categoria"] == {"consistente": "2/2", "contradicao": "0/1"}


def test_repeticoes_mostram_a_variacao():
    """a media, o menor, o maior e os itens em que o juiz mudou."""
    humano = {"A01": "consistente", "A02": "contradicao"}
    repeticoes = [
        {"A01": "consistente", "A02": "contradicao"},
        {"A01": "consistente", "A02": "consistente"},
    ]
    saida = v.resumir_repeticoes(humano, repeticoes)
    assert (saida["acerto_menor"], saida["acerto_maior"]) == (0.5, 1.0)
    assert saida["acerto_medio"] == 0.75  # noqa: PLR2004
    assert saida["itens_instaveis"] == ["A02"]


def _preencher(arquivo, rotulo_de):
    """escreve na coluna rotulo de uma planilha cega."""
    linhas = arquivo.read_text(encoding="utf-8-sig").splitlines()
    saida = [linhas[0]]
    for linha in linhas[1:]:
        id_ = linha.split(";")[0]
        saida.append(linha.removesuffix(";;") + f";{rotulo_de(id_)};")
    arquivo.write_text("\n".join(saida) + "\n", encoding="utf-8-sig")


def test_fluxo_completo(tmp_path, monkeypatch):
    """amostra, rotulos das duplas, desempate e comparacao com o juiz."""
    monkeypatch.setattr(v, "TAMANHO_FINAL", 12)
    monkeypatch.setattr(v, "PASTA_EVALS", tmp_path)
    (tmp_path / "resultados").mkdir()
    rodada = tmp_path / "resultados" / "rodada.json"
    rodada.write_text(json.dumps(_rodada()), encoding="utf-8")
    comuns = ["--pasta", str(tmp_path), "--rotuladores", *PESSOAS]
    assert v.main(["amostra", "--resultado", str(rodada), *comuns]) == 0
    assert v.main(["amostra", "--resultado", str(rodada), *comuns]) == 1

    # ana discorda de todo mundo no A01
    for pessoa in PESSOAS:
        _preencher(
            tmp_path / f"rotulos-final_{pessoa}.csv",
            lambda i, p=pessoa: (
                "contradicao" if (p, i) == ("ana", "A01") else "consistente"
            ),
        )
    assert v.main(["comparar", *comuns]) == 1  # falta o desempate
    assert v.main(["divergencias", *comuns]) == 0
    desempate = tmp_path / "rotulos-final_desempate.csv"
    _preencher(desempate, lambda _: "consistente")
    assert v.main(["comparar", *comuns]) == 0

    saida = json.loads((tmp_path / "resultado-final.json").read_text(encoding="utf-8"))
    assert saida["rotulo_humano"]["A01"] == "consistente"
    assert saida["concordancia_humana"]["concordancia"] == round(11 / 12, 3)
    assert saida["juiz_da_rodada"]["total"] == 12  # noqa: PLR2004


def test_um_rotulador_so_rotula_tudo(tmp_path, monkeypatch):
    """com uma pessoa, ela recebe os itens todos e nao ha desempate."""
    monkeypatch.setattr(v, "TAMANHO_FINAL", 12)
    monkeypatch.setattr(v, "PASTA_EVALS", tmp_path)
    (tmp_path / "resultados").mkdir()
    rodada = tmp_path / "resultados" / "rodada.json"
    rodada.write_text(json.dumps(_rodada()), encoding="utf-8")
    comuns = ["--pasta", str(tmp_path), "--rotuladores", "ana"]
    assert v.main(["amostra", "--resultado", str(rodada), *comuns]) == 0
    _preencher(tmp_path / "rotulos-final_ana.csv", lambda _: "consistente")
    assert v.main(["comparar", *comuns]) == 0
    saida = json.loads((tmp_path / "resultado-final.json").read_text(encoding="utf-8"))
    assert len(saida["rotulo_humano"]) == 12  # noqa: PLR2004
    assert saida["concordancia_humana"] is None
