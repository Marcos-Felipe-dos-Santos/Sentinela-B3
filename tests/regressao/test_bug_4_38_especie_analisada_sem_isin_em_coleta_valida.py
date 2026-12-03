"""BUG-4-38 (F4-C21; auditoria Codex 5; ficha F4-D01b, C2): espécie analisada sem ISIN próprio.

A regra do F4-D06 (com o código CVM conferido, a regra 33 (a) vale só para a espécie analisada)
só rodava na releitura de `proventos_ate`, que só acontecia quando a coleta gravada estava
reprovada. Uma coleta válida para outra classe (relação e GetDetail só da PN) liberava a leitura
para a ON sem ISIN próprio no GetDetail e sem CODISI guardado antes de D; e a unit cuja composição
exige uma componente sem ISIN da companhia também passava.

Regra (ficha F4-D01b, C2, e decisão do Marcos de 03/12/2026): com o código CVM conferido e o
ticker informado, a conferência é refeita também sobre a coleta válida: o ISIN do ticker no
pregão antes de D precisa ser da companhia (no GetDetail ou pela raiz da decisão 43), e a espécie
analisada e as componentes exigidas da unit precisam de ISIN da companhia; senão, abstém. Pelos
produtores reais: `coletar`, `gravar_proventos`, COTAHIST e `proventos_ate`.
"""

import zipfile
from datetime import date

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    APROVACAO,
    CD_CVM,
    COLETA,
    DATA_COM,
    ON,
    PN,
    UNIT,
    _complemento,
    _obter,
    _registros,
    conn,  # noqa: F401
)
from test_b3_identidade_emissor import IDENTIDADE
from test_cotahist import _linha

from sentinela.data.providers import b3_cotahist, b3_proventos

DIA = date(2026, 11, 2)
IDENTIDADE_COLETA = b3_proventos.MOTIVO_PROVENTO_IDENTIDADE


def _so_pn():
    """Coleta válida só da PN: relação, complemento e GetDetail sem a ON."""
    registros = [
        {
            "typeStock": "PN",
            "corporateAction": "DIVIDENDO",
            "lastDatePriorEx": DATA_COM,
            "dateApproval": APROVACAO,
            "valueCash": "0,50",
            "quotedPerShares": "1",
        }
    ]
    complemento = [
        {
            "label": "DIVIDENDO",
            "lastDatePrior": DATA_COM,
            "approvedOn": APROVACAO,
            "rate": "0,50",
            "isinCode": PN,
        }
    ]
    return registros, complemento, (PN,)


def _ler(conn, tmp_path, coleta, ticker, codisi, acoes_por_unit=None):  # noqa: F811
    registros, complemento, isins = coleta
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter(registros, complemento, isins=isins),
        relogio=lambda: COLETA,
    )
    assert relacao.identidade is None  # a coleta é válida pela regra de base
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    if codisi is not None:
        caminho = tmp_path / f"COTAHIST_{ticker}.ZIP"
        with zipfile.ZipFile(caminho, "w") as zf:
            zf.writestr(
                "COTAHIST.TXT",
                "\n".join(
                    _linha(DATA=d, CODNEG=ticker, CODISI=codisi)
                    for d in ("20260813", "20260814", "20260817", "20261030")
                ).encode("latin-1"),
            )
        b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    return b3_proventos.proventos_ate(
        conn,
        "TAEE",
        DIA,
        por_publicacao=True,
        ticker=ticker,
        cd_cvm=CD_CVM,
        acoes_por_unit=acoes_por_unit,
    )


@pytest.mark.parametrize(
    "codisi",
    [None, "BRLRE2ACNOR3"],
    ids=["sem-codisi-antes-de-d", "codisi-de-outra-raiz"],
)
def test_on_sem_isin_proprio_em_coleta_valida_da_pn_abstem(conn, tmp_path, codisi):  # noqa: F811
    lidos = _ler(conn, tmp_path, _so_pn(), "TAEE3", codisi)
    assert lidos == {
        "abstencao": f"{IDENTIDADE_COLETA}: {IDENTIDADE}: ISIN do ticker TAEE3 não "
        "demonstrado da companhia antes de D"
    }


def test_unit_com_componente_sem_isin_em_coleta_valida_abstem(conn, tmp_path):  # noqa: F811
    """Relação e GetDetail sem a PN: a coleta passa, mas a unit 1 ON + 2 PN exige a PN."""
    registros = [r for r in _registros() if r["typeStock"] != "PN"]
    complemento = [e for e in _complemento() if e["isinCode"] != PN]
    lidos = _ler(
        conn,
        tmp_path,
        (registros, complemento, (ON, UNIT)),
        "TAEE11",
        UNIT,
        acoes_por_unit={"ON": 1, "PN": 2},
    )
    assert lidos == {
        "abstencao": f"{IDENTIDADE_COLETA}: {IDENTIDADE}: espécie PN analisada sem ISIN "
        "da companhia no GetDetail"
    }


@pytest.mark.parametrize(
    ("ticker", "codisi"),
    [("TAEE4", PN), ("TAEE3", ON)],
    ids=["pn-no-getdetail", "on-pela-raiz-do-pregao"],
)
def test_especie_analisada_da_companhia_passa(conn, tmp_path, ticker, codisi):  # noqa: F811
    """Controles: a PN do GetDetail e a ON cuja raiz o GetDetail demonstra (decisão 43)."""
    lidos = _ler(conn, tmp_path, _so_pn(), ticker, codisi)
    assert "abstencao" not in lidos, lidos
    assert [p["especie"] for p in lidos["proventos"]] == ["PN"]


def test_sem_codigo_cvm_a_coleta_valida_segue(conn, tmp_path):  # noqa: F811
    """Sem o código CVM do ativo, a regra restrita não se aplica: vale a coleta (regra antiga)."""
    registros, complemento, isins = _so_pn()
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter(registros, complemento, isins=isins),
        relogio=lambda: COLETA,
    )
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    lidos = b3_proventos.proventos_ate(
        conn, "TAEE", DIA, por_publicacao=True, ticker="TAEE3"
    )
    assert "abstencao" not in lidos, lidos
