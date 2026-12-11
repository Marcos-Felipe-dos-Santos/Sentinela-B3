"""BUG-4-80 (G5): o gate considera o estado final e os dias sem pregão com lacuna."""

import sqlite3
from contextlib import closing
from datetime import date

import pytest

from sentinela.data.store import migracoes
from sentinela.services import fechamento


@pytest.mark.parametrize(
    ("dia", "estado", "esperado"),
    [
        ("2026-12-04", "falhou", 1),
        ("2026-12-04", "iniciado", 1),
        ("2026-12-05", "falhou", 1),
        ("2026-12-05", "iniciado", 1),
        ("2026-12-05", "concluido", 2),
    ],
)
def test_gate_interrompe_quando_o_estado_final_e_invalido(dia, estado, esperado):
    pregoes = [date(2026, 12, 4), date(2026, 12, 7)]
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        conn.executemany(
            "INSERT INTO fechamentos (dia, estado, no_prazo) VALUES (?, ?, 1)",
            [(pregao.isoformat(), "concluido") for pregao in pregoes],
        )
        conn.execute(
            "INSERT INTO fechamentos (dia, estado, no_prazo) VALUES (?, ?, 1) "
            "ON CONFLICT(dia) DO UPDATE SET estado = excluded.estado",
            (dia, estado),
        )
        assert fechamento._sequencia_dos_pregoes(conn, pregoes) == esperado


def test_falha_no_sabado_tambem_interrompe_quando_a_sexta_e_o_ultimo_pregao():
    sexta = date(2026, 12, 4)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        conn.executemany(
            "INSERT INTO fechamentos (dia, estado, no_prazo) VALUES (?, ?, ?)",
            [(sexta.isoformat(), "concluido", 1), ("2026-12-05", "falhou", 0)],
        )
        assert fechamento._sequencia_dos_pregoes(conn, [sexta]) == 0


@pytest.mark.parametrize(
    ("dia_preco", "coleta", "falhas", "esperado"),
    [
        ("2026-12-04", "2026-12-05T10:59:59Z", ["2026-12-05"], False),
        ("2026-12-04", "2026-12-05T11:00:00Z", ["2026-12-05"], False),
        ("2026-12-04", "2026-12-05T11:00:01Z", ["2026-12-05"], True),
        ("2026-12-03", "2026-12-05T10:00:00Z", ["2026-12-05"], True),
        (None, None, ["2026-12-05"], True),
        ("2026-12-04", "2026-12-05T10:00:00Z", ["2026-12-05", "2026-12-06"], False),
        ("2026-12-04", "2026-12-05T12:00:00Z", ["2026-12-05", "2026-12-06"], True),
        (None, None, ["2026-12-04", "2026-12-05"], True),
        (None, None, ["2026-12-04"], False),
    ],
)
def test_lacuna_sem_pregao_exige_cobertura_no_instante_da_falha(
    dia_preco, coleta, falhas, esperado
):
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        for dia in falhas:
            conn.execute(
                "INSERT INTO fechamentos (dia, estado, inicio, fim) VALUES (?, ?, ?, ?)",
                (dia, "falhou", f"{dia}T06:00:00-03:00", f"{dia}T08:00:00-03:00"),
            )
        if dia_preco is not None:
            conn.execute(
                "INSERT INTO precos (data, codigo_negociacao, tipo_mercado, codbdi, "
                "abertura_centavos, maxima_centavos, minima_centavos, media_centavos, "
                "fechamento_centavos, negocios, quantidade, volume_centavos, fator_cotacao, "
                "fonte, coleta, hash_sha256) "
                "VALUES (?, 'AAAA3', '010', '02', 1, 1, 1, 1, 1, 1, 1, 1, 1, 'f', ?, 'h')",
                (dia_preco, coleta),
            )
        assert fechamento._falha_sem_pregao(
            conn, date(2026, 12, 3), date(2026, 12, 7)
        ) is esperado
