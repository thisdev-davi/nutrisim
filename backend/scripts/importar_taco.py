"""importa categorias e alimentos da base TACO para o banco."""

import csv
import logging
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.deps import obter_engine
from app.db.modelos import AcidosGraxos, Alimentos, Categorias, Nutrientes

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "taco"
logger = logging.getLogger(__name__)

CAMPOS_NUTRIENTES = {
    "moisture": "umidade",
    "kcal": "kcal",
    "kJ": "kj",
    "protein": "proteina",
    "lipids": "lipidios",
    "cholesterol": "colesterol",
    "carbohydrates": "carboidratos",
    "dietaryFiber": "fibra_alimentar",
    "ash": "cinzas",
    "calcium": "calcio",
    "magnesium": "magnesio",
    "manganese": "manganes",
    "phosphorus": "fosforo",
    "iron": "ferro",
    "sodium": "sodio",
    "potassium": "potassio",
    "copper": "cobre",
    "zinc": "zinco",
    "retinol": "retinol",
    "re": "re",
    "rae": "rae",
    "thiamin": "tiamina",
    "riboflavin": "riboflavina",
    "pyridoxine": "piridoxina",
    "niacin": "niacina",
    "vitaminC": "vitamina_c",
}

CAMPOS_ACIDOS_GRAXOS = {
    "saturated": "gordura_saturada",
    "monounsaturated": "gordura_monoinsaturada",
    "polyunsaturated": "gordura_poliinsaturada",
    "12:0": "acido_laurico",
    "14:0": "acido_miristico",
    "16:0": "acido_palmitico",
    "18:0": "acido_estearico",
    "20:0": "acido_araquidico",
    "22:0": "acido_behenico",
    "24:0": "acido_lignocerico",
    "14:1": "acido_miristoleico",
    "16:1": "acido_palmitoleico",
    "18:1": "acido_oleico",
    "20:1": "acido_eicosenoico",
    "18:2n6": "acido_linoleico",
    "18:3n3": "acido_linolenico",
    "20:4": "acido_araquidonico",
    "20:5": "acido_epa",
    "22:5": "acido_dpa",
    "22:6": "acido_dha",
    "18:1t": "acido_oleico_trans",
    "18:2t": "acido_linoleico_trans",
}


def ler_csv(nome: str) -> list[dict[str, str]]:
    """le um CSV da base TACO.

    Returns:
        linhas do arquivo representadas como dicionarios.
    """
    with (DATA_DIR / nome).open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def converter_float(valor: str) -> float | None:
    """converte um valor da TACO, tratando vazio, ``Tr``, ``NA`` e ``*``.

    Returns:
        valor convertido, zero para traco ou ``None`` para dado ausente.
    """
    valor = valor.strip().lower()
    if valor == "tr":
        return 0.0
    return None if valor in {"", "na", "*"} else float(valor)


def valores(nome: str, campos: dict[str, str]) -> list[dict]:
    """linhas de nutrientes ou acidos graxos, com o nome das colunas do banco.

    Returns:
        um registro por alimento.
    """
    return [
        {"id": int(linha["foodId"])}
        | {
            destino: converter_float(linha[origem])
            for origem, destino in campos.items()
        }
        for linha in ler_csv(nome)
    ]


def upsert(sessao: Session, modelo: type, registros: list[dict]) -> None:
    """insere ou atualiza os registros pelo id."""
    comando = insert(modelo).values(registros)
    colunas = registros[0].keys() - {"id"}
    sessao.execute(
        comando.on_conflict_do_update(
            index_elements=[modelo.id],
            set_={c: comando.excluded[c] for c in colunas},
        )
    )
    logger.info("%s importados: %s", modelo.__tablename__, len(registros))


def main() -> None:
    """importa as tabelas da TACO em uma unica transacao."""
    logging.basicConfig(level=logging.INFO)
    # o begin desfaz tudo se uma tabela falhar
    with Session(obter_engine()) as sessao, sessao.begin():
        categorias = ler_csv("categories.csv")
        upsert(
            sessao,
            Categorias,
            [{"id": int(c["id"]), "nome": c["name"]} for c in categorias],
        )
        upsert(
            sessao,
            Alimentos,
            [
                {
                    "id": int(a["id"]),
                    "category_id": int(a["categoryId"]),
                    "nome": " ".join(a["name"].split()),  # a taco tem espaco duplo
                }
                for a in ler_csv("food.csv")
            ],
        )
        upsert(sessao, Nutrientes, valores("nutrients.csv", CAMPOS_NUTRIENTES))
        upsert(sessao, AcidosGraxos, valores("fatty-acids.csv", CAMPOS_ACIDOS_GRAXOS))


if __name__ == "__main__":
    main()
