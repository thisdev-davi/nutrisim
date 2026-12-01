# etapa 5: avaliacao por rubrica (NS-051)
# o llm so escolhe o nivel de cada criterio e acha as omissoes reveladas;
# os pontos, a nota e o percentual de descobertas saem das contas daqui
import html
import json
from pathlib import Path

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.plano import calcular
from app.db import modelos
from app.llm import cliente, rubricas
from app.schemas.api import (
    Avaliacao,
    CriterioAvaliado,
    Etapa,
    InformacaoOculta,
    NivelRubrica,
    NovoPlano,
)
from app.schemas.ficha import Ficha

VERSAO = "avaliacao-v1"
PROMPT = Path(__file__).with_name("prompts") / f"{VERSAO}.md"
TENTATIVAS = 2  # alem das do cliente: criterio ou omissao faltando na saida
# fracao do peso de cada nivel, como em content/rubricas/consulta.md
FRACAO = {
    NivelRubrica.INSUFICIENTE: 0,
    NivelRubrica.PARCIAL: 1 / 3,
    NivelRubrica.ADEQUADO: 2 / 3,
    NivelRubrica.EXCELENTE: 1,
}
# "informacoes omitidas descobertas": o nivel sai da contagem, nao do llm
CRITERIO_OMISSOES = 4


class NivelCriterio(BaseModel):
    """nivel que o llm deu a um criterio."""

    criterio: int
    nivel: NivelRubrica
    justificativa: str = Field(min_length=1)


class Achado(BaseModel):
    """se o paciente revelou uma omissao da ficha."""

    indice: int = Field(ge=0)
    descoberta: bool
    trecho: str = ""


class Saida(BaseModel):
    """o que o llm devolve: sem pontos, nota nem percentual."""

    criterios: list[NivelCriterio]
    descobertas: list[Achado]
    pontos_fortes: list[str]
    lacunas: list[str]


def _marcar(autor: str, texto: str) -> str:
    tag = "resposta" if autor == "paciente" else "pergunta"
    # escapa para nenhuma fala fechar a tag e forjar outro turno
    return f"<{tag}>{html.escape(texto, quote=False)}</{tag}>"


def _conversa(mensagens: list[modelos.Mensagem]) -> str:
    blocos = []
    for etapa, tag in (
        (Etapa.ANAMNESE, "primeira_consulta"),
        (Etapa.RETORNO, "retorno"),
    ):
        falas = [_marcar(m.autor, m.texto) for m in mensagens if m.etapa == etapa]
        blocos.append("\n".join([f"<{tag}>", *falas, f"</{tag}>"]))
    return "\n".join(blocos)


def _conduta(db: Session, sessao: modelos.Sessao, ficha: Ficha) -> tuple[str, str]:
    """conduta registrada, em texto para o prompt.

    Returns:
        (escolhida, texto): encaminhamento tem prioridade, como na ADR-006, e
        nele nao ha plano nem cenarios.

    Raises:
        ValueError: a sessao nao tem plano nem encaminhamento.
    """
    if sessao.encaminhamento is not None:
        motivo = html.escape(sessao.encaminhamento, quote=False)
        return "encaminhamento", (
            "O estudante encaminhou o paciente, sem plano alimentar nem cenarios.\n"
            f"<encaminhamento>{motivo}</encaminhamento>"
        )
    if sessao.plano is None:
        raise ValueError("avaliacao sem plano nem encaminhamento")
    plano = calcular(db, ficha, NovoPlano.model_validate(sessao.plano))
    resumo = {
        "refeicoes": [
            {
                "nome": r.nome,
                "itens": [{"nome": i.nome, "gramas": i.gramas} for i in r.itens],
            }
            for r in plano.refeicoes
        ],
        "get_kcal": plano.get_kcal,
        "kcal_total": plano.total.valores.get("kcal"),
        "adequacao": {
            n: {"percentual": a.percentual, "classificacao": a.classificacao}
            for n, a in plano.adequacao.items()
        },
        "violacoes": [v.mensagem for v in plano.violacoes],
        "custo_diario_reais": plano.custo_diario_reais,
        "sem_preco": plano.sem_preco,
    }
    return "plano", "O estudante montou este plano (numeros do motor):\n" + json.dumps(
        resumo, ensure_ascii=False, indent=2
    )


def _citado(trecho: str, falas: list[str]) -> str | None:
    """trecho, se ele estiver numa fala do paciente; None se nao.

    Returns:
        trecho conferido ou None.
    """
    return trecho if trecho and any(trecho in f for f in falas) else None


def _nivel_omissoes(achadas: int, total: int) -> NivelRubrica:
    """criterio 4 da rubrica: nenhuma, menos da metade, metade ou mais, todas.

    Args:
        achadas: omissoes que o paciente revelou.
        total: omissoes da ficha.

    Returns:
        nivel do criterio.
    """
    if achadas == total:
        return NivelRubrica.EXCELENTE  # inclui o caso sem omissao
    if achadas == 0:
        return NivelRubrica.INSUFICIENTE
    if achadas * 2 < total:
        return NivelRubrica.PARCIAL
    return NivelRubrica.ADEQUADO


