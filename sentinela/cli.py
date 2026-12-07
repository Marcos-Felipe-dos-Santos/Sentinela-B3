"""Entrada de linha de comando para o Sentinela B3."""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

FUSO_SP = ZoneInfo("America/Sao_Paulo")


def _instante(texto: str) -> datetime:
    try:
        instante = datetime.fromisoformat(texto)
    except ValueError as erro:
        raise argparse.ArgumentTypeError("informe uma data ISO 8601 com fuso") from erro
    if instante.utcoffset() is None:
        raise argparse.ArgumentTypeError("as-of exige fuso horário")
    return instante


def _sem_nao_finitos(valor: object) -> object:
    """JSON estrito: número não finito sai como `null`, nunca como `NaN` ou `Infinity`."""
    if isinstance(valor, float) and not math.isfinite(valor):
        return None
    if isinstance(valor, dict):
        return {chave: _sem_nao_finitos(item) for chave, item in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_sem_nao_finitos(item) for item in valor]
    return valor


def _analisar(args: argparse.Namespace) -> int:
    from fii_engine import FIIEngine
    from market_engine import MarketEngine
    from sentinela.services.analyze_asset import AnalysisService
    from technical_engine import TechnicalEngine
    from valuation_engine import ValuationEngine

    agora = datetime.now(FUSO_SP)
    instante = args.as_of if args.as_of is not None else agora
    mercado = (
        None
        if args.offline or instante.astimezone(FUSO_SP).date() < agora.date()
        else MarketEngine()
    )
    servico = AnalysisService(
        mercado, ValuationEngine(), FIIEngine(), TechnicalEngine(), hoje=agora.date()
    )
    resultado = servico.analisar(
        args.ticker,
        instante,
        use_ai=False,
        offline=args.offline,
        banco_offline=args.banco,
    )
    saida = _sem_nao_finitos(resultado.to_dict())
    print(json.dumps(saida, default=str, ensure_ascii=False, allow_nan=False))
    return 0 if resultado.success else 1


def main(argv: list[str] | None = None) -> int:
    argumentos = list(sys.argv[1:] if argv is None else argv)
    if argumentos and argumentos[0] == "backfill":
        from scripts.backfill_fase3 import main as backfill

        return backfill(argumentos[1:])

    parser = argparse.ArgumentParser(prog="sentinela", description=__doc__)
    comandos = parser.add_subparsers(dest="comando", required=True)
    analisar = comandos.add_parser(
        "analisar", help="analisa um ativo no corte informado"
    )
    analisar.add_argument("ticker")
    analisar.add_argument("--as-of", type=_instante)
    analisar.add_argument(
        "--offline", action="store_true", help="lê somente o histórico local"
    )
    analisar.add_argument(
        "--banco", type=Path, help="arquivo SQLite para a análise offline"
    )
    comandos.add_parser("backfill", help="chama o produtor de dados históricos")
    comandos.add_parser("fechamento", help="integração prevista no F4-2")
    comandos.add_parser("relatorio", help="integração prevista no F4-4")
    args = parser.parse_args(argumentos)
    if args.comando != "analisar":
        print(
            f"{args.comando} indisponível: integração ainda pendente", file=sys.stderr
        )
        return 2
    if args.banco is not None and not args.offline:
        analisar.error("--banco exige --offline")
    return _analisar(args)


if __name__ == "__main__":
    raise SystemExit(main())
