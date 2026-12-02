"""tokens por sessao, lidos da tabela chamadas_llm (NS-059).

Uso: uv run --env-file .env python -m scripts.tokens_por_sessao

So numeros: sessao, perfil, etapa e tokens. Nenhum texto de conversa, nome ou
e-mail sai daqui. A equipe usa para ver o custo por consulta antes de uma
sessao com estudantes e para medir os tokens da NS-064.
"""

import sys
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.db import modelos
from app.db.deps import obter_engine

CONCLUIDA = "feedback"


@dataclass
class Tarefa:
    """chamadas e tokens de uma tarefa (gatilhos, paciente, caso...)."""

    chamadas: int = 0
    entrada: int = 0
    saida: int = 0


@dataclass
class Linha:
    """consumo de uma sessao."""

    sessao_id: UUID
    perfil: str
    etapa: str
    criada_em: datetime
    tarefas: dict[str, Tarefa] = field(default_factory=lambda: defaultdict(Tarefa))

    @property
    def chamadas(self) -> int:
        """chamadas ao llm, contando cada nova tentativa.

        Returns:
            total de chamadas da sessao.
        """
        return sum(t.chamadas for t in self.tarefas.values())

    @property
    def entrada(self) -> int:
        """tokens de entrada da sessao.

        Returns:
            total de tokens enviados ao llm.
        """
        return sum(t.entrada for t in self.tarefas.values())

    @property
    def saida(self) -> int:
        """tokens de saida da sessao (o raciocinio do modelo conta como saida).

        Returns:
            total de tokens devolvidos pelo llm.
        """
        return sum(t.saida for t in self.tarefas.values())


def consolidar(
    chamadas: Iterable[Any], sessoes: dict[UUID, Any]
) -> tuple[list[Linha], Tarefa]:
    """soma os tokens por sessao e por tarefa.

    Args:
        chamadas: linhas de chamadas_llm (sessao_id, tarefa, tokens_entrada,
            tokens_saida).
        sessoes: sessoes por id (perfil_id, etapa, criada_em).

    Returns:
        as sessoes, da mais nova para a mais antiga, e a soma das chamadas fora
        de sessao (eval, scripts) ou de sessao apagada.
    """
    linhas: dict[UUID, Linha] = {}
    fora = Tarefa()
    for c in chamadas:
        sessao = sessoes.get(c.sessao_id) if c.sessao_id else None
        if sessao is None:
            alvo = fora
        else:
            linha = linhas.setdefault(
                c.sessao_id,
                Linha(c.sessao_id, sessao.perfil_id, sessao.etapa, sessao.criada_em),
            )
            alvo = linha.tarefas[c.tarefa]
        alvo.chamadas += 1
        alvo.entrada += c.tokens_entrada
        alvo.saida += c.tokens_saida
    ordenadas = sorted(linhas.values(), key=lambda s: s.criada_em, reverse=True)
    return ordenadas, fora


def _mil(n: float) -> str:
    return f"{round(n):,}".replace(",", ".")


def formatar(linhas: list[Linha], fora: Tarefa) -> str:
    """tabela por sessao, com medias das concluidas e soma por tarefa.

    Args:
        linhas: sessoes consolidadas.
        fora: chamadas sem sessao.

    Returns:
        texto para imprimir.
    """
    saida = [
        f"{'sessao':8}  {'data':11}  {'perfil':27} {'etapa':9} "
        f"{'chamadas':>8} {'entrada':>9} {'saida':>7}"
    ]
    por_tarefa: dict[str, Tarefa] = defaultdict(Tarefa)
    for s in linhas:
        saida.append(
            f"{str(s.sessao_id)[:8]:8}  {s.criada_em:%d/%m %H:%M}   {s.perfil:27} "
            f"{s.etapa:9} {s.chamadas:>8} {_mil(s.entrada):>9} {_mil(s.saida):>7}"
        )
        for nome, t in s.tarefas.items():
            soma = por_tarefa[nome]
            soma.chamadas += t.chamadas
            soma.entrada += t.entrada
            soma.saida += t.saida
    concluidas = [s for s in linhas if s.etapa == CONCLUIDA]
    saida.append("")
    saida.append(f"sessoes: {len(linhas)} | concluidas: {len(concluidas)}")
    if concluidas:
        n = len(concluidas)
        saida.append(
            f"media por sessao concluida: {sum(s.chamadas for s in concluidas) / n:.0f}"
            f" chamadas, {_mil(sum(s.entrada for s in concluidas) / n)} tokens de "
            f"entrada, {_mil(sum(s.saida for s in concluidas) / n)} de saida"
        )
    saida.append("por tarefa (todas as sessoes):")
    for nome, t in sorted(por_tarefa.items(), key=lambda i: -i[1].entrada):
        saida.append(
            f"  {nome:10} {t.chamadas:>6} chamadas {_mil(t.entrada):>10} entrada "
            f"{_mil(t.saida):>8} saida"
        )
    if fora.chamadas:
        saida.append(
            f"fora de sessao (eval e scripts): {fora.chamadas} chamadas, "
            f"{_mil(fora.entrada)} de entrada, {_mil(fora.saida)} de saida"
        )
    return "\n".join(saida)


def main() -> int:
    """imprime o consumo de tokens por sessao.

    Returns:
        codigo de saida do processo.
    """
    with Session(obter_engine()) as db:
        chamadas = list(db.scalars(select(modelos.ChamadaLLM)))
        sessoes = {
            s.id: s
            for s in db.scalars(
                select(modelos.Sessao).options(
                    load_only(
                        modelos.Sessao.perfil_id,
                        modelos.Sessao.etapa,
                        modelos.Sessao.criada_em,
                    )
                )
            )
        }
    linhas, fora = consolidar(chamadas, sessoes)
    sys.stdout.write(formatar(linhas, fora) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
