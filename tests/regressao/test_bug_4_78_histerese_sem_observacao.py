"""BUG-4-78 (C4): um fechamento sem observação interrompe a confirmação."""

import json
import sqlite3
from contextlib import closing
from datetime import date


from sentinela.data.store import migracoes
from sentinela.reports import digest
from tests.test_fechamento import _executar, _graham, _resultado


def test_abstencoes_separadas_por_fechamento_sem_lente_nao_confirmam_e1(tmp_path):
    abstencao = {
        "AAAA3": _resultado({"Graham": _graham(abstencao="série indisponível")})
    }
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        for dia, analise in (
            (7, None),
            (8, abstencao),
            (9, {"AAAA3": _resultado(erro="erro de análise")}),
            (10, abstencao),
            (11, abstencao),
        ):
            _executar(conn, tmp_path, dia=date(2026, 12, dia), analise=analise)
    dias = tmp_path / "digest"
    apos_lacuna = json.loads((dias / "2026-12-10.json").read_text(encoding="utf-8"))
    confirmado = json.loads((dias / "2026-12-11.json").read_text(encoding="utf-8"))
    assert not any(
        e["tipo"] == digest.E1 for e in apos_lacuna["transicoes"]["universo"]
    )
    (evento,) = [
        e for e in confirmado["transicoes"]["universo"] if e["tipo"] == digest.E1
    ]
    assert evento["primeiro_dia"] == "2026-12-10"
