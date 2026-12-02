from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

from scripts.tokens_por_sessao import consolidar, formatar

ANTIGA, NOVA = uuid4(), uuid4()
SESSOES = {
    ANTIGA: SimpleNamespace(
        perfil_id="adulto-hipertensao",
        etapa="feedback",
        criada_em=datetime(2026, 12, 1, 9, tzinfo=UTC),
    ),
    NOVA: SimpleNamespace(
        perfil_id="idoso-baixa-ingestao",
        etapa="anamnese",
        criada_em=datetime(2026, 12, 2, 9, tzinfo=UTC),
    ),
}


def chamada(sessao_id, tarefa, entrada, saida):
    """linha de chamadas_llm.

    Returns:
        chamada com os campos que o relatorio le.
    """
    return SimpleNamespace(
        sessao_id=sessao_id, tarefa=tarefa, tokens_entrada=entrada, tokens_saida=saida
    )


CHAMADAS = [
    chamada(ANTIGA, "caso", 1000, 500),
    chamada(ANTIGA, "gatilhos", 600, 10),
    chamada(ANTIGA, "gatilhos", 700, 12),  # 2a pergunta, ou nova tentativa
    chamada(ANTIGA, "paciente", 1700, 50),
    chamada(NOVA, "gatilhos", 300, 5),
    chamada(None, "juiz", 2000, 100),  # eval: sem sessao
    chamada(uuid4(), "paciente", 50, 5),  # sessao que nao existe mais
]


def test_soma_por_sessao_e_por_tarefa_da_mais_nova_para_a_mais_antiga():
    """cada chamada soma na sessao dela; as sem dono vao para `fora`."""
    linhas, fora = consolidar(CHAMADAS, SESSOES)

    assert [s.sessao_id for s in linhas] == [NOVA, ANTIGA]
    antiga = linhas[1]
    assert (antiga.chamadas, antiga.entrada, antiga.saida) == (4, 4000, 572)
    assert antiga.tarefas["gatilhos"].chamadas == 2  # noqa: PLR2004
    assert antiga.tarefas["gatilhos"].entrada == 1300  # noqa: PLR2004
    assert (fora.chamadas, fora.entrada, fora.saida) == (2, 2050, 105)


def test_relatorio_mostra_media_das_concluidas_e_so_numeros():
    """a media usa so as sessoes em feedback; o texto nao traz conversa nem e-mail."""
    texto = formatar(*consolidar(CHAMADAS, SESSOES))

    assert "sessoes: 2 | concluidas: 1" in texto
    assert "media por sessao concluida: 4 chamadas, 4.000 tokens de entrada" in texto
    assert "adulto-hipertensao" in texto
    assert "fora de sessao (eval e scripts): 2 chamadas, 2.050 de entrada" in texto
    # tarefas da maior para a menor entrada
    por_tarefa = texto.split("por tarefa (todas as sessoes):")[1]
    assert por_tarefa.index("paciente") < por_tarefa.index("gatilhos")
    assert "@" not in texto


def test_sem_nenhuma_sessao_nao_quebra():
    """banco vazio: relatorio vazio, sem divisao por zero."""
    texto = formatar(*consolidar([], {}))
    assert "sessoes: 0 | concluidas: 0" in texto
    assert "media por sessao" not in texto
