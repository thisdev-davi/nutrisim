# cliente do llm (NS-018): saida estruturada validada e tokens registrados
import hashlib
import os
import threading
import time
from collections import OrderedDict
from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from functools import cache
from typing import Any, TypeVar
from uuid import UUID

from google import genai
from google.genai import types

# sem alias publico no sdk 2.x para os erros da api de interactions
from google.genai._gaos.lib.compat_errors import (  # noqa: PLC2701
    APIConnectionError,
    InternalServerError,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.db.modelos import ChamadaLLM

TENTATIVAS = 3
# 4xx fica de fora de proposito: e bug nosso, nao sobrecarga; o timeout
# (APITimeoutError) e um APIConnectionError
ERROS_PASSAGEIROS = (InternalServerError, RateLimitError, APIConnectionError)
# segundos sem dado no stream: o gemini as vezes trava minutos sem responder
TIMEOUT_STREAM = 30
# prazo de relogio ate o primeiro texto da fala; o normal e 1 a 2 s
PRAZO_PRIMEIRO_TEXTO = 6

T = TypeVar("T", bound=BaseModel)

# cache de respostas validas (NS-059): so para a mesma entrada, o mesmo prompt e
# o mesmo modelo. Quem pede (cache=True) so repete o que a sessao ja decidiu.
# ponytail: em memoria, por processo; reinicio ou varias instancias zeram
CACHE_TTL = 3600  # segundos
CACHE_MAX = 256
_cache: OrderedDict[str, tuple[float, str]] = OrderedDict()
_trava_cache = threading.Lock()
agora = time.monotonic  # os testes trocam por um relogio manual


class SaidaInvalidaError(Exception):
    """o llm nao devolveu json valido no schema depois de todas as tentativas."""


class LLMIndisponivelError(Exception):
    """o provedor falhou (sobrecarga, fora do ar, conexao); vale tentar depois."""


def registrar_uso(  # noqa: PLR0913
    db: Session,
    resposta: Any,  # noqa: ANN401
    *,
    tarefa: str,
    modelo: str,
    tentativa: int,
    sessao_id: UUID | None,
) -> None:
    """guarda os tokens de uma chamada em chamadas_llm (o commit e de quem chama)."""
    uso = resposta.usage  # vem None quando a saida e bloqueada
    db.add(
        ChamadaLLM(
            sessao_id=sessao_id,
            tarefa=tarefa,
            modelo=modelo,
            tentativa=tentativa,
            tokens_entrada=getattr(uso, "total_input_tokens", None) or 0,
            # o gemini cobra o raciocinio como saida
            tokens_saida=sum(
                getattr(uso, campo, None) or 0
                for campo in ("total_output_tokens", "total_thought_tokens")
            ),
        )
    )


@cache
def _cliente() -> genai.Client:
    # le GEMINI_API_KEY do ambiente; o padrao do sdk (3 retentativas) segurava
    # o estudante ~2 min com o gemini sobrecarregado
    if os.environ.get("LLM_FALSO") == "1":  # e2e sem gemini (NS-060)
        from app.llm.falso import CLIENTE  # noqa: PLC0415

        return CLIENTE
    retentativa = types.HttpRetryOptions(attempts=1)
    return genai.Client(http_options=types.HttpOptions(retry_options=retentativa))


# chamadas com prazo rodam aqui; a que estoura segue sozinha e e descartada.
# as threads so esperam a rede: com poucas, os descartados presos no gemini
# enchem o pool e o pedido novo estoura o prazo ainda na fila
_PRAZOS = ThreadPoolExecutor(max_workers=32)


def _no_prazo(timeout: float | None, **pedido: Any) -> Any:  # noqa: ANN401
    """chamada ao provedor com prazo de relogio.

    O timeout do httpx vale por leitura, e o gemini segura a conexao viva
    enquanto trava, entao ele nunca estoura. So a rede vai para a thread; o
    banco fica com quem chama.

    Returns:
        resposta do sdk.

    Raises:
        TimeoutError: passou do prazo; a chamada que ja comecou segue e e
            ignorada, a que ainda estava na fila e cancelada.
    """
    if timeout is None:
        return _cliente().interactions.create(**pedido)
    # ponytail: a chamada descartada ocupa um worker ate o gemini responder e
    # os tokens dela nao sao registrados
    futuro = _PRAZOS.submit(_cliente().interactions.create, **pedido)
    try:
        return futuro.result(timeout)
    except TimeoutError:
        futuro.cancel()  # ainda na fila: sai dela sem chamar o provedor
        raise


def _chave(modelo: str, schema: type[BaseModel], instrucao: str, entrada: str) -> str:
    # hash do que define a resposta: modelo, schema, prompt e entrada
    partes = (modelo, schema.__qualname__, instrucao, entrada)
    return hashlib.sha256("\0".join(partes).encode()).hexdigest()


def _do_cache(chave: str) -> str | None:
    # saida guardada e ainda dentro do prazo, ou None
    with _trava_cache:
        achado = _cache.get(chave)
        if achado is None:
            return None
        if agora() - achado[0] >= CACHE_TTL:
            del _cache[chave]
            return None
        _cache.move_to_end(chave)
        return achado[1]


def _guardar(chave: str, saida: str) -> None:
    """guarda a saida; passando do maximo, sai a mais antiga."""
    with _trava_cache:
        _cache[chave] = (agora(), saida)
        _cache.move_to_end(chave)
        while len(_cache) > CACHE_MAX:
            _cache.popitem(last=False)


def gerar(  # noqa: PLR0913
    db: Session,
    *,
    tarefa: str,
    schema: type[T],
    entrada: str,
    instrucao: str,
    sessao_id: UUID | None = None,
    modelo: str | None = None,
    timeout: float | None = None,
    cache: bool = False,
) -> T:
    """pede ao llm uma saida no schema e valida com pydantic.

    Cada tentativa vira uma linha em chamadas_llm (o commit fica com quem chama).

    Args:
        db: sessao do banco onde os tokens sao registrados.
        tarefa: nome da tarefa (caso, adesao, retorno, rubrica).
        schema: modelo pydantic da saida.
        entrada: mensagem do usuario para o llm.
        instrucao: prompt de sistema.
        sessao_id: sessao do estudante, quando houver.
        modelo: modelo do gemini; vazio usa LLM_MODELO (o juiz do eval passa
            LLM_MODELO_JUIZ).
        timeout: prazo de relogio por tentativa, em segundos; estourou, tenta
            de novo. Vazio espera o provedor sem prazo.
        cache: devolve a saida guardada quando modelo, schema, prompt e entrada
            sao os mesmos de uma chamada que ja deu certo, sem chamar o llm nem
            gastar tokens. So vale para tarefas em que repetir e correto.

    Returns:
        saida validada.

    Raises:
        SaidaInvalidaError: nenhuma tentativa passou no schema.
        LLMIndisponivelError: o provedor falhou de forma passageira ou estourou
            o timeout em todas as tentativas.
    """
    modelo = modelo or os.environ["LLM_MODELO"]
    erro: Exception | None = None
    chave = _chave(modelo, schema, instrucao, entrada) if cache else ""
    if cache and (guardada := _do_cache(chave)) is not None:
        try:
            return schema.model_validate_json(guardada)
        except ValidationError:
            pass  # schema mudou desde que guardou: chama de novo
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            resposta = _no_prazo(
                timeout,
                model=modelo,
                input=entrada,
                system_instruction=instrucao,
                store=False,  # nao guarda a conversa no servidor do provedor
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema.model_json_schema(),
                },
            )
        except TimeoutError as e:
            # o gemini as vezes trava dezenas de segundos; outra chamada volta em ~1 s
            erro = e
            continue
        except ERROS_PASSAGEIROS as e:
            raise LLMIndisponivelError(f"{tarefa}: provedor indisponivel") from e
        registrar_uso(
            db,
            resposta,
            tarefa=tarefa,
            modelo=modelo,
            tentativa=tentativa,
            sessao_id=sessao_id,
        )
        try:
            saida = schema.model_validate_json(resposta.output_text or "")
        except ValidationError as e:
            erro = e
            continue
        if cache:
            _guardar(chave, resposta.output_text)
        return saida
    if isinstance(erro, TimeoutError):
        raise LLMIndisponivelError(f"{tarefa}: timeout em {TENTATIVAS} tentativas")
    raise SaidaInvalidaError(
        f"{tarefa}: saida invalida em {TENTATIVAS} tentativas"
    ) from erro


