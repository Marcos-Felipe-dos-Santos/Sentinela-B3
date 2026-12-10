"""BUG-4-75 (C3): os artefatos são obrigatórios para confirmar o fechamento."""

import json
import sqlite3
from contextlib import closing

import pytest

from sentinela.data.store import migracoes
from sentinela.services import backup_diario, fechamento
from tests.test_fechamento import D, _executar


@pytest.mark.parametrize("etapa", ["incidentes", "saude", "digest"])
def test_falha_ao_publicar_exclui_o_dia_do_gate_e_do_backup(tmp_path, monkeypatch, etapa):
    def falhar(*args, **kwargs):
        raise OSError(f"falhou ao gravar {etapa}")

    if etapa == "digest":
        monkeypatch.setattr(fechamento.digest, "gravar", falhar)
    elif etapa == "saude":
        original = fechamento._gravar_atomico

        def interceptar(caminho, texto):
            if caminho.name == "saude.json":
                falhar()
            original(caminho, texto)

        monkeypatch.setattr(fechamento, "_gravar_atomico", interceptar)
    else:
        monkeypatch.setattr(fechamento, "registrar_incidentes", falhar)

    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        resultado = _executar(conn, tmp_path)
        assert resultado.estado == fechamento.FALHOU
        assert fechamento._sequencia_dos_pregoes(conn, [D]) == 0
        estado, contagens = conn.execute("SELECT estado, contagens_json FROM fechamentos").fetchone()
        assert estado == fechamento.FALHOU
        assert f"falhou ao gravar {etapa}" in contagens


def test_saida_de_risco_ilegivel_falha_com_evidencia(tmp_path):
    banco = tmp_path / "temporario.db"
    (tmp_path / "risco").write_text("arquivo no lugar do diretório", encoding="utf-8")
    with closing(sqlite3.connect(banco)) as conn:
        migracoes.aplicar(conn)
        resultado = _executar(conn, tmp_path, risco=lambda _: {"motivo": "indisponível"})
        assert resultado.estado == fechamento.FALHOU
        assert fechamento._sequencia_dos_pregoes(conn, [D]) == 0
        (contagens,) = conn.execute("SELECT contagens_json FROM fechamentos").fetchone()
        assert "saída ilegível" in json.loads(contagens)["falhas_saida"][0]
        assert any(
            i["origem"] == "risco" and i["nivel"] == fechamento.BLOQUEIO
            for i in fechamento.ler_incidentes(tmp_path / "fechamento" / "incidentes.jsonl")
        )
    assert backup_diario._estado_do_fechamento(banco, D) == fechamento.FALHOU
