"""Bazin e perfil usavam relação de proventos velha como se fosse completa (F4B-06).

MDIA3 calculou o Bazin em 22/12/2026 sem um provento já declarado: a B3 passou a recusar o
emissor, e a coleta antiga, anterior à recusa, continuou valendo.
"""

import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta

import pytest
from test_bloco_bazin_historico import _pregoes
from test_eventos_societarios import COLETA, _obter

from sentinela.data.providers import b3_proventos
from sentinela.data.store import migracoes
from sentinela.services.proventos_semanais import DIAS_CONFIRMACAO

LREN = 8133
DIA_DA_COLETA = COLETA.astimezone(b3_proventos.proventos_b3.FUSO).date()


@pytest.fixture
def conn(tmp_path):
    with closing(sqlite3.connect(":memory:")) as conexao:
        migracoes.aplicar(conexao)
        b3_proventos.gravar_proventos(
            conexao, b3_proventos.coletar(LREN, COLETA, _obter()), LREN
        )
        _pregoes(conexao, tmp_path, ["20260701", "20261020"])  # o ISIN da PN no pregão
        yield conexao


def _motivo(conn, dia: date) -> str | None:
    lida = b3_proventos.relacao_ate(conn, "LREN", dia, ticker="LREN4", cd_cvm=LREN)
    return lida.get("abstencao")


def _recusar(conn, quando: datetime):
    conn.execute(
        "INSERT OR REPLACE INTO proventos_fila (cd_cvm, tentativas, ultima_tentativa, "
        "rejeicao, rejeitado_em) VALUES (?, 1, ?, 'recusa', ?)",
        (LREN, quando.isoformat(), quando.isoformat()),
    )


def test_coleta_vale_o_ciclo_da_fila(conn):
    ultimo = DIA_DA_COLETA + timedelta(days=DIAS_CONFIRMACAO)
    assert _motivo(conn, ultimo) is None
    motivo = _motivo(conn, ultimo + timedelta(days=1))
    assert "não cobre a janela" in motivo and DIA_DA_COLETA.isoformat() in motivo


def test_recusa_posterior_invalida_a_coleta(conn):
    dia = DIA_DA_COLETA + timedelta(days=5)
    _recusar(conn, COLETA + timedelta(days=3))
    assert "resposta recusada" in _motivo(conn, dia)


def test_recusa_que_nao_alcanca_a_coleta_nao_conta(conn):
    dia = DIA_DA_COLETA + timedelta(days=5)
    _recusar(conn, COLETA - timedelta(days=1))  # a coleta boa veio depois
    assert _motivo(conn, dia) is None
    _recusar(conn, COLETA + timedelta(days=6))  # ainda não existia em D
    assert _motivo(conn, dia) is None


def test_coleta_feita_depois_da_data_cobre_a_janela(conn):
    # Análise de data passada com coleta de hoje, mesmo com recusa mais nova.
    _recusar(conn, COLETA + timedelta(days=3))
    assert _motivo(conn, DIA_DA_COLETA - timedelta(days=60)) is None
