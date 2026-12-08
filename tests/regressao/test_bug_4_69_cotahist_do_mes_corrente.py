"""BUG-4-69 (F4-3): o fechamento só baixa o COTAHIST mensal, que a B3 não publica no mês corrente.

No fechamento manual de 08/12/2026, a fonte `cotahist` do fechamento (F4-2) pediu
`COTAHIST_M122026.ZIP` para o pregão esperado de 07/12, e a B3 respondeu 404. Conferido no
mesmo dia: `COTAHIST_M122026.ZIP` → 404, `COTAHIST_M112026.ZIP` → 200 e
`COTAHIST_D07122026.ZIP` (arquivo diário) → 200. O arquivo mensal só sai depois do mês; sem o
diário, um fechamento no meio do mês nunca grava os preços do mês corrente.

Pelas fontes do fechamento, com o download falso do F4-2: o arquivo mensal do mês corrente
falha, como na B3; o pregão esperado precisa ser pedido pelo arquivo diário.
"""

import sqlite3
from contextlib import closing, suppress
from datetime import date

import pytest

from sentinela.data.store import migracoes
from tests.test_fechamento import _Backfill, _fonte_do_dia, _preco


@pytest.mark.xfail(
    strict=True,
    reason="BUG-4-69: a fonte cotahist do fechamento só conhece o arquivo mensal; item da "
    "fila que corrige a definir pelo Marcos (fechamento.py fora do F4-3)",
)
def test_bug_4_69_pregao_do_mes_corrente_pelo_arquivo_diario(tmp_path, monkeypatch):
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        _pedidos_do_dia(conn, tmp_path, monkeypatch)


def _pedidos_do_dia(conn, tmp_path, monkeypatch):
    _preco(conn, date(2026, 12, 4))  # sexta; D = terça, 08/12, pregão esperado 07/12
    backfill = _Backfill(falhas={"M122026"}, brutos=tmp_path)
    fonte, _ = _fonte_do_dia(
        conn, monkeypatch, tmp_path, date(2026, 12, 8), "cotahist", backfill=backfill
    )
    with suppress(Exception):  # o que importa é o arquivo pedido
        fonte.coletar()
    pedidos = [chamada[1] for chamada in backfill.chamadas]
    assert any(url.endswith("/COTAHIST_D07122026.ZIP") for url in pedidos)
