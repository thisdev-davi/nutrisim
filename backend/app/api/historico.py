# historico e evolucao do estudante (NS-053, RF11)
# a nota e o percentual vem da avaliacao gravada pela NS-051; aqui so se le
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.api.auth import UsuarioAtual
from app.api.caso import PERFIS
from app.db import modelos
from app.db.deps import obter_sessao
from app.schemas.api import (
    Etapa,
    Historico,
    ItemHistorico,
    PontoEvolucao,
    RespostaErro,
)

router = APIRouter(tags=["historico"], responses={401: {"model": RespostaErro}})


@router.get("/historico")
def ler_historico(
    db: Annotated[Session, Depends(obter_sessao)], usuario: UsuarioAtual
) -> Historico:
    """sessoes do estudante com a nota da rubrica e a evolucao ao longo delas.

    Args:
        db: sessao do banco.
        usuario: estudante autenticado; so as sessoes dele entram.

    Returns:
        sessoes da mais nova para a mais antiga e, separada, a evolucao das
        sessoes ja avaliadas, da mais antiga para a mais nova.
    """
    # ficha, plano e cenarios ficam no banco: o historico nao precisa deles
    linhas = list(
        db.scalars(
            select(modelos.Sessao)
            .where(modelos.Sessao.usuario_id == usuario.id)
            .options(
                load_only(
                    modelos.Sessao.id,
                    modelos.Sessao.perfil_id,
                    modelos.Sessao.dificuldade,
                    modelos.Sessao.etapa,
                    modelos.Sessao.criada_em,
                    modelos.Sessao.avaliacao,
                )
            )
            .order_by(modelos.Sessao.criada_em.desc())
        )
    )
    nomes = {p.id: p.nome for p in PERFIS}
    sessoes = [
        ItemHistorico(
            id=str(s.id),
            etapa=s.etapa,
            perfil=nomes.get(s.perfil_id, s.perfil_id),
            dificuldade=s.dificuldade,
            criada_em=s.criada_em,
            concluida=s.etapa == Etapa.FEEDBACK,
            nota=s.avaliacao["nota"] if s.avaliacao else None,
            descobertas_pct=s.avaliacao["descobertas_pct"] if s.avaliacao else None,
        )
        for s in linhas
    ]
    avaliadas = [s for s in reversed(sessoes) if s.nota is not None]
    evolucao = [
        PontoEvolucao(
            numero=i,
            sessao_id=s.id,
            criada_em=s.criada_em,
            nota=s.nota,
            descobertas_pct=s.descobertas_pct,
        )
        for i, s in enumerate(avaliadas, 1)
    ]
    return Historico(sessoes=sessoes, evolucao=evolucao)
