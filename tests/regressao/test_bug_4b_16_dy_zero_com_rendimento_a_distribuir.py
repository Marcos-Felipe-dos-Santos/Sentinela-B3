"""BUG-4B-16 (F4B-25): DY zero declarado no Informe com rendimento a distribuir no balanço.

O zero entrava na soma de 12 meses e a lente saía abaixo do devido. Caso real: PVBI11 em
08/2024, DY zero com 0,6184% do patrimônio a distribuir (em 07/2024 o DY foi de 0,6136%).
Limite decidido em 31/12/2026: a partir de 25% do DY mensal mediano positivo da janela, abstém.
"""

import pytest
from test_fii_rendimento_elegivel import _avaliar, _composicao, _registros

from sentinela.data import rendimento_fii as rf

MES = "2026-03"
DY = 0.006136  # patrimônio do cenário: 1000 cotas × R$ 100


def _posicao(fracao_do_pl, mes=(2026, 3), **extra):
    return _composicao(final=mes, Rendimentos_Distribuir=fracao_do_pl * 100_000, **extra)


def _com_zero(outras, dy_do_mes="0", **por_mes):
    registros = _registros(
        dy=str(DY), **{MES: {"Percentual_Dividend_Yield_Mes": dy_do_mes}}, **por_mes
    )
    return _avaliar(registros, _composicao() + outras)


def test_caso_pvbi11_abstem_com_o_mes():
    lido = _com_zero(_posicao(0.006184))
    assert isinstance(lido, rf.Abstencao)
    assert lido.motivo == f"{rf.MOTIVO_DY_ZERO_SUSPEITO}: {MES}"


@pytest.mark.parametrize(("fator", "abstem"), [(0.2499, False), (0.2501, True), (0, False)])
def test_limite_de_25_por_cento(fator, abstem):
    lido = _com_zero(_posicao(fator * DY))
    assert isinstance(lido, rf.Abstencao) is abstem


def test_dy_positivo_com_valor_a_distribuir_segue():
    assert not isinstance(_com_zero(_posicao(DY), dy_do_mes=str(DY)), rf.Abstencao)


def test_mes_que_so_da_o_vp_nao_conta():
    """O 13º mês não entra na soma do rendimento."""
    registros = _registros(dy=str(DY), **{"2025-09": {"Percentual_Dividend_Yield_Mes": "0"}})
    lido = _avaliar(registros, _composicao() + _posicao(DY, (2025, 9)))
    assert not isinstance(lido, rf.Abstencao)


@pytest.mark.parametrize("outras", [[], _posicao(DY, (2026, 4)), _posicao(DY)])
def test_so_a_composicao_da_mesma_versao_e_mes_conta(outras):
    outras = [linha | {"Versao": "2"} for linha in outras]
    assert not isinstance(_com_zero(outras), rf.Abstencao)
