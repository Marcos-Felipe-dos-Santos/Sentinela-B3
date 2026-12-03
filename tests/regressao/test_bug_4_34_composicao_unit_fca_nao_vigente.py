"""BUG-4-34 (F4-C19; auditoria Codex 5; ficha F4-D01b, D3): composição de FCA não vigente.

`BacktestPIT._composicao_unit` lia a composição da unit na referência mais nova do FCA que
trazia o ticker, entre as entregues até T. Se a referência vigente em T (a mais nova entregue)
estava sem valores mobiliários guardados, o leitor recuava para uma composição antiga; duas
linhas do ticker na mesma referência, com composições diferentes, ficavam com a primeira; e a
evidência do retorno não dizia de que FCA veio a composição.

Regra (ficha D3 e decisão do Marcos de 03/12/2026): a composição vem só do FCA vigente em T
(entrega até T, inclusive; referência mais nova com o ticker). Referência mais nova sem valores
mobiliários ou com composições conflitantes para o ticker abstém, sem recuar; a entrega em T
vale e a de T+1 não. A evidência do retorno identifica o FCA usado (CNPJ, referência, versão e
entrega). Pelos produtores reais: `coletar`, `gravar_proventos`, COTAHIST, carga do FCA e
`_retornos`.
"""

from datetime import date

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    CD_CVM,
    CNPJ,
    REFERENCIA,
    D,
    T,
    _cadastro,
    _complemento,
    _cotahist,
    _gravar_coleta,
    _registros,
    conn,  # noqa: F401
)
from test_universo_pit import _fca_sintetico

from backtesting.backtest_pit import BacktestPIT
from sentinela.data import proventos_b3
from sentinela.data.providers import b3_proventos

# Com 1 ON + 1 PN (a composição antiga), cada unit recebe duas ações de cada provento.
REFERENCIA_1_1 = (1 + 2 * (0.08025458488 + 0.11982485996) / 39) * 42 / 40 - 1


def _linha(referencia, composicao, versao="1"):
    return {
        "CNPJ_Companhia": CNPJ,
        "Data_Referencia": referencia,
        "Versao": versao,
        "Codigo_Negociacao": "TAEE11",
        "Valor_Mobiliario": "Units",
        "Composicao_BDR_Unit": composicao,
        "Data_Inicio_Negociacao": "2006-10-27",
    }


def _retornos(conn, tmp_path, entregas, valores):  # noqa: F811
    _gravar_coleta(conn, _registros(), _complemento())
    _cotahist(conn, tmp_path)
    _fca_sintetico(conn, tmp_path, entregas, valores)
    executor = BacktestPIT(
        conn, _cadastro(), hoje=date(2026, 12, 3), cache_dir=tmp_path / "c"
    )
    retorno, *_, evidencia = executor._retornos(
        "TAEE11", CNPJ, D, T, [], {"IBOV": [], "CDI": []}, b3_proventos
    )
    return retorno, evidencia


ANTIGA = (CNPJ, "2025-01-01", "1", "2025-02-01", str(CD_CVM))


@pytest.mark.parametrize(
    ("entrega_nova", "valor", "fca"),
    [
        # a referência nova entregue no próprio T vale
        (
            T.isoformat(),
            REFERENCIA,
            {
                "cnpj": CNPJ,
                "referencia": "2026-01-01",
                "versao": 1,
                "entrega": "2026-10-30",
            },
        ),
        # entregue em T+1, ainda não existia em T: vale a antiga (1 ON + 1 PN)
        (
            "2026-10-31",
            REFERENCIA_1_1,
            {
                "cnpj": CNPJ,
                "referencia": "2025-01-01",
                "versao": 1,
                "entrega": "2025-02-01",
            },
        ),
    ],
    ids=["entrega-em-t", "entrega-em-t-mais-1"],
)
def test_composicao_do_fca_vigente_em_t(conn, tmp_path, entrega_nova, valor, fca):  # noqa: F811
    retorno, evidencia = _retornos(
        conn,
        tmp_path,
        [ANTIGA, (CNPJ, "2026-01-01", "1", entrega_nova, str(CD_CVM))],
        [_linha("2025-01-01", "1 ON / 1 PN"), _linha("2026-01-01", "1 ON / 2 PN")],
    )
    assert retorno["abstencao"] is None, retorno
    assert retorno["retorno"] == pytest.approx(valor, rel=1e-12)
    assert evidencia["fca_composicao"] == fca


@pytest.mark.parametrize(
    ("entregas", "valores"),
    [
        # a referência mais nova, entregue até T, está sem valores mobiliários guardados
        (
            [ANTIGA, (CNPJ, "2026-01-01", "1", "2026-02-01", str(CD_CVM))],
            [_linha("2025-01-01", "1 ON / 2 PN")],
        ),
        # duas linhas do ticker na referência vigente, com composições diferentes
        (
            [(CNPJ, "2026-01-01", "1", "2026-02-01", str(CD_CVM))],
            [_linha("2026-01-01", "1 ON / 2 PN"), _linha("2026-01-01", "1 ON / 4 PN")],
        ),
    ],
    ids=["vigente-sem-valores", "composicao-conflitante"],
)
def test_composicao_sem_prova_no_fca_vigente_abstem(conn, tmp_path, entregas, valores):  # noqa: F811
    retorno, evidencia = _retornos(conn, tmp_path, entregas, valores)
    assert retorno["abstencao"] == proventos_b3.MOTIVO_UNIT
    assert evidencia["fca_composicao"] is None
