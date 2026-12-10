"""Ficha de fechamento §2: o universo consulta a B3 às segundas e publica por anúncio."""

from datetime import date

import pytest

from scripts.backfill_fase3 import Backfill, Fontes
from sentinela.services import fechamento
from tests import test_fechamento
from tests.test_fechamento import (
    _as_of,
    _executar,
    _fontes_padrao,
    _provento_com_data,
)

conn = test_fechamento.conn

SEGUNDA = date(2026, 12, 7)
QUINTA = date(2026, 12, 10)


def _medir(conn, monkeypatch, tmp_path, dia, obter):
    backfill = Backfill(
        conn,
        tmp_path / "brutos",
        tmp_path / "coleta" / dia.isoformat(),
        Fontes(obter_b3=obter, agora=lambda: _as_of(dia), pausa=0),
    )
    fontes, _ = _fontes_padrao(
        conn, monkeypatch, dia=dia, backfill=backfill, universo_cvm=[2]
    )
    return _executar(conn, tmp_path, dia=dia, fontes=[fontes["proventos_universo"]])


def _b3_sem_eventos(url):
    if "GetDetail" in url:
        corpo = {"tradingName": "EMPRESA TESTE", "issuingCompany": "TEST"}
    elif "GetListedCashDividends" in url:
        corpo = {"results": [], "page": {"totalRecords": 0, "totalPages": 1}}
    else:
        corpo = [{"cashDividends": [], "stockDividends": []}]
    return corpo, {"url": url, "sha256": "h"}


def _b3_fora(_url):
    raise OSError("B3 indisponível")


@pytest.mark.parametrize("ultima_data", [None, date(2026, 10, 30)])
def test_segunda_sem_evento_novo_renova_a_coleta(
    conn, monkeypatch, tmp_path, ultima_data
):
    if ultima_data:
        _provento_com_data(conn, ultima_data)
    segunda = _medir(conn, monkeypatch, tmp_path, SEGUNDA, _b3_sem_eventos)
    quinta = _medir(conn, monkeypatch, tmp_path, QUINTA, _b3_fora)
    for execucao, estado in [(segunda, fechamento.OK), (quinta, fechamento.NAO_VENCEU)]:
        registro = execucao.saude["proventos_universo"]
        assert registro["estado"] == estado
        assert registro["ultima_coleta_ok"] == _as_of(SEGUNDA).isoformat()
        assert registro["ultima_data_coberta"] == (
            ultima_data.isoformat() if ultima_data else None
        )
        assert registro["atraso"] == 0
        assert not any(
            i["origem"] == "proventos_universo"
            for i in execucao.avisos + execucao.incidentes
        )


def test_segunda_perdida_aparece_mesmo_com_evento_recente(conn, monkeypatch, tmp_path):
    _provento_com_data(conn, SEGUNDA)
    quinta = _medir(conn, monkeypatch, tmp_path, QUINTA, _b3_fora)
    registro = quinta.saude["proventos_universo"]
    assert registro["estado"] == fechamento.ATRASADA
    assert registro["ultima_coleta_ok"] is None
    assert registro["atraso"] is None
    assert any(i["origem"] == "proventos_universo" for i in quinta.incidentes)


def test_falha_da_b3_na_segunda_preserva_coleta_da_semana_anterior(
    conn, monkeypatch, tmp_path
):
    anterior = date(2026, 11, 30)
    _provento_com_data(conn, date(2026, 10, 30))
    _medir(conn, monkeypatch, tmp_path, anterior, _b3_sem_eventos)
    segunda = _medir(conn, monkeypatch, tmp_path, SEGUNDA, _b3_fora)
    registro = segunda.saude["proventos_universo"]
    assert registro["estado"] == fechamento.FALHA
    assert "B3 indisponível" in registro["motivo"]
    assert registro["ultima_coleta_ok"] == _as_of(anterior).isoformat()
    assert registro["atraso"] == registro["tolerancia"] == 7
    assert any(i["origem"] == "proventos_universo" for i in segunda.avisos)
