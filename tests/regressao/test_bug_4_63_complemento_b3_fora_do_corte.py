"""BUG-4-63 (F4-C47): o complemento em dinheiro respeita a data de aprovação."""

from dataclasses import replace
from datetime import timedelta

import pytest
from test_backtest_pit_e2e import T, banco_publico  # noqa: F401
from test_bug_3_61_identidade_ate_o_corte import POSTERIOR, _anuncio, _coleta_oficial

from sentinela.data.proventos_b3 import conferir_emissor
from sentinela.data.providers.b3_proventos import gravar_proventos, relacao_ate


def _linha_da_relacao(anuncio):
    return {
        "typeStock": "ON",
        "dateApproval": anuncio["approvedOn"],
        "lastDatePriorEx": anuncio["lastDatePrior"],
        "corporateAction": "DIVIDENDO",
        "valueCash": anuncio["rate"],
        "quotedPerShares": "1",
    }


@pytest.mark.parametrize(
    ("aprovacao", "data_com"),
    [
        (T.strftime("%d/%m/%Y"), "20/03/2023"),
        ("13/11/2026", "20/03/2023"),
        ("13/11/2026", ""),
    ],
)
def test_relacao_historica_preserva_complemento_conhecido(
    banco_publico,  # noqa: F811
    aprovacao,
    data_com,
):
    oficial = _coleta_oficial()
    conhecido = _anuncio("15/03/2023", "20/03/2023")
    novo = _anuncio(aprovacao, data_com, valor="0,60000000000")
    registros = (*oficial.registros, _linha_da_relacao(conhecido))

    def gravar(coleta, registros, complemento):
        relacao = replace(
            oficial,
            coleta=coleta.isoformat(),
            registros=registros,
            total=len(registros),
            dinheiro_complemento=complemento,
            identidade=conferir_emissor(registros, complemento, oficial.isins),
        )
        gravar_proventos(banco_publico, relacao, 23264)

    def ler():
        return relacao_ate(banco_publico, "ABEV", T, ticker="ABEV3", cd_cvm=23264)

    gravar(POSTERIOR, registros, (conhecido,))
    antes = ler()
    assert antes.get("dinheiro_complemento") == [conhecido], antes
    # A retificação tem uma linha correspondente na relação. O anúncio ainda em
    # aberto só consta do suplemento, como na resposta da B3 antes da homologação.
    if data_com:
        registros = (*registros, _linha_da_relacao(novo))
    gravar(POSTERIOR + timedelta(days=1), registros, (conhecido, novo))
    depois = ler()
    assert "abstencao" not in depois, depois
    assert depois["registros"] == antes["registros"]
    assert depois["total"] == antes["total"]
    assert depois["dinheiro_complemento"] == [conhecido]
