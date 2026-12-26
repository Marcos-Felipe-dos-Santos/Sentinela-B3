"""F4-C39 (decisão (6) do Marcos de 04/12/2026, auditoria Codex 7): duas declarações, um fator.

Com a migração 013 (F4-C29, BUG-4-41), o mesmo evento em ações declarado pelos dois códigos CVM
da raiz fica gravado duas vezes, e o `relacao_ate` devolve uma linha por declaração. O consumidor
de fatores (`fatores_da_relacao`) tem deduplicação própria; este teste integrado prova que as
duas declarações geram um único fator (1,1 da bonificação de 10%, não 1,21), nas duas ordens de
gravação. Pelos produtores reais: `coletar`, `gravar_proventos`, `gravar_eventos`,
`relacao_ate` e `fatores_da_relacao`; os documentos da DFP são sintéticos.
"""

from datetime import UTC, datetime, timedelta

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    CD_CVM,
    COLETA,
    PN,
    conn,  # noqa: F401
)
from regressao.test_bug_4_35_evento_alheio_na_componente_unit import (
    ALHEIO,
    _bonificacao,
    _gravar,
)
from regressao.test_bug_4_41_evento_de_componente_perde_emissor import ANTES

from sentinela.data.fatores_acoes_b3 import fatores_da_relacao
from sentinela.data.providers import b3_proventos

INSTANTE = datetime(2027, 3, 2, 15, tzinfo=UTC)


def _documentos():
    """Ações de 100 até 2025 e 110 em 2026: a bonificação de 10% de 14/08/2026."""
    return [
        {"exercicio": ano, "inicio": f"{ano}-01-01", "fim": f"{ano}-12-31", "acoes": acoes,
         "proveniencia": {"fonte": "DFP sintética",
                          "data_coleta": "2027-03-01T12:00:00+00:00"}}
        for ano, acoes in zip(range(2022, 2027), (100, 100, 100, 100, 110), strict=True)
    ]  # fmt: skip


@pytest.mark.parametrize(
    "ordem",
    [("alheio", "proprio"), ("proprio", "alheio")],
    ids=["alheio-antes", "emissor-antes"],
)
def test_duas_declaracoes_do_mesmo_evento_geram_um_fator(conn, ordem):  # noqa: F811
    gravacoes = {
        "alheio": (ALHEIO, ANTES, [_bonificacao(PN)]),
        "proprio": (CD_CVM, COLETA, [_bonificacao(PN)]),
    }
    for quem in ordem:
        _gravar(conn, *gravacoes[quem])
    # F4B-06: a relação vale 14 dias; o evento de agosto já aparece no dia seguinte à coleta.
    dia = COLETA.date() + timedelta(days=1)
    relacao = b3_proventos.relacao_ate(conn, "TAEE", dia, cd_cvm=CD_CVM)
    assert len(relacao["eventos_acoes"]) == 2  # uma linha por declaração (migração 013)

    resultado = fatores_da_relacao(
        {
            "classe_ativo": "STOCK",
            "especie": "PN",
            "proventos_b3": relacao,
            "disponibilidade_por_publicacao": True,
        },
        _documentos(),
        INSTANTE,
    )

    assert resultado.get("abstencao") is None, resultado
    assert resultado["fatores"]["2025"] == pytest.approx(1.1)
    (par,) = [e for e in resultado["evidencias"] if e["eventos"]]
    assert par["fator"] == pytest.approx(1.1)
    assert len(par["eventos"]) == 1
