"""Aplicação FastAPI local, só de leitura (Fase 7).

    python -m sentinela.api --banco <arquivo> --saida <pasta>

Só rotas GET. O pedido precisa ser endereçado a `127.0.0.1` ou `localhost`: outro nome é
recusado, para uma página da internet não ler a API pelo navegador (DNS rebinding).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from sentinela.api import leitura, modelos
from sentinela.domain import ticker as ticker_b3

FUSO = ZoneInfo("America/Sao_Paulo")
HOSTS = ["127.0.0.1", "localhost"]
SEM_FECHAMENTO = "nenhum fechamento terminado no banco"

DiaPedido = Annotated[
    date | None, Query(description="Dia D; padrão: último terminado.")
]


def _hoje() -> date:
    return datetime.now(FUSO).date()


def _ticker(texto: str) -> str:
    try:
        return ticker_b3.validar(texto)
    except ValueError as erro:
        raise HTTPException(422, str(erro)) from erro


def criar_app(banco: Path, saida: Path, *, hoje: Callable[[], date] = _hoje) -> FastAPI:
    """A aplicação sobre um banco e uma pasta de saída; `hoje` é o relógio da borda."""
    # As páginas de documentação do FastAPI buscam arquivos na internet: ficam desligadas.
    app = FastAPI(title="Sentinela B3", docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=HOSTS)

    @app.exception_handler(leitura.BancoIndisponivel)
    def _banco_indisponivel(_: Request, erro: leitura.BancoIndisponivel):
        return JSONResponse({"detail": str(erro)}, status_code=503)

    def _resolver(conn, dia: date | None) -> tuple[str, str]:
        """O dia pedido (ou o último terminado) e o estado dele; 404 sem registro."""
        texto = leitura.ultimo_terminado(conn) if dia is None else dia.isoformat()
        if texto is None:
            raise HTTPException(404, SEM_FECHAMENTO)
        linha = conn.execute(
            "SELECT estado FROM fechamentos WHERE dia = ?", (texto,)
        ).fetchone()
        if linha is None:
            raise HTTPException(404, f"sem fechamento registrado em {texto}")
        return texto, linha[0]

    def _fechamento(dia: date | None) -> dict:
        with leitura.abrir(banco) as conn:
            texto, _ = _resolver(conn, dia)
            return leitura.fechamento_do_dia(conn, saida, texto) | {
                "situacao": leitura.situacao(conn, hoje())
            }

    @app.get("/api/v1/fechamentos", response_model=modelos.Fechamentos)
    def fechamentos(limite: Annotated[int, Query(ge=1, le=366)] = 30):
        with leitura.abrir(banco) as conn:
            return {
                "situacao": leitura.situacao(conn, hoje()),
                "fechamentos": leitura.listar_fechamentos(conn, limite),
            }

    @app.get("/api/v1/fechamentos/ultimo", response_model=modelos.Fechamento)
    def fechamento_ultimo():
        return _fechamento(None)

    @app.get("/api/v1/fechamentos/{dia}", response_model=modelos.Fechamento)
    def fechamento_do_dia(dia: date):
        return _fechamento(dia)

    @app.get("/api/v1/ativos", response_model=modelos.Ativos)
    def ativos(
        dia: DiaPedido = None,
        busca: Annotated[str, Query(max_length=10)] = "",
        situacao: modelos.SituacaoDoAtivo | None = None,
    ):
        with leitura.abrir(banco) as conn:
            texto, estado = _resolver(conn, dia)
            lista = leitura.ativos_do_dia(conn, texto)
        trecho = busca.strip().upper()
        lista = [
            a
            for a in lista
            if trecho in a["ticker"] and situacao in (None, a["situacao"])
        ]
        return {"dia": texto, "estado": estado, "total": len(lista), "ativos": lista}

    @app.get("/api/v1/ativos/{ticker}", response_model=modelos.Ativo)
    def ativo(ticker: str, dia: DiaPedido = None):
        codigo = _ticker(ticker)
        with leitura.abrir(banco) as conn:
            texto, estado = _resolver(conn, dia)
            return leitura.ativo_no_dia(conn, codigo, texto) | {"estado": estado}

    @app.get("/api/v1/ativos/{ticker}/historico", response_model=modelos.Historico)
    def historico(
        ticker: str,
        lente: Annotated[str | None, Query(max_length=40)] = None,
        limite: Annotated[int, Query(ge=1, le=2000)] = 200,
    ):
        codigo = _ticker(ticker)
        with leitura.abrir(banco) as conn:
            return leitura.historico_do_ativo(conn, codigo, lente, limite)

    return app
