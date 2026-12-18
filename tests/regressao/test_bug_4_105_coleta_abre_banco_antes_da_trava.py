"""D27, BUG-4-105: a coleta pelo banco padrão abria e migrava o SQLite antes da trava.

Auditoria Codex 14 (17/12/2026, ressalva): o lançador chama a CLI sem `--banco`, e
`unico.caminho_padrao()` abria o banco e aplicava as migrações antes de a coleta saber se devia
sair com 3. Com a trava ocupada, a CLI agora sai com 3 sem abrir nem migrar o banco.
"""

import fcntl
import json
import sqlite3
from contextlib import closing

import pytest

from sentinela import cli
from sentinela.data.store import migracoes, unico
from tests.regressao.test_bug_4_99_coleta_proventos_separada import _ligar
from tests.regressao.test_pre_piloto_proventos import B3


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    """O banco padrão é relativo à pasta corrente: nunca a raiz do projeto aqui."""
    monkeypatch.chdir(tmp_path)
    indice = tmp_path / "referencia" / "indice.json"
    indice.parent.mkdir()
    registros = {f"TES{i}3": {"classe": "STOCK", "cd_cvm": i} for i in range(1, 4)}
    indice.write_text(json.dumps({"registros": registros}))
    return tmp_path


def _coleta(pasta):
    return cli.main(
        ["proventos", "--indice", str(pasta / "referencia" / "indice.json"),
         "--saida", str(pasta / "saida"), "--brutos", str(pasta / "brutos")]
    )  # fmt: skip


def _travar(pasta):
    arquivo = (pasta / f"{unico.BANCO_UNICO}.proventos.lock").open("ab")
    fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return arquivo


def test_trava_ocupada_sem_banco_nao_cria_o_banco(pasta, monkeypatch, capsys):
    b3 = B3()
    _ligar(monkeypatch, b3)
    with _travar(pasta):
        assert _coleta(pasta) == 3
    assert json.loads(capsys.readouterr().out)["estado"] == "em_curso"
    assert not (pasta / unico.BANCO_UNICO).exists()
    assert b3.codigos == []


def test_trava_ocupada_nao_migra_o_banco_existente(pasta, monkeypatch):
    banco = pasta / unico.BANCO_UNICO
    with closing(sqlite3.connect(banco)) as conn, conn:
        conn.execute("CREATE TABLE marcador (x)")
    antes = banco.read_bytes()
    _ligar(monkeypatch, B3())
    with _travar(pasta):
        assert _coleta(pasta) == 3
    assert banco.read_bytes() == antes  # nem `schema_version` nem tabela nova


def test_trava_ocupada_nao_chama_a_abertura_do_banco(pasta, monkeypatch):
    chamadas = []
    monkeypatch.setattr(unico, "caminho_padrao", lambda *a: chamadas.append(a))
    monkeypatch.setattr(migracoes, "aplicar", lambda *a: chamadas.append(a))
    _ligar(monkeypatch, B3())
    with _travar(pasta):
        assert _coleta(pasta) == 3
    assert chamadas == []


def test_trava_livre_abre_e_migra_o_banco_padrao(pasta, monkeypatch, capsys):
    _ligar(monkeypatch, B3())
    assert _coleta(pasta) == 0
    assert json.loads(capsys.readouterr().out)["confirmados_na_fila"] == 3
    with closing(sqlite3.connect(pasta / unico.BANCO_UNICO)) as conn:
        assert conn.execute("SELECT count(coleta) FROM proventos_fila").fetchone() == (
            3,
        )


def test_bancos_antigos_sem_o_unico_continuam_recusados(pasta, monkeypatch):
    (pasta / next(iter(unico.TABELAS))).write_bytes(b"")
    _ligar(monkeypatch, B3())
    with pytest.raises(RuntimeError, match="banco único"):
        _coleta(pasta)
    assert not (pasta / unico.BANCO_UNICO).exists()


def test_caminho_sem_abrir_nao_toca_no_disco(tmp_path, monkeypatch):
    assert unico.caminho_sem_abrir(tmp_path) == str(tmp_path / unico.BANCO_UNICO)
    assert list(tmp_path.iterdir()) == []
    monkeypatch.chdir(tmp_path)
    assert unico.caminho_sem_abrir() == unico.BANCO_UNICO
    assert list(tmp_path.iterdir()) == []
