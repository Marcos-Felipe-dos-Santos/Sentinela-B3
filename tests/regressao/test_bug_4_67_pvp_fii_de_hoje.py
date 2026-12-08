"""BUG-4-67 (F4-10): o aceite 2 da ficha FII 1.4 (§3d) também na análise de hoje.

Até o F4-10, a regra do P/VP do FII valia só no caminho histórico (decisão de 06/12/2026,
opção (b)). Na análise de hoje, o P/VP ficava no resultado mesmo sem VP datado (o do
yfinance ou da brapi, sem o Informe), com VP de mais de três meses civis ou sem a base entre
o mês do VP e o preço provada, e a competência e a idade do VP não apareciam. Aceite: VP
ausente, inválido, velho ou de base indeterminada geram motivo próprio e retiram o P/VP; o
bruto de cada fonte continua em `valores_por_fonte`; o fundo com base comprovada preserva o
P/VP mesmo com a lente de rendimento abstida.

Pela cascata real (`MarketEngine.buscar_dados_ticker`) e pelo serviço, com o relógio fixo em
15/09/2026 e fontes falsas: o Informe da CVM e o complemento da B3 do fundo.
"""

import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime
from unittest.mock import Mock

import pytest

import market_engine
from fii_engine import FIIEngine
from sentinela.data.store import migracoes
from sentinela.methods.fii_yield import FiiYield
from sentinela.services.analyze_asset import AnalysisService
from tests.test_market_engine import ReferenciaDosMapas, _engine, _historico
from tests.test_market_engine_fii_cvm import INFO, INFORME

AGORA = datetime(2026, 9, 15, 15, tzinfo=UTC)
RESPOSTA = {
    "code": "HGLG",
    "fund": "CSHG LOGISTICA FDO INV IMOB",
    "cashDividends": [],
    "stockDividends": [],
}
DESDOBRAMENTO = {"label": "DESDOBRAMENTO", "lastDatePrior": "10/09/2026"}


class _Relogio(datetime):
    @classmethod
    def now(cls, tz=None):
        return AGORA if tz is None else AGORA.astimezone(tz)


class _Informe:
    """`CVMFIIProvider` falso: o VP do Informe e um histórico de rendimento vazio."""

    def __init__(self, informe):
        self.informe = informe

    def obter_dados_fii(self, cnpj, as_of=None):
        return self.informe

    def obter_rendimentos_fii(self, cnpj, as_of=None):
        # sem registros, a lente de rendimento abstém; o P/VP não depende dela
        return {"registros": [], "proveniencia": {"documento": "Informe Mensal"}}


class _B3Fundos:
    def __init__(self, resposta):
        self.resposta = resposta

    def coletar(self, cnpj, ticker, agora):
        return {"resposta": self.resposta, "coleta": agora.isoformat()}


def _motor(monkeypatch, informe=INFORME, resposta=RESPOSTA):
    monkeypatch.setattr(market_engine, "datetime", _Relogio)
    engine = _engine(monkeypatch, info=INFO, historico=_historico(90.0))
    engine.cvm_fii = _Informe(informe)
    engine.referencia = ReferenciaDosMapas()  # o CNPJ e a classe vêm do índice
    if resposta is not None:
        engine.b3_fundos = _B3Fundos(resposta)
    return engine


def _cascata(monkeypatch, **kwargs):
    return _motor(monkeypatch, **kwargs).buscar_dados_ticker("HGLG11")


def test_pvp_de_outra_fonte_sem_vp_datado_sai_do_resultado(monkeypatch):
    dados = _cascata(monkeypatch, informe=None)
    assert dados["vp_fii"] == {
        "competencia": None,
        "idade_meses": None,
        "valor_cota": None,
        "abstencao_pvp": market_engine.MOTIVO_PVP_VP_INVALIDO,
    }
    assert "pvp" not in dados
    assert dados["field_provenance"]["pvp"]["value"] is None
    # o bruto da fonte continua distinguível do resultado
    assert dados["valores_por_fonte"]["yfinance"]["pvp"] == pytest.approx(1.5)


