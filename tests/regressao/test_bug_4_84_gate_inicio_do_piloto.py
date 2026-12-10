"""BUG-4-84 (C10): ensaios ficam fora do gate até registrar o piloto."""

import sqlite3
from contextlib import closing
from datetime import date, timedelta

import pytest

from sentinela.data.store import migracoes
from sentinela.services import fechamento
from tests.test_fechamento import D, _as_of, _executar


def test_gate_publico_ignora_ensaios_com_piloto_ainda_pendente():
    dia = date(2026, 12, 8)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        conn.execute(
            "INSERT INTO fechamentos (dia, estado, no_prazo) VALUES (?, ?, 1)",
            (dia.isoformat(), "concluido"),
        )
        assert fechamento.sequencia_do_gate(conn, [dia]) == 0


ACEITE = "a" * 40
VERSAO = "b" * 40


@pytest.fixture
def git_piloto(monkeypatch):
    import subprocess

    def git(*args):
        if args == ("show", "-s", "--format=%ct", ACEITE):
            return str(int(_as_of(D).timestamp()) - 3600)
        if args == ("merge-base", "--is-ancestor", ACEITE, VERSAO):
            return ""
        raise subprocess.CalledProcessError(1, "git")

    monkeypatch.setattr(fechamento, "_git_piloto", git)


def test_gate_exige_conclusao_posterior_ao_aceite_com_versao_verificavel(tmp_path, git_piloto):
    registro = tmp_path / "piloto.json"
    registro.write_text(
        f'{{"data": "{D}", "versao": "{VERSAO}", "aceite": "{ACEITE}"}}', encoding="utf-8"
    )
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        vespera = D - timedelta(days=1)
        _executar(conn, tmp_path, dia=vespera, automatico=True, versao_codigo=VERSAO)
        _executar(conn, tmp_path, automatico=True, versao_codigo="0" * 40)
        pregoes = [vespera, D]
        assert fechamento.sequencia_do_gate(conn, pregoes, registro_piloto=registro) == 0
        _executar(conn, tmp_path, automatico=True, versao_codigo=VERSAO)
        _executar(conn, tmp_path, versao_codigo="2" * 40)
        assert fechamento.sequencia_do_gate(conn, pregoes, registro_piloto=registro) == 1


def test_falha_automatica_e_sucesso_manual_nao_comprovam_conclusao(tmp_path, monkeypatch, git_piloto):
    sha = VERSAO
    registro = tmp_path / "piloto.json"
    registro.write_text(f'{{"data": "{D}", "versao": "{sha}", "aceite": "{ACEITE}"}}', encoding="utf-8")
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        with monkeypatch.context() as contexto:
            def falhar(*args, **kwargs):
                raise OSError("digest ilegível")

            contexto.setattr(fechamento.digest, "gravar", falhar)
            assert _executar(
                conn, tmp_path, automatico=True, versao_codigo=sha
            ).estado == fechamento.FALHOU
        assert _executar(conn, tmp_path, versao_codigo=sha).estado == fechamento.CONCLUIDO
        assert fechamento.sequencia_do_gate(conn, [D], registro_piloto=registro) == 0


def test_dia_sem_pregao_pode_marcar_piloto_sem_somar_pregao(tmp_path, git_piloto):
    sabado = D + timedelta(days=(5 - D.weekday()) % 7)
    segunda = sabado + timedelta(days=2)
    registro = tmp_path / "piloto.json"
    registro.write_text(
        f'{{"data": "{sabado}", "versao": "{VERSAO}", "aceite": "{ACEITE}"}}', encoding="utf-8"
    )
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        assert _executar(
            conn, tmp_path, dia=sabado, automatico=True, versao_codigo=VERSAO
        ).estado == fechamento.CONCLUIDO
        assert fechamento.sequencia_do_gate(conn, [], registro_piloto=registro) == 0
        _executar(conn, tmp_path, dia=segunda)
        assert fechamento.sequencia_do_gate(conn, [segunda], registro_piloto=registro) == 1


def test_arvore_suja_nao_reivindica_versao_verificavel(monkeypatch):
    import subprocess
    from types import SimpleNamespace

    from sentinela import cli

    def git(args, **kwargs):
        return SimpleNamespace(stdout=VERSAO if args[1] == "rev-parse" else " M arquivo.py\n")

    monkeypatch.setattr(subprocess, "run", git)
    assert cli._versao_codigo() is None
