"""Ficha de fechamento §2.1: a tolerância CVM vale sobre a coleta."""

from dataclasses import replace
from datetime import date

import pytest

from sentinela.services import fechamento
from tests import test_fechamento
from tests.test_fechamento import _as_of, _Backfill, _executar, _fontes_padrao

conn = test_fechamento.conn


@pytest.mark.parametrize("nome", ["dfp", "itr", "fca", "fre", "fii_informe"])
def test_cvm_revalida_sem_publicacao_nova(conn, monkeypatch, tmp_path, nome):
    dia = date(2026, 12, 10)
    antiga = date(2026, 11, 5)
    backfill = _Backfill(brutos=tmp_path)
    fontes, _ = _fontes_padrao(conn, monkeypatch, backfill=backfill, dia=dia)

    fonte = replace(fontes[nome], cobertura=lambda _: antiga)
    primeira = _executar(conn, tmp_path, dia=dia, fontes=[fonte])
    assert primeira.saude[nome]["estado"] == fechamento.OK
    assert primeira.saude[nome]["atraso"] == 0
    assert primeira.saude[nome]["ultima_data_coberta"] == antiga.isoformat()

    depois = _as_of(dia).replace(hour=9)
    saude, ocorrencias = fechamento.coletar_e_medir(conn, [fonte], dia, depois)
    assert backfill.chamadas == [(nome.upper(), 2025), (nome.upper(), 2026)]
    assert saude[nome]["ultima_coleta_ok"] == primeira.saude[nome]["ultima_coleta_ok"]
    assert saude[nome]["estado"] == fechamento.NAO_VENCEU
    assert ocorrencias == []


@pytest.mark.parametrize("falha", [False, True])
def test_cvm_cache_ou_falha_nao_renova_coleta(conn, monkeypatch, tmp_path, falha):

    antiga, hoje = date(2026, 12, 6), date(2026, 12, 10)
    for dia in (antiga, hoje):
        backfill = _Backfill(
            brutos=tmp_path, falhas={"DFP"} if falha and dia == hoje else ()
        )
        if dia == hoje and not falha:
            backfill.estado |= {"DFP:2025": "ok", "DFP:2026": "ok"}
        fontes, _ = _fontes_padrao(conn, monkeypatch, backfill=backfill, dia=dia)
        fonte = replace(fontes["dfp"], cobertura=lambda _: antiga)
        execucao = _executar(conn, tmp_path, dia=dia, fontes=[fonte])
        if dia == antiga:
            coleta = execucao.saude["dfp"]["ultima_coleta_ok"]

    registro = execucao.saude["dfp"]
    assert registro["ultima_coleta_ok"] == coleta
    assert registro["ultima_data_coberta"] == antiga.isoformat()
    assert registro["atraso"] == 4
    assert registro["estado"] == (fechamento.FALHA if falha else fechamento.ATRASADA)
    assert any(i["origem"] == "dfp" for i in execucao.incidentes)
    assert backfill.chamadas == (
        [("DFP", 2025), ("DFP", 2026)] if falha else []
    )
