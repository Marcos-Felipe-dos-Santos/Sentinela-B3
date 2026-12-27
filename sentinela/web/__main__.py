"""`python -m sentinela.web`: sobe as telas e a API em 127.0.0.1, sem opção de outro endereço."""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from sentinela.data.store import unico
from sentinela.web import conferir, risco, sob_demanda
from sentinela.web.app import criar_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m sentinela.web")
    parser.add_argument("--banco", type=Path, default=Path(unico.BANCO_UNICO))
    parser.add_argument("--saida", type=Path, default=Path("outputs"))
    parser.add_argument("--porta", type=int, default=8000)
    parser.add_argument(
        "--conferir", action="store_true",
        help="abre todas as telas com este banco, sem gravar, e diz o que falha ou falta",
    )  # fmt: skip
    args = parser.parse_args(argv)
    if args.conferir:
        return conferir.main(args.banco, args.saida)
    app = criar_app(
        args.banco,
        args.saida,
        analisar=sob_demanda.analisar_em_processo,
        calcular_risco=risco.calcular_em_processo,
    )
    uvicorn.run(app, host="127.0.0.1", port=args.porta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
