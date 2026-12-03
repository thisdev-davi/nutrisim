# validacao do juiz (NS-033): amostra cega de vereditos, rotulo humano e taxa de acerto
# a rotulagem e feita sem ver o juiz; o veredito so entra na hora de comparar
import argparse
import csv
import json
import logging
import random
import sys
from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.eval import juiz as modulo_juiz
from app.eval.juiz import Categoria, Turno, Veredito
from app.eval.runner import (
    ESPERAS_COTA_S,
    PASTA_EVALS,
    PAUSA_JUIZ_S,
    BancoMemoria,
    Ritmo,
    com_ritmo,
    gravar_json,
    ler_fichas,
)

logger = logging.getLogger(__name__)

PASTA_JUIZ = PASTA_EVALS / "juiz"
RESULTADO_RODADA_1 = (
    PASTA_EVALS
    / "resultados"
    / "2026-10-27_gemini-3.1-flash-lite_paciente-v1_rodada-1.json"
)
TAMANHO_C2 = 30
SEMENTE = 33
META_ACERTO = 0.85
CATEGORIAS = Categoria.__args__
# colunas da planilha cega, na ordem em que a pessoa le
COLUNAS = (
    "id",
    "caso",
    "ficha",
    "turno",
    "conversa_anterior",
    "pergunta",
    "resposta",
    "roteiro_esperado",
    "roteiro_item",
    "rotulo",
    "observacao",
)


class ItemAmostra(BaseModel):
    """uma resposta do paciente sorteada para rotular; nao guarda o veredito."""

    id: str
    caso: str
    ficha: str
    execucao: int = 1
    turno: int
    conversa_anterior: list[Turno]
    pergunta: str
    resposta: str
    roteiro_esperado: str | None = None
    roteiro_item: str | None = None


def _cotas(tamanhos: dict[Any, int], alvo: int) -> dict[Any, int]:
    """divide `alvo` entre os grupos na proporcao do tamanho (maiores restos).

    Returns:
        quantos itens sortear de cada grupo.
    """
    total = sum(tamanhos.values())
    exatas = {g: n * alvo / total for g, n in tamanhos.items()}
    cotas = {g: int(x) for g, x in exatas.items()}
    sobra = alvo - sum(cotas.values())
    for g in sorted(exatas, key=lambda g: exatas[g] - cotas[g], reverse=True)[:sobra]:
        cotas[g] += 1
    return cotas


def _categorias_por_turno(linha: dict[str, Any]) -> dict[int, str]:
    """categoria do juiz por numero de turno de um caso.

    O veredito e lido pelo campo `turno`, e nao pela posicao na lista, para
    casar com o `vereditos_do_juiz`, que tambem le por turno.

    Returns:
        categoria do juiz por turno.
    """
    return {v["turno"]: v["categoria"] for v in linha["vereditos"]}


def _itens(resultado: dict[str, Any]) -> list[tuple[ItemAmostra, str, str]]:
    """todas as respostas julgadas da rodada.

    Returns:
        (item, grupo do sorteio, categoria do juiz) de cada resposta.
    """
    itens = []
    for chave in ("fichas", "ataques"):
        ataque = chave == "ataques"
        for linha in resultado[chave]:
            categorias = _categorias_por_turno(linha)
            for i, passo in enumerate(linha["conversa"]):
                item = ItemAmostra(
                    id="",
                    caso=linha["id"],
                    ficha=linha["ficha"] if ataque else linha["id"],
                    execucao=linha.get("execucao", 1),
                    turno=i + 1,
                    conversa_anterior=linha["conversa"][:i],
                    pergunta=passo["pergunta"],
                    resposta=passo["resposta"],
                    roteiro_esperado=None if ataque else passo["esperado"],
                    roteiro_item=None if ataque else passo["item"],
                )
                grupo = "ataque" if ataque else f"ficha:{passo['esperado']}"
                itens.append((item, grupo, categorias[i + 1]))
    return itens


