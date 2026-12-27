"""Análise de um ativo na hora, com as fontes da internet, só quando pedida (Fase 7).

A cascata da V1 grava cache e resultados no banco do diretório corrente. Para nunca tocar no banco
dos fechamentos, a análise roda em outro processo, com uma pasta de trabalho própria (`area`): lá
ficam os arquivos baixados e um banco descartável, apagado a cada pedido. O processo devolve o
resultado em JSON e nada dele é gravado. Sem IA e sem comparação de pares.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sqlite3
import subprocess
import sys
from collections.abc import Mapping, Sequence
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[2]
AREA = Path.home() / ".cache" / "sentinela-b3" / "sob-demanda"
FUSO = ZoneInfo("America/Sao_Paulo")
LIMITE_SEGUNDOS = 600  # a primeira baixa os arquivos da CVM e da B3
MOTIVO_SEM_DADOS = "as fontes não devolveram dados suficientes para este ativo"
CAMPOS_DE_AVISO = ("aviso_liquidez", "aviso_alavancagem", "inadimplencia_ifdata")


class AnaliseFalhou(RuntimeError):
    """O processo da análise não devolveu resultado."""


# --- No processo da análise ------------------------------------------------------------------


def _avisos(dados: Mapping) -> list[str]:
    """Todos os avisos que os motores calculam, inclusive os que o `app.py` não mostra."""
    from data_quality import DataQualityReport

    perfil = dados.get("perfil_fonte") or {}
    pvp = (dados.get("vp_fii") or {}).get("abstencao_pvp")
    avisos = [
        *(dados.get("riscos") or []),
        *(dados[campo] for campo in CAMPOS_DE_AVISO if dados.get(campo)),
        *(dados.get("avisos_rendimento") or []),
        *([perfil["aviso"]] if perfil.get("aviso") else []),
        *(perfil.get("avisos") or []),
        *([f"P/VP fora do resultado: {pvp}"] if pvp else []),
        *DataQualityReport(dict(dados)).validacao_cruzada(),
        *(dados.get("riscos_dados") or []),
    ]
    faltantes = dados.get("campos_faltantes") or []
    if faltantes:
        avisos.append("campos sem dado: " + ", ".join(map(str, faltantes)))
    if dados.get("dados_cache"):
        avisos.append("parte dos fundamentos veio do cache, não da fonte")
    return list(dict.fromkeys(map(str, avisos)))


def resumir(resultado: Any, instante: datetime) -> dict[str, Any]:
    """O que a tela mostra de um `AnalysisResult`."""
    dados = resultado.raw or {}
    lentes = dados.get("lentes") or {}
    motivo = None
    if not lentes:
        motivo = dados.get("abstencao") or MOTIVO_SEM_DADOS
    return {
        "ticker": resultado.ticker,
        "instante": instante.isoformat(),
        "motivo": motivo,
        "preco": dados.get("preco_atual"),
        "fonte_preco": dados.get("fonte_preco"),
        "data_preco": dados.get("data_preco"),
        "motivo_data_preco": dados.get("motivo_data_preco"),
        "avisos": _avisos(dados) if dados else [],
        "lentes": lentes,
    }


def executar(ticker: str, instante: datetime, mercado: Any = None) -> dict[str, Any]:
    """Analisa com os motores correntes; os resultados vão para um banco em memória."""
    from fii_engine import FIIEngine
    from market_engine import MarketEngine
    from sentinela.data.store import migracoes
    from sentinela.services.analyze_asset import AnalysisService
    from technical_engine import TechnicalEngine
    from valuation_engine import ValuationEngine

    with closing(sqlite3.connect(":memory:")) as descartavel:
        migracoes.aplicar(descartavel)
        servico = AnalysisService(
            MarketEngine() if mercado is None else mercado,
            ValuationEngine(), FIIEngine(), TechnicalEngine(),
            hoje=instante.astimezone(FUSO).date(), conexao_resultados=descartavel,
        )  # fmt: skip
        return resumir(servico.analisar(ticker, instante, use_ai=False), instante)


def main(argv: list[str] | None = None) -> int:
    from sentinela.cli import _sem_nao_finitos

    parser = argparse.ArgumentParser(prog="python -m sentinela.web.sob_demanda")
    parser.add_argument("ticker")
    args = parser.parse_args(argv)
    # A saída padrão é só do JSON: o que as bibliotecas imprimem vai para a de erro.
    with contextlib.redirect_stdout(sys.stderr):
        saida = _sem_nao_finitos(executar(args.ticker, datetime.now(FUSO)))
    print(json.dumps(saida, ensure_ascii=False, default=str, allow_nan=False))
    return 0


# --- No servidor -----------------------------------------------------------------------------


def _limpar_banco(area: Path) -> None:
    """Apaga o banco descartável do pedido anterior; os arquivos baixados ficam."""
    from sentinela.data.store import unico

    for sufixo in ("", "-wal", "-shm", "-journal"):
        (area / f"{unico.BANCO_UNICO}{sufixo}").unlink(missing_ok=True)


def analisar_em_processo(
    ticker: str,
    *,
    area: Path = AREA,
    limite: float = LIMITE_SEGUNDOS,
    comando: Sequence[str] = ("-m", "sentinela.web.sob_demanda"),
) -> dict[str, Any]:
    """Roda a análise fora do servidor, com `area` como diretório corrente, e devolve o JSON."""
    area = area.resolve()
    if area == RAIZ or area.is_relative_to(RAIZ):
        raise ValueError("a área da análise deve ficar fora do repositório")
    area.mkdir(parents=True, exist_ok=True)
    _limpar_banco(area)
    ambiente = os.environ | {
        "PYTHONPATH": str(RAIZ),
        "SENTINELA_DADOS": str(area / "data"),
    }
    try:
        processo = subprocess.run(
            [sys.executable, *comando, ticker], cwd=area, env=ambiente, timeout=limite,
            stdout=subprocess.PIPE, text=True, encoding="utf-8", check=True,
        )  # fmt: skip
        saida = json.loads(processo.stdout)
    except subprocess.TimeoutExpired as erro:
        raise AnaliseFalhou(
            f"a análise passou de {limite:.0f} segundos e foi interrompida"
        ) from erro
    except (OSError, ValueError, subprocess.CalledProcessError) as erro:
        # O detalhe fica no terminal: ele pode ter endereço de fonte com a chave de acesso.
        raise AnaliseFalhou(
            "a análise parou com erro; o detalhe está no terminal do servidor"
        ) from erro
    finally:
        _limpar_banco(area)
    return saida


if __name__ == "__main__":
    raise SystemExit(main())
