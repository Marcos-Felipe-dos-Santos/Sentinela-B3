"""Contrato de fechamento pré-piloto: recuperação de fontes e tempos de execução."""

from datetime import date
from itertools import count

from sentinela.services import fechamento
from tests import test_fechamento
from tests.test_fechamento import _executar, _fonte, _graham, _resultado

conn = test_fechamento.conn


def test_tempos_preservam_resultados_e_proveniencia(conn, tmp_path, monkeypatch):
    ticks = count(10, 10)
    monkeypatch.setattr(fechamento, "monotonic_ns", lambda: next(ticks))
    analise = {
        "AAAA3": _resultado({"Graham": _graham()}),
        "BBBB3": _resultado({"Graham": _graham(abstencao="sem dado")}),
        "CCCC3": RuntimeError("teste"),
    }
    fonte = _fonte(cobertura=date(2026, 12, 7))
    primeira = _executar(conn, tmp_path, fontes=[fonte], analise=analise)
    linhas = conn.execute("SELECT * FROM resultados_analise").fetchall()
    segunda = _executar(conn, tmp_path, fontes=[fonte], analise=analise)
    assert conn.execute("SELECT * FROM resultados_analise").fetchall() == linhas
    assert len(linhas) == 2
    assert primeira.contagens["ativos"] == segunda.contagens["ativos"]
    assert not segunda.divergencias
    tempos = segunda.contagens["tempos"]
    assert tempos == {
        "ativos": {"quantidade": 3, "total_ns": 30, "maximo_ns": 10},
        "fontes_ns": {"cotahist": 10},
        "fases_ns": {
            "preparacao": 10, "coleta": 30, "selecao": 10,
            "analise_e_gravacao": 70, "saidas": 10,
        },
        "total_antes_do_estado_final_ns": 170,
    }
    (persistido,) = conn.execute(
        "SELECT json_extract(contagens_json, '$.tempos.ativos.total_ns') FROM fechamentos"
    ).fetchone()
    assert persistido == 30
