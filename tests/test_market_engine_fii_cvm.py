"""VPA e P/VP oficiais do FII pela cascata (F2A-11; E-10, armadilha 9).

O `CVMFIIProvider` nunca rodava: o `app.py` monta `FIIEngine()` sem provedor. A busca vai
para a cascata: Informe Mensal pelo CNPJ do índice oficial (sem reserva no mapa desde o F2A-31).
"""

import pytest

from market_engine import MOTIVO_PVP_VP_INVALIDO
from tests.test_market_engine import ReferenciaDosMapas, _engine, _historico

INFO = {
    "currentPrice": 90.0,
    "priceToBook": 1.5,
    "dividendYield": 9.0,
    "quoteType": "MUTUALFUND",
}
INFORME = {
    "cnpj_fundo": "11.728.688/0001-47",
    "dt_referencia": "2026-08-01",
    "patrimonio_liquido": 5_000_000_000.0,
    "cotas_emitidas": 50_000_000.0,
    "valor_cota": 100.0,
    "vacancia_fisica": None,
    "proveniencia": {"documento": "Informe Mensal", "periodo_referencia": "2026-08-01"},
}


class _InformeFalso:
    def __init__(self, resposta=None, erro=None):
        self.resposta, self.erro, self.cnpjs = resposta, erro, []

    def obter_dados_fii(self, cnpj):
        self.cnpjs.append(cnpj)
        if self.erro:
            raise self.erro
        return self.resposta


def _cascata(monkeypatch, informe):
    engine = _engine(monkeypatch, info=INFO, historico=_historico(90.0))
    engine.cvm_fii = informe
    engine.referencia = ReferenciaDosMapas()  # F2A-31: o CNPJ vem só do índice
    return engine.buscar_dados_ticker("HGLG11")  # FII do mapa público


def test_fii_recebe_pvp_oficial_pela_cascata(monkeypatch):
    informe = _InformeFalso(INFORME)
    dados = _cascata(monkeypatch, informe)
    assert informe.cnpjs == ["11.728.688/0001-47"]  # do mapa, sem o índice oficial
    assert dados["vpa"] == 100.0
    # preço ÷ valor da cota, sobre o 1,5 do yfinance; sem o complemento da B3, a base entre o
    # VP e o preço fica indeterminada e o P/VP só no bruto da CVM (F4-10, BUG-4-67)
    assert dados["valores_por_fonte"]["CVM"]["pvp"] == pytest.approx(0.9)
    assert "pvp" not in dados
    assert dados["vp_fii"]["competencia"] == "2026-08"
    assert dados["vp_fii"]["valor_cota"] == 100.0
    assert dados["patrimonio_liquido"] == 5_000_000_000.0
    assert dados["cotas_emitidas"] == 50_000_000.0
    assert dados["cvm_fii_dt_referencia"] == "2026-08-01"
    assert dados["cvm_disponivel"] is True
    assert dados["proveniencia"]["vpa"] == INFORME["proveniencia"]


@pytest.mark.parametrize(
    "informe",
    [
        _InformeFalso(erro=OSError("sem rede")),
        _InformeFalso(None),
        _InformeFalso({**INFORME, "valor_cota": 0.0}),
    ],
)
def test_falha_do_informe_mantem_as_outras_fontes(monkeypatch, informe):
    dados = _cascata(monkeypatch, informe)
    # F4-10: o do yfinance fica só no bruto da fonte; sem VP datado, sai do resultado
    assert dados["valores_por_fonte"]["yfinance"]["pvp"] == 1.5
    assert "pvp" not in dados
    assert dados["vp_fii"]["abstencao_pvp"] == MOTIVO_PVP_VP_INVALIDO
    assert "vpa" not in dados
    assert dados["cvm_disponivel"] is False
    if informe.erro:
        assert "Informe Mensal do FII indisponível: sem rede" in dados["riscos_dados"]


def test_acao_nao_consulta_o_informe(monkeypatch):
    informe = _InformeFalso(INFORME)
    engine = _engine(monkeypatch, info=INFO, historico=_historico(90.0))
    engine.cvm_fii = informe
    engine.buscar_dados_ticker("PETR4")
    assert informe.cnpjs == []


