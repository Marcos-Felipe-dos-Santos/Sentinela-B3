"""BUG-4-45 (F4-C34; revisão do F4-C25; ficha F4-D01b, C8): coleta alheia mais recente.

`b3_proventos.proventos_ate` toma a coleta mais recente da raiz de quatro letras e só depois
confere o código CVM. Quando outro emissor com a mesma raiz (raiz reciclada, outro código CVM)
foi coletado depois do ativo, a coleta válida do ativo é ignorada e a leitura abstém por
"código CVM da coleta ... diverge do ativo". O alheio muda o resultado, contra a ficha F4-D01b
(o emissor alheio com a mesma raiz "não muda a identidade nem o resultado").

Regra esperada (ficha F4-D01b, C8): com o código CVM do ativo informado, a leitura usa a coleta
mais recente desse código; a coleta alheia, mais nova ou não, não muda a identidade nem os
valores. Nos quatro cenários do F4-C25 (C5, C6, C1 e C7), com a coleta alheia depois da do
ativo, o resultado é o mesmo da ordem inversa. Pelos produtores reais (`coletar`,
`gravar_proventos`, COTAHIST e `proventos_ate`).
"""

from datetime import UTC, date, datetime

from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    _complemento as _complemento_completo,
)
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    _obter as _obter_completo,
)
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    _registros as _registros_completos,
)
from regressao.test_bug_4_30_complemento_com_data_futura import _jcp
from regressao.test_bug_4_30_complemento_com_data_futura import _ler as _ler_c7
from test_identidade_c5_preferenciais_historicas import (
    ALHEIO,
    CD_CVM,
    COLETA,
    DEPOIS,
    ISIN_ALHEIO,
    ON,
    PNB,
    _gravar_alheia,
    _ler,
    _obter,
    _registro,
    conn,  # noqa: F401
)

from sentinela.data.providers import b3_proventos

PN = "BRTAEEACNPR6"


def _proventos(lidos):
    assert "abstencao" not in lidos, lidos
    assert lidos["coleta"] == COLETA.isoformat()  # a coleta do ativo, não a alheia
    return [(p["especie"], p["data_com"], p["valor_bruto"]) for p in lidos["proventos"]]


def test_c5_especie_analisada(conn, tmp_path):  # noqa: F811
    _gravar_alheia(conn, DEPOIS)
    _, lidos = _ler(conn, tmp_path, (PNB,), "PNB", PNB, ["PNA", "PND", "ON"])
    assert _proventos(lidos) == [("PNB", "2026-08-14", "0,50")]


def test_c6_on_fechada(conn, tmp_path):  # noqa: F811
    _gravar_alheia(conn, DEPOIS)
    _, lidos = _ler(conn, tmp_path, (PN,), "PN", PN, ["ON"])
    assert _proventos(lidos) == [("PN", "2026-08-14", "0,50")]


def test_c1_complemento_vazio(conn, tmp_path):  # noqa: F811
    _gravar_alheia(conn, DEPOIS)
    _, lidos = _ler(conn, tmp_path, (ON,), "ON", ON, [], complemento=[])
    assert _proventos(lidos) == [("ON", "2026-08-14", "0,50")]


def test_c7_data_com_futura(conn, tmp_path):  # noqa: F811
    _gravar_alheia(conn, DEPOIS)
    _, lidos = _ler_c7(conn, tmp_path, [_jcp("03/11/2026", "15/06/2026")])
    assert _proventos(lidos) == [("ON", "2026-03-02", "0,02")]


def _gravar_alheia_com(conn, registros):  # noqa: F811
    """Coleta do outro código CVM da raiz, depois da do ativo, com a relação dada."""
    complemento = [
        {
            "label": r["corporateAction"],
            "lastDatePrior": r["lastDatePriorEx"],
            "approvedOn": r["dateApproval"],
            "rate": r["valueCash"],
            "isinCode": ISIN_ALHEIO,
        }
        for r in registros
    ]
    relacao = b3_proventos.coletar(
        ALHEIO,
        DEPOIS,
        _obter(registros, complemento, isins=(ISIN_ALHEIO,)),
        relogio=lambda: DEPOIS,
    )
    b3_proventos.gravar_proventos(conn, relacao, ALHEIO)


