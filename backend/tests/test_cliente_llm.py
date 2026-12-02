import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.llm import cliente

TOKENS = 10
SAIDA, RACIOCINIO = 3, 2


class Saida(BaseModel):
    """schema de teste."""

    nota: int


class BancoFalso(list):
    """guarda o que seria gravado no banco."""

    add = list.append


USO = SimpleNamespace(
    total_input_tokens=TOKENS,
    total_output_tokens=SAIDA,
    total_thought_tokens=RACIOCINIO,
)


def em_stream(texto, uso=USO):
    """eventos de um stream: o texto em dois pedacos e o fim com os tokens.

    Uma lista vira um pedaco por item; uma excecao na lista e lancada ali.

    Returns:
        stream falso.
    """
    meio = len(texto) // 2
    pedacos = texto if isinstance(texto, list) else [texto[:meio], texto[meio:]]

    def eventos():
        for pedaco in pedacos:
            if isinstance(pedaco, Exception):
                raise pedaco
            if pedaco:
                delta = SimpleNamespace(text=pedaco)
                yield SimpleNamespace(event_type="step.delta", delta=delta)
        fim = SimpleNamespace(usage=uso)
        yield SimpleNamespace(event_type="interaction.completed", interaction=fim)

    return eventos()  # como o stream do sdk: iteravel e com close()


def provedor_falso(monkeypatch, textos, uso=USO):
    """troca o gemini por respostas fixas, uma por chamada.

    Com stream=True (NS-070), a resposta vira eventos (ver em_stream).

    Returns:
        argumentos de cada chamada ao provedor.
    """
    respostas = iter(textos)
    chamadas = []

    def create(**kwargs):
        chamadas.append(kwargs)
        if kwargs.get("stream"):
            return em_stream(next(respostas), uso)
        return SimpleNamespace(output_text=next(respostas), usage=uso)

    falso = SimpleNamespace(interactions=SimpleNamespace(create=create))
    monkeypatch.setattr(cliente, "_cliente", lambda: falso)
    monkeypatch.setenv("LLM_MODELO", "modelo-teste")
    return chamadas


def gerar(db):
    """chama o cliente com valores fixos.

    Returns:
        saida validada.
    """
    return cliente.gerar(db, tarefa="caso", schema=Saida, entrada="e", instrucao="i")


def test_tenta_de_novo_e_registra_cada_tentativa(monkeypatch):
    """saida invalida gera nova tentativa; as duas chamadas ficam registradas."""
    provedor_falso(monkeypatch, ['{"nota": "dez"}', '{"nota": 10}'])
    db = BancoFalso()
    assert gerar(db) == Saida(nota=10)
    assert [c.tentativa for c in db] == [1, 2]
    assert db[0].modelo == "modelo-teste"
    assert db[0].tokens_entrada == TOKENS
    assert db[0].tokens_saida == SAIDA + RACIOCINIO  # raciocinio e cobrado como saida


def test_resposta_sem_usage_registra_zero(monkeypatch):
    """saida bloqueada vem sem usage; registra zero em vez de quebrar."""
    provedor_falso(monkeypatch, ['{"nota": 10}'], uso=None)
    db = BancoFalso()
    assert gerar(db) == Saida(nota=10)
    assert (db[0].tokens_entrada, db[0].tokens_saida) == (0, 0)


def test_erro_claro_quando_as_tentativas_acabam(monkeypatch):
    """depois de TENTATIVAS saidas invalidas, gera SaidaInvalidaError."""
    provedor_falso(monkeypatch, ["nao e json"] * cliente.TENTATIVAS)
    db = BancoFalso()
    with pytest.raises(cliente.SaidaInvalidaError, match="caso"):
        gerar(db)
    assert len(db) == cliente.TENTATIVAS


def test_modelo_da_chamada_vence_o_padrao(monkeypatch):
    """o juiz do eval passa o proprio modelo, que vai ao provedor e ao registro."""
    chamadas = provedor_falso(monkeypatch, ['{"nota": 10}'])
    db = BancoFalso()
    cliente.gerar(
        db, tarefa="juiz", schema=Saida, entrada="e", instrucao="i", modelo="juiz"
    )
    assert chamadas[0]["model"] == db[0].modelo == "juiz"


def transmitir(db):
    """chama o stream com valores fixos.

    Returns:
        pedacos recebidos.
    """
    return list(cliente.transmitir(db, tarefa="paciente", entrada="e", instrucao="i"))


def test_stream_repassa_os_pedacos_e_registra_os_tokens_uma_vez(monkeypatch):
    """texto puro em pedacos, na ordem; tokens no fim, sem schema json."""
    chamadas = provedor_falso(monkeypatch, [["Uso ", "tempero ", "pronto."]])
    db = BancoFalso()
    assert transmitir(db) == ["Uso ", "tempero ", "pronto."]
    assert chamadas[0]["stream"] is True
    assert chamadas[0]["timeout"] == cliente.TIMEOUT_STREAM
    assert "response_format" not in chamadas[0]
    (chamada,) = db
    assert (chamada.tarefa, chamada.tokens_saida) == ("paciente", SAIDA + RACIOCINIO)


