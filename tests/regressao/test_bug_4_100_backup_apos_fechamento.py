"""D27, BUG-4-100: o backup de horário fixo era pulado quando o fechamento passava das 12h."""

import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pytest

from sentinela.data.store import migracoes
from sentinela.services import backup_diario
from sentinela.services.fechamento import FUSO

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "fechamento-wsl.sh"
REPESCAGEM = RAIZ / "scripts" / "backup-wsl.sh"


def _ambiente(tmp_path, corpo):
    python = tmp_path / "python-falso"
    python.write_text(f"#!/bin/sh\n{corpo}\n")
    python.chmod(0o755)
    return {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path / "home"),
        "REGISTRO": str(tmp_path / "registro.txt"),
        "SENTINELA_PYTHON": str(python),
        "SENTINELA_LOGS": str(tmp_path / "logs"),
        "SENTINELA_LOGS_BACKUP": str(tmp_path / "logs-backup"),
        "SENTINELA_DESTINO": str(tmp_path / "destino"),
    }


def _rodar(script, env, tmp_path):
    return subprocess.run(
        ["/bin/sh", str(script)], cwd=tmp_path, env=env, timeout=60, check=False
    ).returncode


@pytest.mark.parametrize(
    ("fechamento", "backup", "comandos"),
    [
        (0, 0, ["fechamento", "backup"]),
        (2, 0, ["fechamento", "backup"]),  # concluído com Bloqueio também tem cópia
        (0, 2, ["fechamento", "backup"]),  # a falha do backup não muda a saída
        (3, 0, ["fechamento"]),  # outro fechamento ativo: ele chama o backup dele
        (127, 0, ["fechamento"]),
    ],
)
def test_lancador_chama_o_backup_ao_terminar(tmp_path, fechamento, backup, comandos):
    corpo = (
        'echo "$3" >> "$REGISTRO"\n'
        f'case "$3" in fechamento) exit {fechamento};; *) exit {backup};; esac'
    )
    env = _ambiente(tmp_path, corpo)
    assert _rodar(SCRIPT, env, tmp_path) == fechamento
    assert (tmp_path / "registro.txt").read_text().split() == comandos
    (log,) = (tmp_path / "logs").glob("*.log")
    fim = [f"codigo_saida={fechamento}"]
    if backup:  # só a falha do backup aparece no log do fechamento
        fim.append(f"backup_codigo_saida={backup}")
    assert log.read_text().splitlines()[-len(fim) :] == fim
    logs_backup = list((tmp_path / "logs-backup").glob("backup-*.log"))
    assert len(logs_backup) == comandos.count("backup")
    for registro in logs_backup:
        assert f"--destino {tmp_path / 'destino'}" in registro.read_text()
        assert registro.read_text().splitlines()[-1] == f"codigo_saida={backup}"


def test_backup_sem_pasta_de_log_deixa_rastro_no_log_do_fechamento(tmp_path):
    env = _ambiente(tmp_path, "exit 0")
    (tmp_path / "logs-backup").write_text("não é pasta")
    assert _rodar(SCRIPT, env, tmp_path) == 0
    (log,) = (tmp_path / "logs").glob("*.log")
    linhas = log.read_text().splitlines()
    assert "codigo_saida=0" in linhas
    assert linhas[-1] == "backup_codigo_saida=4"


BACKUP_REAL = """
import sys
from pathlib import Path
from sentinela import cli
from sentinela.services import backup_diario
tmp = Path(sys.argv[1])
backup_diario.PASTA_PROIBIDA = tmp / "proibida"
sys.exit(cli.main(sys.argv[4:] + [
    "--banco", str(tmp / "sentinela_store.db"), "--saida", str(tmp / "saida"),
    "--local", str(tmp / "local"),
]))
"""


def _com_banco_real(tmp_path, estado):
    """Banco temporário com o fechamento de hoje; `backup` roda o serviço de verdade."""
    hoje = datetime.now(FUSO).date().isoformat()
    banco = tmp_path / "sentinela_store.db"
    with closing(sqlite3.connect(banco)) as conn, conn:
        migracoes.aplicar(conn)
        conn.execute(
            "INSERT INTO fechamentos (dia, estado) VALUES (?, ?)", (hoje, estado)
        )
    programa = tmp_path / "backup_real.py"
    programa.write_text(BACKUP_REAL)
    corpo = (
        f'[ "$3" = fechamento ] && exit 0\n'
        f'PYTHONPATH="{RAIZ}" exec "{sys.executable}" "{programa}" "{tmp_path}" "$@"'
    )
    env = _ambiente(tmp_path, corpo)
    estado_do_dia = tmp_path / "saida" / "backup" / f"{hoje}.json"
    return banco, env, lambda: json.loads(estado_do_dia.read_text())


def _copias(tmp_path):
    return list((tmp_path / "destino" / "diario").glob("*/manifesto.json"))


def _repescar(env, tmp_path):
    return _rodar(
        REPESCAGEM, env | {"SENTINELA_LOGS": env["SENTINELA_LOGS_BACKUP"]}, tmp_path
    )


@pytest.mark.parametrize("estado", ["concluido", "concluido_com_falhas", "falhou"])
def test_repescagem_nao_duplica_o_backup_do_dia(tmp_path, estado):
    """Backup real pelos dois scripts: um dia apto tem uma cópia; um não apto, nenhuma."""
    _, env, ler = _com_banco_real(tmp_path, estado)
    assert _rodar(SCRIPT, env, tmp_path) == 0
    primeiro = ler()
    assert _repescar(env, tmp_path) == 0
    if estado == "falhou":
        assert primeiro["estado"] == backup_diario.NAO_EXECUTADO
        assert _copias(tmp_path) == []
    else:
        assert primeiro["estado"] == backup_diario.CONCLUIDO
        assert ler() == primeiro
        (copia,) = _copias(tmp_path)
        assert json.loads(copia.read_text())["sha256"] == primeiro["sha256"]


def test_repescagem_com_fechamento_rodando_nao_impede_o_backup_do_fim(tmp_path):
    """17/12/2026: a tarefa das 12h00 encontrou o fechamento `iniciado`, que acabou às 12h11."""
    banco, env, ler = _com_banco_real(tmp_path, "iniciado")
    assert _repescar(env, tmp_path) == 0
    # sem estado: a cópia fica para o backup encadeado (BUG-4-102)
    with pytest.raises(FileNotFoundError):
        ler()
    with closing(sqlite3.connect(banco)) as conn, conn:
        conn.execute("UPDATE fechamentos SET estado = 'concluido_com_falhas'")
    assert _rodar(SCRIPT, env, tmp_path) == 0
    assert ler()["estado"] == backup_diario.CONCLUIDO
    assert len(_copias(tmp_path)) == 1
