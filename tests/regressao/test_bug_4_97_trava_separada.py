"""D27: exclusão entre processos e retomada imediata após uma queda."""

import select
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from sentinela.data.store import migracoes
from sentinela.services import fechamento
from tests.test_fechamento import D, _as_of, _executar

PROGRAMA = """
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tests.test_fechamento import _as_of, _resultado

caminho, pasta, modo = sys.argv[1:]

def impedir_open(evento, argumentos):
    if evento == "open" and argumentos[0] == caminho:
        raise AssertionError("open fora do SQLite no arquivo do banco")

def analisar(_ticker):
    if modo == "queda":
        os._exit(77)
    print("pronto", flush=True)
    sys.stdin.read(1)
    return _resultado()

if modo != "queda":
    sys.addaudithook(impedir_open)
with closing(sqlite3.connect(caminho)) as conn:
    agora = _as_of(hora=8).replace(minute=30)
    from sentinela.services import fechamento
    resultado = fechamento.executar(
        conn, as_of=agora, agora=agora, tickers=["AAAA3"], analisar=analisar,
        saida=Path(pasta),
    )
sys.exit(resultado.saida)
"""


def _banco_vazio(tmp_path):
    caminho = tmp_path / "fechamento.db"
    with closing(sqlite3.connect(caminho)) as conn:
        migracoes.aplicar(conn)
    return caminho


def test_dois_processos_so_abrem_o_banco_pelo_sqlite(tmp_path):
    caminho = _banco_vazio(tmp_path)
    cmd = [
        sys.executable,
        "-c",
        PROGRAMA,
        str(caminho),
        str(tmp_path / "saida"),
        "ativo",
    ]
    with subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as primeiro:
        try:
            assert select.select([primeiro.stdout], [], [], 30)[0], (
                "primeiro processo não sinalizou"
            )
            pronto = primeiro.stdout.readline()
            if not pronto:
                pytest.fail(primeiro.stderr.read())
            assert pronto.strip() == "pronto"
            segundo = subprocess.run(
                cmd, input="", capture_output=True, text=True, timeout=30, check=False
            )
            assert segundo.returncode == fechamento.SAIDA_SOBREPOSICAO, segundo.stderr
        finally:
            _, erros = primeiro.communicate("x", timeout=20)
        assert primeiro.returncode == fechamento.SAIDA_OK, erros
    assert caminho.with_suffix(".db.fechamento.lock").is_file()
    with closing(sqlite3.connect(caminho)) as conn:
        assert conn.execute("SELECT estado FROM fechamentos").fetchone() == (
            "concluido",
        )
        assert conn.execute("SELECT motivo FROM fechamento_tentativas").fetchone() == (
            fechamento.MOTIVO_SOBREPOSICAO,
        )


def test_nova_execucao_no_mesmo_dia_apos_queda(tmp_path):
    caminho = _banco_vazio(tmp_path)
    saida = tmp_path / "saida"
    cmd = [sys.executable, "-c", PROGRAMA, str(caminho), str(saida), "queda"]
    assert (
        subprocess.run(cmd, capture_output=True, timeout=30, check=False).returncode
        == 77
    )
    with closing(sqlite3.connect(caminho)) as conn:
        assert conn.execute("SELECT estado, inicio FROM fechamentos").fetchone() == (
            "iniciado",
            _as_of(hora=8).replace(minute=30).isoformat(),
        )
        resultado = _executar(conn, saida, hora=9)
        assert (resultado.estado, resultado.saida) == ("concluido", 0)
        assert conn.execute(
            "SELECT dia, estado, inicio FROM fechamentos"
        ).fetchone() == (
            D.isoformat(),
            "concluido",
            _as_of(hora=9).isoformat(),
        )
