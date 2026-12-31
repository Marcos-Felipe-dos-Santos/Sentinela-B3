"""BUG-4B-15 (F4B-07): a fila rejeitava a relação que a análise aceita.

A fila usava só a regra de base da identidade e rejeitava, sem gravar, o complemento completo e
vazio (F4-D09) e a relação com espécie histórica sem ISIN (F4-D06). A análise aceita os dois com
o código CVM conferido e o ISIN do ticker, mas a relação nunca chegava ao banco.

Pelos produtores reais: `Fila.coletar`, COTAHIST e `relacao_ate`.
"""

import zipfile
from datetime import date

import pytest
from test_cotahist import _linha

from sentinela.data.providers import b3_cotahist, b3_proventos
from sentinela.services.proventos_semanais import Fila
from tests import test_fechamento
from tests.regressao.test_bug_4_28_especie_historica_sem_isin import (
    COMPLEMENTO,
    REGISTROS,
)
from tests.test_fechamento import _as_of

conn = test_fechamento.conn

CD_CVM = 20257
ON = "BRTAEEACNOR9"
PN = "BRTAEEACNPR6"
DIA = date(2026, 12, 9)


def _b3(registros, dinheiro, isins=(ON,), codigo=CD_CVM):
    """GetDetail, relação de uma página e complemento completo, no leiaute da B3."""

    def obter(endereco):
        if "/GetDetail/" in endereco:
            corpo = {
                "tradingName": "TAESA",
                "issuingCompany": "TAEE",
                "codeCVM": str(codigo),
                "otherCodes": [{"code": "x", "isin": i} for i in isins],
            }
        elif "/GetListedCashDividends/" in endereco:
            corpo = {
                "results": list(registros),
                "page": {"totalRecords": len(registros), "totalPages": 1},
            }
        else:
            corpo = [
                {
                    "code": "TAEE",
                    "codeCVM": str(CD_CVM),
                    "tradingName": "TAESA",
                    "cashDividends": list(dinheiro),
                    "stockDividends": [],
                    "subscriptions": [],
                }
            ]
        return corpo, {"url": endereco, "sha256": "0" * 64}

    return obter


def _coletar(conn, *args, **kwargs):  # noqa: F811
    fila = Fila(conn, [CD_CVM], _as_of(), _b3(*args, **kwargs), relogio=_as_of)
    resumo = fila.coletar()
    assert resumo["falhas"] == {}
    return resumo["rejeitados"]


def _ler(conn, tmp_path, ticker, isin):  # noqa: F811
    caminho = tmp_path / "COTAHIST.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            _linha(DATA="20261207", CODNEG=ticker, CODISI=isin).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=_as_of().isoformat())
    return b3_proventos.relacao_ate(conn, "TAEE", DIA, ticker=ticker, cd_cvm=CD_CVM)


@pytest.mark.parametrize(
    ("registros", "dinheiro"),
    [(REGISTROS[:1], []), (REGISTROS, COMPLEMENTO), (REGISTROS, [])],
    ids=["complemento_vazio", "especie_historica", "os_dois"],
)
def test_relacao_aceita_pela_analise_e_gravada(conn, tmp_path, registros, dinheiro):  # noqa: F811
    assert _coletar(conn, registros, dinheiro) == {}
    lida = _ler(conn, tmp_path, "TAEE3", ON)
    assert "abstencao" not in lida, lida
    assert lida["total"] == len(registros)
    # o motivo da regra de base continua gravado
    assert conn.execute("SELECT identidade FROM proventos_coletas").fetchone()[0]


def test_ticker_sem_isin_no_cadastro_continua_abstendo(conn, tmp_path):  # noqa: F811
    """A confirmação na fila não dispensa a conferência por ticker da análise."""
    assert _coletar(conn, REGISTROS, []) == {}
    assert "abstencao" in _ler(conn, tmp_path, "TAEE4", PN)


@pytest.mark.parametrize(
    ("registros", "dinheiro", "extra"),
    [
        (REGISTROS[:1], [], {"codigo": 99999}),
        (REGISTROS[:1], [], {"isins": ()}),
        (REGISTROS[:1], [COMPLEMENTO[0] | {"rate": "9,99"}], {}),
    ],
    ids=["codigo_divergente", "sem_isin", "provento_ausente_da_relacao"],
)
def test_identidade_nao_provada_segue_rejeitada(conn, registros, dinheiro, extra):  # noqa: F811
    assert list(_coletar(conn, registros, dinheiro, **extra)) == [str(CD_CVM)]
    assert conn.execute("SELECT count(*) FROM proventos_coletas").fetchone() == (0,)
