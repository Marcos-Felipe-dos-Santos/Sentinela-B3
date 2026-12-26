"""Provento e evento em ações com a mesma data ex: o provento é por ação da data com (F4B-08)."""

from datetime import date

import pytest

from backtesting.backtest_pit import retorno_total

D, COM, EX, T = (
    date(2020, 1, 31),
    date(2020, 6, 30),
    date(2020, 7, 1),
    date(2021, 1, 29),
)


def _retorno(precos, fator, *, valor=10, com=COM, ex_evento=EX, **opcoes):
    return retorno_total(
        precos,
        [{"data_ex": EX, "valor": valor}],
        [{"data_com": com, "data_ex": ex_evento, "fator": fator}],
        inicio=D,
        fim=T,
        **opcoes,
    )


@pytest.mark.parametrize("fator", [2, 5, 1.1, 0.5])
def test_provento_na_mesma_ex_do_evento_nao_cria_nem_destroi_riqueza(fator):
    # 1 ação a 100 recebe 10 e vira `fator` ações; o papel cai só o provento: (100-10)/fator.
    # Valor final: fator x 90/fator + 10 reinvestidos = 100, retorno zero.
    ex = 90 / fator
    saida = _retorno({D: 100, COM: 100, EX: ex, T: ex}, fator)
    assert saida["abstencao"] is None
    assert saida["retorno"] == pytest.approx(0)


def test_evento_posterior_continua_na_base_de_antes():
    # Outro desdobramento, 2:1, depois da ex: 90/2 vira 45/2 e nada muda no retorno.
    com, ex = date(2020, 9, 30), date(2020, 10, 1)
    saida = retorno_total(
        {D: 100, EX: 45, com: 45, ex: 22.5, T: 22.5},
        [{"data_ex": EX, "valor": 10}],
        [
            {"data_com": COM, "data_ex": EX, "fator": 2},
            {"data_com": com, "data_ex": ex, "fator": 2},
        ],
        inicio=D,
        fim=T,
    )
    assert saida["retorno"] == pytest.approx(0)


def test_evento_entre_o_ultimo_negocio_e_a_ex_nao_entra_na_conta_do_provento():
    # Desdobramento 2:1 em 29/06 sem negócio nesse dia; o provento de 5 já é por ação nova.
    saida = _retorno(
        {D: 100, EX: 45, T: 45},
        2,
        valor=5,
        com=date(2020, 6, 26),
        ex_evento=date(2020, 6, 29),
    )
    assert saida["retorno"] == pytest.approx(0)


def test_data_com_antes_de_fim_de_semana():
    sexta, segunda = date(2020, 7, 3), date(2020, 7, 6)
    saida = retorno_total(
        {sexta: 100, segunda: 45, T: 45},
        [{"data_ex": segunda, "valor": 10}],
        [{"data_com": sexta, "data_ex": segunda, "fator": 2}],
        inicio=sexta,
        fim=T,
    )
    assert saida["retorno"] == pytest.approx(0)


def test_ex_sem_negocio_usa_o_preco_mantido_na_base_nova():
    # Preço mantido 100/2 = 50; 10 por ação antiga equivalem a 5 por ação nova: +10%.
    saida = _retorno({D: 100, COM: 100, T: 50}, 2, pregoes=[D, COM, EX, T])
    assert saida["retorno"] == pytest.approx(0.10)
