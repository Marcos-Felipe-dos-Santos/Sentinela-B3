"""BUG-4-35 (F4-C20; auditoria Codex 5; ficha F4-D01b, C8): evento alheio na componente da unit.

O F4-D04 passou a abster o retorno da unit quando um evento em ações cai no ISIN de uma
componente (`MOTIVO_EVENTO_DE_COMPONENTE`). O predicado usava só a raiz de quatro letras e a
espécie do ISIN: `eventos_ate` agrupa os eventos pela raiz e não devolvia o código CVM de quem
os declarou. Um evento de outro emissor com a mesma raiz (C8, BUG-3-60) fazia a unit abster.

Regra (ficha F4-D01b, C8, e decisão do Marcos de 03/12/2026): o evento de componente só conta
com o código CVM do emissor do ativo; o evento de outro código CVM com a mesma raiz não afeta o
retorno, e o evento equivalente da componente do próprio emissor mantém a abstenção. Pelos
produtores reais: `coletar`, `gravar_proventos`, `gravar_eventos`, COTAHIST, FCA e `_retornos`.
"""

from datetime import UTC, date, datetime

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    APROVACAO,
    CD_CVM,
    COLETA,
    DATA_COM,
    PN,
    REFERENCIA,
    _complemento,
    _cotahist,
    _fca,
    _obter,
    _registros,
    _retorno,
    conn,  # noqa: F401
)

from backtesting.backtest_pit import MOTIVO_EVENTO_DE_COMPONENTE
from sentinela.data.providers import b3_proventos

ALHEIO = 99999


def _bonificacao(isin):
    return {
        "label": "BONIFICACAO",
        "factor": "10,00000000000",
        "isinCode": isin,
        "assetIssued": isin,
        "approvedOn": APROVACAO,
        "lastDatePrior": DATA_COM,
    }


def _gravar(conn, cd_cvm, coleta, eventos):  # noqa: F811
    relacao = b3_proventos.coletar(
        cd_cvm,
        coleta,
        _obter(_registros(), _complemento(), eventos_acoes=eventos),
        relogio=lambda: coleta,
    )
    b3_proventos.gravar_proventos(conn, relacao, cd_cvm)
    b3_proventos.gravar_eventos(conn, relacao, cd_cvm)


def test_evento_de_outro_codigo_cvm_na_componente_nao_afeta_o_retorno(conn, tmp_path):  # noqa: F811
    # o outro emissor da raiz TAEE declarou uma bonificação no ISIN PN da mesma raiz
    _gravar(conn, ALHEIO, datetime(2026, 11, 1, 18, tzinfo=UTC), [_bonificacao(PN)])
    _gravar(conn, CD_CVM, COLETA, [])
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    retorno = _retorno(conn, tmp_path)
    assert retorno["abstencao"] is None, retorno
    assert retorno["retorno"] == pytest.approx(REFERENCIA, rel=1e-12)


def test_evento_da_componente_do_proprio_emissor_abstem(conn, tmp_path):  # noqa: F811
    _gravar(conn, ALHEIO, datetime(2026, 11, 1, 18, tzinfo=UTC), [])
    _gravar(conn, CD_CVM, COLETA, [_bonificacao(PN)])
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    assert _retorno(conn, tmp_path)["abstencao"] == MOTIVO_EVENTO_DE_COMPONENTE


def test_eventos_ate_devolve_o_codigo_cvm_de_quem_declarou(conn):  # noqa: F811
    _gravar(conn, CD_CVM, COLETA, [_bonificacao(PN)])
    lidos = b3_proventos.eventos_ate(conn, "TAEE", date(2026, 12, 1))
    assert [e["cd_cvm"] for e in lidos["eventos"]] == [str(CD_CVM)]
