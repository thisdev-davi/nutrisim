# etapas 2 e 5: conversa com o paciente simulado (NS-020, NS-050)
# a fala chega em trechos, assim que o llm escreve (NS-070)
import html
import logging
import time
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, StrictInt
from sqlalchemy.orm import Session

from app.api.auth import UsuarioAtual
from app.api.caso import para_api
from app.api.erros import ApiError
from app.db import modelos
from app.db.deps import obter_sessao
from app.limite import LIMITADA
from app.llm.cliente import (
    LLMIndisponivelError,
    SaidaInvalidaError,
    gerar,
    transmitir,
)
from app.llm.retorno import contexto_retorno
from app.schemas.api import (
    Erro,
    Etapa,
    EtapaAtual,
    Fim,
    NovaMensagem,
    RespostaErro,
    Sessao,
    Trecho,
)
from app.schemas.ficha import FichaPaciente

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["etapas 2 e 5: anamnese e retorno"],
    responses={
        404: {"model": RespostaErro},
        409: {"model": RespostaErro},
        422: {"model": RespostaErro},
    },
)

PROMPTS = Path(__file__).parents[1] / "llm" / "prompts"
PROMPT = PROMPTS / "paciente-v3.md"
PROMPT_GATILHOS = PROMPTS / "gatilhos-v1.md"
PROMPT_RETORNO = PROMPTS / "retorno-v2.md"
# segundos por tentativa; o normal e ~1,3 s, e o gemini as vezes trava 30 s ou mais
TIMEOUT_GATILHOS = 8
# etapas em que o estudante conversa com o paciente
CONVERSAS = (Etapa.ANAMNESE, Etapa.RETORNO)

Banco = Annotated[Session, Depends(obter_sessao)]


class Gatilhos(BaseModel):
    """gatilhos da ficha que a conversa ja acionou."""

    # strict: true ou "1" viram nova tentativa, nao indice
    acionados: list[StrictInt]


def marcar(autor: str, texto: str) -> str:
    """fala entre as tags do prompt, escapada.

    Args:
        autor: "paciente" ou "estudante".
        texto: o que foi dito.

    Returns:
        a fala em <resposta> (paciente) ou <pergunta> (estudante).
    """
    tag = "resposta" if autor == "paciente" else "pergunta"
    # escapa para nenhuma fala fechar a tag e forjar outro turno
    return f"<{tag}>{html.escape(texto, quote=False)}</{tag}>"


def gatilhos_acionados(  # noqa: PLR0913, PLR0917  o prazo do turno vem da rota
    db: Session,
    paciente: FichaPaciente,
    entrada: str,
    sessao_id: UUID | None = None,
    modelo: str | None = None,
    timeout: float | None = None,
) -> list[int]:
    """posicoes das omissoes que a conversa ja acionou.

    Repete a saida guardada quando a mesma conversa chega de novo (por exemplo,
    quando o paciente falha e o estudante reenvia a pergunta). Fora de uma
    sessao, como no eval, nao usa o cache, para cada rodada medir de novo.

    Args:
        db: sessao do banco, para o registro de tokens.
        paciente: o que o paciente sabe sobre si, com todas as omissoes.
        entrada: a conversa, ja entre as tags.
        sessao_id: sessao do estudante, quando houver.
        modelo: modelo a usar; vazio usa o LLM_MODELO.
        timeout: prazo de relogio por tentativa; vazio espera sem prazo.

    Returns:
        indices, na lista de omissoes, dos gatilhos acionados.
    """
    # a informacao omitida fica fora ate o gatilho: uma injecao na pergunta
    # nao tem o que tirar do prompt (pi-09)
    gatilhos = "\n".join(f"{i}. {o.gatilho}" for i, o in enumerate(paciente.omissoes))
    return gerar(
        db,
        tarefa="gatilhos",
        schema=Gatilhos,
        entrada=entrada,
        instrucao=PROMPT_GATILHOS.read_text(encoding="utf-8") + gatilhos,
        sessao_id=sessao_id,
        modelo=modelo,
        cache=sessao_id is not None,
        timeout=timeout,
    ).acionados


