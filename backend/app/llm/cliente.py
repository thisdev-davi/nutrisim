# cliente do llm (NS-018): saida estruturada validada e tokens registrados
import hashlib
import os
import threading
import time
from collections import OrderedDict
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
    retentativa = types.HttpRetryOptions(attempts=1)
    return genai.Client(http_options=types.HttpOptions(retry_options=retentativa))


def modelo_simples() -> str | None:
    """modelo das tarefas simples (gatilhos), de LLM_MODELO_SIMPLES.

    Returns:
        nome do modelo, ou None para usar o LLM_MODELO.
    """
    return os.environ.get("LLM_MODELO_SIMPLES") or None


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
        cache: devolve a saida guardada quando modelo, schema, prompt e entrada
            sao os mesmos de uma chamada que ja deu certo, sem chamar o llm nem
            gastar tokens. So vale para tarefas em que repetir e correto.

    Returns:
        saida validada.

    Raises:
        SaidaInvalidaError: nenhuma tentativa passou no schema.
        LLMIndisponivelError: o provedor falhou de forma passageira.
    """
    modelo = modelo or os.environ["LLM_MODELO"]
    chave = _chave(modelo, schema, instrucao, entrada) if cache else ""
    if cache and (guardada := _do_cache(chave)) is not None:
        try:
            return schema.model_validate_json(guardada)
        except ValidationError:
            pass  # schema mudou desde que guardou: chama de novo
    erro: ValidationError | None = None
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            resposta = _cliente().interactions.create(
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
    raise SaidaInvalidaError(
        f"{tarefa}: saida invalida em {TENTATIVAS} tentativas"
    ) from erro
