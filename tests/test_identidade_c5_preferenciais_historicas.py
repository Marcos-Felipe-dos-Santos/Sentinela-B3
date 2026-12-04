"""F4-D07 (decisão 53, causa C5; ficha F4-D01b): PNA, PNB e PND históricas.

A regra do F4-D06 (só a espécie analisada precisa de ISIN no GetDetail, com o código CVM
conferido) vale para as classes preferenciais com o mapeamento do F4-A02 (`ACNPA`, `ACNPB`,
`ACNPD`). Pelo adendo 2, item 4, o teste pode nascer verde e fica como regressão. Pelos
produtores reais: `coletar`, `gravar_proventos`, COTAHIST e `proventos_ate`.
"""

import zipfile
from datetime import UTC, date, datetime

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    APROVACAO,
    CD_CVM,
    COLETA,
    _obter,
    conn,  # noqa: F401
)
from test_b3_identidade_emissor import IDENTIDADE
from test_cotahist import _linha

from sentinela.data.providers import b3_cotahist, b3_proventos

ON, PNA, PNB, PND = "BRTAEEACNOR9", "BRTAEEACNPA2", "BRTAEEACNPB0", "BRTAEEACNPD6"


def _registro(especie, data_com, valor):
    return {
        "typeStock": especie,
        "corporateAction": "DIVIDENDO",
        "lastDatePriorEx": data_com,
        "dateApproval": APROVACAO if data_com.endswith("2026") else data_com,
        "valueCash": valor,
        "quotedPerShares": "1",
    }


def _ler(
    conn,  # noqa: F811
    tmp_path,
    isins,
    especie,
    isin_ticker,
    historicas,
    cd_cvm=CD_CVM,
    complemento=None,
):
    registros = [_registro(especie, "14/08/2026", "0,50")] + [
        _registro(h, "15/04/2008", "0,30") for h in historicas
    ]
    complemento = (
        complemento
        if complemento is not None
        else [
            {
                "label": "DIVIDENDO",
                "lastDatePrior": "14/08/2026",
                "approvedOn": APROVACAO,
                "rate": "0,50",
                "isinCode": isin_ticker,
            }
        ]
    )
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter(registros, complemento, isins=isins),
        relogio=lambda: COLETA,
    )
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    caminho = tmp_path / "COTAHIST.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            "\n".join(
                _linha(DATA=d, CODNEG="TAEE5", CODISI=isin_ticker)
                for d in ("20260813", "20260814", "20260817", "20261030")
            ).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    return relacao, b3_proventos.proventos_ate(
        conn,
        "TAEE",
        date(2026, 11, 2),
        por_publicacao=True,
        ticker="TAEE5",
        cd_cvm=cd_cvm,
    )


@pytest.mark.parametrize(
    ("isins", "especie", "isin_ticker", "historicas"),
    [
        ((ON,), "ON", ON, ["PNA", "PNB"]),  # hoje só ON; PNA e PNB pagaram no passado
        ((PNB,), "PNB", PNB, ["PNA", "PND", "ON"]),  # hoje só PNB
        ((PNA, ON), "PNA", PNA, ["PND"]),
    ],
)
def test_preferencial_historica_nao_bloqueia_a_especie_analisada(
    conn,  # noqa: F811
    tmp_path,
    isins,
    especie,
    isin_ticker,
    historicas,
):
    relacao, lidos = _ler(conn, tmp_path, isins, especie, isin_ticker, historicas)
    # a coleta, sem o ticker, mantém a regra antiga
    assert relacao.identidade is not None
    assert "abstencao" not in lidos, lidos
    assert [p["especie"] for p in lidos["proventos"]] == [especie]


def test_codigo_cvm_divergente_abstem(conn, tmp_path):  # noqa: F811
    _, lidos = _ler(conn, tmp_path, (PNB,), "PNB", PNB, ["PNA"], cd_cvm=99999)
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: código CVM da coleta "
        "20257 diverge do ativo 99999"
    }


def test_pnb_analisada_sem_isin_da_companhia_abstem(conn, tmp_path):  # noqa: F811
    """O CODISI PNB de outra raiz não é da companhia: vale a regra antiga, e a linha PNB
    analisada, sem ISIN da companhia, bloqueia (com a regra restrita, seria «analisada»)."""
    _, lidos = _ler(conn, tmp_path, (ON,), "PNB", "BRLRE2ACNPB0", ["PNA"])
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: {IDENTIDADE}: espécie "
        "PNB da relação sem ISIN da companhia no GetDetail"
    }


# F4-C25 (ressalva da auditoria Codex 5): raiz reciclada. Outro emissor (outro código CVM) com
# a mesma raiz TAEE, o mesmo nome de pregão (TAESA) e um ISIN da mesma raiz tem coleta própria no
# banco, com outro valor. Coletada antes da do ativo, não muda a identidade nem os valores; a
# coleta alheia posterior é o BUG-4-45 (`test_bug_4_45_coleta_alheia_mais_recente.py`).
ALHEIO = 99999
ISIN_ALHEIO = "BRTAEEBCNOR7"  # legível, raiz TAEE, outro corpo: papel de outra companhia


def _gravar_alheia(conn, instante):  # noqa: F811
    registros = [_registro("ON", "14/08/2026", "9,99")]
    complemento = [
        {
            "label": "DIVIDENDO",
            "lastDatePrior": "14/08/2026",
            "approvedOn": APROVACAO,
            "rate": "9,99",
            "isinCode": ISIN_ALHEIO,
        }
    ]
    relacao = b3_proventos.coletar(
        ALHEIO,
        instante,
        _obter(registros, complemento, isins=(ISIN_ALHEIO,)),
        relogio=lambda: instante,
    )
    b3_proventos.gravar_proventos(conn, relacao, ALHEIO)
    return relacao


# antes e depois da coleta do ativo (COLETA, 20/11)
ANTES = datetime(2026, 11, 1, 18, tzinfo=UTC)
DEPOIS = datetime(2026, 11, 25, 18, tzinfo=UTC)


def test_raiz_reciclada_coletada_antes_nao_muda_a_especie_analisada(conn, tmp_path):  # noqa: F811
    _gravar_alheia(conn, ANTES)
    relacao, lidos = _ler(conn, tmp_path, (PNB,), "PNB", PNB, ["PNA", "PND", "ON"])
    assert relacao.identidade is not None
    assert "abstencao" not in lidos, lidos
    assert [(p["especie"], p["valor_bruto"]) for p in lidos["proventos"]] == [
        ("PNB", "0,50")
    ]
    assert lidos["coleta"] == COLETA.isoformat()