def test_vp_com_mais_de_tres_meses_civis_sai_do_resultado(monkeypatch):
    dados = _cascata(monkeypatch, informe={**INFORME, "dt_referencia": "2026-05-01"})
    assert dados["vp_fii"] == {
        "competencia": "2026-05",
        "idade_meses": 4,
        "valor_cota": 100.0,
        "abstencao_pvp": market_engine.MOTIVO_PVP_IDADE.format(
            competencia="2026-05", idade=4
        ),
    }
    assert "pvp" not in dados
    assert dados["valores_por_fonte"]["CVM"]["pvp"] == pytest.approx(0.9)


@pytest.mark.parametrize(
    "resposta",
    [
        None,  # sem o complemento da B3
        {**RESPOSTA, "stockDividends": None},  # estrutura inválida
        {**RESPOSTA, "code": "XPML"},  # outro fundo
        {**RESPOSTA, "stockDividends": [DESDOBRAMENTO]},  # evento de base depois do VP
        # o primeiro dia do mês do VP já está no intervalo
        {**RESPOSTA, "stockDividends": [{**DESDOBRAMENTO, "lastDatePrior": "01/08/2026"}]},
    ],
)
def test_base_indeterminada_sai_do_resultado(monkeypatch, resposta):
    dados = _cascata(monkeypatch, resposta=resposta)
    assert dados["vp_fii"]["competencia"] == "2026-08"
    assert dados["vp_fii"]["abstencao_pvp"] == market_engine.MOTIVO_PVP_BASE
    assert "pvp" not in dados
    assert dados["field_provenance"]["pvp"]["value"] is None


def test_base_comprovada_mostra_competencia_e_idade_e_mantem_o_pvp(monkeypatch):
    # o desdobramento antes do mês do VP não afeta a base
    anterior = {**DESDOBRAMENTO, "lastDatePrior": "31/07/2026"}
    dados = _cascata(monkeypatch, resposta={**RESPOSTA, "stockDividends": [anterior]})
    assert dados["vp_fii"] == {
        "competencia": "2026-08",
        "idade_meses": 1,
        "valor_cota": 100.0,
        "abstencao_pvp": None,
    }
    assert dados["pvp"] == pytest.approx(0.9)
    assert dados["field_provenance"]["pvp"]["provenance"]["source"] == "CVM"


def _analisar(monkeypatch, **kwargs):
    """`AnalysisService.analisar` na data de hoje, com o banco de resultados em memória."""
    tecnico = Mock()
    tecnico.calcular_indicadores.return_value = {}
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        servico = AnalysisService(
            _motor(monkeypatch, **kwargs), Mock(), FIIEngine(), tecnico,
            hoje=date(2026, 9, 15), conexao_resultados=conn,
        )  # fmt: skip
        return servico.analisar("HGLG11", AGORA, use_ai=False).raw


def test_servico_de_hoje_preserva_o_pvp_com_a_lente_abstida(monkeypatch):
    """[e2e] O serviço na data de hoje: lente de rendimento abstida, P/VP de base provada."""
    raw = _analisar(monkeypatch)
    assert raw["lentes"][FiiYield.nome]["abstencao"] is not None
    assert raw["vp_fii"]["abstencao_pvp"] is None
    assert raw["pvp"] == pytest.approx(0.9)


def test_servico_de_hoje_mostra_o_motivo_sem_o_pvp(monkeypatch):
    """[e2e] Sem VP datado, o serviço de hoje mostra o motivo e não usa o P/VP de outra fonte."""
    raw = _analisar(monkeypatch, informe=None)
    assert raw["vp_fii"]["abstencao_pvp"] == market_engine.MOTIVO_PVP_VP_INVALIDO
    assert raw["pvp"] is None
