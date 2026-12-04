"""F4-D08 (decisão 53, causa C6; ficha F4-D01b): ON fechada em emissor listado só em PN.

A regra do F4-D06 vista do lado da PN: a linha da ON fechada (fora do GetDetail e do COTAHIST)
não bloqueia a identidade da PN com o código CVM conferido e não muda os valores; PN sem ISIN
da companhia continua abstendo. Pelo adendo 2, item 4, o teste pode nascer verde e fica como
regressão. Pelos produtores reais, com o auxiliar do C5.
"""

from test_b3_identidade_emissor import IDENTIDADE
from test_identidade_c5_preferenciais_historicas import (
    ANTES,
    _gravar_alheia,
    _ler,
    conn,  # noqa: F401
)

from sentinela.data.providers import b3_proventos

PN = "BRTAEEACNPR6"


def test_on_fechada_nao_bloqueia_a_pn_nem_muda_os_valores(conn, tmp_path):  # noqa: F811
    relacao, lidos = _ler(conn, tmp_path, (PN,), "PN", PN, ["ON"])
    assert relacao.identidade == (
        f"{IDENTIDADE}: espécie ON da relação sem ISIN da companhia no GetDetail"
    )
    assert "abstencao" not in lidos, lidos
    assert [(p["especie"], p["valor_bruto"]) for p in lidos["proventos"]] == [
        ("PN", "0,50")
    ]


def test_pn_sem_isin_da_companhia_continua_abstendo(conn, tmp_path):  # noqa: F811
    """CODISI PN de outra raiz: vale a regra antiga e a linha PN analisada bloqueia."""
    _, lidos = _ler(conn, tmp_path, ("BRTAEEACNOR9",), "PN", "BRLRE2ACNPR6", ["ON"])
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: {IDENTIDADE}: espécie "
        "PN da relação sem ISIN da companhia no GetDetail"
    }


def test_raiz_reciclada_coletada_antes_nao_muda_a_pn(conn, tmp_path):  # noqa: F811
    """F4-C25: outro código CVM com a raiz TAEE e o nome TAESA, coletado antes."""
    _gravar_alheia(conn, ANTES)
    _, lidos = _ler(conn, tmp_path, (PN,), "PN", PN, ["ON"])
    assert "abstencao" not in lidos, lidos
    assert [(p["especie"], p["valor_bruto"]) for p in lidos["proventos"]] == [
        ("PN", "0,50")
    ]
