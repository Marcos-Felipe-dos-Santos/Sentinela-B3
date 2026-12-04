"""BUG-4-30 (F4-D10; decisão 53, causa C7; ficha F4-D01b): complemento com data com futura.

Na prova de identidade com corte (decisão 51), o provento do complemento anunciado antes do corte
e ainda ausente da relação reprovava a identidade, mesmo com data com depois do corte: o JCP
mensal do BBDC com data com em 03/11/2026 bloqueava o retorno com horizonte em 30/06/2026
(«provento do complemento JRS CAP PROPRIO 03/11/2026 ausente da relação»).

Regra aprovada pelo Marcos em 03/12/2026 (F4-D01b, C7): também sai da comparação o provento do
complemento com data com posterior ao limite (no corte ou depois; o corte do retorno é o dia
seguinte a T); data com em T ou antes, sem par e com anúncio elegível, continua exigida; o
anúncio depois do corte continua fora; a DD-90 e a guarda do código CVM não mudam. Pelos
produtores reais: `coletar`, `gravar_proventos`, COTAHIST e `proventos_ate`.
"""

import zipfile
from datetime import date

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    CD_CVM,
    COLETA,
    _obter,
    conn,  # noqa: F401
)
from test_b3_identidade_emissor import IDENTIDADE
from test_cotahist import _linha
from test_identidade_c5_preferenciais_historicas import ANTES, _gravar_alheia

from sentinela.data.providers import b3_cotahist, b3_proventos

ON = "BRTAEEACNOR9"
CORTE = date(2026, 7, 1)  # T = 30/06/2026
JCP = "JRS CAP PROPRIO"


def _jcp(data_com, aprovacao, valor="0,02"):
    return {"label": JCP, "lastDatePrior": data_com, "approvedOn": aprovacao,
            "rate": valor, "isinCode": ON}  # fmt: skip


def _ler(conn, tmp_path, complemento_extra, cd_cvm=CD_CVM):  # noqa: F811
    registros = [
        {"typeStock": "ON", "corporateAction": JCP, "lastDatePriorEx": "02/03/2026",
         "dateApproval": "20/02/2026", "valueCash": "0,02", "quotedPerShares": "1"}
    ]  # fmt: skip
    complemento = [_jcp("02/03/2026", "20/02/2026"), *complemento_extra]
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter(registros, complemento, isins=(ON,)),
        relogio=lambda: COLETA,
    )
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    caminho = tmp_path / "COTAHIST.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            "\n".join(
                _linha(DATA=d, CODNEG="TAEE3", CODISI=ON)
                for d in ("20260302", "20260303", "20260630")
            ).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    return relacao, b3_proventos.proventos_ate(
        conn, "TAEE", CORTE, por_publicacao=True, ticker="TAEE3", cd_cvm=cd_cvm
    )


def test_jcp_com_data_com_depois_de_t_anunciado_antes_nao_bloqueia(conn, tmp_path):  # noqa: F811
    relacao, lidos = _ler(conn, tmp_path, [_jcp("03/11/2026", "15/06/2026")])
    assert relacao.identidade == (
        f"{IDENTIDADE}: provento do complemento {JCP} 03/11/2026 ausente da relação"
    )
    assert "abstencao" not in lidos, lidos
    assert [p["data_com"] for p in lidos["proventos"]] == ["2026-03-02"]


def test_data_com_no_dia_do_corte_tambem_fica_fora(conn, tmp_path):  # noqa: F811
    _, lidos = _ler(conn, tmp_path, [_jcp("01/07/2026", "15/06/2026")])
    assert "abstencao" not in lidos, lidos


@pytest.mark.parametrize("data_com", ["30/06/2026", "01/06/2026"])
def test_data_com_ate_t_sem_par_continua_exigida(conn, tmp_path, data_com):  # noqa: F811
    _, lidos = _ler(conn, tmp_path, [_jcp(data_com, "15/05/2026")])
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: {IDENTIDADE}: "
        f"provento do complemento {JCP} {data_com} ausente da relação"
    }


def test_anunciado_depois_do_corte_continua_fora(conn, tmp_path):  # noqa: F811
    _, lidos = _ler(conn, tmp_path, [_jcp("15/06/2026", "05/07/2026")])
    assert "abstencao" not in lidos, lidos


def test_codigo_cvm_divergente_continua_abstendo(conn, tmp_path):  # noqa: F811
    _, lidos = _ler(conn, tmp_path, [_jcp("03/11/2026", "15/06/2026")], cd_cvm=99999)
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: código CVM da coleta "
        "20257 diverge do ativo 99999"
    }


def test_provento_futuro_nao_encerra_a_conferencia_dos_seguintes(conn, tmp_path):  # noqa: F811
    """Depois do provento com data com futura, o seguinte sem par continua exigido."""
    _, lidos = _ler(
        conn,
        tmp_path,
        [_jcp("03/11/2026", "15/06/2026"), _jcp("01/06/2026", "15/05/2026")],
    )
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: {IDENTIDADE}: "
        f"provento do complemento {JCP} 01/06/2026 ausente da relação"
    }


@pytest.mark.parametrize(
    ("data_com", "fica_fora"), [("03/11/2026", True), ("01/06/2026", False)]
)
def test_aprovacao_ilegivel_so_segue_comparada_antes_do_corte(
    conn,  # noqa: F811
    tmp_path,
    data_com,
    fica_fora,
):
    _, lidos = _ler(conn, tmp_path, [_jcp(data_com, "sem data")])
    if fica_fora:
        assert "abstencao" not in lidos, lidos
    else:
        assert lidos["abstencao"].endswith(f"{JCP} {data_com} ausente da relação")


def test_raiz_reciclada_coletada_antes_nao_muda_o_corte(conn, tmp_path):  # noqa: F811
    """F4-C25: outro código CVM com a raiz TAEE e o nome TAESA, coletado antes; o JCP futuro do
    ativo continua fora da comparação e a coleta dele é a usada."""
    _gravar_alheia(conn, ANTES)
    _, lidos = _ler(conn, tmp_path, [_jcp("03/11/2026", "15/06/2026")])
    assert "abstencao" not in lidos, lidos
    assert [(p["data_com"], p["valor_bruto"]) for p in lidos["proventos"]] == [
        ("2026-03-02", "0,02")
    ]
