"""BUG-4-81 (C9): reprocessamento retroativo não reescreve a série de E6."""

import json
import sqlite3
from contextlib import closing
from datetime import date


from sentinela.data.store import migracoes
from sentinela.reports import digest
from sentinela.services import risco
from tests.test_fechamento import _executar
from tests.test_risco import _quadro


def test_risco_retroativo_preserva_indicador_e_nao_gera_novo_e6(tmp_path):
    primeira, alvo, seguinte = [date(2026, 12, dia) for dia in (7, 8, 9)]
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        _executar(conn, tmp_path, dia=primeira, risco=lambda _: _quadro({"AAAA3": 0.1}))
        _executar(conn, tmp_path, dia=alvo, risco=lambda _: _quadro({"AAAA3": 0.2}))
        caminho = tmp_path / "risco" / f"{alvo}.json"
        original = caminho.read_bytes()
        _executar(
            conn,
            tmp_path,
            dia=alvo,
            retroativo=True,
            risco=lambda _: {"motivo": risco.MOTIVO_RETROATIVO},
        )
        assert caminho.read_bytes() == original
        _executar(conn, tmp_path, dia=seguinte, risco=lambda _: _quadro({"AAAA3": 0.2}))

    def eventos(dia):
        return json.loads(
            (tmp_path / "digest" / f"{dia}.json").read_text(encoding="utf-8")
        )["risco"]["eventos"]

    assert not any(e["tipo"] == digest.E6_ENTRA for e in eventos(alvo))
    assert not any(e["tipo"] == digest.E6_ENTRA for e in eventos(seguinte))
