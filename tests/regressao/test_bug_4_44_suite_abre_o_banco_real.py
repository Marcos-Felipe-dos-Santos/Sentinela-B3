"""BUG-4-44 (F4-C33; achado no F4-C29): a suíte abre o banco real do repositório.

Treze testes (`test_bug_3_58_relogio_abaixo_do_servico_historico.py`,
`test_bug_4_10_download_da_execucao_no_as_of.py` e `test_proveniencia_dois_instantes.py`) criam o
`MarketEngine` ou o serviço sem caminho de banco: o `DatabaseManager` abre o `sentinela_store.db`
do diretório corrente, que na suíte é a raiz do repositório, e `unico.caminho_padrao` aplica ao
banco real as migrações pendentes. Foi assim que a migração 013 chegou ao banco real numa rodada
da suíte do F4-C29, antes do passo planejado.

Regra (como a guarda de rede do `conftest`): nenhum teste abre os bancos do repositório
(`backup.PADRAO`); a tentativa é recusada e registrada, e derruba o teste e a sessão. Os testes
usam banco temporário.
"""

import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from sentinela.data.store import backup

RAIZ = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("nome", backup.PADRAO)
@pytest.mark.parametrize("forma", ["absoluto", "relativo", "uri"])
def test_banco_do_repositorio_e_recusado(nome, forma, monkeypatch):
    monkeypatch.chdir(RAIZ)
    alvo, uri = {
        "absoluto": (str(RAIZ / nome), False),
        "relativo": (nome, False),
        "uri": (f"file:{RAIZ / nome}?mode=ro", True),
    }[forma]
    # só leitura: sem a guarda, o teste não muda o banco real
    destino = alvo if uri else f"file:{alvo}?mode=ro"
    with (
        pytest.raises(PermissionError, match="banco real bloqueado"),
        closing(sqlite3.connect(destino, uri=True)),
    ):
        pass


def test_banco_temporario_continua_livre(tmp_path):
    with closing(sqlite3.connect(tmp_path / "sentinela_store.db")) as conn:
        assert conn.execute("SELECT 1").fetchone() == (1,)
    with closing(sqlite3.connect(":memory:")) as conn:
        assert conn.execute("SELECT 1").fetchone() == (1,)


@pytest.mark.parametrize("alvo", [RAIZ / "sentinela_store.db", "sentinela_store.db"])
def test_caminho_simples_como_na_producao_e_recusado(alvo, monkeypatch):
    """Como `database.py` e `unico.caminho_padrao`: `Path` ou texto, sem URI. A guarda recusa
    antes de abrir (só o banco que existe: o caminho simples criaria um banco ausente)."""
    monkeypatch.chdir(RAIZ)
    with pytest.raises(PermissionError, match="banco real bloqueado"):
        sqlite3.connect(alvo)


# ── F4-19: formas de URI, ATTACH e exceção engolida pelo código ───────────────

BANCO = RAIZ / "sentinela_store.db"


@pytest.mark.parametrize(
    "uri",
    [
        f"file://{BANCO}?mode=ro",
        f"file://localhost{BANCO}?mode=ro",
        f"file:{str(BANCO).replace('_store', '%5Fstore')}?mode=ro",
    ],
    ids=["autoridade_vazia", "localhost", "percentual"],
)
def test_outras_formas_de_uri_sao_recusadas(uri):
    with (
        pytest.raises(PermissionError, match="banco real bloqueado"),
        closing(sqlite3.connect(uri, uri=True)),
    ):
        pass


def test_link_simbolico_para_o_banco_e_recusado(tmp_path):
    atalho = tmp_path / "atalho.db"
    atalho.symlink_to(BANCO)
    with (
        pytest.raises(PermissionError, match="banco real bloqueado"),
        closing(sqlite3.connect(f"file:{atalho}?mode=ro", uri=True)),
    ):
        pass


