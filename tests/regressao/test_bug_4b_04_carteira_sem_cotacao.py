"""Aba Carteira em execução, com banco temporário e cotações falsas (F4B-16, F4-19)."""

import math
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from database import DatabaseManager

APP = Path(__file__).resolve().parents[2] / "app.py"


def _abrir(monkeypatch, tmp_path, cotacoes):
    monkeypatch.chdir(tmp_path)
    st.cache_resource.clear()
    st.cache_data.clear()
    monkeypatch.setattr(
        "market_engine.MarketEngine.buscar_dados_ticker",
        lambda self, ticker, **k: cotacoes[ticker],
    )
    banco = DatabaseManager()
    for ticker in cotacoes:
        assert banco.adicionar_posicao(ticker, 10, 20.0)
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    at.sidebar.radio[0].set_value("Carteira").run()
    assert not at.exception
    return at


def _tabela(at):
    return at.dataframe[0].value.set_index("ticker")


@pytest.mark.parametrize(
    "resposta",
    [None, {}, {"preco_atual": 0}, {"preco_atual": math.nan}, {"preco_atual": None}],
)
def test_posicao_sem_cotacao_nao_vira_perda_total(monkeypatch, tmp_path, resposta):
    at = _abrir(
        monkeypatch, tmp_path, {"TSTA3": {"preco_atual": 22.0}, "TSTB4": resposta}
    )
    tabela = _tabela(at)
    assert tabela.loc["TSTA3", "Rentabilidade %"] == pytest.approx(10)
    assert tabela.loc["TSTA3", "Situação"] == "cotado"
    assert tabela.loc["TSTB4", "Situação"] == "sem cotação"
    for coluna in ("Preço Atual", "Valor Atual", "Rentabilidade %"):
        assert math.isnan(tabela.loc["TSTB4", coluna])
    assert [(m.label, m.value) for m in at.metric] == [
        ("Patrimônio com cotação (parcial)", "R$ 220.00")
    ]
    assert any("Sem cotação agora: TSTB4." in w.value for w in at.warning)


def test_carteira_toda_cotada_mostra_o_total(monkeypatch, tmp_path):
    at = _abrir(
        monkeypatch,
        tmp_path,
        {"TSTA3": {"preco_atual": 22.0}, "TSTB4": {"preco_atual": 5}},
    )
    assert [(m.label, m.value) for m in at.metric] == [
        ("Patrimônio Total", "R$ 270.00")
    ]
    assert not any("Sem cotação" in w.value for w in at.warning)


def test_carteira_sem_nenhuma_cotacao_nao_mostra_zero(monkeypatch, tmp_path):
    at = _abrir(monkeypatch, tmp_path, {"TSTA3": None})
    assert [(m.label, m.value) for m in at.metric] == [("Patrimônio Total", "—")]


def _remover(at, ticker):
    at.text_input(key="remover_ticker").set_value(ticker)
    at.button(key="btn_remover").click().run()
    assert not at.exception
    return at


def test_remover_ticker_ausente_nao_diz_que_removeu(monkeypatch, tmp_path):
    at = _remover(
        _abrir(monkeypatch, tmp_path, {"TSTA3": {"preco_atual": 22.0}}), "XXXX3"
    )
    assert [e.value for e in at.error] == [
        "XXXX3 não está na carteira: nada foi removido."
    ]
    assert not at.success
    assert [p["ticker"] for p in DatabaseManager().listar_carteira()] == ["TSTA3"]


def test_remover_ticker_presente(monkeypatch, tmp_path):
    _remover(_abrir(monkeypatch, tmp_path, {"TSTA3": {"preco_atual": 22.0}}), "tsta3")
    assert DatabaseManager().listar_carteira() == []
