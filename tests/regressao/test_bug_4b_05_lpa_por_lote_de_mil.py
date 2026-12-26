"""LPA por lote de mil ações passava como LPA por ação (F4B-04).

Valores da DFP de 31/12/2025 (CVM). Na CBAV3 o LPA (185,91) é por mil ações e a quantidade
(651.073) está em milhares: as duas trocas se anulam e a escala saía UNIDADE, com VPA de
R$ 6.592. O FRE de 2026 dá 651.072.697 ações. Na CGRA4 a quantidade está em unidades e o LPA
(4.032) seguia para os métodos.
"""

from datetime import UTC, datetime

import pytest
import test_servico_historico
from test_market_engine_acoes_cvm import _composicao, _por_classe
from test_servico_historico import CADASTRO

from sentinela.data import acoes_cvm, series_cvm
from sentinela.data.acoes_cvm import Abstencao, LpaDivulgado
from sentinela.domain.units import Escala
from sentinela.services import historico
from tests.test_market_engine_referencia import _registro

banco = test_servico_historico.banco  # fixture

CBAV3 = {
    "lucro_controladores": 121_040_000.0,
    "pl_controladores": 4_291_888_000.0,
    "composicao_capital": _composicao(on=651_073.0, pn=0.0, tes_on=0.0, tes_pn=0.0),
}


def _contradicao(on=700.0, pn=400.0, escala=Escala.UNIDADE, **campos):
    base = {
        "especie": "ON", "classes_preferenciais": None, "acoes_por_unit": None,
        "shares_outstanding": None, "maior_negociada": None,
    }  # fmt: skip
    return acoes_cvm.contradicao_da_escala(
        _composicao(on=on, pn=pn, tes_on=0.0, tes_pn=0.0), escala, **{**base, **campos}
    )


def _cbav3(monkeypatch, shares):
    return _por_classe(
        monkeypatch, "TSTA3", {"ON": [185.91]}, shares=shares,
        registro=_registro("TSTA3", especie="ON"), **CBAV3,
    )  # fmt: skip


def test_cbav3_contradita_pelo_yfinance_se_abstem(monkeypatch):
    dados = _cbav3(monkeypatch, 651_072_697.0)
    for campo in ("lpa", "vpa", "pl", "pvp", "acoes_cvm", "lpa_cvm"):
        assert campo not in dados
    (motivo,) = [r for r in dados["riscos_dados"] if "contradita" in r]
    assert "651073 pela CVM e 651072697 pelo yfinance" in motivo


def test_sem_outra_fonte_a_escala_fica_como_inferida(monkeypatch):
    # Limite declarado: ausência de fonte não é contradição.
    assert _cbav3(monkeypatch, None)["vpa"] == pytest.approx(6_592.02, abs=5e-3)


def test_cgra4_lpa_por_mil_nao_chega_aos_metodos(monkeypatch):
    dados = _por_classe(
        monkeypatch, "TSTA4", {"ON": [4032.0], "PN": [4061.0]}, shares=13_606_052.0,
        lucro_controladores=83_855_000.0, pl_controladores=878_113_000.0,
        composicao_capital=_composicao(10_007_950.0, 13_949_369.0, 70_284.0, 343_317.0),
    )  # fmt: skip
    assert "lpa" not in dados and "pl" not in dados and "vpa" not in dados
    assert any(acoes_cvm.MOTIVO_LPA_FORA_DE_REAIS in r for r in dados["riscos_dados"])


def test_mais_negociadas_que_emitidas_contradiz():
    motivo = _contradicao(on=651_073.0, pn=0.0, maior_negociada=10_043_400)
    assert "10043400 ações negociadas" in motivo and "651073 emitidas" in motivo
    assert _contradicao(maior_negociada=1_100) is None
    assert _contradicao(maior_negociada=1_101) is not None
    assert _contradicao(escala=Escala.MIL, maior_negociada=1_101) is None
    # Unit: 400 units de 3 ações são 1.200 ações.
    unit = {"ON": 1, "PN": 2}
    assert _contradicao(acoes_por_unit=unit, maior_negociada=400) is not None
    assert _contradicao(acoes_por_unit=unit, maior_negociada=366) is None


