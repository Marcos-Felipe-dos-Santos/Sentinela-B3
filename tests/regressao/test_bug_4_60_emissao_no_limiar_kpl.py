"""BUG-4-60 (F4-C51): compare o limiar de k_PL sem erro de arredondamento."""

import math

from sentinela.data import fii_elegibilidade as fe


def test_emissao_na_igualdade_exata_passa():
    # PL: 3 milhões → 4 milhões. A variação do PL é metade da variação de cotas.
    resultado = fe.continuidade_de_cotas(
        [("2023-06", 300_000.0, 10.0), ("2023-07", 500_000.0, 8.0)]
    )
    assert isinstance(resultado, list), resultado


def test_emissao_logo_abaixo_do_limiar_abstem():
    vp = math.nextafter(8.0, 0.0)
    resultado = fe.continuidade_de_cotas(
        [("2023-06", 300_000.0, 10.0), ("2023-07", 500_000.0, vp)]
    )
    assert resultado == fe.Abstencao(fe.MOTIVO_SUSPEITA.format(mes="2023-07"))