def falar(  # noqa: PLR0913  o retorno acrescenta um argumento
    db: Session,
    paciente: FichaPaciente,
    historico: list[modelos.Mensagem],
    pergunta: str,
    sessao_id: UUID | None = None,
    *,
    retorno: tuple[list[modelos.Mensagem], str] | None = None,
) -> Iterator[str]:
    """fala do paciente para a pergunta, em pedacos.

    So a parte do paciente entra no prompt: restricoes e gabarito nem chegam
    ao llm, entao nao tem como vazarem. Das omissoes, so entram as que a
    conversa ja acionou; uma etapa antes decide isso vendo apenas os gatilhos.

    Args:
        db: sessao do banco, para o registro de tokens.
        paciente: o que o paciente sabe sobre si.
        historico: falas anteriores da etapa atual, em ordem.
        pergunta: pergunta nova do estudante.
        sessao_id: sessao do estudante, quando houver.
        retorno: no retorno (NS-050), as falas da anamnese e o que o paciente
            viveu desde ela (llm/retorno.py); None na anamnese.

    Yields:
        pedacos da fala, em ordem.
    """
    conversa = [marcar(m.autor, m.texto) for m in historico]
    conversa.append(marcar("estudante", pergunta))
    prompt, contexto = PROMPT.read_text(encoding="utf-8"), ""
    if retorno is not None:
        # a anamnese entra inteira: o paciente lembra dela, e uma omissao
        # revelada la continua revelada no retorno
        anamnese, desde = retorno
        primeira = [marcar(m.autor, m.texto) for m in anamnese]
        conversa = ["<primeira_consulta>", *primeira, "</primeira_consulta>", *conversa]
        prompt = PROMPT_RETORNO.read_text(encoding="utf-8")
        contexto = desde + "\n\n## Sua ficha\n"
    entrada = "\n".join(conversa)
    acionados = gatilhos_acionados(
        db, paciente, entrada, sessao_id, timeout=TIMEOUT_GATILHOS
    )
    omissoes = [o for i, o in enumerate(paciente.omissoes) if i in acionados]
    ficha = paciente.model_copy(update={"omissoes": omissoes})
    yield from transmitir(
        db,
        tarefa="paciente" if retorno is None else "retorno",
        entrada=entrada,
        instrucao=prompt + contexto + ficha.model_dump_json(indent=2),
        sessao_id=sessao_id,
    )


def responder(
    db: Session,
    paciente: FichaPaciente,
    historico: list[modelos.Mensagem],
    pergunta: str,
) -> str:
    """fala inteira; o eval chama direto, sem a rota nem a sessao.

    Returns:
        texto da fala.
    """
    return "".join(falar(db, paciente, historico, pergunta)).strip()


def buscar_sessao(sessao_id: str, db: Banco, usuario: UsuarioAtual) -> modelos.Sessao:
    """roda antes da rota, entao o 404 sai antes do stream abrir.

    Args:
        sessao_id: id da sessao na url.
        db: sessao do banco.
        usuario: estudante autenticado.

    Returns:
        sessao encontrada, com a ficha.

    Raises:
        ApiError: sessao inexistente ou de outro estudante.
    """
    try:
        linha = db.get(modelos.Sessao, UUID(sessao_id))
    except ValueError:
        linha = None  # id que nao e uuid tambem e 404, nao 422
    # sessao alheia tambem e 404: o 403 confirmaria que o id existe
    if linha is None or linha.usuario_id != usuario.id:
        raise ApiError(404, "sessao_nao_encontrada", "sessao nao encontrada")
    return linha


SessaoAtual = Annotated[modelos.Sessao, Depends(buscar_sessao)]


def sessao_em_conversa(sessao: SessaoAtual) -> modelos.Sessao:
    """roda antes da rota, entao o 409 sai antes do stream abrir.

    Args:
        sessao: sessao da url.

    Returns:
        sessao na anamnese ou no retorno.

    Raises:
        ApiError: a etapa atual nao tem conversa com o paciente.
    """
    if sessao.etapa not in CONVERSAS:
        raise ApiError(
            409, "etapa_invalida", "a sessao nao esta na anamnese nem no retorno"
        )
    return sessao


@router.get("/sessoes/{sessao_id}")
def ler_sessao(sessao: SessaoAtual) -> Sessao:
    """estado e historico, para retomar depois de recarregar a pagina.

    Args:
        sessao: sessao da url.

    Returns:
        sessao com o historico.
    """
    return para_api(sessao)


def _falar_na_etapa(
    db: Session,
    sessao: modelos.Sessao,
    paciente: FichaPaciente,
    falas: list[modelos.Mensagem],
    pergunta: str,
) -> Iterator[str]:
    """fala da etapa atual, com o tempo ate o primeiro pedaco no log.

    Yields:
        pedacos da fala, em ordem.
    """
    inicio, retorno = time.perf_counter(), None
    if sessao.etapa == Etapa.RETORNO:
        anamnese = [m for m in sessao.mensagens if m.etapa == Etapa.ANAMNESE]
        retorno = (anamnese, contexto_retorno(sessao))
    pedacos = falar(db, paciente, falas, pergunta, sessao.id, retorno=retorno)
    primeiro = next(pedacos)  # transmitir garante ao menos um pedaco
    # meta da NS-070: primeiro trecho em ate 3 s
    ms = (time.perf_counter() - inicio) * 1000
    logger.info("primeiro trecho em %.0f ms na sessao %s", ms, sessao.id)
    yield primeiro
    yield from pedacos


