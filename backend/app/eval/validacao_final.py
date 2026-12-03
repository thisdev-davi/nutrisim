# validacao final do juiz (NS-064): 50 respostas da rodada final, rotuladas pela
# equipe em duplas, sem ver o juiz; o rejulgamento repete para medir a variacao
import argparse
import json
import logging
import sys
from collections import Counter
from collections.abc import Sequence
from itertools import combinations
from pathlib import Path
from typing import Any

from app.eval import juiz as modulo_juiz
from app.eval.juiz import Veredito
from app.eval.runner import (
    PASTA_EVALS,
    PAUSA_JUIZ_S,
    BancoMemoria,
    Ritmo,
    gravar_json,
    ler_fichas,
)
from app.eval.validacao_juiz import (
    CATEGORIAS,
    PASTA_JUIZ,
    ItemAmostra,
    comparar,
    conferir_cobertura,
    escrever_planilha,
    julgar_real,
    ler_rotulos,
    montar_amostra,
    rejulgar,
    vereditos_do_juiz,
)

logger = logging.getLogger(__name__)

TAMANHO_FINAL = 50
SEMENTE_FINAL = 64
ROTULADORES = ("arthur", "davi", "mauro", "pedro")
REPETICOES = 3
DESEMPATE = "desempate"
ARQUIVO_AMOSTRA = "amostra-final.json"
ARQUIVO_RESULTADO = "resultado-final.json"


def distribuir(ids: Sequence[str], rotuladores: Sequence[str]) -> dict[str, list[str]]:
    """da cada item a uma dupla, girando entre todas as duplas possiveis.

    Com 4 pessoas ha 6 duplas; cada pessoa fica em 3 delas, entao cada uma
    rotula cerca de metade dos itens, e todo par de pessoas divide itens, o que
    permite medir a concordancia entre elas. Com uma pessoa so, ela rotula tudo.

    Returns:
        ids que cada rotulador recebe, na ordem da amostra.
    """
    duplas = list(combinations(rotuladores, 2)) or [tuple(rotuladores)]
    por_pessoa: dict[str, list[str]] = {r: [] for r in rotuladores}
    for k, item in enumerate(ids):
        for pessoa in duplas[k % len(duplas)]:
            por_pessoa[pessoa].append(item)
    return por_pessoa


def juntar_duplas(
    rotulos: dict[str, dict[str, str]], ids: Sequence[str]
) -> dict[str, tuple[str, str]]:
    """junta os dois rotulos de cada item.

    Args:
        rotulos: por rotulador, categoria por id.
        ids: ids da amostra.

    Returns:
        os dois rotulos de cada id.

    Raises:
        ValueError: algum id nao tem exatamente dois rotulos.
    """
    pares: dict[str, list[str]] = {i: [] for i in ids}
    for por_id in rotulos.values():
        for i, rotulo in por_id.items():
            if i not in pares:
                raise ValueError(f"{i}: rotulado, mas fora da amostra")
            pares[i].append(rotulo)
    por_item = min(2, len(rotulos))
    if errados := sorted(i for i, r in pares.items() if len(r) != por_item):
        raise ValueError(f"itens sem exatamente {por_item} rotulo(s): {errados}")
    # com um rotulador so, o par repete o rotulo e nunca diverge
    return {i: (r[0], r[-1]) for i, r in pares.items()}


def divergencias(pares: dict[str, tuple[str, str]]) -> list[str]:
    """ids em que a dupla discordou.

    Returns:
        ids, em ordem.
    """
    return sorted(i for i, (a, b) in pares.items() if a != b)


def rotulo_final(
    pares: dict[str, tuple[str, str]], desempate: dict[str, str]
) -> dict[str, str]:
    """rotulo de referencia: o da dupla quando concorda, senao o do desempate.

    O `conferir_cobertura` para se falta desempate de um item em que a dupla
    discordou, ou se o desempate traz um item em que ela concordou.

    Returns:
        categoria humana por id.
    """
    conferir_cobertura(desempate, divergencias(pares))
    return {i: desempate.get(i, a) for i, (a, _) in pares.items()}


def kappa_cohen(a: Sequence[str | None], b: Sequence[str | None]) -> float | None:
    """kappa de Cohen entre duas listas de categorias do mesmo tamanho.

    Desconta o acerto que viria por acaso: 0 e o acaso, 1 e concordancia
    perfeita. Uma falha do juiz (None) conta como uma categoria a mais, que
    nunca bate com o humano.

    Returns:
        o kappa, ou None quando o acaso ja explica tudo (as duas listas so tem
        a mesma categoria) e a conta divide por zero.
    """
    n = len(a)
    observado = sum(x == y for x, y in zip(a, b, strict=True)) / n
    conta_a, conta_b = Counter(a), Counter(b)
    acaso = sum(conta_a[c] * conta_b[c] for c in conta_a) / (n * n)
    if acaso == 1:
        return None
    return round((observado - acaso) / (1 - acaso), 3)


