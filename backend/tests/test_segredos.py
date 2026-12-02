import re
import shutil
import subprocess  # noqa: S404
from pathlib import Path

import pytest

RAIZ = Path(__file__).parents[2]
# o que nunca pode entrar no repositorio (NS-059): chave do Gemini, JWT,
# chave privada, token do GitHub e URL de banco com senha de verdade
PADROES = {
    "chave do Gemini": re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    "token JWT": re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ"),
    "chave privada": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"),
    "token do GitHub": re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    "chave sk-": re.compile(r"\bsk-[A-Za-z0-9]{20,}"),
    "senha em URL de banco": re.compile(r"postgres(?:ql)?://[^\s:@/]+:([^\s:@/]+)@"),
}
# senhas de exemplo: o postgres local da documentacao e o dado de teste
SENHAS_DE_EXEMPLO = {"dev", "s3nha", "senha", "password", "xxx"}
BINARIOS = {".png", ".svg", ".ico", ".drawio", ".csv", ".lock", ".pyc"}


def arquivos_versionados() -> list[Path]:
    """arquivos que o git acompanha, sem os binarios e as listas de pacotes.

    Returns:
        caminhos dos arquivos de texto do repositorio.
    """
    if shutil.which("git") is None:
        pytest.skip("git nao encontrado")
    saida = subprocess.run(  # noqa: S603
        ["git", "ls-files"],  # noqa: S607
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    return [
        RAIZ / f
        for f in saida
        if Path(f).suffix not in BINARIOS and "package-lock" not in f
    ]


def test_nenhuma_chave_ou_senha_no_repositorio():
    """varre todo arquivo versionado atras de chaves, tokens e senhas de banco."""
    achados = []
    for arquivo in arquivos_versionados():
        if arquivo.name == "test_segredos.py" or not arquivo.is_file():
            continue
        try:
            texto = arquivo.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for nome, padrao in PADROES.items():
            for achado in padrao.finditer(texto):
                if nome == "senha em URL de banco" and (
                    achado.group(1) in SENHAS_DE_EXEMPLO
                ):
                    continue
                achados.append(f"{arquivo.relative_to(RAIZ)}: {nome}")
    assert not achados, achados


def test_env_real_nao_e_versionado():
    """so os .env.example entram no git; o .env com as chaves fica de fora."""
    nomes = {a.name for a in arquivos_versionados()}
    assert ".env" not in nomes
    assert {n for n in nomes if n.startswith(".env")} <= {".env.example"}


def test_frontend_so_conhece_a_url_da_api():
    """o front nao le nenhuma variavel de ambiente alem da URL publica."""
    usadas = set()
    for arquivo in arquivos_versionados():
        caminho = arquivo.as_posix()
        # o playwright roda no node do ci e nao entra no bundle do navegador
        e2e = "/e2e/" in caminho or arquivo.name == "playwright.config.ts"
        if "frontend/" in caminho and arquivo.suffix in {".ts", ".tsx"} and not e2e:
            usadas |= set(re.findall(r"process\.env\.(\w+)", arquivo.read_text()))
    assert usadas <= {"NEXT_PUBLIC_BACK_END_API", "NODE_ENV"}


# nada que o estudante escreveu, senha ou token vai para o log
LOG_PROIBIDO = re.compile(
    r"logger\.\w+\([^)]*\b(texto|senha|token|authorization|api_key|jwt|\.pergunta)\b",
    re.IGNORECASE,
)


def test_logs_do_backend_nao_citam_texto_senha_nem_token():
    """as chamadas de logger do app so levam id de sessao, tentativa e tipo de erro."""
    achados = []
    for arquivo in (RAIZ / "backend" / "app").rglob("*.py"):
        if "eval" in arquivo.parts:
            continue  # o eval roda na maquina da equipe, com fichas sinteticas
        for numero, linha in enumerate(arquivo.read_text().splitlines(), 1):
            if LOG_PROIBIDO.search(linha):
                achados.append(f"{arquivo.name}:{numero}: {linha.strip()}")
    assert not achados, achados
