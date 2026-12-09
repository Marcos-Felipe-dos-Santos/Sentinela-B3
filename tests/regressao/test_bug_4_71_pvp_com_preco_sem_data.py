"""BUG-4-71 (C2): a ficha FII 1.4 exige prova da base até a cotação usada."""

import pytest

from market_engine import MOTIVO_PVP_BASE
from tests.regressao.test_bug_4_67_pvp_fii_de_hoje import _analisar


def test_servico_abstem_pvp_quando_o_indice_da_cotacao_nao_tem_data(monkeypatch):
    monkeypatch.setattr("market_engine._data_do_fechamento", lambda _indice: None)

    raw = _analisar(monkeypatch)

    assert raw["pvp"] is None
    assert raw["vp_fii"]["abstencao_pvp"] == MOTIVO_PVP_BASE
    assert raw["valores_por_fonte"]["CVM"]["pvp"] == pytest.approx(0.9)
