"""O índice só pode ser dividido no mesmo fechamento, banco e dia."""

import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from sentinela.services import historico


def test_indice_por_banco_e_dia(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(historico.universo, "indice_em", lambda *_: object())
    banco = tmp_path / "a.db"
    corte = datetime.fromisoformat("2026-12-14T08:00:00-03:00")

    def indice(arquivo: Path = banco, instante: datetime = corte) -> object:
        with closing(sqlite3.connect(arquivo)) as conn:
            motor = historico.motor_do_banco(conn, instante)
            return motor.referencia.indice(instante)

    with historico.indice_do_fechamento(banco, corte.date()):
        primeiro = indice()
        assert indice() is primeiro
        assert indice(tmp_path / "b.db") is not primeiro
        assert indice(instante=corte + timedelta(days=1)) is not primeiro
        assert indice() is primeiro
    assert indice() is not primeiro
    with historico.indice_do_fechamento(banco, corte.date()):
        assert indice() is not primeiro
