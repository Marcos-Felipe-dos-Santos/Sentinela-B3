"""As telas sobre a API local (Fase 7): resumo do dia, lista de ativos e ativo.

    python -m sentinela.web --banco <arquivo> --saida <pasta>

Toda página funciona sem JavaScript; o HTMX só troca partes dela. O Jinja escapa todo texto
(`autoescape`), e a política de conteúdo só aceita arquivos desta aplicação.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError, StarletteHTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from sentinela.api import app as api
from sentinela.api import leitura
from sentinela.web import visao

PASTA = Path(__file__).parent
DIAS_NO_SELETOR = 90
LINHAS_DO_HISTORICO = 60
CABECALHOS = {
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; "
        "img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
TITULOS_DE_ERRO = {
    400: "Pedido inválido",
    404: "Não encontrado",
    422: "Pedido inválido",
    503: "Banco indisponível",
}

_ENV = Environment(
    loader=FileSystemLoader(PASTA / "templates"),
    autoescape=True,
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
_ENV.filters.update(visao.FORMATOS)


def _pagina(modelo: str, codigo: int = 200, **contexto) -> HTMLResponse:
    return HTMLResponse(_ENV.get_template(modelo).render(**contexto), codigo)


def _dia_pedido(texto: str) -> date | None:
    """O `dia` do endereço; vazio é o último terminado."""
    if not texto:
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError as erro:
        raise HTTPException(422, f"dia inválido: {texto}") from erro


def criar_app(
    banco: Path, saida: Path, *, hoje: Callable[[], date] = api.hoje_local
) -> FastAPI:
    """A API com as telas; nenhuma rota escreve."""
    app = api.criar_app(banco, saida, hoje=hoje)
    app.mount("/static", StaticFiles(directory=PASTA / "static"), name="static")

    @app.middleware("http")
    async def _cabecalhos(request: Request, seguir):
        resposta = await seguir(request)
        resposta.headers.update(CABECALHOS)
        return resposta

    def _erro(request: Request, codigo: int, detalhe: str) -> HTMLResponse:
        parcial = request.headers.get("hx-request") == "true"
        return _pagina(
            "_erro.html" if parcial else "erro.html",
            codigo,
            titulo=TITULOS_DE_ERRO.get(codigo, "Erro"),
            detalhe=detalhe,
        )

    def _da_api(request: Request) -> bool:
        return request.url.path.startswith("/api/")

    respostas_da_api = dict(app.exception_handlers)

    @app.exception_handler(leitura.BancoIndisponivel)
    def _banco_indisponivel(request: Request, erro: leitura.BancoIndisponivel):
        if _da_api(request):
            return respostas_da_api[leitura.BancoIndisponivel](request, erro)
        return _erro(request, 503, str(erro))

    @app.exception_handler(leitura.SemFechamento)
    def _sem_fechamento(request: Request, erro: leitura.SemFechamento):
        if _da_api(request):
            return respostas_da_api[leitura.SemFechamento](request, erro)
        return _erro(request, 404, str(erro))

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, erro: StarletteHTTPException):
        if _da_api(request):
            return await http_exception_handler(request, erro)
        return _erro(request, erro.status_code, str(erro.detail))

    @app.exception_handler(RequestValidationError)
    async def _validacao(request: Request, erro: RequestValidationError):
        if _da_api(request):
            return await request_validation_exception_handler(request, erro)
        return _erro(request, 422, "o endereço tem um valor fora do formato esperado")

    def _comum(conn, dia: str, estado: str) -> dict:
        """O que toda página de um dia tem: a faixa e o seletor de dias."""
        dias = [d["dia"] for d in leitura.listar_fechamentos(conn, DIAS_NO_SELETOR)]
        return {
            "faixa": visao.faixa(dia, estado, leitura.situacao(conn, hoje())),
            "dias": dias if dia in dias else [*dias, dia],
        }

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def pagina_resumo(dia: str = ""):
        with leitura.abrir(banco) as conn:
            texto, estado = leitura.resolver_dia(conn, _dia_pedido(dia))
            fechamento = leitura.fechamento_do_dia(conn, saida, texto)
            comum = _comum(conn, texto, estado)
        return _pagina("resumo.html", aba="resumo", r=visao.resumo(fechamento), **comum)

    @app.get("/ativos", response_class=HTMLResponse, include_in_schema=False)
    def pagina_ativos(
        dia: str = "",
        busca: Annotated[str, Query(max_length=10)] = "",
        situacao: str = "",
    ):
        if situacao and situacao not in visao.FILTROS:
            raise HTTPException(422, f"situação desconhecida: {situacao}")
        with leitura.abrir(banco) as conn:
            texto, estado = leitura.resolver_dia(conn, _dia_pedido(dia))
            todos = leitura.ativos_do_dia(conn, texto)
            comum = _comum(conn, texto, estado)
        achados = leitura.filtrar(todos, busca, situacao or None)
        return _pagina(
            "ativos.html", aba="ativos", ativos=visao.lista(achados), total=len(todos),
            busca=busca, situacao=situacao, filtros=visao.FILTROS, **comum,
        )  # fmt: skip

    def _historico(conn, ticker: str, lente: str) -> dict:
        return visao.historico(
            leitura.historico_do_ativo(conn, ticker, lente, LINHAS_DO_HISTORICO)
        )

    @app.get("/ativos/{ticker}", response_class=HTMLResponse, include_in_schema=False)
    def pagina_ativo(
        ticker: str, dia: str = "", lente: Annotated[str, Query(max_length=40)] = ""
    ):
        codigo = api.validar_ticker(ticker)
        with leitura.abrir(banco) as conn:
            texto, estado = leitura.resolver_dia(conn, _dia_pedido(dia))
            bruto = leitura.ativo_no_dia(conn, codigo, texto)
            nomes = leitura.lentes_do_ativo(conn, codigo)
            escolhida = lente or (nomes[0] if nomes else "")
            historico = _historico(conn, codigo, escolhida) if escolhida else None
            comum = _comum(conn, texto, estado)
        return _pagina(
            "ativo.html", aba="ativos", a=visao.ativo(bruto), nomes=nomes,
            h=historico, **comum,
        )  # fmt: skip

    return app
