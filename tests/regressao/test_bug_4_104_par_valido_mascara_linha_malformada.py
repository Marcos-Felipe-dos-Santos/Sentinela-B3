"""D27, BUG-4-104: um par válido mascarava outra linha malformada na mesma resposta.

Auditoria Codex 14 (17/12/2026): o provedor sinalizava o desvio de leiaute, mas `_validar` só o
consultava quando a guarda já tinha recusado a identidade. Uma relação com um par válido e uma
linha sem a data com (ou com valor não finito) era confirmada e gravada. Decisão do Marcos de
17/12/2026 (noite): o sinal de leiaute é checado sempre.
"""

from datetime import timedelta

import pytest

from tests import test_fechamento
from tests.regressao.test_bug_4_101_rejeicao_definitiva_na_saude import (
    COMPLEMENTAR,
    COMPLEMENTO,
    DIA,
    ISINS,
    PROVENTO,
    RELACAO,
    _fila,
    _rejeicoes,
)
from tests.regressao.test_pre_piloto_proventos import B3, _ciclo

conn = test_fechamento.conn
PAR = COMPLEMENTO | {"lastDatePrior": "10/12/2026"}  # confere com o PROVENTO


def _com_par(registros=(PROVENTO,), complementos=(PAR,), detalhe=None):
    b3 = B3()

    def obter(url):
        corpo, fonte = b3(url)
        if "/GetDetail/" in url:
            corpo = corpo | (detalhe or {})
            corpo = {k: v for k, v in corpo.items() if v != "ausente"}
        elif "/GetListedSupplementCompany/" in url:
            corpo = [{"stockDividends": [], "cashDividends": list(complementos)}]
        elif "/GetListedCashDividends/" in url:
            corpo = {
                "results": list(registros),
                "page": {"totalRecords": len(registros), "totalPages": 1},
            }
        return corpo, fonte

    return obter


def _coletas(conn):
    return conn.execute("SELECT COUNT(*) FROM proventos_coletas").fetchone()[0]


def test_par_valido_sozinho_e_confirmado(conn):
    """Controle: sem linha malformada, o par comprova a identidade."""
    fila = _fila(conn, [1], _com_par())
    assert fila.coletar()["confirmados_na_fila"] == 1
    assert _coletas(conn) == 1


@pytest.mark.parametrize(
    ("registros", "complementos", "motivo"),
    [
        ((PROVENTO, PROVENTO | {"lastDatePriorEx": None}), (PAR,), RELACAO),
        ((PROVENTO, PROVENTO | {"lastDatePriorEx": "31/02/2026"}), (PAR,), RELACAO),
        ((PROVENTO, PROVENTO | {"valueCash": "NaN"}), (PAR,), RELACAO),
        ((PROVENTO, PROVENTO | {"valueCash": "Infinity"}), (PAR,), RELACAO),
        (
            (PROVENTO,),
            (PAR, COMPLEMENTO | {"lastDatePrior": "10-12-2026"}),
            COMPLEMENTAR,
        ),
        ((PROVENTO,), (PAR, COMPLEMENTO | {"rate": "NaN"}), COMPLEMENTAR),
    ],
)
def test_linha_malformada_com_par_valido_e_falha(conn, registros, complementos, motivo):
    fila = _fila(conn, [1], _com_par(registros, complementos))
    resumo = fila.coletar()
    assert (resumo["falhas"], resumo["rejeitados"]) == ({"1": motivo}, {})
    assert resumo["confirmados_na_fila"] == 0
    assert _rejeicoes(conn) == []
    assert fila.rejeitados(DIA) == (0, None)
    assert _coletas(conn) == 0  # nenhuma coleta elegível para a lente
    assert conn.execute(
        "SELECT coleta FROM proventos_fila WHERE cd_cvm = 1"
    ).fetchone() == (None,)


@pytest.mark.parametrize(
    ("registros", "detalhe", "motivo"),
    [
        ((PROVENTO, PROVENTO | {"typeStock": ""}), None, RELACAO),
        ((PROVENTO,), {"otherCodes": "ausente"}, ISINS),
    ],
)
def test_outros_desvios_com_par_valido_tambem_sao_falha(
    conn, registros, detalhe, motivo
):
    """Controle do alcance: espécie vazia e `otherCodes` ausente também recusam o par.

    Já davam falha antes do F4-P12, porque nesses desvios a identidade também cai.
    """
    fila = _fila(conn, [1], _com_par(registros, detalhe=detalhe))
    resumo = fila.coletar()
    assert (resumo["falhas"], resumo["rejeitados"]) == ({"1": motivo}, {})
    assert _coletas(conn) == 0


def test_confirmacao_anterior_nao_e_trocada_pela_resposta_malformada(conn):
    ontem = DIA - timedelta(days=1)
    _fila(conn, [1], _com_par(), ontem).coletar()
    antes = conn.execute("SELECT coleta FROM proventos_fila").fetchall()
    ruim = _com_par((PROVENTO, PROVENTO | {"valueCash": "NaN"}))
    resumo = _fila(conn, [1], ruim).coletar()
    assert resumo["falhas"] == {"1": RELACAO}
    assert conn.execute("SELECT coleta FROM proventos_fila").fetchall() == antes
    assert _coletas(conn) == 1


def test_ciclo_semanal_tambem_recusa(conn):
    ciclo = _ciclo(
        conn, DIA, _com_par((PROVENTO, PROVENTO | {"valueCash": "NaN"})), (1,)
    )
    with pytest.raises(
        RuntimeError, match="relação de proventos da B3 fora do leiaute"
    ):
        ciclo.coletar()
    assert _coletas(conn) == 0