@pytest.mark.parametrize("via", ["parametro", "nomeado", "literal", "parenteses", "comentario", "cursor", "script"])
def test_attach_do_banco_real_e_recusado(via):
    alvo = f"file:{BANCO}?mode=ro"
    with closing(sqlite3.connect("file::memory:", uri=True)) as conn:
        chamadas = {
            "parametro": lambda: conn.execute("ATTACH DATABASE ? AS real", (alvo,)),
            "literal": lambda: conn.execute(f"attach '{alvo}' as real"),
            "nomeado": lambda: conn.execute("ATTACH :p AS real", {"p": alvo}),
            "parenteses": lambda: conn.execute("ATTACH DATABASE (?) AS real", (alvo,)),
            "comentario": lambda: conn.execute(f"-- a\n/* b */ ATTACH '{alvo}' AS real"),
            "cursor": lambda: conn.cursor().execute("ATTACH ? AS real", (alvo,)),
            "script": lambda: conn.executescript(f"SELECT 1; ATTACH '{alvo}' AS real;"),
        }
        with pytest.raises(PermissionError, match="banco real bloqueado"):
            chamadas[via]()


def test_attach_de_banco_temporario_continua_livre(tmp_path):
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("ATTACH DATABASE ? AS outro", (str(tmp_path / "x.db"),))
        assert conn.execute("SELECT 1").fetchone() == (1,)


BANCO_ENGOLIDO = f"""
import sqlite3
import subprocess
import sys
def tocar():
    try:
        sqlite3.connect("file:{BANCO}?mode=ro", uri=True).close()
    except Exception:
        pass
"""
REDE_ENGOLIDA = """
import socket
def tocar():
    try:
        socket.create_connection(("127.0.0.1", 9), timeout=1)
    except OSError:
        pass
"""


@pytest.mark.parametrize(
    ("codigo", "mensagem"),
    [
        (BANCO_ENGOLIDO, "Teste abriu o banco real"),
        (REDE_ENGOLIDA, "Teste tentou acessar a rede"),
    ],
    ids=["banco", "rede"],
)
@pytest.mark.parametrize("onde", ["teste", "importacao"])
def test_excecao_engolida_derruba_o_teste_e_a_sessao(
    codigo, mensagem, onde, tmp_path
):
    """O código de produção engole exceções: a guarda ainda precisa derrubar a suíte."""
    corpo = "def test_a():\n    tocar()\n" if onde == "teste" else "tocar()\ndef test_a(): pass\n"
    arquivo = tmp_path / "test_interno.py"
    arquivo.write_text(codigo + corpo, encoding="utf-8")
    saida = subprocess.run(
        [sys.executable, "-m", "pytest", str(arquivo), "-q", "-p", "tests.conftest",
         f"--rootdir={tmp_path}", f"--basetemp={tmp_path / 'base'}"],
        cwd=RAIZ, capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert saida.returncode == 1, saida.stdout + saida.stderr
    if onde == "teste":
        assert mensagem in saida.stdout
    else:
        assert "1 passed" in saida.stdout  # só a sessão acusa


def test_app_test_nao_vira_o_modulo_principal_do_processo_filho(tmp_path):
    """Depois do `AppTest`, um processo `spawn` reexecutava o `app.py` na raiz, sem a guarda."""
    arquivo = tmp_path / "test_interno.py"
    arquivo.write_text(
        "import sys\n"
        "from streamlit.testing.v1 import AppTest\n"
        "def test_a():\n"
        "    AppTest.from_string('import streamlit as st; st.write(1)').run()\n"
        "    assert not sys.modules['__main__'].__file__.endswith('__main__.py')\n"
        "def test_b():\n"
        "    assert sys.modules['__main__'].__file__.endswith('__main__.py')\n",
        encoding="utf-8",
    )
    saida = subprocess.run(
        [sys.executable, "-m", "pytest", str(arquivo), "-q", "-p", "tests.conftest",
         f"--rootdir={tmp_path}", f"--basetemp={tmp_path / 'base'}"],
        cwd=RAIZ, capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert saida.returncode == 0, saida.stdout + saida.stderr
