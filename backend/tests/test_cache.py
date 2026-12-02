import json

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.api import anamnese
from app.db.modelos import ChamadaLLM
from app.llm import cliente
from app.main import app
from app.schemas.ficha import FichaPaciente
from tests.test_anamnese import NENHUM, fala
from tests.test_cliente_llm import provedor_falso
from tests.test_ficha import EXEMPLO

client = TestClient(app=app)
NOVA = {"perfil_id": "adulto-hipertensao", "dificuldade": "medio"}
OK = json.dumps({"nota": 7})


class Saida(BaseModel):
    """saida de teste."""

    nota: int


class Relogio:
    """relogio manual do cache."""

    agora = 1000.0

    def __call__(self) -> float:
        """segundo atual.

        Returns:
            o tempo em segundos.
        """
        return self.agora


@pytest.fixture(autouse=True)
def cache_limpo(monkeypatch):
    """cada teste comeca com o cache vazio e o relogio parado.

    Yields:
        o relogio manual.
    """
    relogio = Relogio()
    monkeypatch.setattr(cliente, "agora", relogio)
    cliente._cache.clear()  # noqa: SLF001
    yield relogio
    cliente._cache.clear()  # noqa: SLF001


def chamar(db, entrada="e", instrucao="i", **kwargs) -> Saida:
    """chama o cliente com a tarefa de teste.

    Returns:
        saida validada.
    """
    return cliente.gerar(
        db, tarefa="t", schema=Saida, entrada=entrada, instrucao=instrucao, **kwargs
    )


def test_mesma_entrada_com_cache_nao_chama_o_llm_de_novo(monkeypatch, banco):
    """a 2a chamada sai do cache: sem provedor e sem tokens gastos."""
    chamadas = provedor_falso(monkeypatch, [OK, OK])

    assert chamar(banco, cache=True).nota == 7  # noqa: PLR2004
    assert chamar(banco, cache=True).nota == 7  # noqa: PLR2004
    assert len(chamadas) == 1
    assert len([o for o in banco.objetos if isinstance(o, ChamadaLLM)]) == 1


def test_sem_cache_chama_sempre(monkeypatch, banco):
    """o padrao nao guarda nada."""
    chamadas = provedor_falso(monkeypatch, [OK, OK])
    chamar(banco)
    chamar(banco)
    assert len(chamadas) == 2  # noqa: PLR2004


@pytest.mark.parametrize(
    "muda",
    [{"entrada": "outra"}, {"instrucao": "outra"}, {"modelo": "outro-modelo"}],
)
def test_entrada_prompt_ou_modelo_diferentes_nao_acertam_o_cache(
    monkeypatch, banco, muda
):
    """a chave inclui tudo que muda a resposta."""
    chamadas = provedor_falso(monkeypatch, [OK, OK])
    chamar(banco, cache=True)
    chamar(banco, cache=True, **muda)
    assert len(chamadas) == 2  # noqa: PLR2004


def test_saida_invalida_nao_entra_no_cache(monkeypatch, banco):
    """so o que passou no schema e guardado; depois da falha chama de novo."""
    ruim = ["nao e json"] * cliente.TENTATIVAS
    chamadas = provedor_falso(monkeypatch, [*ruim, OK])
    with pytest.raises(cliente.SaidaInvalidaError):
        chamar(banco, cache=True)
    assert chamar(banco, cache=True).nota == 7  # noqa: PLR2004
    assert len(chamadas) == cliente.TENTATIVAS + 1


def test_cache_expira(monkeypatch, banco, cache_limpo):
    """passada a validade, a resposta antiga nao vale."""
    chamadas = provedor_falso(monkeypatch, [OK, OK])
    chamar(banco, cache=True)
    cache_limpo.agora += cliente.CACHE_TTL - 1
    chamar(banco, cache=True)
    assert len(chamadas) == 1
    cache_limpo.agora += 1
    chamar(banco, cache=True)
    assert len(chamadas) == 2  # noqa: PLR2004


def test_cache_tem_tamanho_maximo(monkeypatch, banco):
    """passando do maximo, sai a entrada mais antiga."""
    monkeypatch.setattr(cliente, "CACHE_MAX", 2)
    chamadas = provedor_falso(monkeypatch, [OK] * 5)
    for entrada in ("a", "b", "c"):
        chamar(banco, entrada=entrada, cache=True)
    assert len(cliente._cache) == 2  # noqa: PLR2004,SLF001
    chamar(banco, entrada="c", cache=True)  # ainda guardada
    assert len(chamadas) == 3  # noqa: PLR2004
    chamar(banco, entrada="a", cache=True)  # saiu: chama de novo
    assert len(chamadas) == 4  # noqa: PLR2004


@pytest.mark.usefixtures("usuario", "banco")
def test_reenvio_depois_de_falha_do_paciente_reaproveita_os_gatilhos(monkeypatch):
    """o paciente falha, o estudante reenvia: os gatilhos nao gastam outra chamada."""
    ruim = ["nao e json"] * cliente.TENTATIVAS
    chamadas = provedor_falso(
        monkeypatch, [EXEMPLO, NENHUM, *ruim, fala("Uso tempero pronto.")]
    )
    sessao = client.post("/api/sessoes", json=NOVA).json()
    url = f"/api/sessoes/{sessao['id']}/mensagens"

    assert "paciente_indisponivel" in client.post(url, json={"texto": "Tempera?"}).text
    assert "Uso tempero pronto." in client.post(url, json={"texto": "Tempera?"}).text

    # caso + gatilhos + 3 tentativas do paciente + paciente: o 2o gatilho veio do cache
    assert len(chamadas) == 1 + 1 + cliente.TENTATIVAS + 1


@pytest.mark.usefixtures("banco")
def test_eval_sem_sessao_nao_usa_cache(monkeypatch, banco):
    """cada rodada do eval mede de novo: sem sessao, o cache nao entra."""
    chamadas = provedor_falso(monkeypatch, [NENHUM, NENHUM])
    paciente = FichaPaciente.model_validate(json.loads(EXEMPLO)["paciente"])

    anamnese.gatilhos_acionados(banco, paciente, "<pergunta>oi</pergunta>")
    anamnese.gatilhos_acionados(banco, paciente, "<pergunta>oi</pergunta>")
    assert len(chamadas) == 2  # noqa: PLR2004


@pytest.mark.usefixtures("usuario", "banco")
def test_gatilhos_usam_o_modelo_simples_e_o_paciente_o_principal(monkeypatch):
    """LLM_MODELO_SIMPLES troca so a etapa de gatilhos."""
    chamadas = provedor_falso(monkeypatch, [EXEMPLO, NENHUM, fala("Oi.")])
    monkeypatch.setenv("LLM_MODELO_SIMPLES", "modelo-pequeno")
    sessao = client.post("/api/sessoes", json=NOVA).json()
    client.post(f"/api/sessoes/{sessao['id']}/mensagens", json={"texto": "Oi"})

    assert [c["model"] for c in chamadas] == [
        "modelo-teste",  # caso
        "modelo-pequeno",  # gatilhos
        "modelo-teste",  # paciente
    ]


def test_modelo_simples_vazio_cai_no_principal(monkeypatch):
    """sem a variavel (ou vazia), nada muda."""
    monkeypatch.delenv("LLM_MODELO_SIMPLES", raising=False)
    assert cliente.modelo_simples() is None
    monkeypatch.setenv("LLM_MODELO_SIMPLES", "")
    assert cliente.modelo_simples() is None
