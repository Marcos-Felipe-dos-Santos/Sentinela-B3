"""Coleta da B3 para companhias sem coleta de proventos no banco (F4-D17, L6-B).

Coleta nova autorizada pelo Marcos em 23/11/2026 (adendo 1, A3) para AESB3, CESP6, ENBR3,
JBSS3 e OIBR3. O código CVM de cada ticker é o da entrega do FCA da referência mais nova que
traz o ticker (`fca_entregas`, a fonte do índice oficial; o ticker que já saiu do índice atual
continua com o vínculo datado). A coleta usa o produtor existente (`b3_proventos.coletar`,
`gravar_eventos`, `gravar_proventos`), com proveniência, sem regra nova de identidade além da do
F4-D01b, e rede só nos endpoints da B3 já usados, um pedido de cada vez com pausa. A companhia
sem relação na B3 (incorporada ou fechada) fica registrada com o erro, para a limitação do
F4-D16.

Banco real: só grava com o `backup.json` do `sentinela.data.store.backup` cuja cópia e
restauração conferem e cujas contagens de antes são as de agora (política §3; a conferência é a
do `backfill_fase3`). O resultado por ticker vai para `--saida` (fora do git).

Uso: `python scripts/coletar_proventos_b3.py --banco sentinela_store.db --backup <backup.json>`.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from collections.abc import Callable
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from backfill_fase3 import conferir_backup

from sentinela.data.providers import b3_proventos
from sentinela.data.store import migracoes

TICKERS = ("AESB3", "CESP6", "ENBR3", "JBSS3", "OIBR3")


def vinculo_pelo_fca(conn, ticker: str) -> dict | None:
    """CNPJ, referência e código CVM da entrega do FCA mais nova que traz o ticker.

    Com mais de um CNPJ trazendo o ticker na referência mais nova, não há vínculo único e nada
    é coletado, qualquer que seja a ordem de leitura (BUG-4-47).
    """
    por_referencia: dict[str, set[str]] = {}
    for cnpj, referencia, texto in conn.execute(
        "SELECT cnpj, dt_refer, linha_json FROM fca_linhas WHERE parte = 'valor_mobiliario'"
    ):
        codigo = (json.loads(texto).get("Codigo_Negociacao") or "").strip().upper()
        if codigo == ticker:
            por_referencia.setdefault(referencia, set()).add(cnpj)
    if not por_referencia:
        return None
    referencia = max(por_referencia)
    if len(por_referencia[referencia]) != 1:
        return None
    melhor = (next(iter(por_referencia[referencia])), referencia)
    codigos = {
        str(cd or "").strip().lstrip("0")
        for (cd,) in conn.execute(
            "SELECT cd_cvm FROM fca_entregas WHERE cnpj = ? AND dt_refer = ?", melhor
        )
    } - {""}
    if len(codigos) != 1 or not next(iter(codigos)).isdigit():
        return None
    return {
        "cnpj": melhor[0],
        "referencia": melhor[1],
        "cd_cvm": int(next(iter(codigos))),
    }


def coletar(
    conn,
    tickers: tuple[str, ...],
    agora: datetime,
    obter: Callable[[str], tuple[Any, dict]] = b3_proventos.obter_json,
    dormir: Callable[[float], None] = time.sleep,
    pausa: float = 2.0,
) -> list[dict]:
    """Coleta e grava cada ticker; devolve o resultado por ticker, com o erro quando houver."""
    pedidos: list[str] = []

    def obter_pausado(endereco: str):
        if pedidos:
            dormir(pausa)
        pedidos.append(endereco)
        return obter(endereco)

    resultados = []
    for ticker in tickers:
        vinculo = vinculo_pelo_fca(conn, ticker)
        if vinculo is None:
            resultados.append({"ticker": ticker, "erro": "sem vínculo único no FCA"})
            continue
        try:
            relacao = b3_proventos.coletar(vinculo["cd_cvm"], agora, obter_pausado)
            # as duas gravações numa transação só: o savepoint de cada uma não confirma sozinho
            conn.execute("BEGIN")
            eventos = b3_proventos.gravar_eventos(conn, relacao, vinculo["cd_cvm"])
            proventos = b3_proventos.gravar_proventos(conn, relacao, vinculo["cd_cvm"])
            conn.commit()
        except Exception as erro:  # noqa: BLE001 — o resultado registra a falha por ticker
            if conn.in_transaction:
                conn.rollback()  # nada do ticker que falhou fica gravado
            resultados.append(
                vinculo | {"ticker": ticker, "erro": f"{type(erro).__name__}: {erro}"}
            )
            continue
        resultados.append(
            vinculo
            | {
                "ticker": ticker,
                "emissor": relacao.emissor,
                "nome_pregao": relacao.nome_pregao,
                "total": relacao.total,
                "registros": len(relacao.registros),
                "identidade": relacao.identidade,
                "eventos": eventos,
                "proventos": proventos,
            }
        )
    return resultados


def main(argv: list[str] | None = None) -> int:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--banco", type=Path, required=True)
    args.add_argument("--backup", type=Path)
    args.add_argument("--saida", type=Path, default=Path("outputs/F4-D17/coleta.json"))
    args.add_argument("--pausa", type=float, default=2.0)
    args.add_argument("--tickers", nargs="+", default=list(TICKERS))
    a = args.parse_args(argv)
    if a.saida.exists():
        raise FileExistsError(f"resultado já existe: {a.saida}")
    conferir_backup(a.banco, a.backup)
    with closing(sqlite3.connect(a.banco)) as conn:
        migracoes.aplicar(conn)
        resultados = coletar(conn, tuple(a.tickers), datetime.now(UTC), pausa=a.pausa)
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    a.saida.write_text(
        json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for r in resultados:
        print(
            r["ticker"], r.get("erro") or f"{r['registros']} registros, {r['emissor']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
