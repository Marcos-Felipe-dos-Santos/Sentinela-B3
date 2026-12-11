"""BUG-4-89 (G4): SGS 12 tem data-base em dia interbancário sem pregão B3."""

import sqlite3
from contextlib import closing
from datetime import date, datetime

from sentinela.data.store import migracoes
from sentinela.services import fechamento
from tests import test_fechamento


def test_coleta_de_cdi_em_janeiro_inclui_ultimo_dia_interbancario(monkeypatch):
    # SGS 12 de 30/12/2022: 0,050788%. O COTAHIST termina em 29/12 (BUG-3-32).
    dia = date(2023, 1, 2)
    coleta = datetime(2023, 1, 2, 14, 17, tzinfo=fechamento.FUSO)
    monkeypatch.setattr(test_fechamento, "COLETA", coleta)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        fontes, chamadas = test_fechamento._fontes_padrao(conn, monkeypatch, dia=dia)
        fontes["cdi"].coletar()
    assert chamadas == [("cdi", date(2022, 12, 30), coleta)]
