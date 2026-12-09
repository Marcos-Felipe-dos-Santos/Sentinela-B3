"""BUG-4-77: retenção por dias distintos com cópias presentes e checksum válido."""

import hashlib
import json


from sentinela.services import backup_diario


def test_retencao_exige_copias_integrias_de_dias_distintos(tmp_path):
    dados = b"snapshot sintetico"
    for numero, dia, copia in (
        (1, "2026-12-01", dados),
        (2, "2026-12-02", dados),
        (3, "2026-12-03", dados),
        (4, "2026-12-03", dados),
        (5, "2026-12-04", None),
        (6, "2026-12-05", b"dado corrompido"),
    ):
        pasta = tmp_path / str(numero)
        pasta.mkdir()
        (pasta / backup_diario.MANIFESTO).write_text(
            json.dumps(
                {
                    "tipo": backup_diario.TIPO,
                    "dia": dia,
                    "arquivo": "snapshot.db",
                    "sha256": hashlib.sha256(dados).hexdigest(),
                }
            ),
            encoding="utf-8",
        )
        if copia is not None:
            (pasta / "snapshot.db").write_bytes(copia)

    apagadas = backup_diario.aplicar_retencao(tmp_path, manter=2)
    assert apagadas == ["1"]
    assert {p.name for p in tmp_path.iterdir()} == {"2", "3", "4", "5", "6"}