def _abrir(**pedido: Any) -> tuple[Any, list[Any]]:  # noqa: ANN401
    """abre o stream e le ate o primeiro texto; roda na thread do prazo.

    Returns:
        o stream aberto e os eventos ja lidos.
    """
    eventos = _cliente().interactions.create(
        stream=True, store=False, timeout=TIMEOUT_STREAM, **pedido
    )
    lidos = []
    for evento in eventos:
        lidos.append(evento)
        if getattr(getattr(evento, "delta", None), "text", None):
            break
    return eventos, lidos


def _fechar_se_abriu(futuro: Future) -> None:
    """fecha o stream de uma tentativa descartada, quando ela terminar."""
    if futuro.exception() is None:
        futuro.result()[0].close()


def _abrir_no_prazo(tarefa: str, **pedido: Any) -> tuple[Any, list[Any]]:  # noqa: ANN401
    """abre o stream com prazo de relogio ate o primeiro texto.

    O gemini as vezes trava dezenas de segundos antes de escrever; outra
    chamada costuma voltar em ~1 s.

    Returns:
        o stream aberto e os eventos ja lidos.

    Raises:
        LLMIndisponivelError: o provedor falhou ou estourou o prazo em todas
            as tentativas.
    """
    for _ in range(TENTATIVAS):
        futuro = _PRAZOS.submit(_abrir, **pedido)
        try:
            return futuro.result(PRAZO_PRIMEIRO_TEXTO)
        except TimeoutError:
            # na fila, sai sem abrir; ja rodando, fecha o stream quando abrir
            if not futuro.cancel():
                futuro.add_done_callback(_fechar_se_abriu)
        except ERROS_PASSAGEIROS as e:
            raise LLMIndisponivelError(f"{tarefa}: provedor indisponivel") from e
    raise LLMIndisponivelError(f"{tarefa}: sem texto em {TENTATIVAS} tentativas")