def test_cnpj_do_indice_tem_prioridade(monkeypatch):
    informe = _InformeFalso(INFORME)
    engine = _engine(monkeypatch, info=INFO, historico=_historico(90.0))
    engine.cvm_fii = informe
    dados = {
        "ticker": "HGLG11",
        "cnpj": "99.999.999/0001-99",
        "preco_atual": 90.0,
        "riscos_dados": [],
    }
    assert engine._buscar_cvm_fii("HGLG11", dados) is True
    assert informe.cnpjs == ["99.999.999/0001-99"]


def test_informe_grava_valores_por_fonte(monkeypatch):
    # F2B-16 (BUG-2A-12): o que o Informe entregou fica em `valores_por_fonte['CVM']`.
    dados = _cascata(monkeypatch, _InformeFalso(INFORME))
    assert dados["valores_por_fonte"]["CVM"] == {
        "vpa": 100.0,
        "pvp": pytest.approx(0.9),
        "patrimonio_liquido": 5_000_000_000.0,
    }
    assert dados["valores_por_fonte"]["yfinance"]["pvp"] == pytest.approx(1.5)


# ── avisos de cobertura do FII (F2B-17; BUG-2A-13) ───────────────────────────


def test_fii_nao_recebe_o_aviso_de_cobertura_das_companhias(monkeypatch):
    from market_engine import RISCO_FORA_DA_CVM
    from tests.test_market_engine import FakeCVM

    engine = _engine(monkeypatch, info=INFO, historico=_historico(90.0), cvm=FakeCVM())
    engine.cvm_fii = _InformeFalso(INFORME)
    dados = engine.buscar_dados_ticker("HGLG11")  # FII do índice falso, sem CD_CVM
    assert dados["vpa"] == 100.0
    assert RISCO_FORA_DA_CVM not in dados["riscos_dados"]


def test_fii_sem_indice_tem_o_aviso_de_referencia(monkeypatch):
    from market_engine import RISCO_SEM_REFERENCIA

    engine = _engine(monkeypatch, info=INFO, historico=_historico(90.0))  # sem índice
    engine.cvm_fii = _InformeFalso(INFORME)
    dados = engine.buscar_dados_ticker("HGLG11")
    assert dados["riscos_dados"].count(RISCO_SEM_REFERENCIA) == 1


def test_fii_sem_cnpj_tem_o_aviso_do_informe(monkeypatch):
    from market_engine import RISCO_FII_FORA_DO_INFORME, RISCO_FORA_DA_CVM
    from tests.test_market_engine_referencia import FakeReferencia, _indice, _registro

    registro = _registro("TSTF11", classe="FII", especie=None, cnpj=None, cd_cvm=None)
    engine = _engine(monkeypatch, info=INFO, historico=_historico(90.0))
    engine.referencia = FakeReferencia(_indice(registro))
    engine.cvm_fii = _InformeFalso(INFORME)
    dados = engine.buscar_dados_ticker("TSTF11")
    assert engine.cvm_fii.cnpjs == []
    assert RISCO_FII_FORA_DO_INFORME == "FII fora da cobertura do Informe Mensal"
    assert RISCO_FII_FORA_DO_INFORME in dados["riscos_dados"]
    assert RISCO_FORA_DA_CVM not in dados["riscos_dados"]


def test_informe_com_data_ilegivel_vira_aviso_sem_numero(monkeypatch):
    # F2B-2 (aceite Gemini HEAD60e61e2): a abstenção do provedor chega com o motivo.
    informe = _InformeFalso(
        {"abstencao": "Informe Mensal com Data_Referencia ilegível"}
    )
    dados = _cascata(monkeypatch, informe)
    assert "pvp" not in dados  # F4-10: o 1,5 do yfinance fica só no bruto da fonte
    assert dados["vp_fii"]["abstencao_pvp"] == MOTIVO_PVP_VP_INVALIDO
    assert "vpa" not in dados
    assert (
        "Informe Mensal do FII não usado: Informe Mensal com Data_Referencia ilegível"
        in dados["riscos_dados"]
    )