def test_stream_sem_texto_e_saida_invalida(monkeypatch):
    """sem nova tentativa: a fala vazia vira erro para a rota."""
    provedor_falso(monkeypatch, [""])
    with pytest.raises(cliente.SaidaInvalidaError):
        transmitir(BancoFalso())


def test_stream_com_evento_de_erro_e_provedor_indisponivel(monkeypatch):
    """o provedor avisa o erro dentro do stream, depois de abrir com 200."""

    def create(**_):
        yield SimpleNamespace(event_type="error")

    falso = SimpleNamespace(interactions=SimpleNamespace(create=create))
    monkeypatch.setattr(cliente, "_cliente", lambda: falso)
    monkeypatch.setenv("LLM_MODELO", "modelo-teste")
    with pytest.raises(cliente.LLMIndisponivelError):
        transmitir(BancoFalso())


def provedor_que_trava(monkeypatch, travadas: int):
    """o gemini estoura o timeout nas primeiras chamadas e depois responde.

    Returns:
        argumentos de cada chamada ao provedor.
    """
    chamadas = []

    def create(**kwargs):
        chamadas.append(kwargs)
        if len(chamadas) <= travadas:
            time.sleep(0.2)  # passa do prazo de 0,05 s do teste
        return SimpleNamespace(output_text='{"nota": 7}', usage=USO)

    falso = SimpleNamespace(interactions=SimpleNamespace(create=create))
    monkeypatch.setattr(cliente, "_cliente", lambda: falso)
    monkeypatch.setenv("LLM_MODELO", "modelo-teste")
    return chamadas


def gerar_com_timeout(db):
    """gerar com timeout por tentativa, como a etapa de gatilhos.

    Returns:
        saida validada.
    """
    return cliente.gerar(
        db, tarefa="gatilhos", schema=Saida, entrada="e", instrucao="i", timeout=0.05
    )


def test_timeout_tenta_de_novo_quando_ha_limite(monkeypatch):
    """a travada do provedor vira nova tentativa, que costuma voltar rapido."""
    chamadas = provedor_que_trava(monkeypatch, travadas=1)
    db = BancoFalso()
    assert gerar_com_timeout(db).nota == 7  # noqa: PLR2004
    assert len(chamadas) == 2  # noqa: PLR2004
    assert "timeout" not in chamadas[0]  # o prazo e de relogio, nao do httpx
    assert len(db) == 1  # so a chamada que respondeu tem tokens


def test_timeout_em_todas_as_tentativas_e_provedor_indisponivel(monkeypatch):
    """estourou sempre: a rota mostra paciente_indisponivel, nao saida invalida."""
    provedor_que_trava(monkeypatch, travadas=cliente.TENTATIVAS)
    with pytest.raises(cliente.LLMIndisponivelError):
        gerar_com_timeout(BancoFalso())


def test_stream_travado_antes_do_primeiro_texto_tenta_de_novo(monkeypatch):
    """passou do prazo sem texto: abre outro stream, e o estudante ve so esse."""
    chamadas = provedor_falso(monkeypatch, ["Travou.", "Respondeu."])
    criar = cliente._cliente().interactions.create

    def create(**kwargs):
        eventos = criar(**kwargs)
        if len(chamadas) == 1:  # a primeira demora mais que o prazo do teste
            time.sleep(0.2)
        return eventos

    monkeypatch.setattr(cliente._cliente().interactions, "create", create)
    monkeypatch.setattr(cliente, "PRAZO_PRIMEIRO_TEXTO", 0.05)
    assert "".join(transmitir(BancoFalso())) == "Respondeu."
    assert len(chamadas) == 2  # noqa: PLR2004


def pool_ocupado(monkeypatch):
    """pool de um worker so, preso num descartado que o gemini nao solta.

    Returns:
        o evento que solta o worker e o pool, para esperar a fila esvaziar.
    """
    pool = ThreadPoolExecutor(max_workers=1)
    monkeypatch.setattr(cliente, "_PRAZOS", pool)
    solta = threading.Event()
    pool.submit(solta.wait)
    return solta, pool


def test_pool_cheio_nao_gasta_a_tentativa_que_ficou_na_fila(monkeypatch):
    """o prazo estourou na fila: a tentativa sai dela e nao chama o provedor depois."""
    chamadas = provedor_que_trava(monkeypatch, travadas=0)
    solta, pool = pool_ocupado(monkeypatch)
    with pytest.raises(cliente.LLMIndisponivelError):
        gerar_com_timeout(BancoFalso())
    solta.set()
    pool.shutdown(wait=True)
    assert chamadas == []


def test_pool_cheio_nao_abre_o_stream_que_ficou_na_fila(monkeypatch):
    """mesma regra no primeiro texto do stream."""
    chamadas = provedor_falso(monkeypatch, ["Oi."] * cliente.TENTATIVAS)
    monkeypatch.setattr(cliente, "PRAZO_PRIMEIRO_TEXTO", 0.05)
    solta, pool = pool_ocupado(monkeypatch)
    with pytest.raises(cliente.LLMIndisponivelError):
        transmitir(BancoFalso())
    solta.set()
    pool.shutdown(wait=True)
    assert chamadas == []