def concordancia_humana(
    rotulos: dict[str, dict[str, str]], pares: dict[str, tuple[str, str]]
) -> dict[str, Any]:
    """concordancia entre os rotuladores antes do desempate.

    O kappa geral usa o primeiro e o segundo rotulo de cada item como se fossem
    dois rotuladores, como o kappa de Fleiss faz com duas pessoas por item; por
    dupla, o kappa de Cohen usa so os itens que ela dividiu.

    Returns:
        acerto e kappa geral, e por dupla.
    """
    primeiro = [a for a, _ in pares.values()]
    segundo = [b for _, b in pares.values()]
    por_dupla = {}
    for x, y in combinations(sorted(rotulos), 2):
        comuns = sorted(set(rotulos[x]) & set(rotulos[y]))
        if not comuns:
            continue
        rx, ry = [rotulos[x][i] for i in comuns], [rotulos[y][i] for i in comuns]
        por_dupla[f"{x}+{y}"] = {
            "itens": len(comuns),
            "concordancia": round(
                sum(p == q for p, q in zip(rx, ry, strict=True)) / len(comuns), 3
            ),
            "kappa": kappa_cohen(rx, ry),
        }
    return {
        "itens": len(pares),
        "concordancia": round(1 - len(divergencias(pares)) / len(pares), 3),
        "kappa": kappa_cohen(primeiro, segundo),
        "por_dupla": por_dupla,
    }


def medir_juiz(humano: dict[str, str], juiz: dict[str, str | None]) -> dict[str, Any]:
    """o `comparar` da NS-033 mais o que a NS-033 recomendou medir.

    Mede o kappa, o acerto por categoria humana e o acerto do juiz trivial, que
    responde sempre `consistente`: um acerto alto que so empata com ele nao
    mostra que o juiz funciona.

    Returns:
        saida do `comparar` com `kappa`, `acerto_por_categoria` e
        `acerto_sempre_consistente`.
    """
    saida = comparar(humano, juiz)
    ids = sorted(humano)
    por_categoria = {}
    for categoria in CATEGORIAS:
        dela = [i for i in ids if humano[i] == categoria]
        if dela:
            certos = sum(juiz[i] == categoria for i in dela)
            por_categoria[categoria] = f"{certos}/{len(dela)}"
    trivial = sum(humano[i] == "consistente" for i in ids) / len(ids)
    return saida | {
        "kappa": kappa_cohen([humano[i] for i in ids], [juiz[i] for i in ids]),
        "acerto_por_categoria": por_categoria,
        "acerto_sempre_consistente": round(trivial, 3),
    }


def resumir_repeticoes(
    humano: dict[str, str], repeticoes: list[dict[str, str | None]]
) -> dict[str, Any]:
    """mede cada rejulgamento e quanto o juiz muda de uma vez para outra.

    Returns:
        acerto e kappa de cada repeticao, media, menor e maior acerto, e os
        itens em que o juiz nao deu a mesma categoria em todas.
    """
    medidas = [medir_juiz(humano, r) for r in repeticoes]
    acertos = [m["acerto"] for m in medidas]
    instaveis = sorted(i for i in humano if len({r[i] for r in repeticoes}) > 1)
    return {
        "repeticoes": len(repeticoes),
        "acerto_medio": round(sum(acertos) / len(acertos), 3),
        "acerto_menor": min(acertos),
        "acerto_maior": max(acertos),
        "itens_instaveis": instaveis,
        "por_repeticao": medidas,
    }


def _planilha(pasta: Path, nome: str) -> Path:
    return pasta / f"rotulos-final_{nome}.csv"


def _desempate(pasta: Path, pares: dict[str, tuple[str, str]]) -> dict[str, str] | None:
    """rotulo final, lendo a planilha do desempate se a dupla discordou.

    Returns:
        categoria humana por id, ou None se o desempate ainda nao existe.
    """
    if not divergencias(pares):
        return rotulo_final(pares, {})
    arquivo = _planilha(pasta, DESEMPATE)
    if not arquivo.exists():
        return None
    return rotulo_final(pares, ler_rotulos(arquivo))


def passo_amostra(resultado: Path, pasta: Path, rotuladores: list[str]) -> None:
    """sorteia as 50 respostas e grava uma planilha cega por pessoa."""
    rodada = json.loads(resultado.read_text(encoding="utf-8"))
    amostra = montar_amostra(rodada, TAMANHO_FINAL, SEMENTE_FINAL)
    itens = [i.model_dump() for i in amostra]
    gravar_json(pasta / ARQUIVO_AMOSTRA, {"resultado": resultado.name, "itens": itens})
    por_id = {i.id: i for i in amostra}
    for pessoa, ids in distribuir(list(por_id), rotuladores).items():
        escrever_planilha(_planilha(pasta, pessoa), [por_id[i] for i in ids])
        logger.info("%s: %s itens", pessoa, len(ids))


def ler_amostra(pasta: Path) -> tuple[str, list[ItemAmostra]]:
    """le a amostra gravada no passo `amostra`.

    Returns:
        nome do arquivo da rodada e os itens.
    """
    dados = json.loads((pasta / ARQUIVO_AMOSTRA).read_text(encoding="utf-8"))
    return dados["resultado"], [ItemAmostra.model_validate(i) for i in dados["itens"]]


