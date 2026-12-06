"""BUG-4-65 (F4-C49): a cobertura do COTAHIST chega ao corte da análise."""

import sqlite3
from contextlib import closing
from datetime import date

import pytest
from test_calendario_proventos import COLETA, _anual

from sentinela.data import proventos_b3 as pb
from sentinela.data.providers import b3_cotahist
from sentinela.data.store import migracoes


@pytest.mark.parametrize(
    ("ano", "geracao", "dia", "motivo"),
    [
        (
            2026,
            date(2026, 11, 12),
            date(2026, 12, 1),
            pb.MOTIVO_CALENDARIO_GERACAO.format(
                ano=2026, geracao="2026-11-12", fim="2026-11-30"
            ),
        ),
        (
            2025,
            date(2025, 12, 30),
            date(2026, 2, 15),
            pb.MOTIVO_CALENDARIO_SEM_ANO.format(ano=2026),
        ),
    ],
)
def test_carga_parcial_nao_encurta_intervalo(tmp_path, ano, geracao, dia, motivo):
    zip_anual = _anual(tmp_path, ano, geracao, ate=geracao)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        b3_cotahist.carregar(conn, zip_anual, fonte="b3", coleta=COLETA)
        calendario = pb.calendario_do_banco(conn, date(ano, 11, 1), dia, dia=dia)
    assert calendario == pb.Abstencao(motivo), calendario


def test_carga_ate_o_ultimo_pregao_antes_do_natal_cobre_o_intervalo(tmp_path):
    geracao = date(2026, 12, 23)
    dia = date(2026, 12, 26)
    zip_anual = _anual(tmp_path, 2026, geracao, ate=geracao)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        b3_cotahist.carregar(conn, zip_anual, fonte="b3", coleta=COLETA)
        calendario = pb.calendario_do_banco(conn, date(2026, 12, 1), dia, dia=dia)
    assert isinstance(calendario, dict), calendario
    assert calendario["pregoes"][-1] == "2026-12-23"


def test_carga_parcial_na_virada_exige_o_ultimo_pregao_do_ano(tmp_path):
    geracao = date(2026, 12, 29)
    dia = date(2027, 1, 1)
    zip_anual = _anual(tmp_path, 2026, geracao, ate=geracao)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        b3_cotahist.carregar(conn, zip_anual, fonte="b3", coleta=COLETA)
        calendario = pb.calendario_do_banco(conn, date(2026, 12, 1), dia, dia=dia)
    motivo = pb.MOTIVO_CALENDARIO_GERACAO.format(
        ano=2026, geracao="2026-12-29", fim="2026-12-30"
    )
    assert calendario == pb.Abstencao(motivo), calendario


@pytest.mark.parametrize(
    ("dia", "ultimo"),
    [
        (date(2026, 2, 17), date(2026, 2, 13)),
        (date(2026, 2, 18), date(2026, 2, 13)),
        (date(2026, 4, 4), date(2026, 4, 2)),
        (date(2026, 4, 22), date(2026, 4, 20)),
        (date(2026, 6, 5), date(2026, 6, 3)),
        (date(2026, 5, 2), date(2026, 4, 30)),
        (date(2026, 9, 8), date(2026, 9, 4)),
        (date(2026, 10, 13), date(2026, 10, 9)),
        (date(2026, 11, 3), date(2026, 10, 30)),
        (date(2024, 11, 16), date(2024, 11, 14)),
        (date(2024, 11, 21), date(2024, 11, 19)),
        (date(2026, 11, 21), date(2026, 11, 19)),
        (date(2024, 1, 2), date(2023, 12, 28)),
    ],
)
def test_feriados_do_listado_nao_exigem_geracao_de_cotahist(tmp_path, dia, ultimo):
    zip_anual = _anual(tmp_path, ultimo.year, ultimo, ate=ultimo)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        b3_cotahist.carregar(conn, zip_anual, fonte="b3", coleta=COLETA)
        calendario = pb.calendario_do_banco(conn, ultimo, dia, dia=dia)
    assert isinstance(calendario, dict), calendario
    assert calendario["fim"] == ultimo.isoformat()
    assert calendario["pregoes"] == [ultimo.isoformat()]


@pytest.mark.parametrize(
    ("dia", "geracao", "fim"),
    [
        (date(2023, 11, 21), date(2023, 11, 17), "2023-11-20"),
        (date(2026, 2, 19), date(2026, 2, 13), "2026-02-18"),
        (date(2026, 7, 10), date(2026, 7, 8), "2026-07-09"),
    ],
)
def test_datas_com_pregao_no_calendario_exigem_carga(tmp_path, dia, geracao, fim):
    zip_anual = _anual(tmp_path, geracao.year, geracao, ate=geracao)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        b3_cotahist.carregar(conn, zip_anual, fonte="b3", coleta=COLETA)
        calendario = pb.calendario_do_banco(conn, geracao, dia, dia=dia)
    assert calendario == pb.Abstencao(
        pb.MOTIVO_CALENDARIO_GERACAO.format(
            ano=dia.year, geracao=geracao.isoformat(), fim=fim
        )
    )
