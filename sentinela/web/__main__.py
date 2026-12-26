"""`python -m sentinela.web`: sobe as telas e a API em 127.0.0.1, sem opção de outro endereço."""

from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from sentinela.data.store import unico
from sentinela.web import sob_demanda
from sentinela.web.app import criar_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m sentinela.web")
    parser.add_argument("--banco", type=Path, default=Path(unico.BANCO_UNICO))
    parser.add_argument("--saida", type=Path, default=Path("outputs"))
    parser.add_argument("--porta", type=int, default=8000)
    args = parser.parse_args(argv)
    uvicorn.run(
        criar_app(args.banco, args.saida, analisar=sob_demanda.analisar_em_processo),
        host="127.0.0.1",
        port=args.porta,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
