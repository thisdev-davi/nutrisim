# recuperacao de contexto da rubrica (NS-051, ADR-004)
# filtro pelos metadados do cabecalho de cada arquivo de content/, sem vetores:
# o professor edita o markdown e o criterio, o peso e o texto mudam sozinhos
import re
from dataclasses import dataclass
from pathlib import Path

CONTENT = Path(__file__).parents[3] / "content"
PASTAS = ("rubricas", "roteiros")  # a rubrica vem primeiro no prompt

CABECALHO = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
PERFIS = re.compile(r"^perfis:\s*\[(.*?)\]", re.MULTILINE)
CRITERIO = re.compile(r"^## (\d+)\. (.+?) \(peso (\d+(?:[.,]\d+)?)\)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Arquivo:
    """um arquivo de content/ ja filtrado pelo perfil."""

    pasta: str
    nome: str
    corpo: str  # sem o cabecalho


@dataclass(frozen=True)
class Criterio:
    """criterio de uma rubrica, lido do titulo da secao."""

    numero: int
    nome: str
    peso: float


def carregar(perfil_id: str) -> list[Arquivo]:
    """arquivos de rubrica e de roteiro cujo `perfis` inclui o perfil do caso.

    Args:
        perfil_id: perfil da sessao.

    Returns:
        rubricas e depois roteiros, cada pasta em ordem de nome.
    """
    achados = []
    for pasta in PASTAS:
        for caminho in sorted((CONTENT / pasta).glob("*.md")):
            # utf-8-sig: o bloco de notas salva com bom e o cabecalho nao casaria
            texto = caminho.read_text(encoding="utf-8-sig")
            cabecalho = CABECALHO.match(texto)
            perfis = PERFIS.search(cabecalho.group(1)) if cabecalho else None
            if perfis is None:
                continue
            if perfil_id in {p.strip() for p in perfis.group(1).split(",")}:
                corpo = texto[cabecalho.end() :].strip()
                achados.append(Arquivo(pasta, caminho.stem, corpo))
    return achados


def criterios(arquivos: list[Arquivo]) -> list[Criterio]:
    """criterios das rubricas filtradas, na ordem dos numeros.

    Args:
        arquivos: saida de `carregar`.

    Returns:
        numero, nome e peso de cada criterio.

    Raises:
        ValueError: nenhum criterio, ou numero repetido entre as rubricas.
    """
    achados = [
        Criterio(int(n), nome, float(peso.replace(",", ".")))
        for a in arquivos
        if a.pasta == "rubricas"
        for n, nome, peso in CRITERIO.findall(a.corpo)
    ]
    numeros = [c.numero for c in achados]
    if not achados or len(numeros) != len(set(numeros)):
        raise ValueError("rubrica sem criterios ou com numeros repetidos")
    return sorted(achados, key=lambda c: c.numero)
