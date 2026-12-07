"""BUG-4-59 (F4-C50): PL implícito não finito impede a continuidade do FII."""

from test_fii_continuidade_historica import _a_partir_de_julho, _avaliar

from sentinela.data import fii_elegibilidade as fe
from sentinela.data import rendimento_fii

MOTIVO = "PL implícito não finito na continuidade de cotas (2023-07)"


def test_pl_infinito_no_informe_abstem_a_lente(tmp_path):
    medida, _ = _avaliar(tmp_path, _a_partir_de_julho("Cotas_Emitidas", 1e300))
    assert medida == rendimento_fii.Abstencao(MOTIVO), medida


def test_razao_indeterminada_entre_dois_pls_infinitos():
    medida = fe.continuidade_de_cotas(
        [("2023-06", 2e306, 100.0), ("2023-07", 3e306, 100.0)]
    )
    assert medida == fe.Abstencao(MOTIVO), medida


def test_variacao_do_pl_nao_finita_com_produtos_finitos():
    medida = fe.continuidade_de_cotas(
        [("2023-06", 1e-308, 1.0), ("2023-07", 1e308, 1.0)]
    )
    assert medida == fe.Abstencao(MOTIVO), medida


def test_pl_finito_preserva_emissao_no_informe(tmp_path):
    medida, _ = _avaliar(tmp_path, _a_partir_de_julho("Cotas_Emitidas", 1.1))
    assert not isinstance(medida, rendimento_fii.Abstencao), medida
    assert medida["emissoes"][0]["mes"] == "2023-07"
    julho = next(
        par
        for par in medida["continuidade_historica"]["pares"]
        if par["mes"] == "2023-07"
    )
    assert julho["pl"] == tuple(
        cotas * vp for cotas, vp in zip(julho["cotas"], julho["vp"], strict=True)
    )