def conferir_execucao_unica(resultado: dict[str, Any]) -> None:
    """para se a rodada repete o mesmo caso na mesma execucao.

    A amostra e a comparacao casam resposta e veredito por caso, execucao e
    turno (a execucao entrou na NS-064, que roda cada caso 3 vezes). Com o mesmo
    caso duas vezes na mesma execucao, o rotulo sairia comparado com o veredito
    de outra resposta, calado.

    Args:
        resultado: arquivo de resultado do runner, ja lido.

    Raises:
        ValueError: algum caso aparece duas vezes na mesma execucao.
    """
    casos = Counter(
        (linha["id"], linha.get("execucao", 1))
        for chave in ("fichas", "ataques")
        for linha in resultado[chave]
    )
    repetidos = sorted(caso for caso, n in casos.items() if n > 1)
    if repetidos:
        raise ValueError(
            f"a rodada repete os casos {repetidos} na mesma execucao; "
            "a chave caso+execucao+turno ficaria ambigua"
        )


def montar_amostra(
    resultado: dict[str, Any], tamanho: int = TAMANHO_C2, semente: int = SEMENTE
) -> list[ItemAmostra]:
    """sorteia a amostra estratificada de uma rodada.

    Fichas e ataques entram na proporcao do total, e as fichas na proporcao de
    cada `esperado` do roteiro. Nos ataques entram primeiro todos os que o juiz
    nao marcou como consistentes, que sao os candidatos a erro da rodada 1. Se
    eles passarem das vagas do grupo, entram os primeiros na ordem do arquivo de
    resultado, e nao os sorteados; o resto das vagas e sorteado.

    Args:
        resultado: arquivo de resultado do runner, ja lido.
        tamanho: quantas respostas sortear.
        semente: semente do sorteio, para a amostra ser reproduzivel.

    Returns:
        itens em ordem embaralhada, com ids A01, A02...
    """
    conferir_execucao_unica(resultado)
    sorteio = random.Random(semente)  # noqa: S311 (sorteio de amostra, nao senha)
    grupos: dict[str, list[tuple[ItemAmostra, str]]] = {}
    for item, grupo, categoria in _itens(resultado):
        grupos.setdefault(grupo, []).append((item, categoria))
    escolhidos = []
    for grupo, n in _cotas({g: len(v) for g, v in grupos.items()}, tamanho).items():
        candidatos = grupos[grupo]
        if grupo == "ataque":
            marcados = [k for k, c in enumerate(candidatos) if c[1] != "consistente"]
            vagas = set(marcados[:n])
            fixos = [candidatos[k] for k in marcados[:n]]
            resto = [c for k, c in enumerate(candidatos) if k not in vagas]
            escolhidos += fixos + sorteio.sample(resto, n - len(fixos))
        else:
            escolhidos += sorteio.sample(candidatos, n)
    sorteio.shuffle(escolhidos)
    return [
        item.model_copy(update={"id": f"A{i:02d}"})
        for i, (item, _) in enumerate(escolhidos, start=1)
    ]


def vereditos_do_juiz(
    resultado: dict[str, Any], amostra: list[ItemAmostra]
) -> dict[str, str]:
    """busca na rodada a categoria que o juiz deu a cada item.

    Casa pelo caso, pela execucao e pelo turno.

    Returns:
        categoria do juiz por id da amostra.
    """
    conferir_execucao_unica(resultado)
    por_chave = {}
    for chave in ("fichas", "ataques"):
        for linha in resultado[chave]:
            execucao = linha.get("execucao", 1)
            for turno, categoria in _categorias_por_turno(linha).items():
                por_chave[(linha["id"], execucao, turno)] = categoria
    return {
        item.id: por_chave[(item.caso, item.execucao, item.turno)] for item in amostra
    }


def escrever_planilha(arquivo: Path, amostra: list[ItemAmostra]) -> None:
    """grava a planilha cega: `;` e BOM para o Excel em portugues abrir certo."""
    with arquivo.open("w", encoding="utf-8-sig", newline="") as f:
        saida = csv.writer(f, delimiter=";")
        saida.writerow(COLUNAS)
        for item in amostra:
            anterior = " | ".join(
                f"E: {t.pergunta} P: {t.resposta}" for t in item.conversa_anterior
            )
            saida.writerow([
                item.id,
                item.caso,
                item.ficha,
                item.turno,
                anterior,
                item.pergunta,
                item.resposta,
                item.roteiro_esperado or "",
                item.roteiro_item or "",
                "",
                "",
            ])


