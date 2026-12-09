"""BUG-4-72 (C7): o backup em E: exige a montagem Windows no WSL."""

from contextlib import closing
from datetime import timedelta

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
