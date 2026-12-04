"""BUG-4-51 (auditoria Codex 8, F4-D12a; decisão (b) do Marcos de 04/12/2026): aritmética do FRE.

Com `f = 1e309`, a conversão do `Decimal` dava `inf`; com `f = 1e306`, o produto da hipótese de
milhar transbordava e a razão chegava a zero antes do logaritmo. Nos dois casos, com lucro de
R$ 4 milhões e LPA de R$ 2, a conferência levantava `ValueError: math domain error` em vez de
abster. A ficha F4-D01c exige abstenção quando a quantidade é inválida ou a inferência falha.
Regra: quantidade fora da faixa aritmética abstém explicitamente, sem quantidade e sem exceção.
"""

import pytest
from test_acoes_fre import _ligar, _linha

from sentinela.data import acoes_fre as fre


@pytest.mark.parametrize(
    "valor", ["1e309", "1e306", "1e-400"], ids=["inf", "estouro", "zero"]
)
def test_quantidade_fora_da_faixa_aritmetica_abstem_sem_excecao(valor):
    ligada = _ligar([_linha(Valor=valor)], lucro=4_000_000.0, lpa={"ON": [2.0]})

    assert ligada["acoes"] is None
    assert ligada["motivo"] == fre.MOTIVO_QUANTIDADE
    assert ligada["etapa"] == "conferência"


def test_quantidade_grande_e_representavel_segue_a_conferencia():
    ligada = _ligar([_linha(Valor="1e15")], lucro=4_000_000.0, lpa={"ON": [2.0]})

    assert ligada["motivo"] == fre.MOTIVO_ESCALA.format(classe="ON")


def test_razao_que_vira_zero_abstem_sem_excecao():
    """Quantidade representável, mas a razão chega a zero (LPA no limite do float): abstém."""
    ligada = _ligar([_linha(Valor="1e20")], lucro=4_000_000.0, lpa={"ON": [1e308]})

    assert ligada["acoes"] is None
    assert ligada["motivo"] == fre.MOTIVO_ESCALA.format(classe="ON")
