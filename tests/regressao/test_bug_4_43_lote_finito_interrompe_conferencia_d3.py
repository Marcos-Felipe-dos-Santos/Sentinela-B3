"""BUG-4-43 (F4-C31; auditoria Codex 6; ficha F4-D01b, D3): lote finito interrompe a D3.

O F4-C22 (BUG-4-37) passou a dividir o valor da linha pelo lote (`quotedPerShares`) finito e
positivo antes da soma das componentes da unit. Um lote textual finito e positivo, mas mínimo
(`1e-100`), faz o valor por ação passar da precisão do contexto decimal, e o arredondamento da
soma a quatro casas (DD-06) lança `decimal.InvalidOperation`: a conferência D3 (e a leitura dos
proventos que a chama) cai com exceção em vez de abster.

Regra (decisão do Marcos de 03/12/2026, auditoria Codex 6): lote que torna a aritmética da D3
inválida abstém explicitamente, sem exceção ("provento do complemento ... ausente da relação");
o controle de R$ 600,00 por mil ações continua provando R$ 0,60 por ação. Pela conferência e
pelos produtores reais (`coletar`, `gravar_proventos`, COTAHIST e `proventos_ate`).
"""

from datetime import date

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    CD_CVM,
    DATA_COM,
    ON,
    PN,
    UNIT,
    _cotahist,
    _gravar_coleta,
    conn,  # noqa: F401
)
from regressao.test_bug_4_37_lote_invalido_no_provento_de_unit import (
    COMPLEMENTO,
    COMPOSICAO,
    _evento,
    _linha,
)
from test_b3_identidade_emissor import IDENTIDADE

from sentinela.data import proventos_b3
from sentinela.data.providers import b3_proventos

AUSENTE = (
    f"{IDENTIDADE}: provento do complemento DIVIDENDO {DATA_COM} ausente da relação"
)


@pytest.mark.parametrize(
    "lote", ["1e-100", "1E-30", "0,0000000000000000000000000000001", "1E-1000000"]
)
def test_d3_com_lote_que_invalida_a_aritmetica_abstem(lote):
    registros = [_linha("ON", "1,00", "1"), _linha("PN", "0,60", lote)]
    assert (
        proventos_b3.conferir_emissor(
            registros, COMPLEMENTO, (ON, PN, UNIT), acoes_por_unit=COMPOSICAO
        )
        == AUSENTE
    )


def _ler(conn, tmp_path, lote_pn, valor_pn):  # noqa: F811
    """Relação só com as componentes (sem linha UNT): o CDAM só se prova pela D3. O
    complemento traz a ON e o CDAM (o valor da PN por lote de mil não pareia com o por ação)."""
    _gravar_coleta(
        conn,
        [_linha("ON", "1,00", "1"), _linha("PN", valor_pn, lote_pn)],
        [_evento(ON, "1,00"), _evento(UNIT, "2,20")],
    )
    _cotahist(conn, tmp_path)
    return b3_proventos.proventos_ate(
        conn,
        "TAEE",
        date(2026, 11, 2),
        por_publicacao=True,
        ticker="TAEE11",
        cd_cvm=CD_CVM,
        acoes_por_unit=COMPOSICAO,
    )


def test_leitura_com_lote_que_invalida_a_aritmetica_abstem(conn, tmp_path):  # noqa: F811
    assert _ler(conn, tmp_path, "1e-100", "0,60") == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: {AUSENTE}"
    }


def test_leitura_com_lote_de_mil_prova_a_unit(conn, tmp_path):  # noqa: F811
    """Controle: R$ 600,00 por mil ações é R$ 0,60 por PN; 1 ON + 2 PN = R$ 2,20 por unit."""
    lidos = _ler(conn, tmp_path, "1000", "600,00")
    assert "abstencao" not in lidos, lidos
    assert {p["especie"] for p in lidos["proventos"]} == {"ON", "PN"}
