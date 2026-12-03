"""BUG-4-28 (F4-D06; decisão 53, causa C2; ficha F4-D01b): espécie histórica sem ISIN hoje.

A decisão 33 (a) exigia ISIN da companhia no GetDetail para toda espécie da relação da B3.
Companhia que hoje só negocia a ON e pagou proventos PN no passado (LREN3, WEGE3, VALE3 e mais
26 na sonda C3-SONDA) tinha a identidade recusada com «espécie PN da relação sem ISIN da
companhia no GetDetail», e a ON perdia retornos e o Bazin.

Regra aprovada pelo Marcos em 03/12/2026 (F4-D01b, C2): com o código CVM da coleta igual ao do
ativo na data, a regra (a) vale só para a espécie analisada (e as componentes documentadas da
unit); espécie histórica alheia à análise não exige ISIN e não entra na soma. A falta do ISIN da
própria espécie analisada continua abstendo, e sem o código CVM conferido vale a regra antiga.
Tudo pelos produtores reais: `coletar` sobre respostas no leiaute da B3, `gravar_proventos`,
`b3_cotahist.carregar` e o leitor `proventos_ate`.
"""

import zipfile
from datetime import date

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    APROVACAO,
    CD_CVM,
    COLETA,
    ON,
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
SEM_ISIN_PN = f"{IDENTIDADE}: espécie PN da relação sem ISIN da companhia no GetDetail"


def _registro(especie, data_com, valor):
    return {
        "typeStock": especie,
        "corporateAction": "DIVIDENDO",
        "lastDatePriorEx": data_com,
        "dateApproval": APROVACAO if data_com.endswith("2026") else data_com,
        "valueCash": valor,
        "quotedPerShares": "1",
    }


# Hoje só a ON; a PN pagou em 2008 e saiu de negociação.
REGISTROS = [
    _registro("ON", "14/08/2026", "0,50"),
    _registro("PN", "15/04/2008", "0,30"),
]
COMPLEMENTO = [
    {
        "label": "DIVIDENDO",
        "lastDatePrior": "14/08/2026",
        "approvedOn": APROVACAO,
        "rate": "0,50",
        "isinCode": ON,
    }
]


def _preparar(conn, tmp_path, isins=(ON,), codisi=ON, ticker="TAEE3"):  # noqa: F811
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter(REGISTROS, COMPLEMENTO, isins=isins),
        relogio=lambda: COLETA,
    )
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    caminho = tmp_path / f"COTAHIST_{ticker}.ZIP"
    linhas = [
        _linha(DATA=d, CODNEG=ticker, CODISI=codisi)
        for d in ("20260813", "20260814", "20260817", "20261030")
    ]
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr("COTAHIST.TXT", "\n".join(linhas).encode("latin-1"))
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    return relacao


def _ler(conn, cd_cvm=CD_CVM, ticker="TAEE3"):  # noqa: F811
    return b3_proventos.proventos_ate(
        conn, "TAEE", DIA, por_publicacao=True, ticker=ticker, cd_cvm=cd_cvm
    )


def test_pn_historica_nao_bloqueia_a_on_com_o_codigo_cvm_conferido(conn, tmp_path):  # noqa: F811
    relacao = _preparar(conn, tmp_path)
    assert relacao.identidade == SEM_ISIN_PN  # a coleta, sem o ticker, mantém a regra
    lidos = _ler(conn)
    assert "abstencao" not in lidos, lidos
    assert [(p["especie"], p["data_com"]) for p in lidos["proventos"]] == [
        ("ON", "2026-08-14")
    ]
    # a PN de 2008 continua na relação lida, sem data ex (sem pregões guardados em volta):
    # o consumidor da ON a descarta pela espécie e ela não entra na soma
    assert [(p["especie"], p["data_com"]) for p in lidos["sem_prova"]] == [
        ("PN", "2008-04-15")
    ]


def test_codigo_cvm_divergente_abstem(conn, tmp_path):  # noqa: F811
    _preparar(conn, tmp_path)
    assert _ler(conn, cd_cvm=99999) == {
        "abstencao": f"{IDENTIDADE_COLETA}: código CVM da coleta 20257 diverge do ativo 99999"
    }


def test_sem_codigo_cvm_vale_a_regra_antiga(conn, tmp_path):  # noqa: F811
    _preparar(conn, tmp_path)
    assert _ler(conn, cd_cvm=None) == {
        "abstencao": f"{IDENTIDADE_COLETA}: {SEM_ISIN_PN}"
    }


def test_codisi_de_outra_raiz_mantem_a_regra_antiga(conn, tmp_path):  # noqa: F811
    """O ticker PN com CODISI de outra raiz: a espécie analisada não tem ISIN da companhia."""
    _preparar(conn, tmp_path, codisi="BRLRE2ACNPR6", ticker="TAEE4")
    assert _ler(conn, ticker="TAEE4") == {
        "abstencao": f"{IDENTIDADE_COLETA}: {SEM_ISIN_PN}"
    }


def test_sem_isin_do_pregao_vale_a_regra_antiga(conn, tmp_path):  # noqa: F811
    """Sem CODISI do ticker antes de D, a espécie analisada não é conhecida: regra antiga."""
    _preparar(conn, tmp_path, ticker="TAEE3")
    assert _ler(conn, ticker="TAEE9") == {
        "abstencao": f"{IDENTIDADE_COLETA}: {SEM_ISIN_PN}"
    }


@pytest.mark.parametrize(
    ("isins", "motivo"),
    [
        # a unit e as componentes têm ISIN: as linhas da relação passam
        ((ON, "BRTAEEACNPR6", UNIT), None),
        # componente PN da unit sem ISIN da companhia: a espécie exigida abstém
        (
            (ON, UNIT),
            (
                f"{IDENTIDADE_COLETA}: {IDENTIDADE}: espécie PN analisada sem ISIN da "
                "companhia no GetDetail"
            ),
        ),
    ],
)
def test_unit_exige_isin_das_componentes(conn, tmp_path, isins, motivo):  # noqa: F811
    registros = [r for r in _registros() if r["typeStock"] != "UNT"]
    registros.append({**registros[0], "typeStock": "PNB"})  # espécie histórica alheia
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter(registros, _complemento(), isins=isins),
        relogio=lambda: COLETA,
    )
    assert relacao.identidade is not None  # sem o ticker, a PNB histórica bloqueia
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    caminho = tmp_path / "COTAHIST_TAEE11.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            _linha(DATA="20261030", CODNEG="TAEE11", CODISI=UNIT).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    lidos = b3_proventos.proventos_ate(
        conn,
        "TAEE",
        DIA,
        por_publicacao=True,
        ticker="TAEE11",
        cd_cvm=CD_CVM,
        acoes_por_unit={"ON": 1, "PN": 2},
    )
    assert lidos.get("abstencao") == motivo


@pytest.mark.parametrize("especie", ["", None, "ON ", " PN"])
def test_especie_ilegivel_continua_bloqueando_com_o_codigo_conferido(especie):
    """A regra restrita à espécie analisada não dispensa a leitura da espécie da linha."""
    registros = [*REGISTROS, {**REGISTROS[1], "typeStock": especie}]
    assert b3_proventos.proventos_b3.conferir_emissor(
        registros, COMPLEMENTO, (ON,), especies_exigidas={"ON"}
    ) == (
        f"{IDENTIDADE}: espécie {especie} da relação sem ISIN da companhia no GetDetail"
    )
    assert (
        b3_proventos.proventos_b3.conferir_emissor(
            REGISTROS, COMPLEMENTO, (ON,), especies_exigidas={"ON"}
        )
        is None
    )
