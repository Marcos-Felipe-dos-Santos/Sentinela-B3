"""D27, D2 de 16/12: o backup inclui resultados de fechamento com incidentes."""

import json

from sentinela.data.store import backup
from tests import test_backup_diario
from tests.test_backup_diario import TERCA, _banco, _pastas, _rodar

_pasta_proibida_isolada = test_backup_diario._pasta_proibida_isolada


def test_copia_verificada_de_fechamento_com_falhas(tmp_path):
    banco = _banco(tmp_path, TERCA.date(), estado="concluido_com_falhas")
    codigo, registro = _rodar(tmp_path, banco)
    assert (codigo, registro["estado"]) == (0, "concluido")
    (pasta,) = _pastas(tmp_path)
    manifesto = json.loads((pasta / "manifesto.json").read_text())
    assert backup.sha256(pasta / manifesto["arquivo"]) == registro["sha256"]


def test_backup_parcial_verificado_encerra_bloqueio(tmp_path):
    from datetime import timedelta

    from sentinela.services import fechamento

    dia = TERCA.date()
    anterior = dia - timedelta(days=1)
    banco = _banco(tmp_path, anterior, dia, estado="concluido_com_falhas")
    estados = tmp_path / "saida" / "backup"
    estados.mkdir(parents=True)
    (estados / f"{anterior}.json").write_text(
        json.dumps({"estado": "falhou", "motivo": "simulado"})
    )
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(banco)) as conn:
        assert (
            fechamento.backup_anterior(conn, tmp_path / "saida", dia)[0]["nivel"]
            == "bloqueio"
        )
        assert _rodar(tmp_path, banco)[1]["estado"] == "concluido"
        assert (
            fechamento.backup_anterior(
                conn, tmp_path / "saida", dia + timedelta(days=1)
            )
            == []
        )
