from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.db.modelos import Sessao
from app.main import app

pytestmark = pytest.mark.usefixtures("usuario")

client = TestClient(app=app)
INICIO = datetime(2026, 11, 1, 10, tzinfo=UTC)


def sessao(banco, usuario, dia: int, etapa: str, **campos) -> Sessao:
    """sessao do estudante criada `dia` dias depois do inicio.

    Returns:
        sessao gravada no banco falso; grave em ordem de data.
    """
    linha = Sessao(
        id=uuid4(),
        usuario_id=usuario.id,
        perfil_id="adulto-hipertensao",
        dificuldade="medio",
        etapa=etapa,
        # o que a ficha e a avaliacao guardam e o historico nunca devolve
        ficha={"gabarito": {"o_que_investigar": ["sal escondido"]}},
        avaliacao=None,
        criada_em=INICIO + timedelta(days=dia),
    )
    for campo, valor in campos.items():
        setattr(linha, campo, valor)
    banco.add(linha)
    return linha


def avaliada(nota: float, pct: float | None) -> dict:
    """avaliacao gravada pela NS-051, com o que nao pode vazar.

    Returns:
        avaliacao no formato salvo na sessao.
    """
    return {
        "nota": nota,
        "descobertas_pct": pct,
        "lacunas": ["lacuna secreta"],
        "criterios": [{"justificativa": "justificativa secreta"}],
    }


def test_lista_as_sessoes_com_nota_e_a_evolucao_so_das_avaliadas(banco, usuario):
    """mais nova primeiro na lista; a evolucao vai da mais antiga para a nova."""
    a = sessao(banco, usuario, 0, "feedback", avaliacao=avaliada(40, 33.3))
    b = sessao(banco, usuario, 1, "retorno")
    c = sessao(
        banco,
        usuario,
        2,
        "feedback",
        perfil_id="adulto-jovem-emagrecimento",
        dificuldade="dificil",
        avaliacao=avaliada(70.5, 100),
    )
    d = sessao(banco, usuario, 3, "anamnese")

    resposta = client.get("/api/historico")
    assert resposta.status_code == status.HTTP_200_OK
    corpo = resposta.json()
    assert [s["id"] for s in corpo["sessoes"]] == [str(x.id) for x in (d, c, b, a)]
    nova, avaliada_c, _, antiga = corpo["sessoes"]
    assert (nova["etapa"], nova["concluida"], nova["nota"]) == ("anamnese", False, None)
    assert nova["descobertas_pct"] is None
    assert avaliada_c == {
        "id": str(c.id),
        "etapa": "feedback",
        "perfil": "Adulto jovem que quer emagrecer",
        "dificuldade": "dificil",
        "criada_em": "2026-11-03T10:00:00Z",
        "concluida": True,
        "nota": 70.5,
        "descobertas_pct": 100,
    }
    assert antiga["perfil"] == "Adulto com hipertensão"
    assert (antiga["nota"], antiga["descobertas_pct"]) == (40, 33.3)

    assert corpo["evolucao"] == [
        {
            "numero": 1,
            "sessao_id": str(a.id),
            "criada_em": "2026-11-01T10:00:00Z",
            "nota": 40,
            "descobertas_pct": 33.3,
        },
        {
            "numero": 2,
            "sessao_id": str(c.id),
            "criada_em": "2026-11-03T10:00:00Z",
            "nota": 70.5,
            "descobertas_pct": 100,
        },
    ]


def test_cada_estudante_ve_so_o_proprio_historico(banco, usuario):
    """sessao e nota de outro estudante nao entram nem na lista nem na evolucao."""
    minha = sessao(banco, usuario, 0, "feedback", avaliacao=avaliada(55, 50))
    sessao(
        banco, usuario, 1, "feedback", usuario_id=uuid4(), avaliacao=avaliada(99, 99)
    )

    corpo = client.get("/api/historico").json()
    assert [s["id"] for s in corpo["sessoes"]] == [str(minha.id)]
    assert [p["nota"] for p in corpo["evolucao"]] == [55]


def test_sem_sessoes_devolve_listas_vazias(banco):
    """estudante novo: a tela mostra o historico vazio, sem erro."""
    resposta = client.get("/api/historico")
    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json() == {"sessoes": [], "evolucao": []}


def test_caso_sem_informacao_oculta_tem_percentual_nulo(banco, usuario):
    """a nota entra na evolucao mesmo sem percentual (caso sem omissoes)."""
    sessao(banco, usuario, 0, "feedback", avaliacao=avaliada(60, None))

    corpo = client.get("/api/historico").json()
    assert corpo["sessoes"][0]["descobertas_pct"] is None
    assert corpo["evolucao"][0]["nota"] == 60  # noqa: PLR2004
    assert corpo["evolucao"][0]["descobertas_pct"] is None


def test_historico_nao_devolve_ficha_nem_o_detalhe_da_avaliacao(banco, usuario):
    """so data, perfil, dificuldade e as duas notas; o feedback fica na sua rota."""
    sessao(banco, usuario, 0, "feedback", avaliacao=avaliada(80, 100))

    texto = client.get("/api/historico").text
    for oculto in ["sal escondido", "gabarito", "lacuna secreta", "justificativa"]:
        assert oculto not in texto


def test_sessao_sem_perfil_conhecido_mostra_o_id(banco, usuario):
    """perfil que saiu da lista nao derruba o historico."""
    sessao(banco, usuario, 0, "anamnese", perfil_id="perfil-antigo")

    assert (
        client.get("/api/historico").json()["sessoes"][0]["perfil"] == "perfil-antigo"
    )
