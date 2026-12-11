"""BUG-4-72 (C7): o backup em E: exige a montagem Windows no WSL."""

from contextlib import closing
from datetime import timedelta
from pathlib import Path

import pytest

from sentinela.services import backup_diario, fechamento
from tests.test_backup_diario import TERCA, _banco, _conn_com


def test_backup_em_e_desmontado_falha_antes_do_snapshot(tmp_path, monkeypatch):
    ponto = tmp_path / "e"
    ponto.mkdir()
    monkeypatch.setattr(backup_diario, "PONTO_DRIVE_E", ponto)
    monkeypatch.setattr(backup_diario, "PASTA_PROIBIDA", tmp_path / "proibida")
    dia = TERCA.date()
    banco = _banco(tmp_path, dia)

    codigo, registro = backup_diario.executar(
        banco, raiz=ponto / "sentinela-backups", estados=tmp_path / "backup",
        local=tmp_path / "local", agora=TERCA,
    )

    assert codigo == backup_diario.SAIDA_FALHA
    assert registro["estado"] == "falhou"
    assert "E:" in registro["motivo"]
    assert list(ponto.iterdir()) == []
    assert not (tmp_path / "local").exists()
    with closing(_conn_com((dia.isoformat(), "concluido"))) as conn:
        (incidente,) = fechamento.backup_anterior(conn, tmp_path, dia + timedelta(days=1))
    assert incidente["nivel"] == "bloqueio"
    assert incidente["origem"] == dia.isoformat()


@pytest.mark.parametrize(
    ("ponto", "tipo", "origem", "opcoes", "esperado"),
    [
        ("/mnt/e", "drvfs", "E:", "rw", True),
        ("/mnt/e", "9p", "e:", "rw,aname=drvfs;path=E", True),
        ("/mnt/e", "9p", "E:", "rw,aname=outro;", False),
        ("/mnt/e", "9p", "E:", "rw,aname=drvfs2;path=E", False),
        ("/mnt/e", "ext4", "E:", "rw", False),
        ("/mnt/e", "drvfs", "F:", "rw", False),
        ("/mnt/f", "drvfs", "E:", "rw", False),
    ],
)
def test_reconhece_apenas_a_montagem_windows_e(monkeypatch, ponto, tipo, origem, opcoes, esperado):
    dados = (
        "7 1 8:0 / / rw - ext4 /dev/sda rw\n"
        f"8 7 0:8 / {ponto} rw - {tipo} {origem} {opcoes}\n"
    )

    def ler(caminho, *args, **kwargs):
        assert caminho == Path("/proc/self/mountinfo")
        return dados

    monkeypatch.setattr(Path, "read_text", ler)
    assert backup_diario._drive_e_montado() is esperado
