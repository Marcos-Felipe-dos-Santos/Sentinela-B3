"""BUG-4-40 (F4-C28; auditoria Codex 6; ficha F4-D01b, D3): composição de versão superada.

`BacktestPIT._composicao_unit` lê as referências do FCA por `universo._fca_por_referencia`, que
devolve as linhas da maior versão **com linhas guardadas**. Com a v2 da referência entregue até
T sem linhas guardadas, a composição saía da v1, já superada; e uma referência nova que omitia o
ticker (com outras linhas) fazia o leitor recuar para a referência antiga que o trazia.

Regra (decisão do Marcos de 03/12/2026, auditoria Codex 6): a composição vem da última versão
entregue até T da referência mais nova do CNPJ. Versão mais nova entregue até T sem linhas
guardadas abstém, sem recuar para a versão superada; a v1 só vale se a v2 chegou depois de T.
Referência nova que omite o ticker também abstém. Pelos produtores reais: `coletar`,
`gravar_proventos`, COTAHIST, carga do FCA e `_retornos`.
"""

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    CD_CVM,
    CNPJ,
    REFERENCIA,
    conn,  # noqa: F401
)
from regressao.test_bug_4_34_composicao_unit_fca_nao_vigente import (
    REFERENCIA_1_1,
    _linha,
    _retornos,
)

from sentinela.data import proventos_b3

ANTIGA = (CNPJ, "2025-01-01", "1", "2025-02-01", str(CD_CVM))
V1 = (CNPJ, "2026-01-01", "1", "2026-02-01", str(CD_CVM))


def _v2(entrega):
    return (CNPJ, "2026-01-01", "2", entrega, str(CD_CVM))


def _on(referencia, versao="1"):
    return _linha(referencia, "", versao) | {
        "Codigo_Negociacao": "TAEE3",
        "Valor_Mobiliario": "Ações Ordinárias",
    }


@pytest.mark.parametrize(
    ("entregas", "valores"),
    [
        # a v2 da referência vigente, entregue antes de T, está sem linhas guardadas
        ([V1, _v2("2026-03-01")], [_linha("2026-01-01", "1 ON / 1 PN")]),
        # a v2 sem linhas listada antes da v1 na carga: vale a maior versão, não a última lida
        ([_v2("2026-03-01"), V1], [_linha("2026-01-01", "1 ON / 1 PN")]),
        # a v2 entregue no próprio T também é a vigente
        ([V1, _v2("2026-10-30")], [_linha("2026-01-01", "1 ON / 1 PN")]),
        # a referência nova traz outras linhas e omite o ticker: sem recuar para a antiga
        ([ANTIGA, V1], [_linha("2025-01-01", "1 ON / 1 PN"), _on("2026-01-01")]),
    ],
    ids=[
        "v2-sem-linhas-antes-de-t",
        "v2-carregada-antes-da-v1",
        "v2-sem-linhas-em-t",
        "referencia-nova-sem-o-ticker",
    ],
)
def test_versao_ou_referencia_superada_nao_da_a_composicao(
    conn,  # noqa: F811
    tmp_path,
    entregas,
    valores,
):
    retorno, evidencia = _retornos(conn, tmp_path, entregas, valores)
    assert retorno["abstencao"] == proventos_b3.MOTIVO_UNIT, retorno
    assert evidencia["fca_composicao"] is None


@pytest.mark.parametrize(
    ("entregas", "valores", "valor", "versao"),
    [
        # a v2 sem linhas só chega em T+1: em T vale a v1
        (
            [V1, _v2("2026-10-31")],
            [_linha("2026-01-01", "1 ON / 1 PN")],
            REFERENCIA_1_1,
            1,
        ),
        # a v2 entregue antes de T com linhas guardadas é a usada
        (
            [V1, _v2("2026-03-01")],
            [_linha("2026-01-01", "1 ON / 2 PN", "2")],
            REFERENCIA,
            2,
        ),
        # a referência nova traz o ticker junto com outras linhas
        (
            [ANTIGA, V1],
            [
                _linha("2025-01-01", "1 ON / 1 PN"),
                _on("2026-01-01"),
                _linha("2026-01-01", "1 ON / 2 PN"),
            ],
            REFERENCIA,
            1,
        ),
    ],
    ids=["v2-em-t-mais-1", "v2-com-linhas", "referencia-nova-com-o-ticker"],
)
def test_ultima_versao_vigente_da_a_composicao(
    conn,  # noqa: F811
    tmp_path,
    entregas,
    valores,
    valor,
    versao,
):
    retorno, evidencia = _retornos(conn, tmp_path, entregas, valores)
    assert retorno["abstencao"] is None, retorno
    assert retorno["retorno"] == pytest.approx(valor, rel=1e-12)
    assert evidencia["fca_composicao"]["referencia"] == "2026-01-01"
    assert evidencia["fca_composicao"]["versao"] == versao
