"""BUG-4-73 (G3): o fechamento seguinte exige um backup verificado para liberar o Bloqueio."""

from contextlib import closing
from datetime import date

import pytest

from sentinela.services import fechamento
from tests.test_backup_diario import _conn_com, _estado


@pytest.mark.parametrize("estado_posterior", [None, "nao_executado"])
def test_bloqueio_persiste_ate_backup_verificado(tmp_path, estado_posterior):
    with closing(_conn_com(("2026-12-07", "concluido"), ("2026-12-08", "concluido"))) as conn:
        _estado(tmp_path, "2026-12-07", estado="falhou", motivo="disco indisponível")
        if estado_posterior is not None:
            _estado(tmp_path, "2026-12-08", estado=estado_posterior)

        dia = date(2026, 12, 9)
        (incidente,) = fechamento.backup_anterior(conn, tmp_path, dia)
        assert incidente["nivel"] == "bloqueio"
        assert incidente["origem"] == "2026-12-07"

        _estado(tmp_path, "2026-12-08", estado="concluido")
        assert fechamento.backup_anterior(conn, tmp_path, dia) == []
