"""Contrato de fechamento pré-piloto: recuperação de fontes e tempos de execução."""

from datetime import date

from tests import test_fechamento
from tests.test_fechamento import _executar, _fonte, _graham, _resultado

conn = test_fechamento.conn


def test_tempos_preservam_resultados_e_proveniencia(conn, tmp_path):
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
    assert tempos["ativos"]["quantidade"] == 3
    assert tempos["ativos"]["maximo_ns"] <= tempos["ativos"]["total_ns"]
    assert tempos["fontes_ns"]["cotahist"] >= 0
    assert tempos["fases_ns"].keys() >= {"coleta", "selecao", "analise_e_gravacao", "saidas"}
