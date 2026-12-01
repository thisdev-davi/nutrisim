# cliente do llm (NS-018): saida estruturada validada e tokens registrados
import os
from collections.abc import Iterator
from functools import cache
from typing import Any, TypeVar
from uuid import UUID

from google import genai
from google.genai import types

# sem alias publico no sdk 2.x para os erros da api de interactions
from google.genai._gaos.lib.compat_errors import (  # noqa: PLC2701
    APIConnectionError,
    APITimeoutError,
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

T = TypeVar("T", bound=BaseModel)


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
        timeout: segundos por tentativa; estourou, tenta de novo. Vazio usa o
            padrao do sdk e nao tenta de novo.

    Returns:
        saida validada.

    Raises:
        SaidaInvalidaError: nenhuma tentativa passou no schema.
        LLMIndisponivelError: o provedor falhou de forma passageira ou estourou
            o timeout em todas as tentativas.
    """
    modelo = modelo or os.environ["LLM_MODELO"]
    limite = {} if timeout is None else {"timeout": timeout}
    erro: Exception | None = None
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
                **limite,
            )
        except APITimeoutError as e:
            # o gemini as vezes trava dezenas de segundos; outra chamada volta em ~1 s
            if not limite:
                raise LLMIndisponivelError(f"{tarefa}: provedor indisponivel") from e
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
            return schema.model_validate_json(resposta.output_text or "")
        except ValidationError as e:
            erro = e
    if isinstance(erro, APITimeoutError):
        raise LLMIndisponivelError(f"{tarefa}: timeout em {TENTATIVAS} tentativas")
    raise SaidaInvalidaError(
        f"{tarefa}: saida invalida em {TENTATIVAS} tentativas"
    ) from erro


def _eventos(tarefa: str, **kwargs: Any) -> Iterator[Any]:  # noqa: ANN401
    """eventos do stream do provedor, com o erro passageiro traduzido.

    Yields:
        eventos do sdk, em ordem.

    Raises:
        LLMIndisponivelError: o provedor falhou de forma passageira.
    """
    try:
        # o with fecha a conexao se o estudante sair no meio
        with _cliente().interactions.create(
            stream=True, store=False, timeout=TIMEOUT_STREAM, **kwargs
        ) as eventos:
            yield from eventos
    except ERROS_PASSAGEIROS as e:
        raise LLMIndisponivelError(f"{tarefa}: provedor indisponivel") from e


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
