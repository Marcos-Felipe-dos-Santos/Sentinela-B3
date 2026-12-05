"""BUG-4-58: o resíduo de cotas fracionárias vira emissão ou redução e abstém.

Decisão do Marcos de 05/12/2026 (noite), depois da medição do F4-D02c (428 aumentos e 407
reduções com |q| < 1e-6): a variação relativa de cotas abaixo de 1e-6 conta como cotas
constantes, nos dois sentidos (ficha FII 1.4, D1). Corrige: F4-D02e.
"""

import pytest
from test_fii_continuidade_historica import _a_partir_de_julho, _avaliar

from sentinela.data import fii_elegibilidade as fe
from sentinela.data import rendimento_fii

XFAIL = pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="BUG-4-58: resíduo fracionário de cotas abstém (F4-D02e)",
)


@XFAIL
@pytest.mark.parametrize("q", [5e-7, -5e-7, 9.9e-7, -9.9e-7])
def test_variacao_abaixo_de_um_milionesimo_e_cotas_constantes(q):
    # Sem limiar de emissão: só o de minimis pode deixar o par passar.
    serie = [("2023-01", 1_000_000.0, 10.0), ("2023-02", 1_000_000.0 * (1 + q), 10.0)]
    resultado = fe.continuidade_de_cotas(serie, k_pl=None)
    assert isinstance(resultado, list), resultado


@pytest.mark.parametrize(
    ("q", "motivo"),
    [(2e-6, fe.MOTIVO_EMISSAO), (-2e-6, fe.MOTIVO_REDUCAO)],
    ids=["aumento", "reducao"],
)
def test_variacao_a_partir_de_um_milionesimo_segue_a_regra(q, motivo):
    serie = [("2023-01", 1_000_000.0, 10.0), ("2023-02", 1_000_000.0 * (1 + q), 10.0)]
    assert fe.continuidade_de_cotas(serie, k_pl=None) == fe.Abstencao(
        motivo.format(mes="2023-02")
    )


@XFAIL
@pytest.mark.parametrize("cotas", [1, -1], ids=["mais-uma-cota", "menos-uma-cota"])
def test_uma_cota_a_mais_ou_a_menos_pelo_produtor(tmp_path, cotas):
    # 2.800.149 cotas: uma cota é |q| ≈ 3,6e-7.
    medida, _ = _avaliar(
        tmp_path, _a_partir_de_julho("Cotas_Emitidas", (2800149 + cotas) / 2800149)
    )
    assert not isinstance(medida, rendimento_fii.Abstencao), medida
