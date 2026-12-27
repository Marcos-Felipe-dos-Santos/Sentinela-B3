"""As telas sobre a API local (Fase 7): resumo do dia, lista de ativos e ativo.

    python -m sentinela.web --banco <arquivo> --saida <pasta>

Toda página funciona sem JavaScript; o HTMX só troca partes dela. O Jinja escapa todo texto
(`autoescape`), e a política de conteúdo só aceita arquivos desta aplicação.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError, StarletteHTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from sentinela.api import app as api
from sentinela.api import leitura
from sentinela.domain import ticker as ticker_b3
from sentinela.web import carteira, sob_demanda, visao
from sentinela.web import risco as risco_web

PASTA = Path(__file__).parent
DIAS_NO_SELETOR = 90
LINHAS_DO_HISTORICO = 60
CABECALHOS = {
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; "
        "img-src 'self'; font-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "Cache-Control": "no-store",
}
TITULOS_DE_ERRO = {
    400: "Pedido inválido",
    403: "Pedido recusado",
    404: "Não encontrado",
    409: "Cálculo não iniciado",
    413: "Pedido inválido",
    422: "Pedido inválido",
    502: "Cálculo sem resultado",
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


def _da_propria_pagina(request: Request) -> bool:
    """O pedido veio desta aplicação, não de outro site aberto no navegador (CSRF)."""
    origem = request.headers.get("sec-fetch-site")
    if origem is not None:
        return origem == "same-origin"
    return request.headers.get("origin") == f"http://{request.headers['host']}"


async def _formulario(request: Request) -> bytes:
    """O corpo de um formulário curto, vindo desta aplicação."""
    if not _da_propria_pagina(request):
        raise HTTPException(403, "a carteira só muda pelos botões desta aplicação")
    corpo = b""
    async for parte in request.stream():
        corpo += parte
        if len(corpo) > carteira.LIMITE_DO_PEDIDO:
            raise HTTPException(413, "formulário maior que o esperado")
    return corpo


Formulario = Annotated[bytes, Depends(_formulario)]


def criar_app(
    banco: Path,
    saida: Path,
    *,
    hoje: Callable[[], date] = api.hoje_local,
    analisar: Callable[[str], dict] | None = None,
    calcular_risco: Callable[[Path, Path], None] | None = None,
) -> FastAPI:
    """A API com as telas; no banco, só o cadastro da carteira escreve.

    `analisar(ticker)` é a análise na hora: só o POST do botão a chama, uma de cada vez. Sem ela,
    o botão não aparece. `calcular_risco(banco, saida)` segue a mesma regra na carteira.
    """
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

    em_analise = Lock()
    em_calculo = Lock()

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
        codigo = ticker_b3.normalizar(busca)
        fora = codigo if codigo not in {a["ticker"] for a in todos} else None
        return _pagina(
            "ativos.html", aba="ativos", ativos=visao.lista(achados), total=len(todos),
            busca=busca, situacao=situacao, fora=fora, filtros=visao.FILTROS, **comum,
        )  # fmt: skip

    def _fora_do_fechamento() -> None:
        with leitura.abrir(banco) as conn:
            recente = leitura.situacao(conn, hoje())["mais_recente"]
        if recente == {"dia": hoje().isoformat(), "estado": "iniciado"}:
            raise HTTPException(
                409, "o fechamento de hoje está em andamento; espere terminar"
            )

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
            h=historico, sob_demanda=analisar is not None, **comum,
        )  # fmt: skip

    @app.post(
        "/ativos/{ticker}/analise", response_class=HTMLResponse, include_in_schema=False
    )
    def analise_na_hora(request: Request, ticker: str):
        if not _da_propria_pagina(request):
            raise HTTPException(403, "a análise só começa pelo botão desta aplicação")
        codigo = api.validar_ticker(ticker)
        if analisar is None:
            raise HTTPException(404, "análise na hora desligada neste servidor")
        _fora_do_fechamento()
        if not em_analise.acquire(blocking=False):
            raise HTTPException(409, "já há uma análise em andamento; espere terminar")
        try:
            resultado = analisar(codigo)
        except sob_demanda.AnaliseFalhou as erro:
            raise HTTPException(502, str(erro)) from erro
        finally:
            em_analise.release()
        parcial = request.headers.get("hx-request") == "true"
        return _pagina(
            "_analise.html" if parcial else "analise.html", n=visao.analise(resultado)
        )

    def _risco(posicoes: dict) -> dict:
        atuais = [p["ticker"] for p in posicoes["posicoes"]]
        return visao.risco(leitura.relatorio_de_risco(saida), atuais)

    @app.post("/carteira/risco", response_class=HTMLResponse, include_in_schema=False)
    def risco_na_hora(request: Request):
        if not _da_propria_pagina(request):
            raise HTTPException(403, "o cálculo só começa pelo botão desta aplicação")
        if calcular_risco is None:
            raise HTTPException(404, "cálculo do risco desligado neste servidor")
        _fora_do_fechamento()
        if not em_calculo.acquire(blocking=False):
            raise HTTPException(409, "já há um cálculo em andamento; espere terminar")
        try:
            calcular_risco(banco, saida)
        except risco_web.CalculoFalhou as erro:
            raise HTTPException(502, str(erro)) from erro
        finally:
            em_calculo.release()
        if request.headers.get("hx-request") != "true":
            return RedirectResponse("/carteira#risco", 303)
        with leitura.abrir(banco) as conn:
            return _pagina("_risco.html", q=_risco(leitura.carteira(conn)))

    cadastro = carteira.Cadastro(banco)

    def _carteira(
        codigo: int = 200,
        erro=None,
        feito=None,
        digitado=None,
        saida_recusada=None,
        erro_na_remocao=None,
    ):
        with leitura.abrir(banco) as conn:
            posicoes = leitura.carteira(conn)
            try:
                dia, _ = leitura.resolver_dia(conn, None)
                risco = visao.concentracao(leitura.fechamento_do_dia(conn, saida, dia))
            except leitura.SemFechamento as falta:
                dia, risco = None, {"motivo": str(falta)}
        return _pagina(
            "carteira.html", codigo, aba="carteira", p=visao.carteira(posicoes), dia=dia,
            risco=risco, erro=erro, feito=feito, chave=cadastro.nova_chave(),
            recusada=saida_recusada, nao_removida=erro_na_remocao, q=_risco(posicoes), pode_calcular=calcular_risco is not None,
            digitado={"ticker": "", "quantidade": "", "preco": ""} | (digitado or {}),
        )  # fmt: skip

    @app.get("/carteira", response_class=HTMLResponse, include_in_schema=False)
    def pagina_carteira(entrada: str = "", saida: str = "", removido: str = ""):
        feito = None
        if codigo := ticker_b3.normalizar(entrada):
            feito = f"Entrada de {codigo} registrada."
        elif codigo := ticker_b3.normalizar(saida):
            feito = f"Saída de {codigo} registrada."
        elif codigo := ticker_b3.normalizar(removido):
            feito = f"{codigo} removido da carteira."
        return _carteira(feito=feito)

    @app.post("/carteira", response_class=HTMLResponse, include_in_schema=False)
    def registrar_entrada(corpo: Formulario):
        digitado = {}
        try:
            digitado = carteira.campos(corpo)
            codigo = cadastro.registrar(
                *(
                    digitado.get(c, "")
                    for c in ("ticker", "quantidade", "preco", "chave")
                )
            )
        except carteira.EntradaInvalida as erro:
            return _carteira(422, erro=str(erro), digitado=digitado)
        except carteira.NaoGravado as erro:
            return _carteira(503, erro=str(erro), digitado=digitado)
        return RedirectResponse(f"/carteira?entrada={codigo}", 303)

    @app.post("/carteira/{ticker}/saida", include_in_schema=False)
    def registrar_saida(ticker: str, corpo: Formulario):
        codigo, qtd = api.validar_ticker(ticker), ""
        try:
            digitado = carteira.campos(corpo)
            qtd = digitado.get("quantidade", "")
            zerou = cadastro.reduzir(codigo, qtd, digitado.get("chave", ""))
        except carteira.EntradaInvalida as erro:
            return _carteira(422, saida_recusada=(codigo, qtd, str(erro)))
        except carteira.NaoGravado as erro:
            return _carteira(503, saida_recusada=(codigo, qtd, str(erro)))
        return RedirectResponse(
            f"/carteira?{'removido' if zerou else 'saida'}={codigo}", 303
        )

    @app.post("/carteira/{ticker}/remover", include_in_schema=False)
    def remover_posicao(ticker: str, corpo: Formulario):
        codigo = api.validar_ticker(ticker)
        try:
            cadastro.remover(codigo, carteira.campos(corpo).get("confirmo", ""))
        except carteira.EntradaInvalida as erro:
            return _carteira(422, erro_na_remocao=(codigo, str(erro)))
        except carteira.NaoGravado as erro:
            raise HTTPException(503, str(erro)) from erro
        return RedirectResponse(f"/carteira?removido={codigo}", 303)

    return app
