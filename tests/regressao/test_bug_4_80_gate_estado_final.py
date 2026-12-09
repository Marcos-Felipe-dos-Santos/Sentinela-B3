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
