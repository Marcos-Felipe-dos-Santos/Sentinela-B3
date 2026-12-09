"""BUG-4-82 (C8): calendário oficial detecta pregão sem carga no risco."""

import sqlite3
from contextlib import closing
from datetime import date


from sentinela.data.store import migracoes
from sentinela.services import risco
from tests.test_risco import _cotacao, _Indice, _registro


def test_risco_preserva_lacuna_de_pregao_sem_carga(tmp_path, monkeypatch):
    monkeypatch.setattr(risco, "MIN_RETORNOS", 2)
    calculados = []

    def calcular(_ticker, _cnpj, inicio, fim):
        calculados.append((inicio, fim))
        return {"retorno": 0.01}

    sexta, segunda, terca, quarta, quinta = [
        date(2026, 12, d) for d in (4, 7, 8, 9, 10)
    ]
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        for dia in (sexta, segunda, quarta, quinta):
            _cotacao(conn, "AAAA3", dia, 10.0)
        resultado = risco.avaliar(
            conn,
            date(2026, 12, 11),
            _Indice(AAAA3=_registro()),
            calcular_retorno=calcular,
            carteira=[("AAAA3", 1)],
        )

    assert calculados == [(sexta, segunda), (quarta, quinta)]
    ativo = resultado["ativos"]["AAAA3"]
    assert ativo["drawdown"]["cobertura"]["pregoes"] == 4
    assert ativo["drawdown"]["motivo"] == "lacuna interna na janela do drawdown"
    assert terca not in {fim for _, fim in calculados}