def test_c7_linha_alheia_antes_do_corte_nao_vaza(conn, tmp_path):  # noqa: F811
    """A linha alheia tem data com e aprovação antes do corte: se a coleta alheia fosse lida, o
    valor dela (R$ 9,99) entraria; vale só a do ativo."""
    _gravar_alheia_com(
        conn,
        [{"typeStock": "ON", "corporateAction": "JRS CAP PROPRIO",
          "lastDatePriorEx": "02/03/2026", "dateApproval": "20/02/2026",
          "valueCash": "9,99", "quotedPerShares": "1"}],
    )  # fmt: skip
    _, lidos = _ler_c7(conn, tmp_path, [_jcp("03/11/2026", "15/06/2026")])
    assert _proventos(lidos) == [("ON", "2026-03-02", "0,02")]


def test_linha_alheia_identica_a_do_ativo(conn, tmp_path):  # noqa: F811
    """O mesmo JSON de linha nas duas coletas fica gravado uma vez em `proventos`; a coleta do
    ativo continua com a linha dela."""
    _gravar_alheia_com(conn, [_registro("PNB", "14/08/2026", "0,50")])
    _, lidos = _ler(conn, tmp_path, (PNB,), "PNB", PNB, ["PNA"])
    assert _proventos(lidos) == [("PNB", "2026-08-14", "0,50")]


def test_so_coletas_de_outros_codigos_mantem_o_motivo_divergente(conn, tmp_path):  # noqa: F811
    """Homônimo da decisão 30: duas coletas da raiz, nenhuma do código do ativo (55555); vale a
    mais recente da raiz e o motivo do código divergente."""
    _gravar_alheia_com(conn, [_registro("ON", "14/08/2026", "9,99")])
    _, lidos = _ler(conn, tmp_path, (PNB,), "PNB", PNB, ["PNA"], cd_cvm=55555)
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: código CVM da coleta "
        f"{ALHEIO} diverge do ativo 55555"
    }


def test_entre_coletas_do_ativo_vale_a_mais_recente(conn, tmp_path):  # noqa: F811
    """Uma coleta mais antiga do próprio código (R$ 7,77) e a alheia mais recente de todas:
    vale a coleta mais recente do código do ativo."""
    antiga = datetime(2026, 10, 1, 18, tzinfo=UTC)
    relacao = b3_proventos.coletar(
        CD_CVM,
        antiga,
        _obter([_registro("PNB", "14/08/2026", "7,77")], [], isins=(PNB,)),
        relogio=lambda: antiga,
    )
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    _gravar_alheia_com(conn, [_registro("ON", "14/08/2026", "9,99")])
    _, lidos = _ler(conn, tmp_path, (PNB,), "PNB", PNB, ["PNA"])
    assert _proventos(lidos) == [("PNB", "2026-08-14", "0,50")]


def test_codigo_com_zero_a_esquerda_e_final_zero(conn):  # noqa: F811
    """A coleta do ativo gravada com o código no leiaute da CVM (`020250`) é a do ativo `20250`,
    mesmo com a coleta alheia mais recente."""
    relacao = b3_proventos.coletar(
        "020250",
        COLETA,
        _obter_completo(_registros_completos(), _complemento_completo()),
        relogio=lambda: COLETA,
    )
    assert relacao.identidade is None
    b3_proventos.gravar_proventos(conn, relacao, "020250")
    _gravar_alheia_com(conn, [_registro("ON", "14/08/2026", "9,99")])
    lidos = b3_proventos.proventos_ate(
        conn, "TAEE", date(2026, 11, 2), por_publicacao=True, cd_cvm=20250
    )
    assert "abstencao" not in lidos, lidos
    assert lidos["coleta"] == COLETA.isoformat()
