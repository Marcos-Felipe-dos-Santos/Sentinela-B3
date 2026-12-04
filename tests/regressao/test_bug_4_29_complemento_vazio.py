"""BUG-4-29 (F4-D09; decisão 53, causa C1; ficha F4-D01b): complemento válido e vazio.

A decisão 33 (c) recusava a identidade quando o GetListedSupplementCompany vinha sem proventos
em dinheiro («complemento sem proventos para conferir»), mesmo com o código CVM da coleta igual
ao do ativo e o ISIN do ticker no GetDetail (680 retornos e 13 Bazin na sonda C3-SONDA).

Regra aprovada pelo Marcos em 03/12/2026 (F4-D01b, C1): complemento válido e vazio passa se o
código CVM coincidir e o ISIN do ticker estiver no GetDetail; complemento não vazio segue a DD-90;
o homônimo da decisão 30 (coleta por outro código CVM) continua abstendo; sem o ISIN do ticker
no próprio GetDetail (só pela raiz do pregão) ou sem o código conferido, vale a regra antiga.
Pelos produtores reais: `coletar`, `gravar_proventos`, COTAHIST e `proventos_ate`.
"""

from test_b3_identidade_emissor import IDENTIDADE
from test_identidade_c5_preferenciais_historicas import (
    ANTES,
    _gravar_alheia,
    _ler,
    conn,  # noqa: F401
)

from sentinela.data.providers import b3_proventos

ON = "BRTAEEACNOR9"
VAZIO = f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: {IDENTIDADE}: complemento sem proventos para conferir"


def test_complemento_vazio_com_codigo_e_isin_do_getdetail_passa(conn, tmp_path):  # noqa: F811
    relacao, lidos = _ler(conn, tmp_path, (ON,), "ON", ON, [], complemento=[])
    assert (
        relacao.identidade == f"{IDENTIDADE}: complemento sem proventos para conferir"
    )
    assert "abstencao" not in lidos, lidos
    assert [p["especie"] for p in lidos["proventos"]] == ["ON"]


def test_homonimo_por_outro_codigo_cvm_abstem(conn, tmp_path):  # noqa: F811
    _, lidos = _ler(conn, tmp_path, (ON,), "ON", ON, [], complemento=[], cd_cvm=99999)
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: código CVM da coleta "
        "20257 diverge do ativo 99999"
    }


def test_sem_codigo_conferido_vale_a_regra_antiga(conn, tmp_path):  # noqa: F811
    _, lidos = _ler(conn, tmp_path, (ON,), "ON", ON, [], complemento=[], cd_cvm=None)
    assert lidos == {"abstencao": VAZIO}


def test_isin_do_ticker_so_pela_raiz_do_pregao_vale_a_regra_antiga(conn, tmp_path):  # noqa: F811
    """O ISIN do ticker não está no GetDetail (só a PN está); a raiz do pregão não basta."""
    _, lidos = _ler(conn, tmp_path, ("BRTAEEACNPR6",), "ON", ON, [], complemento=[])
    assert lidos == {"abstencao": VAZIO}


def test_complemento_nao_vazio_segue_a_dd_90(conn, tmp_path):  # noqa: F811
    """Com proventos no complemento, ao menos um precisa estar na relação."""
    outro = [
        {
            "label": "DIVIDENDO",
            "lastDatePrior": "14/08/2026",
            "approvedOn": "30/07/2026",
            "rate": "9,99",
            "isinCode": ON,
        }
    ]
    _, lidos = _ler(conn, tmp_path, (ON,), "ON", ON, [], complemento=outro)
    assert lidos["abstencao"].endswith("ausente da relação")


def test_raiz_reciclada_coletada_antes_nao_muda_o_complemento_vazio(conn, tmp_path):  # noqa: F811
    """F4-C25: outro código CVM com a raiz TAEE e o nome TAESA, com complemento não vazio e
    coletado antes; vale a coleta do ativo, com o complemento vazio aceito."""
    _gravar_alheia(conn, ANTES)
    _, lidos = _ler(conn, tmp_path, (ON,), "ON", ON, [], complemento=[])
    assert "abstencao" not in lidos, lidos
    assert [(p["especie"], p["valor_bruto"]) for p in lidos["proventos"]] == [
        ("ON", "0,50")
    ]
