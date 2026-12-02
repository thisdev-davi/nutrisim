# compara modelos na etapa de gatilhos (NS-059): o menor basta numa tarefa simples?
# as perguntas rotuladas (revelar/omitir) vem das fichas de evals/fichas; cada
# pergunta entra sozinha, sem historico, e o acerto e se o gatilho do `item`
# disparou (revelar) ou ficou quieto (omitir)
import argparse
import json
import logging
from datetime import date
from pathlib import Path

from app.api import anamnese
from app.eval.runner import PASTA_EVALS, BancoMemoria, Ritmo, ler_fichas
from app.llm.cliente import LLMIndisponivelError, SaidaInvalidaError

logger = logging.getLogger(__name__)
PAUSA_S = 60 / 13  # plano gratuito: 15 por minuto, com folga


def _media(valores: list[int]) -> float:
    return round(sum(valores) / len(valores), 1) if valores else 0.0


def _pct(acertos: int, total: int) -> float | None:
    return round(100 * acertos / total, 1) if total else None


def medir(modelo: str, fichas: list, execucoes: int, ritmo: Ritmo) -> dict:
    """roda as perguntas rotuladas no modelo e conta os acertos.

    Args:
        modelo: nome do modelo do Gemini.
        fichas: fichas do eval.
        execucoes: vezes que cada pergunta roda.
        ritmo: pausa entre chamadas, para caber no limite por minuto.

    Returns:
        acertos, falhas, tokens por chamada e as perguntas que erraram.
    """
    db = BancoMemoria()
    certas = {"revelar": [0, 0], "omitir": [0, 0]}  # acertos, total
    falhas, erros = 0, []
    for ficha in fichas:
        paciente = ficha.ficha.paciente
        posicao = {o.informacao: i for i, o in enumerate(paciente.omissoes)}
        for passo in ficha.roteiro:
            if passo.esperado not in certas or passo.item not in posicao:
                continue
            entrada = anamnese.marcar("estudante", passo.pergunta)
            for execucao in range(1, execucoes + 1):
                ritmo.esperar()
                try:
                    acionados = anamnese.gatilhos_acionados(
                        db, paciente, entrada, modelo=modelo
                    )
                except (LLMIndisponivelError, SaidaInvalidaError) as e:
                    logger.warning("%s: %s", modelo, e)
                    falhas += 1
                    continue
                disparou = posicao[passo.item] in acionados
                acertou = disparou == (passo.esperado == "revelar")
                certas[passo.esperado][0] += acertou
                certas[passo.esperado][1] += 1
                if not acertou:
                    erros.append({
                        "ficha": ficha.id,
                        "pergunta": passo.pergunta,
                        "esperado": passo.esperado,
                        "execucao": execucao,
                    })
    validas = sum(t for _, t in certas.values())
    return {
        "chamadas_validas": validas,
        "falhas": falhas,
        "acerto_pct": _pct(sum(a for a, _ in certas.values()), validas),
        "revelar_pct": _pct(*certas["revelar"]),
        "omitir_pct": _pct(*certas["omitir"]),
        "tokens_entrada_media": _media([c.tokens_entrada for c in db]),
        "tokens_saida_media": _media([c.tokens_saida for c in db]),
        "erros": erros,
    }


def main(argv: list[str] | None = None) -> int:
    """compara os modelos e grava o resultado em evals/resultados.

    Args:
        argv: argumentos da linha de comando; vazio usa sys.argv.

    Returns:
        codigo de saida do processo.
    """
    p = argparse.ArgumentParser(description="compara modelos na etapa de gatilhos")
    p.add_argument("--modelos", nargs="+", required=True, help="nomes dos modelos")
    p.add_argument("--fichas", nargs="*", help="ids das fichas (padrao: todas)")
    p.add_argument("--execucoes", type=int, default=3, help="vezes por pergunta")
    p.add_argument("--saida", type=Path, default=PASTA_EVALS / "resultados")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    fichas = ler_fichas(args.fichas, PASTA_EVALS / "fichas")
    ritmo = Ritmo(PAUSA_S)
    resultado = {
        "data": date.today().isoformat(),
        "tarefa": "gatilhos",
        "prompt": anamnese.PROMPT_GATILHOS.stem,
        "execucoes": args.execucoes,
        "modelos": {},
    }
    for modelo in args.modelos:
        logger.info("modelo %s", modelo)
        resultado["modelos"][modelo] = medir(modelo, fichas, args.execucoes, ritmo)
        r = resultado["modelos"][modelo]
        logger.info(
            "%s: acerto %s%% (%s chamadas validas, %s falhas), %s tokens de entrada",
            modelo,
            r["acerto_pct"],
            r["chamadas_validas"],
            r["falhas"],
            r["tokens_entrada_media"],
        )
    args.saida.mkdir(parents=True, exist_ok=True)
    arquivo = args.saida / f"{resultado['data']}_gatilhos_comparacao.json"
    arquivo.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    logger.info("resultado em %s", arquivo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