def _pedir(db: Session, sessao: modelos.Sessao, instrucao: str, entrada: str) -> Saida:
    """chama o llm ate a saida cobrir todos os criterios e todas as omissoes.

    Args:
        db: sessao do banco, para o registro de tokens.
        sessao: sessao avaliada.
        instrucao: prompt de sistema, com a rubrica e a ficha.
        entrada: conversa e conduta.

    Returns:
        saida completa do llm.

    Raises:
        SaidaInvalidaError: faltou criterio ou omissao nas novas tentativas.
    """
    ficha = Ficha.model_validate(sessao.ficha)
    esperados = {
        c.numero for c in rubricas.criterios(rubricas.carregar(sessao.perfil_id))
    }
    for _ in range(TENTATIVAS):
        saida = cliente.gerar(
            db,
            tarefa="avaliacao",
            schema=Saida,
            entrada=entrada,
            instrucao=instrucao,
            sessao_id=sessao.id,
        )
        numeros = sorted(c.criterio for c in saida.criterios)
        indices = sorted(a.indice for a in saida.descobertas)
        if numeros == sorted(esperados) and indices == list(
            range(len(ficha.paciente.omissoes))
        ):
            return saida
    raise cliente.SaidaInvalidaError("avaliacao: criterio ou omissao faltando")


def _pontuar(
    criterios: list[rubricas.Criterio], saida: Saida, omissoes: list
) -> list[CriterioAvaliado]:
    """pontos de cada criterio: peso x fracao do nivel; o criterio 4 sai da contagem.

    Args:
        criterios: criterios da rubrica do caso.
        saida: niveis que o llm deu e omissoes que achou reveladas.
        omissoes: omissoes da ficha.

    Returns:
        criterios avaliados, com pontos sem arredondar.
    """
    niveis = {c.criterio: (c.nivel, c.justificativa) for c in saida.criterios}
    achadas = sum(a.descoberta for a in saida.descobertas)
    niveis[CRITERIO_OMISSOES] = (
        _nivel_omissoes(achadas, len(omissoes)),
        f"Você descobriu {achadas} de {len(omissoes)} informações ocultas do caso."
        if omissoes
        else "O caso não tinha informações ocultas.",
    )
    return [
        CriterioAvaliado(
            criterio=c.numero,
            nome=c.nome,
            peso=c.peso,
            nivel=niveis[c.numero][0],
            pontos=c.peso * FRACAO[niveis[c.numero][0]],
            justificativa=niveis[c.numero][1],
        )
        for c in criterios
    ]


def _instrucao(
    ficha: Ficha, arquivos: list[rubricas.Arquivo], criterios: list[rubricas.Criterio]
) -> str:
    """prompt de sistema: instrucoes, rubrica e roteiros do perfil, ficha oculta.

    Args:
        ficha: ficha completa do caso, com o gabarito.
        arquivos: rubricas e roteiros filtrados pelo perfil.
        criterios: criterios que o llm precisa devolver.

    Returns:
        texto da instrucao.
    """
    material = "\n\n".join(f"### {a.pasta}/{a.nome}\n\n{a.corpo}" for a in arquivos)
    numeros = ", ".join(str(c.numero) for c in criterios)
    return (
        PROMPT.read_text(encoding="utf-8")
        + f"\n\n## Rubrica e roteiros do perfil\n\n{material}"
        + f"\n\n## Ficha oculta do caso\n\n{ficha.model_dump_json(indent=2)}"
        + f"\n\n## Critérios a devolver\n\n{numeros}"
    )


def avaliar(db: Session, sessao: modelos.Sessao) -> Avaliacao:
    """corrige a consulta pela rubrica do perfil do caso.

    So este prompt recebe o gabarito da ficha. O contexto vem de content/,
    filtrado pelo perfil: a rubrica da conduta e a que o `perfis` do arquivo
    inclui (plano ou encaminhamento). Levanta SaidaInvalidaError se o llm nao
    devolver a avaliacao completa, LLMIndisponivelError se o provedor falhar e
    ValueError se a sessao nao tiver conduta ou rubrica.

    Args:
        db: sessao do banco, para o registro de tokens e o calculo do plano.
        sessao: sessao no retorno, com ficha, conversa e conduta.

    Returns:
        feedback com a nota por criterio e a nota final.
    """
    ficha = Ficha.model_validate(sessao.ficha)
    arquivos = rubricas.carregar(sessao.perfil_id)
    criterios = rubricas.criterios(arquivos)
    escolhida, texto_conduta = _conduta(db, sessao, ficha)
    instrucao = _instrucao(ficha, arquivos, criterios)
    entrada = f"{_conversa(sessao.mensagens)}\n<conduta>\n{texto_conduta}\n</conduta>"
    saida = _pedir(db, sessao, instrucao, entrada)

    omissoes = ficha.paciente.omissoes
    avaliados = _pontuar(criterios, saida, omissoes)
    nota = 100 * sum(c.pontos for c in avaliados) / sum(c.peso for c in avaliados)
    for c in avaliados:
        c.pontos = round(c.pontos, 2)  # arredonda so depois da soma
    achados = {a.indice: a for a in saida.descobertas}
    # so cita o trecho que o paciente disse de fato: o llm pode parafrasear
    falas = [m.texto for m in sessao.mensagens if m.autor == "paciente"]
    ocultas = [
        (
            achados[i].descoberta,
            InformacaoOculta(
                informacao=o.informacao, trecho=_citado(achados[i].trecho, falas)
            ),
        )
        for i, o in enumerate(omissoes)
    ]
    descobertas = [o for achada, o in ocultas if achada]
    return Avaliacao(
        nota=round(nota, 1),
        descobertas_pct=(
            round(100 * len(descobertas) / len(omissoes), 1) if omissoes else None
        ),
        conduta_esperada=ficha.gabarito.conduta_esperada,
        conduta_escolhida=escolhida,
        criterios=avaliados,
        pontos_fortes=saida.pontos_fortes,
        lacunas=saida.lacunas,
        descobertas=descobertas,
        nao_descobertas=[o for achada, o in ocultas if not achada],
        versao_prompt=VERSAO,
    )