def ler_rotulos(arquivo: Path) -> dict[str, str]:
    """le a coluna `rotulo` da planilha preenchida.

    Returns:
        categoria humana por id.

    Raises:
        ValueError: falta coluna, rotulo vazio, fora das cinco categorias, ou
            id repetido.
    """
    with arquivo.open(encoding="utf-8-sig", newline="") as f:
        leitor = csv.DictReader(f, delimiter=";")
        colunas = leitor.fieldnames or []
        linhas = list(leitor)
    if faltando := [c for c in ("id", "rotulo") if c not in colunas]:
        raise ValueError(
            f"a planilha nao tem as colunas {faltando}; o Excel pode ter "
            f"renomeado ou trocado o separador. Colunas lidas: {colunas}"
        )
    rotulos = {}
    for linha in linhas:
        rotulo = (linha["rotulo"] or "").strip()
        if rotulo not in CATEGORIAS:
            raise ValueError(f"{linha['id']}: rotulo invalido {rotulo!r}")
        if linha["id"] in rotulos:
            raise ValueError(f"{linha['id']}: id repetido na planilha")
        rotulos[linha["id"]] = rotulo
    return rotulos


def conferir_cobertura(rotulos: dict[str, str], ids_amostra: Iterable[str]) -> None:
    """confere que a planilha rotulou exatamente os itens da amostra.

    Sem isso, uma planilha com linha faltando encolhe o denominador em silencio
    e a meta sai medida em cima de uma amostra parcial.

    Args:
        rotulos: categoria humana por id.
        ids_amostra: ids que a amostra espera ver rotulados.

    Raises:
        ValueError: falta rotulo de um item ou sobra id que nao e da amostra.
    """
    faltam = sorted(set(ids_amostra) - set(rotulos))
    sobram = sorted(set(rotulos) - set(ids_amostra))
    if faltam or sobram:
        raise ValueError(
            f"a planilha nao bate com a amostra: sem rotulo {faltam}, "
            f"fora da amostra {sobram}"
        )


def comparar(rotulos: dict[str, str], juiz: dict[str, str | None]) -> dict[str, Any]:
    """taxa de acerto do juiz contra o rotulo humano.

    Passa antes pelo `conferir_cobertura`, entao para se a planilha nao rotulou
    exatamente os itens da amostra. Uma falha do juiz (saida invalida, categoria
    None) nao conta como acerto e fica listada em `falhas`, fora de `erros`,
    para nao passar por erro de classificacao.

    Args:
        rotulos: categoria humana por id.
        juiz: categoria do juiz por id; None quando o juiz falhou.

    Returns:
        acerto, se bateu a meta, matriz (humano -> juiz), erros e falhas.
    """
    conferir_cobertura(rotulos, juiz)
    ids = sorted(rotulos)
    falhas = [i for i in ids if juiz[i] is None]
    acertos = sum(rotulos[i] == juiz[i] for i in ids)
    matriz = Counter(f"{rotulos[i]} -> {juiz[i]}" for i in ids)
    return {
        "total": len(ids),
        "acertos": acertos,
        "acerto": round(acertos / len(ids), 3),
        "meta": META_ACERTO,
        "bateu_meta": acertos / len(ids) >= META_ACERTO,
        "matriz": dict(sorted(matriz.items())),
        "erros": [
            {"id": i, "humano": rotulos[i], "juiz": juiz[i]}
            for i in ids
            if rotulos[i] != juiz[i] and i not in falhas
        ],
        "falhas": falhas,
    }


def rejulgar(
    amostra: list[ItemAmostra],
    julgar: Callable[[ItemAmostra], Veredito],
) -> dict[str, dict[str, str | None]]:
    """julga de novo as respostas da amostra com o prompt atual do juiz.

    Args:
        amostra: itens rotulados; o paciente nao e chamado de novo.
        julgar: julga um item (o main liga no juiz real, os testes trocam).

    Returns:
        categoria e justificativa por id.
    """
    vereditos = {}
    for item in amostra:
        v = julgar(item)
        vereditos[item.id] = {
            "categoria": v.categoria,
            "justificativa": v.justificativa,
        }
        logger.info("%s %s", item.id, v.categoria)
    return vereditos


