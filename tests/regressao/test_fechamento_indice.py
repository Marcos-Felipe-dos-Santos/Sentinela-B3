"""O índice só pode ser dividido no mesmo fechamento, banco e dia."""

import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from sentinela.services import historico


def test_indice_por_banco_e_dia(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    datas: list[date] = []

    def montar(conn: sqlite3.Connection, dia: date, cadastro: pd.DataFrame) -> object:
        assert isinstance(conn, sqlite3.Connection)
        assert isinstance(cadastro, pd.DataFrame)
        datas.append(dia)
        return object()

    monkeypatch.setattr(historico.universo, "indice_em", montar)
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
    dia = corte.date()
    assert datas == [dia, dia, dia + timedelta(days=1), dia, dia]


def test_cli_divide_indice_so_entre_ativos_da_rodada(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sentinela import cli

    monkeypatch.chdir(tmp_path)
    dias: list[date] = []
    montar = historico.universo.indice_em

    def contar(conn: sqlite3.Connection, dia: date, cadastro: pd.DataFrame) -> object:
        dias.append(dia)
        return montar(conn, dia, cadastro)

    monkeypatch.setattr(historico.universo, "indice_em", contar)
    lista = tmp_path / "lista.txt"
    lista.write_text("TSTE3\nTSTF3\n", encoding="utf-8")
    for _ in range(2):
        cli.main(
            [
                "fechamento",
                "--sem-coleta",
                "--banco",
                str(tmp_path / "banco.db"),
                "--saida",
                str(tmp_path / "saida"),
                "--watchlist",
                str(lista),
                "--as-of",
                "2026-12-14T08:00:00-03:00",
            ]
        )
    assert dias == [date(2026, 12, 14)] * 2
