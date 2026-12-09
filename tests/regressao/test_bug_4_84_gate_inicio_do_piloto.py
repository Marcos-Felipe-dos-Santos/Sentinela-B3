"""BUG-4-84 (C10): ensaios ficam fora do gate até registrar o piloto."""

import sqlite3
from contextlib import closing
from datetime import date


from sentinela.data.store import migracoes
from sentinela.services import fechamento


def test_gate_publico_ignora_ensaios_com_piloto_ainda_pendente():
    dia = date(2026, 12, 8)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        conn.execute(
            "INSERT INTO fechamentos (dia, estado, no_prazo) VALUES (?, ?, 1)",
            (dia.isoformat(), "concluido"),
        )
        assert fechamento.sequencia_do_gate(conn, [dia]) == 0


def test_gate_exige_data_e_versao_com_prova_da_execucao_automatica(tmp_path):
    from datetime import timedelta

    from tests.test_fechamento import _executar

    dia = date(2026, 12, 8)
    vespera = dia - timedelta(days=1)
    sha = "1" * 40
    registro = tmp_path / "piloto.json"
    registro.write_text(f'{{"data": "{dia}", "versao": "{sha}"}}', encoding="utf-8")
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        _executar(conn, tmp_path, dia=vespera, automatico=True, versao_codigo="0" * 40)
        _executar(conn, tmp_path, dia=dia, automatico=True, versao_codigo="0" * 40)
        pregoes = [vespera, dia]
        assert (
            fechamento.sequencia_do_gate(conn, pregoes, registro_piloto=registro) == 0
        )
        _executar(conn, tmp_path, dia=dia, automatico=True, versao_codigo=sha)
        _executar(conn, tmp_path, dia=dia, versao_codigo="2" * 40)
        assert (
            fechamento.sequencia_do_gate(conn, pregoes, registro_piloto=registro) == 1
        )