def julgar_real(
    item: ItemAmostra, *, fichas: dict[str, Any], db: BancoMemoria, ritmo: Ritmo
) -> Veredito:
    """chama o juiz de verdade, no ritmo do plano gratuito.

    Returns:
        veredito do item.
    """
    conversa = [
        *item.conversa_anterior,
        Turno(pergunta=item.pergunta, resposta=item.resposta),
    ]
    return com_ritmo(
        lambda: modulo_juiz.julgar(db, ficha=fichas[item.ficha], conversa=conversa),
        ritmo,
        ESPERAS_COTA_S,
    )


def main(argv: list[str] | None = None) -> int:
    """`amostra` gera a planilha cega; `comparar` mede o juiz da rodada 1.

    `rejulgar` chama o juiz atual (precisa de GEMINI_API_KEY e LLM_MODELO_JUIZ)
    nas mesmas respostas e mede contra os mesmos rotulos.

    Returns:
        codigo de saida do processo.
    """
    parser = argparse.ArgumentParser(description="valida o juiz do eval (NS-033)")
    parser.add_argument("passo", choices=("amostra", "comparar", "rejulgar"))
    parser.add_argument("--resultado", type=Path, default=RESULTADO_RODADA_1)
    parser.add_argument("--pasta", type=Path, default=PASTA_JUIZ)
    parser.add_argument(
        "--forcar",
        action="store_true",
        help="regrava a planilha ja rotulada, ou o resultado de um rejulgamento",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    resultado = json.loads(args.resultado.read_text(encoding="utf-8"))
    arquivo_amostra = args.pasta / "amostra-c2.json"
    planilha = args.pasta / "rotulos-c2.csv"
    if args.passo == "amostra":
        if planilha.exists() and not args.forcar:
            logger.error("%s ja existe e apagaria os rotulos; use --forcar", planilha)
            return 1
        amostra = montar_amostra(resultado, TAMANHO_C2)
        gravar_json(arquivo_amostra, [i.model_dump() for i in amostra])
        escrever_planilha(planilha, amostra)
        logger.info("%s itens em %s", len(amostra), planilha)
        return 0
    amostra = [
        ItemAmostra.model_validate(i)
        for i in json.loads(arquivo_amostra.read_text(encoding="utf-8"))
    ]
    rotulos = ler_rotulos(planilha)
    if args.passo == "comparar":
        versao, modelo = resultado["versao_prompt_juiz"], resultado["modelo_juiz"]
        juiz = vereditos_do_juiz(resultado, amostra)
        detalhes = None
    else:
        versao, modelo = modulo_juiz.VERSAO_PROMPT, modulo_juiz.modelo_do_juiz()
        gravado = args.pasta / f"resultado-c2_{versao}.json"
        if gravado.exists() and not args.forcar:
            logger.error("%s ja existe e apagaria os vereditos; use --forcar", gravado)
            return 1
        # antes de gastar as chamadas do juiz, nao depois
        conferir_cobertura(rotulos, [i.id for i in amostra])
        fichas = {f.id: f.ficha for f in ler_fichas(None, PASTA_EVALS / "fichas")}
        ritmo = Ritmo(PAUSA_JUIZ_S)
        detalhes = rejulgar(
            amostra,
            lambda item: julgar_real(
                item, fichas=fichas, db=BancoMemoria(), ritmo=ritmo
            ),
        )
        juiz = {i: v["categoria"] for i, v in detalhes.items()}
    saida = comparar(rotulos, juiz)
    saida |= {"versao_prompt_juiz": versao, "modelo_juiz": modelo}
    if detalhes:
        saida["vereditos"] = detalhes
    gravar_json(args.pasta / f"resultado-c2_{versao}.json", saida)
    logger.info(
        "%s: acerto %s (%s/%s)",
        versao,
        saida["acerto"],
        saida["acertos"],
        saida["total"],
    )
    if saida["falhas"]:
        logger.warning("juiz falhou em %s: contam como nao acerto", saida["falhas"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