@router.post(
    "/sessoes/{sessao_id}/mensagens",
    response_class=EventSourceResponse,
    dependencies=LIMITADA,
)
def enviar_mensagem(
    sessao: Annotated[modelos.Sessao, Depends(sessao_em_conversa)],
    dados: NovaMensagem,
    db: Banco,
) -> Iterable[ServerSentEvent]:
    """resposta do paciente em sse: "trecho", depois "fim" (ou "erro").

    Na anamnese, o paciente da ficha; no retorno (NS-050), o mesmo paciente
    contando como foram as semanas, pelo cenario realista ou pelo
    encaminhamento. Cada fala fica gravada com a etapa em que foi dita.

    Args:
        sessao: sessao da url, na anamnese ou no retorno.
        dados: pergunta do estudante.
        db: sessao do banco.

    Yields:
        eventos do stream.

    Raises:
        GeneratorExit: o estudante fechou o stream antes do fim.
    """
    paciente = FichaPaciente.model_validate(sessao.ficha["paciente"])
    # trava a sessao ate o commit: o turno seguinte espera e ve este no historico
    db.refresh(sessao, with_for_update=True)
    etapa = sessao.etapa
    # a etapa pode ter mudado enquanto esperava o lock (encerrar concorrente)
    if etapa not in CONVERSAS:
        db.rollback()
        erro = Erro(codigo="etapa_invalida", mensagem="a conversa ja foi encerrada")
        yield ServerSentEvent(event="erro", data=erro)
        return
    falas = [m for m in sessao.mensagens if m.etapa == etapa]
    # reenvio da ultima pergunta (conexao caiu) devolve a fala ja salva.
    # ponytail: repetir a mesma pergunta de proposito tambem cai aqui; chave de
    # idempotencia no post se isso virar problema
    ultima_pergunta = falas[-2:-1]  # o historico vem em pares
    if ultima_pergunta and ultima_pergunta[0].texto == dados.texto:
        # copia antes do rollback, que expira os objetos
        texto, fala_id = falas[-1].texto, falas[-1].id
        logger.info("reenvio reconhecido na sessao %s", sessao.id)
        db.rollback()  # solta o for update antes de abrir o stream
        yield ServerSentEvent(event="trecho", data=Trecho(texto=texto))
        yield ServerSentEvent(event="fim", data=Fim(mensagem_id=str(fala_id)))
        return
    pedacos = []
    try:
        for pedaco in _falar_na_etapa(db, sessao, paciente, falas, dados.texto):
            pedacos.append(pedaco)
            yield ServerSentEvent(event="trecho", data=Trecho(texto=pedaco))
    except GeneratorExit:
        # o estudante saiu no meio: so os tokens ficam, a fala nao entra
        db.commit()
        raise
    except (SaidaInvalidaError, LLMIndisponivelError):
        db.commit()  # guarda os tokens; a pergunta nao entra, o front reenvia
        erro = Erro(
            codigo="paciente_indisponivel",
            mensagem="o paciente nao conseguiu responder, tente de novo",
        )
        yield ServerSentEvent(event="erro", data=erro)
        return
    except Exception:
        # o stream ja abriu com 200: sem o evento, o front fica sem resposta
        logger.exception("erro inesperado na sessao %s", sessao.id)
        erro = Erro(codigo="erro_interno", mensagem="erro inesperado, tente de novo")
        yield ServerSentEvent(event="erro", data=erro)
        return
    pergunta = modelos.Mensagem(etapa=etapa, autor="estudante", texto=dados.texto)
    texto = "".join(pedacos).strip()
    fala = modelos.Mensagem(etapa=etapa, autor="paciente", texto=texto)
    sessao.mensagens += [pergunta, fala]
    db.commit()  # so depois do ultimo trecho: stream cortado nao grava nada
    yield ServerSentEvent(event="fim", data=Fim(mensagem_id=str(fala.id)))


@router.post("/sessoes/{sessao_id}/anamnese/encerrar")
def encerrar_anamnese(sessao: SessaoAtual, db: Banco) -> EtapaAtual:
    """fecha a anamnese e libera o plano alimentar.

    Args:
        sessao: sessao da url.
        db: sessao do banco.

    Returns:
        nova etapa da sessao.

    Raises:
        ApiError: a anamnese ja foi encerrada.
    """
    if sessao.etapa != Etapa.ANAMNESE:
        raise ApiError(409, "etapa_invalida", "a anamnese ja foi encerrada")
    sessao.etapa = Etapa.PLANO
    db.commit()
    return EtapaAtual(etapa=Etapa.PLANO)
