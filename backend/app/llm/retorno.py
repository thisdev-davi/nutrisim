# etapa 5: o que o paciente viveu desde a primeira consulta (NS-050)
# sai do cenario realista ja calculado: o llm do retorno nao ve numero nenhum,
# so faixas em palavras, para relatar as dificuldades sem inventar dados
import html

from app.db import modelos
from app.schemas.api import Cenarios

# (adesao minima, como o paciente seguiu a refeicao), da maior para a menor
FAIXAS = [
    (0.85, "seguiu quase todos os dias"),
    (0.6, "seguiu na maior parte dos dias"),
    (0.35, "seguiu mais ou menos metade dos dias"),
    (0.01, "seguiu poucas vezes"),
    (0.0, "praticamente não seguiu"),
]
VARIACAO_KG = 0.5  # abaixo disso o paciente nao nota diferenca na balanca


def _escapar(texto: str) -> str:
    return html.escape(texto, quote=False)


def _faixa(adesao: float) -> str:
    return next(texto for minimo, texto in FAIXAS if adesao >= minimo)


def _balanca(cenarios: Cenarios) -> str:
    peso = cenarios.realista.peso
    variacao = peso[-1].peso_kg - peso[0].peso_kg if peso else 0
    if variacao <= -VARIACAO_KG:
        return "o peso na balança caiu"
    if variacao >= VARIACAO_KG:
        return "o peso na balança subiu"
    return "o peso na balança quase não mudou"


def contexto_retorno(sessao: modelos.Sessao) -> str:
    """o que entra no prompt do retorno, depois de "Desde a primeira consulta".

    Args:
        sessao: sessao na etapa de retorno, com cenarios ou encaminhamento.

    Returns:
        texto em linguagem de paciente, sem os numeros do motor.

    Raises:
        ValueError: a sessao nao tem cenarios nem encaminhamento.
    """
    if sessao.encaminhamento is not None:
        # o motivo e texto do estudante: vai escapado, como as perguntas
        motivo = _escapar(sessao.encaminhamento)
        return (
            "O estudante não montou um plano alimentar: encaminhou você a outro "
            "profissional. O motivo que ele escreveu está abaixo. Conte como foi "
            "seguir ou não esse encaminhamento, de acordo com a sua postura.\n"
            f"<encaminhamento>{motivo}</encaminhamento>"
        )
    if sessao.cenarios is None:
        raise ValueError("retorno sem cenarios nem encaminhamento")
    cenarios = Cenarios.model_validate(sessao.cenarios)
    linhas = ["Você tentou seguir o plano alimentar do estudante. Em cada refeição:"]
    linhas += [
        f"- {_escapar(a.refeicao)}: {_faixa(a.adesao)}"
        for a in cenarios.realista.adesao
    ]
    if cenarios.realista.substituicoes:
        linhas.append("Trocas que você fez:")
        linhas += [
            f"- {_escapar(s.refeicao)}: trocou {_escapar(s.original)} por "
            f"{_escapar(s.substituto)} ({_escapar(s.motivo)})"
            for s in cenarios.realista.substituicoes
        ]
    linhas.append(f"Nessas semanas, {_balanca(cenarios)}.")
    return "\n".join(linhas)
