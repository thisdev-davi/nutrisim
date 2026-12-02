# limite de requisicoes por usuario nas rotas que chamam o llm (NS-059)
# a equipe toda divide a cota de uma chave so: sem isso, uma conta com o
# front travado num laco gasta a cota de todos
import os
import threading
import time
from collections import defaultdict, deque
from uuid import UUID

from fastapi import Depends

from app.api.auth import UsuarioAtual
from app.api.erros import ApiError

JANELA = 60  # segundos
# uma pergunta faz 2 chamadas ao llm; 6 por minuto sao ~12 das 15 do plano gratuito
PADRAO = 6

# ponytail: em memoria, vale para um processo so (o deploy atual); com varias
# instancias o limite passa a ser por instancia
_pedidos: dict[UUID, deque[float]] = defaultdict(deque)
_trava = threading.Lock()
relogio = time.monotonic  # os testes trocam por um relogio manual


def maximo() -> int:
    """pedidos por minuto, de LIMITE_LLM_POR_MINUTO ou o padrao.

    Returns:
        limite por usuario na janela.
    """
    return int(os.environ.get("LIMITE_LLM_POR_MINUTO") or PADRAO)


def conferir(usuario_id: UUID) -> None:
    """conta o pedido do usuario na janela e recusa o que passar do limite.

    Args:
        usuario_id: dono do pedido.

    Raises:
        ApiError: 429 quando o usuario ja fez o maximo de pedidos no ultimo minuto.
    """
    agora = relogio()
    with _trava:
        fila = _pedidos[usuario_id]
        while fila and agora - fila[0] >= JANELA:
            fila.popleft()
        if len(fila) >= maximo():
            espera = int(JANELA - (agora - fila[0])) + 1
            raise ApiError(
                429,
                "limite_excedido",
                "muitos pedidos seguidos, espere alguns segundos e tente de novo",
                headers={"Retry-After": str(espera)},
            )
        fila.append(agora)


def limitar_llm(usuario: UsuarioAtual) -> None:
    """dependencia das rotas que chamam o llm; roda antes do corpo da rota.

    Args:
        usuario: estudante autenticado.
    """
    conferir(usuario.id)


LIMITADA = [Depends(limitar_llm)]
