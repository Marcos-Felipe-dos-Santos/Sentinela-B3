"""Confere a interface com um banco de verdade, sem gravar nada (Fase 7).

    python -m sentinela.web --conferir --banco <arquivo> --saida <pasta>

Abre cada tela por dentro da aplicação, sem subir o servidor, e diz qual delas falha e o que falta
nos dados. Não mostra tickers da carteira nem valores, para o resultado poder ser colado numa conversa.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Iterable, Iterator
from datetime import date
from html import unescape
from pathlib import Path
from urllib.parse import quote, urlencode

from fastapi import FastAPI

from sentinela.api import app as api
from sentinela.api import leitura
from sentinela.web import visao
from sentinela.web.app import criar_app

LIMITE_DE_DIAS = 1000
TICKER = re.compile(r"\b[A-Z][A-Z0-9]{3}\d{1,2}[A-Z]?\b")


async def _pedir(app: FastAPI, caminho: str, consulta: str) -> tuple[int, str]:
    """Um GET direto na aplicação; devolve o código e o texto."""
    recebidas: list[dict] = []

    async def receber() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def enviar(mensagem: dict) -> None:
        recebidas.append(mensagem)

    await app(
        {
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "http", "path": caminho,
            "raw_path": quote(caminho).encode(), "query_string": consulta.encode(),
            "headers": [(b"host", b"127.0.0.1"), (b"hx-request", b"true")],
            "client": ("127.0.0.1", 1), "server": ("127.0.0.1", 80), "root_path": "",
        },
        receber, enviar,
    )  # fmt: skip
    corpo = b"".join(m.get("body", b"") for m in recebidas)
    return recebidas[0]["status"], corpo.decode()


async def _falhas(app: FastAPI, telas: Iterable[tuple[str, str]]) -> list[str]:
    falhas = []
    for caminho, consulta in telas:
        endereco = f"{caminho}?{consulta}" if consulta else caminho
        try:
            codigo, texto = await _pedir(app, caminho, consulta)
        except Exception as erro:  # noqa: BLE001 - toda falha de tela vira linha do resultado
            falhas.append(f"{endereco}: {type(erro).__name__}")
            continue
        if codigo != 200:
            limpo = " ".join(unescape(re.sub(r"<[^>]+>", " ", texto)).split())
            falhas.append(f"{endereco}: {codigo} {limpo}")
    return falhas


def _sem_tickers(texto: str, carteira: Iterable[str]) -> str:
    """O motivo do risco cita posições: saem as da carteira e tudo com formato de ticker."""
    for ticker in sorted(carteira, key=len, reverse=True):
        texto = texto.replace(ticker, "[ativo]")
    return TICKER.sub("[ativo]", texto)


def _faltas(banco: Path, saida: Path, hoje: date) -> Iterator[str]:
    """O que as telas abrem sem mostrar, por falta de dado gravado."""
    with leitura.abrir(banco) as conn:
        situacao = leitura.situacao(conn, hoje)
        ultimo, recente = situacao["ultimo_terminado"], situacao["mais_recente"]
        if recente["dia"] != ultimo:
            yield f"o fechamento de {visao.data(recente['dia'])} está como {recente['estado']}"
        motivo = leitura.fechamento_do_dia(conn, saida, ultimo)["motivo_digest"]
        if motivo:
            yield f"resumo de {visao.data(ultimo)}: {motivo}"
        carteira = visao.carteira(leitura.carteira(conn))
    if not carteira["linhas"]:
        yield "carteira: nenhuma posição cadastrada"
    if carteira["sem_preco"]:
        yield f"carteira: {len(carteira['sem_preco'])} posições sem preço no último pregão"
    tickers = [x["ticker"] for x in carteira["linhas"] if x["ticker"]]
    risco = visao.risco(leitura.relatorio_de_risco(saida), tickers)
    if risco["motivo"]:
        yield f"risco: {_sem_tickers(risco['motivo'], tickers)}"
    elif risco["entraram"] or risco["sairam"]:
        yield "risco: a carteira mudou desde o último cálculo"


def conferir(
    banco: Path, saida: Path, hoje: date | None = None
) -> tuple[list[str], bool]:
    """As linhas do resultado e se todas as telas abriram."""
    hoje = hoje or api.hoje_local()
    try:
        with leitura.abrir(banco) as conn:
            dias = [d["dia"] for d in leitura.listar_fechamentos(conn, LIMITE_DE_DIAS)]
            ultimo, _ = leitura.resolver_dia(conn, None)
            tickers = [a["ticker"] for a in leitura.ativos_do_dia(conn, ultimo)]
    except (leitura.BancoIndisponivel, leitura.SemFechamento) as erro:
        return [f"FALHA  {erro}"], False
    telas = [("/", ""), ("/ativos", ""), ("/carteira", "")]
    telas += [(tela, urlencode({"dia": d})) for d in dias for tela in ("/", "/ativos")]
    telas += [(f"/ativos/{t}", "") for t in tickers]
    app = criar_app(banco, saida, hoje=lambda: hoje)
    falhas = asyncio.run(_falhas(app, telas))
    linhas = [
        f"Dias gravados: {len(dias)}. Último terminado: {visao.data(ultimo)}, {len(tickers)} ativos.",
        f"Telas abertas: {len(telas) - len(falhas)} de {len(telas)}.",
        *(f"FALHA  {f}" for f in falhas),
    ]
    if not falhas:  # com tela quebrada, o motivo já está acima
        linhas += [f"FALTA  {f}" for f in _faltas(banco, saida, hoje)]
    return linhas, not falhas


def main(banco: Path, saida: Path) -> int:
    linhas, abriu = conferir(banco, saida)
    print("\n".join(linhas))
    return 0 if abriu else 1
