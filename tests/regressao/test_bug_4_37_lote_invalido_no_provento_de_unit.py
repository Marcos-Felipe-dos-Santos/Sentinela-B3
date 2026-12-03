"""BUG-4-37 (F4-C22; auditoria Codex 5; ficha F4-D01b, D3): lote inválido e unidade por ação.

Dois defeitos na unidade do provento (`quotedPerShares`, o lote a que o valor se refere):

- no retorno total (`BacktestPIT._retornos`), a guarda `cotado <= 0` deixava passar lote não
  finito: com lote infinito, um provento positivo virava parcela zero, e com `NaN` a parcela
  virava `NaN`;
- na prova da unit pela soma das componentes (D3, `conferir_emissor`), o valor da linha entrava
  sem a unidade: uma linha cotada por lote de mil ações era somada como se fosse por ação, e um
  lote nulo ou ilegível não impedia a prova.

Regra (ficha D3 e decisão do Marcos de 03/12/2026): lote não finito ou não positivo abstém; a
D3 compara o valor por ação (valor ÷ lote demonstrado) antes da soma. Pela conferência e pelos
produtores reais (`coletar`, `gravar_proventos`, COTAHIST, FCA e `_retornos`).
"""

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    APROVACAO,
    DATA_COM,
    ON,
    PN,
    UNIT,
    _complemento,
    _cotahist,
    _fca,
    _gravar_coleta,
    _registros,
    _retorno,
    conn,  # noqa: F401
)
from test_b3_identidade_emissor import IDENTIDADE

from sentinela.data import proventos_b3

COMPOSICAO = {"ON": 1, "PN": 2}


def _linha(especie, valor, lote):
    return {
        "typeStock": especie,
        "corporateAction": "DIVIDENDO",
        "lastDatePriorEx": DATA_COM,
        "dateApproval": APROVACAO,
        "valueCash": valor,
        "quotedPerShares": lote,
    }


def _evento(isin, valor):
    return {
        "label": "DIVIDENDO",
        "lastDatePrior": DATA_COM,
        "approvedOn": APROVACAO,
        "rate": valor,
        "isinCode": isin,
    }


COMPLEMENTO = [_evento(ON, "1,00"), _evento(PN, "0,60"), _evento(UNIT, "2,20")]


def test_d3_usa_o_valor_por_acao_do_lote():
    """PN cotada por lote de mil: R$ 600,00 por mil ações é R$ 0,60 por ação."""
    registros = [_linha("ON", "1,00", "1"), _linha("PN", "600,00", "1000")]
    complemento = [_evento(ON, "1,00"), _evento(UNIT, "2,20")]
    assert (
        proventos_b3.conferir_emissor(
            registros, complemento, (ON, PN, UNIT), acoes_por_unit=COMPOSICAO
        )
        is None
    )


@pytest.mark.parametrize("lote", ["0", "-1", "", None, "NaN", "Infinity", "x"])
def test_d3_com_lote_invalido_abstem(lote):
    registros = [_linha("ON", "1,00", "1"), _linha("PN", "0,60", lote)]
    assert proventos_b3.conferir_emissor(
        registros, COMPLEMENTO, (ON, PN, UNIT), acoes_por_unit=COMPOSICAO
    ) == (
        f"{IDENTIDADE}: provento do complemento DIVIDENDO {DATA_COM} ausente da relação"
    )


def test_d3_com_lote_unitario_continua_passando():
    registros = [_linha("ON", "1,00", "1"), _linha("PN", "0,60", "1")]
    assert (
        proventos_b3.conferir_emissor(
            registros, COMPLEMENTO, (ON, PN, UNIT), acoes_por_unit=COMPOSICAO
        )
        is None
    )


@pytest.mark.parametrize("lote", ["Infinity", "NaN"])
def test_retorno_com_lote_nao_finito_abstem(conn, tmp_path, lote):  # noqa: F811
    """A linha UNT prova a identidade; o lote da PN componente não é finito."""
    registros = [
        {**r, "quotedPerShares": lote}
        if r["typeStock"] == "PN" and r["corporateAction"] == "DIVIDENDO"
        else r
        for r in _registros()
    ]
    _gravar_coleta(conn, registros, _complemento())
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    assert (
        _retorno(conn, tmp_path)["abstencao"] == "provento bruto ou unidade inválidos"
    )


def test_retorno_com_valor_nao_finito_abstem(conn, tmp_path):  # noqa: F811
    """O valor da PN componente não é finito; o lote é unitário."""
    registros = [
        {**r, "valueCash": "Infinity"}
        if r["typeStock"] == "PN" and r["corporateAction"] == "DIVIDENDO"
        else r
        for r in _registros()
    ]
    _gravar_coleta(conn, registros, _complemento())
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    assert (
        _retorno(conn, tmp_path)["abstencao"] == "provento bruto ou unidade inválidos"
    )
