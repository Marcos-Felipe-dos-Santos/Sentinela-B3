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
