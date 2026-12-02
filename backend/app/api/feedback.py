# etapa 5: encerra o retorno e devolve o feedback da rubrica (NS-051)
import logging

from fastapi import APIRouter

from app.api.anamnese import Banco, SessaoAtual
from app.api.erros import ApiError
from app.limite import LIMITADA
from app.llm.avaliacao import avaliar
from app.llm.cliente import LLMIndisponivelError, SaidaInvalidaError
from app.schemas.api import Avaliacao, Etapa, RespostaErro

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["etapa 5: feedback"],
    responses={
        404: {"model": RespostaErro},
        409: {"model": RespostaErro},
        503: {"model": RespostaErro},
    },
)


# def e nao async: o llm bloqueia, entao roda no threadpool
@router.post("/sessoes/{sessao_id}/retorno/encerrar", dependencies=LIMITADA)
def encerrar_retorno(sessao: SessaoAtual, db: Banco) -> Avaliacao:
    """fecha o retorno, avalia pela rubrica e conclui a sessao.

    Na primeira chamada avalia; nas seguintes devolve a avaliacao salva.

    Args:
        sessao: sessao da url.
        db: sessao do banco.

    Returns:
        feedback com a nota por criterio e a nota final.

    Raises:
        ApiError: fora do retorno, ou o llm nao devolveu uma avaliacao valida.
    """
    if sessao.etapa == Etapa.FEEDBACK and sessao.avaliacao is not None:
        return Avaliacao.model_validate(sessao.avaliacao)
    if sessao.etapa != Etapa.RETORNO:
        raise ApiError(409, "etapa_invalida", "a sessao nao esta na etapa de retorno")
    db.commit()  # fecha a leitura: nada fica travado enquanto o llm responde
    try:
        avaliacao = avaliar(db, sessao)
    except Exception as e:
        db.commit()  # guarda os tokens gastos, ate num erro inesperado
        logger.exception("avaliacao nao gerada na sessao %s", sessao.id)
        if isinstance(e, SaidaInvalidaError | LLMIndisponivelError):
            raise ApiError(
                503,
                "avaliacao_nao_gerada",
                "nao foi possivel avaliar a consulta, tente de novo",
            ) from e
        raise
    # ponytail: duplo clique gasta tokens duas vezes; o lock so garante que a
    # avaliacao gravada e uma so
    db.refresh(sessao, with_for_update=True)
    if sessao.avaliacao is None:
        sessao.avaliacao = avaliacao.model_dump(mode="json")
        sessao.etapa = Etapa.FEEDBACK
    db.commit()
    return Avaliacao.model_validate(sessao.avaliacao)


@router.get("/sessoes/{sessao_id}/feedback")
def ler_feedback(sessao: SessaoAtual) -> Avaliacao:
    """feedback salvo, para reabrir a sessao concluida.

    Args:
        sessao: sessao da url.

    Returns:
        avaliacao gravada.

    Raises:
        ApiError: a sessao ainda nao foi avaliada.
    """
    if sessao.avaliacao is None:
        raise ApiError(
            404, "avaliacao_nao_encontrada", "a sessao ainda nao foi avaliada"
        )
    return Avaliacao.model_validate(sessao.avaliacao)