def passo_rejulgar(
    amostra: list[ItemAmostra], humano: dict[str, str], repeticoes: int
) -> dict[str, Any]:
    """chama o juiz atual `repeticoes` vezes nas mesmas respostas.

    Returns:
        resumo das repeticoes, com os vereditos de cada uma.
    """
    fichas = {f.id: f.ficha for f in ler_fichas(None, PASTA_EVALS / "fichas")}
    ritmo = Ritmo(PAUSA_JUIZ_S)

    def julgar(item: ItemAmostra) -> Veredito:
        return julgar_real(item, fichas=fichas, db=BancoMemoria(), ritmo=ritmo)

    detalhes = []
    for n in range(repeticoes):
        logger.info("rejulgamento %s de %s", n + 1, repeticoes)
        detalhes.append(rejulgar(amostra, julgar))
    categorias = [{i: v["categoria"] for i, v in d.items()} for d in detalhes]
    return resumir_repeticoes(humano, categorias) | {
        "versao_prompt_juiz": modulo_juiz.VERSAO_PROMPT,
        "modelo_juiz": modulo_juiz.modelo_do_juiz(),
        "vereditos": detalhes,
    }


def main(argv: list[str] | None = None) -> int:  # noqa: PLR0911
    """passos da validacao final, um por vez.

    - `amostra`: sorteia as 50 e grava uma planilha cega por pessoa;
    - `divergencias`: le as planilhas e grava a do desempate;
    - `comparar`: mede o juiz da propria rodada contra o rotulo final;
    - `rejulgar`: chama o juiz atual `--repeticoes` vezes e mede cada uma.

    Returns:
        codigo de saida do processo.
    """
    parser = argparse.ArgumentParser(description="valida o juiz na rodada final")
    parser.add_argument(
        "passo", choices=("amostra", "divergencias", "comparar", "rejulgar")
    )
    parser.add_argument("--resultado", type=Path)
    parser.add_argument("--pasta", type=Path, default=PASTA_JUIZ)
    parser.add_argument("--rotuladores", nargs="+", default=list(ROTULADORES))
    parser.add_argument("--repeticoes", type=int, default=REPETICOES)
    parser.add_argument("--forcar", action="store_true", help="regrava arquivos")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    pasta = args.pasta

    if args.passo == "amostra":
        if not args.resultado:
            logger.error("o passo amostra precisa de --resultado")
            return 1
        existe = any(_planilha(pasta, r).exists() for r in args.rotuladores)
        if existe and not args.forcar:
            logger.error("ja ha planilhas em %s; use --forcar", pasta)
            return 1
        passo_amostra(args.resultado, pasta, args.rotuladores)
        return 0

    nome_rodada, amostra = ler_amostra(pasta)
    rotulos = {r: ler_rotulos(_planilha(pasta, r)) for r in args.rotuladores}
    pares = juntar_duplas(rotulos, [i.id for i in amostra])

    if args.passo == "divergencias":
        destino = _planilha(pasta, DESEMPATE)
        if destino.exists() and not args.forcar:
            logger.error("%s ja existe; use --forcar", destino)
            return 1
        falta = divergencias(pares)
        escrever_planilha(destino, [i for i in amostra if i.id in falta])
        logger.info("%s divergencias em %s", len(falta), destino)
        return 0

    humano = _desempate(pasta, pares)
    if humano is None:
        logger.error("as duplas discordaram; rode o passo divergencias e desempate")
        return 1
    gravado = pasta / ARQUIVO_RESULTADO
    saida = json.loads(gravado.read_text(encoding="utf-8")) if gravado.exists() else {}
    saida |= {
        "amostra": len(amostra),
        "rotulo_humano": humano,
        "rotuladores": len(rotulos),
        "concordancia_humana": (
            concordancia_humana(rotulos, pares) if len(rotulos) > 1 else None
        ),
    }
    if args.passo == "comparar":
        arquivo = PASTA_EVALS / "resultados" / nome_rodada
        rodada = json.loads(arquivo.read_text(encoding="utf-8"))
        saida["juiz_da_rodada"] = medir_juiz(
            humano, vereditos_do_juiz(rodada, amostra)
        ) | {
            "versao_prompt_juiz": rodada["versao_prompt_juiz"],
            "modelo_juiz": rodada["modelo_juiz"],
        }
        logger.info("juiz da rodada: acerto %s", saida["juiz_da_rodada"]["acerto"])
    else:
        if "rejulgamento" in saida and not args.forcar:
            logger.error("%s ja tem rejulgamento; use --forcar", gravado)
            return 1
        saida["rejulgamento"] = passo_rejulgar(amostra, humano, args.repeticoes)
        logger.info(
            "%(versao_prompt_juiz)s: acerto medio %(acerto_medio)s "
            "(de %(acerto_menor)s a %(acerto_maior)s)",
            saida["rejulgamento"],
        )
    gravar_json(gravado, saida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