@pytest.mark.parametrize(
    ("campos", "contradiz"),
    [
        ({"shares_outstanding": 1_100.0}, False),
        ({"shares_outstanding": 10_999.0}, False),
        ({"shares_outstanding": 11_000.0}, True),
        ({"shares_outstanding": 0.0}, False),
        # CVM acima da faixa: a espécie pequena explica; sem ela, contradiz.
        (
            {"on": 1_000.0, "pn": 10.0, "especie": "PN", "shares_outstanding": 10.0},
            False,
        ),
        ({"shares_outstanding": 1.0}, True),
        ({"shares_outstanding": 1.0, "classes_preferenciais": ["PNA", "PNB"]}, False),
        (
            {"shares_outstanding": 11_000.0, "classes_preferenciais": ["PNA", "PNB"]},
            True,
        ),
    ],
)
def test_contradicao_pelo_yfinance(campos, contradiz):
    assert (_contradicao(**campos) is not None) is contradiz


def test_lpa_em_reais_segue_e_so_a_razao_de_mil_abstem():
    def tratar(valor, lucro=2_000.0, acoes=1_000.0):
        return acoes_cvm.divulgados_em_reais({"ON": LpaDivulgado(valor)}, lucro, acoes)[
            "ON"
        ]

    # Lucro por ação 2,0: por lote de mil seriam 2.000; a faixa vai de 200 a 20.000.
    for valor in (200.0, 2_000.0, 20_000.0):
        assert tratar(valor) == Abstencao(acoes_cvm.MOTIVO_LPA_FORA_DE_REAIS)
    for valor in (2.0, 0.05, 199.0, 20_001.0):
        assert tratar(valor) == LpaDivulgado(valor)
    # Ações em milhares com LPA em reais (a maioria das «MIL») não é tocada.
    assert tratar(2.0, lucro=2_000_000.0) == LpaDivulgado(2.0)
    assert (
        tratar(2_000.0, lucro=None)
        == tratar(2_000.0, acoes=None)
        == LpaDivulgado(2_000.0)
    )
    # Prejuízo: mesma razão.
    assert isinstance(tratar(-2_000.0, lucro=-2_000.0), Abstencao)


def test_serie_perde_os_valores_por_acao():
    exercicios = [{"lpa": 185.91, "vpa": 6_592.0, "acoes": 651_073.0, "roe": 0.03,
                   "lpa_origem": {"origem": "divulgado"}, "motivos": {}}]  # fmt: skip
    series_cvm.sem_valores_por_acao(exercicios, "contradita")
    (e,) = exercicios
    assert (e["lpa"], e["vpa"], e["acoes"], e["lpa_origem"]) == (None,) * 4
    assert e["roe"] == 0.03
    assert e["motivos"] == dict.fromkeys(("lpa", "vpa", "acoes"), "contradita")


def test_fechamento_confere_pelo_cotahist_do_banco(banco, tmp_path):
    # O documento sintético da fixture não traz Composição do Capital: entra a da CBAV3.
    em = datetime(2020, 3, 2, 15, tzinfo=UTC)
    motor = historico.MotorHistorico(banco, em, tmp_path / "pit", CADASTRO)
    documento = _composicao(651_073.0, 0.0, 0.0, 0.0, dt="2019-12-31")
    ind = {**CBAV3, "lucro_liquido": 121_040_000.0, "composicao_capital": documento,
           "lpa_basico_por_classe": {"ON": [185.91]}}  # fmt: skip

    def analisar():
        serie = [
            {"lpa": 1.0, "vpa": 2.0, "acoes": 3.0, "lpa_origem": {}, "motivos": {}}
        ]
        dados = {
            "especie": "ON",
            "preco_atual": 5.0,
            "serie_cvm": {"exercicios": serie},
        }
        return motor._por_acao_cvm("AMER3", dados, ind), dados

    def negociar(quantidade, filtro):
        banco.execute(
            f"UPDATE precos SET quantidade = ? WHERE data {filtro}", (quantidade,)
        )

    # `precos` só aceita inserção; aqui o banco é de teste, em memória.
    for (gatilho,) in banco.execute(
        "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'precos'"
    ).fetchall():
        banco.execute(f"DROP TRIGGER {gatilho}")
    negociar(1_000, "> ''")
    # Pregão até a data do documento não conta: pode haver grupamento no meio.
    negociar(10_043_400, "<= '2019-12-31'")
    campos, dados = analisar()
    assert campos["vpa"] == pytest.approx(6_592.02, abs=5e-3)
    assert dados["serie_cvm"]["exercicios"][0]["vpa"] == 2.0

    negociar(10_043_400, "= '2020-01-15'")
    campos, dados = analisar()
    assert campos == {} and "acoes_cvm" not in dados
    assert dados["serie_cvm"]["exercicios"][0]["vpa"] is None
    assert any("COTAHIST" in r for r in dados["riscos_dados"])
