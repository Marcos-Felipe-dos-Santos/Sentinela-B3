"""Cálculo do risco da carteira pelo botão da tela (Fase 7).

É o comando `sentinela.cli risco` em outro processo, com o banco e a pasta deste servidor. Ele abre
o banco só para leitura, não consulta a internet e grava só `<saida>/risco/relatorio-<D>.json`.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
LIMITE_SEGUNDOS = 1800


class CalculoFalhou(RuntimeError):
    """O processo do risco não terminou bem."""


def calcular_em_processo(
    banco: Path,
    saida: Path,
    *,
    limite: float = LIMITE_SEGUNDOS,
    comando: Sequence[str] = ("-m", "sentinela.cli", "risco"),
) -> None:
    """Roda na raiz do projeto, de onde o comando lê o cadastro da CVM guardado."""
    argumentos = ["--banco", str(banco.resolve()), "--saida", str(saida.resolve())]
    try:
        subprocess.run(
            [sys.executable, *comando, *argumentos], cwd=RAIZ, timeout=limite,
            stdout=subprocess.DEVNULL, check=True,
        )  # fmt: skip
    except subprocess.TimeoutExpired as erro:
        raise CalculoFalhou(
            f"o cálculo passou de {limite / 60:.0f} minutos e foi interrompido"
        ) from erro
    except (OSError, subprocess.CalledProcessError) as erro:
        raise CalculoFalhou(
            "o cálculo parou com erro; o detalhe está no terminal do servidor"
        ) from erro
