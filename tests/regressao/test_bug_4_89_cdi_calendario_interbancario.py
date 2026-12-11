"""BUG-4-89 (G4): SGS 12 tem data-base em dia interbancário sem pregão B3."""

from datetime import date, datetime

from sentinela.services import fechamento
from tests import test_fechamento
from tests.test_fechamento import conn  # noqa: F401 - fixture SQLite em memória


def test_coleta_de_cdi_em_janeiro_inclui_ultimo_dia_interbancario(conn, monkeypatch):
    # SGS 12 de 30/12/2022: 0,050788%. O COTAHIST termina em 29/12 (BUG-3-32).
    dia = date(2023, 1, 2)
    coleta = datetime(2023, 1, 2, 14, 17, tzinfo=fechamento.FUSO)
    monkeypatch.setattr(test_fechamento, "COLETA", coleta)
    fontes, chamadas = test_fechamento._fontes_padrao(conn, monkeypatch, dia=dia)
    fontes["cdi"].coletar()
    assert chamadas == [("cdi", date(2022, 12, 30), coleta)]