def _eventos(tarefa: str, **pedido: Any) -> Iterator[Any]:  # noqa: ANN401
    """eventos do stream; depois do primeiro texto nao ha nova tentativa.

    Yields:
        eventos do sdk, em ordem.

    Raises:
        LLMIndisponivelError: o provedor falhou no meio do stream.
    """
    eventos, lidos = _abrir_no_prazo(tarefa, **pedido)
    try:
        yield from lidos
        yield from eventos
    except ERROS_PASSAGEIROS as e:
        raise LLMIndisponivelError(f"{tarefa}: provedor indisponivel") from e
    finally:
        eventos.close()  # fecha a conexao se o estudante sair no meio


def transmitir(
    db: Session,
    *,
    tarefa: str,
    entrada: str,
    instrucao: str,
    sessao_id: UUID | None = None,
) -> Iterator[str]:
    """pede ao llm texto puro e devolve os pedacos assim que chegam (NS-070).

    Sem nova tentativa: depois do primeiro pedaco o estudante ja leu o texto.
    Os tokens entram em chamadas_llm quando o stream termina.

    Args:
        db: sessao do banco onde os tokens sao registrados.
        tarefa: nome da tarefa (paciente, retorno).
        entrada: mensagem do usuario para o llm.
        instrucao: prompt de sistema.
        sessao_id: sessao do estudante, quando houver.

    Yields:
        pedacos do texto, em ordem.

    Raises:
        SaidaInvalidaError: o llm terminou sem texto.
        LLMIndisponivelError: o provedor falhou ou mandou erro no stream.
    """
    modelo = os.environ["LLM_MODELO"]
    vazio = True
    for evento in _eventos(
        tarefa, model=modelo, input=entrada, system_instruction=instrucao
    ):
        texto = getattr(getattr(evento, "delta", None), "text", None)
        if texto:
            vazio = False
            yield texto
        elif evento.event_type == "interaction.completed":
            registrar_uso(
                db,
                evento.interaction,
                tarefa=tarefa,
                modelo=modelo,
                tentativa=1,
                sessao_id=sessao_id,
            )
        elif evento.event_type == "error":
            raise LLMIndisponivelError(f"{tarefa}: erro no stream")
    if vazio:
        raise SaidaInvalidaError(f"{tarefa}: stream sem texto")
