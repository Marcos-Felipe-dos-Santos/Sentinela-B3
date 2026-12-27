"""BUG-4B-12: com o teto do PIB, o Gordon cortava o crescimento e mantinha o payout antigo.

O lucro que a companhia deixa de reter não era distribuído, e o valor saía sempre baixo. Ficha
Gordon 1.2, decisão do Marcos de 27/12/2026.
"""

from datetime import date

import pytest

from sentinela.domain.enums import AssetType, ModeloDemonstracao
from sentinela.domain.units import (
    BRL,
    Inflacao,
    ProventosControladores,
    RateReal,
    Ratio,
)
from sentinela.methods.base import Abstention, MethodInputs
from sentinela.methods.gordon import (
    ALERTA_TETO,
    MOTIVO_PAYOUT_BAIXO,
    Gordon,
    GordonParams,
)


def _calcular(payout=0.40, *, roe=0.30, teto=0.02, inflacao=0.04, d0=2.0):
    return Gordon().calcular(
        MethodInputs(
            as_of=date(2026, 10, 20),
            classe_ativo=AssetType.STOCK,
            modelo=ModeloDemonstracao.EMPRESA,
            preco=BRL(30.0),
            lpa=BRL(5.0),
            roe=Ratio(roe),
            custo_capital_real=RateReal(0.12),
            inflacao=Inflacao(inflacao),
            teto_pib_real=RateReal(teto),
            proventos_controladores=ProventosControladores(
                BRL(d0), Ratio(payout), date(2025, 1, 1), date(2025, 12, 31)
            ),
        ),
        GordonParams(),
    )


def test_exemplo_da_ficha_com_o_teto():
    r = _calcular()
    assert r.valor.valor == pytest.approx(40.664)
    assert r.obter("payout") == Ratio(0.40)
    assert r.obter("payout_projetado").valor == pytest.approx(0.797333333)
    assert r.obter("g_nominal_efetivo").valor == pytest.approx(0.0608)
    assert ALERTA_TETO in r.alertas


def test_com_o_teto_o_valor_so_depende_do_lucro_e_nao_do_payout_observado():
    # Mesmo lucro por ação (R$ 5) com payouts diferentes: o fluxo projetado é o mesmo.
    assert _calcular(0.40, d0=2.0).valor.valor == pytest.approx(
        _calcular(0.25, d0=1.25).valor.valor
    )


def test_payout_baixo_com_o_teto_abstem():
    r = _calcular(0.1999)
    assert isinstance(r, Abstention) and r.motivo == MOTIVO_PAYOUT_BAIXO
    assert not isinstance(_calcular(0.20), Abstention)


def test_sem_o_teto_nada_muda_nem_com_payout_baixo():
    r = _calcular(0.10, roe=0.05)
    g = 1.045 / 1.04 - 1
    assert r.valor.valor == pytest.approx(2 * (1 + g) / (0.12 - g))
    assert r.obter("payout_projetado") == Ratio(0.10)
    assert ALERTA_TETO not in r.alertas


def test_payout_projetado_acima_de_um_abstem():
    # Deflação maior que o crescimento permitido: a companhia devolveria capital.
    r = _calcular(roe=0.10, teto=0.01, inflacao=-0.03)
    assert isinstance(r, Abstention) and "payout projetado" in r.motivo
