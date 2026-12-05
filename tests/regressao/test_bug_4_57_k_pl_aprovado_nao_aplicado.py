"""BUG-4-57: o k_PL aprovado (0,5) não é aplicado; toda emissão de cotas abstém.

Decisão do Marcos de 05/12/2026 (noite), depois da calibração do F4-D02c: com `q > 0`, VP na
banda e `p > 0`, a emissão passa se `p/q ≥ 0,5` e abstém pela suspeita abaixo disso (ficha FII
1.4, D1). Corrige: F4-D02e.
"""

import pytest
from test_fii_continuidade_historica import _a_partir_de_julho, _avaliar

from sentinela.data import fii_elegibilidade as fe
from sentinela.data import rendimento_fii

XFAIL = pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="BUG-4-57: o k_PL aprovado não é aplicado (F4-D02e)",
)


@XFAIL
def test_limiar_aprovado_e_meio():
    assert fe.K_PL_APROVADO == 0.5


@XFAIL
@pytest.mark.parametrize(
    ("serie", "passa"),
    [
        ([("2023-01", 100.0, 10.0), ("2023-02", 110.0, 10.0)], True),  # p/q = 1
        ([("2023-01", 100.0, 10.0), ("2023-02", 125.0, 9.0)], True),  # p/q = 0,5 exato
        ([("2023-01", 100.0, 10.0), ("2023-02", 125.0, 8.75)], False),  # p/q = 0,375
    ],
    ids=["p-sobre-q-1", "p-sobre-q-0,5-exato", "p-sobre-q-0,375"],
)
def test_emissao_pelo_limiar_aprovado(serie, passa):
    # 100 → 125 cotas e VP 10 → 9: q = 0,25 e p = 0,125, exatos em binário.
    resultado = fe.continuidade_de_cotas(serie)
    if passa:
        assert isinstance(resultado, list), resultado
        assert resultado[0]["p"] / resultado[0]["q"] >= 0.5
    else:
        assert resultado == fe.Abstencao(fe.MOTIVO_SUSPEITA.format(mes="2023-02"))


@XFAIL
def test_emissao_com_pl_compativel_passa_pelo_produtor(tmp_path):
    medida, _ = _avaliar(tmp_path, _a_partir_de_julho("Cotas_Emitidas", 1.1))
    assert not isinstance(medida, rendimento_fii.Abstencao), medida
    julho = next(
        par
        for par in medida["continuidade_historica"]["pares"]
        if par["mes"] == "2023-07"
    )
    # O VP de julho é o do Informe (v ≈ −0,11%): a regra, não um número fixo.
    assert julho["q"] == pytest.approx(0.1)
    assert julho["p"] == pytest.approx((1 + julho["q"]) * (1 + julho["v"]) - 1)
    assert julho["p"] / julho["q"] >= 0.5
