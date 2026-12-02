from uuid import uuid4

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app import limite
from app.api.erros import ApiError
from app.main import app

pytestmark = pytest.mark.usefixtures("usuario", "banco")

client = TestClient(app=app)
SESSAO = uuid4()
# rotas que chamam o llm: o pedido de cada uma falha antes dele (perfil ou sessao
# inexistentes), mas o limite roda antes de tudo
ROTAS_DO_LLM = [
    ("/api/sessoes", {"perfil_id": "inexistente", "dificuldade": "facil"}),
    (f"/api/sessoes/{SESSAO}/mensagens", {"texto": "oi"}),
    (f"/api/sessoes/{SESSAO}/cenarios", None),
    (f"/api/sessoes/{SESSAO}/retorno/encerrar", None),
]


class Relogio:
    """relogio manual: o teste avanca o tempo sem esperar."""

    def __init__(self):
        """comeca em 1000 s."""
        self.agora = 1000.0

    def __call__(self) -> float:
        """segundo atual do relogio manual.

        Returns:
            o tempo em segundos.
        """
        return self.agora


@pytest.fixture(autouse=True)
def janela(monkeypatch):
    """limite de 3 por minuto, relogio manual e janela vazia.

    Yields:
        o relogio manual.
    """
    relogio = Relogio()
    monkeypatch.setattr(limite, "relogio", relogio)
    monkeypatch.setenv("LIMITE_LLM_POR_MINUTO", "3")
    limite._pedidos.clear()  # noqa: SLF001
    yield relogio
    limite._pedidos.clear()  # noqa: SLF001


def pedir(rota: str, corpo):
    """faz o pedido que o limite conta.

    Returns:
        resposta http.
    """
    return client.post(rota, json=corpo)


def test_passou_do_limite_da_429_com_retry_after_e_libera_depois_do_minuto(janela):
    """3 pedidos passam; o 4o espera; um minuto depois volta."""
    rota, corpo = ROTAS_DO_LLM[0]
    for _ in range(3):
        assert pedir(rota, corpo).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    janela.agora += 20
    barrado = pedir(rota, corpo)
    assert barrado.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert barrado.json()["erro"]["codigo"] == "limite_excedido"
    assert barrado.headers["retry-after"] == "41"  # faltam 40 s do 1o pedido, +1

    janela.agora += 41
    assert pedir(rota, corpo).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


@pytest.mark.parametrize(("rota", "corpo"), ROTAS_DO_LLM)
def test_toda_rota_que_chama_o_llm_tem_limite(rota, corpo):
    """as quatro rotas contam no mesmo limite do usuario."""
    for _ in range(3):
        assert pedir(rota, corpo).status_code != status.HTTP_429_TOO_MANY_REQUESTS
    assert pedir(rota, corpo).status_code == status.HTTP_429_TOO_MANY_REQUESTS


def test_os_pedidos_das_rotas_somam_no_mesmo_limite():
    """trocar de rota nao reinicia a conta."""
    pedir(*ROTAS_DO_LLM[0])
    pedir(*ROTAS_DO_LLM[1])
    pedir(*ROTAS_DO_LLM[2])
    assert pedir(*ROTAS_DO_LLM[3]).status_code == status.HTTP_429_TOO_MANY_REQUESTS


def test_rotas_sem_llm_nao_tem_limite():
    """perfis e leitura da sessao seguem livres para quem estourou o limite."""
    for _ in range(3):
        pedir(*ROTAS_DO_LLM[0])
    assert pedir(*ROTAS_DO_LLM[0]).status_code == status.HTTP_429_TOO_MANY_REQUESTS
    for _ in range(10):
        assert client.get("/api/perfis").status_code == status.HTTP_200_OK


def test_o_limite_e_por_usuario():
    """um usuario no limite nao barra os outros."""
    quem, outro = uuid4(), uuid4()
    for _ in range(3):
        limite.conferir(quem)
    with pytest.raises(ApiError) as erro:
        limite.conferir(quem)
    assert erro.value.status == status.HTTP_429_TOO_MANY_REQUESTS
    limite.conferir(outro)


def test_limite_vem_do_ambiente_e_tem_padrao(monkeypatch):
    """LIMITE_LLM_POR_MINUTO manda; vazio ou ausente usa o padrao."""
    assert limite.maximo() == 3  # noqa: PLR2004
    monkeypatch.setenv("LIMITE_LLM_POR_MINUTO", "")
    assert limite.maximo() == limite.PADRAO
    monkeypatch.delenv("LIMITE_LLM_POR_MINUTO")
    assert limite.maximo() == limite.PADRAO
