# mede o tempo ate o primeiro trecho do paciente na url publica (NS-058)
#
# uso, a partir de backend/:
#   NUTRISIM_EMAIL=... NUTRISIM_SENHA=... uv run python -m scripts.medir_latencia \
#     https://nutrisim.onrender.com 10
# a primeira linha mede o despertar: rode depois de 15 min sem uso, quando o
# plano free do render hiberna. cria uma sessao nova na conta informada.
import logging
import os
import statistics
import sys
import time

import httpx

logger = logging.getLogger(__name__)

PERGUNTAS = [
    "Bom dia! Como é a sua alimentação num dia normal?",
    "O que você usa para temperar a comida?",
    "Você costuma comer fora de casa?",
    "No fim de semana muda alguma coisa?",
    "Você bebe alguma coisa alcoólica?",
    "Quem cozinha na sua casa?",
    "Toma café da manhã todo dia?",
    "Come doce depois do almoço?",
    "Toma refrigerante?",
    "Como está o seu sono?",
]


def primeiro_trecho(cliente: httpx.Client, url: str, texto: str) -> float:
    """segundos ate o primeiro evento "trecho" do stream.

    Returns:
        tempo ate o primeiro trecho.

    Raises:
        RuntimeError: o stream terminou sem trecho (erro do paciente).
    """
    inicio = time.perf_counter()
    with cliente.stream("POST", url, json={"texto": texto}) as resposta:
        for linha in resposta.iter_lines():
            if linha == "event: trecho":
                return time.perf_counter() - inicio
    raise RuntimeError(f"stream sem trecho para: {texto}")


def main() -> None:
    """acorda o servico, abre uma sessao e mede as perguntas."""
    base = sys.argv[1].rstrip("/")
    n = int(sys.argv[2]) if len(sys.argv) > 2 else len(PERGUNTAS)  # noqa: PLR2004
    credenciais = {
        "email": os.environ["NUTRISIM_EMAIL"],
        "senha": os.environ["NUTRISIM_SENHA"],
    }
    with httpx.Client(base_url=f"{base}/api", timeout=120) as cliente:
        inicio = time.perf_counter()
        cliente.get(f"{base}/health").raise_for_status()  # publica, sem login
        despertar = time.perf_counter() - inicio
        logger.info("despertar (primeira requisicao): %.1f s", despertar)
        login = cliente.post("/auth/login", json=credenciais)
        login.raise_for_status()
        cliente.headers["Authorization"] = f"Bearer {login.json()['token']}"
        nova = {"perfil_id": "adulto-hipertensao", "dificuldade": "medio"}
        sessao = cliente.post("/sessoes", json=nova)
        sessao.raise_for_status()
        url = f"/sessoes/{sessao.json()['id']}/mensagens"
        tempos = []
        for texto in PERGUNTAS[:n]:
            tempos.append(primeiro_trecho(cliente, url, texto))
            logger.info("%.1f s  %s", tempos[-1], texto)
    tempos.sort()
    p90 = tempos[max(0, round(len(tempos) * 0.9) - 1)]
    mediana = statistics.median(tempos)
    logger.info("mediana %.1f s, p90 %.1f s, max %.1f s", mediana, p90, tempos[-1])


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
