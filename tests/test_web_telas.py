"""Telas locais da Fase 7 sobre um banco gravado pelo próprio fechamento."""

import json
import re
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from scripts import exemplo_interface
from sentinela.api import leitura
from sentinela.data.store import resultados
from sentinela.web import visao
from sentinela.web.app import PASTA, criar_app

ULTIMO = exemplo_interface.ULTIMO.isoformat()
PAGINAS = ("/", "/ativos", "/ativos/AAAA3", "/carteira")


@pytest.fixture
def exemplo(tmp_path):
    return exemplo_interface.gerar(tmp_path / "exemplo")


def _cliente(banco, saida, hoje=exemplo_interface.ULTIMO):
    return TestClient(
        criar_app(banco, saida, hoje=lambda: hoje), base_url="http://127.0.0.1"
    )


@pytest.fixture
def cliente(exemplo):
    return _cliente(*exemplo)


def _alterar(banco: Path, sql: str, parametros=()):
    with closing(sqlite3.connect(banco)) as conn, conn:
        conn.execute(sql, parametros)


def _texto(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def _tela(cliente, rota, codigo=200, **opcoes) -> str:
    resposta = cliente.get(rota, **opcoes)
    assert resposta.status_code == codigo, resposta.text
    assert resposta.headers["content-type"].startswith("text/html")
    return resposta.text


def _reescrever_digest(saida: Path, **mudancas):
    arquivo = saida / "digest" / f"{ULTIMO}.json"
    conteudo = json.loads(arquivo.read_text("utf-8")) | mudancas
    arquivo.write_text(json.dumps(conteudo), encoding="utf-8")


# --- Resumo ----------------------------------------------------------------------------------


def test_resumo_abre_com_o_que_mudou_nos_acompanhados(cliente):
    html = _tela(cliente, "/")
    titulos = re.findall(r"<h2>(.*?)</h2>", html)
    assert titulos == [
        "O que mudou nos ativos que você acompanha",
        "Problemas abertos",
        "O que mudou no resto do universo",
        "Fontes de dados",
        "Concentração da carteira",
        "Cobertura da análise",
    ]
    texto = _texto(html)
    assert "Gordon passou a se abster base acionária incompatível" in texto
    assert "com 2 problemas abertos" in texto
    assert "concluído com falhas" in texto
    assert texto.index("focus falha") < texto.index("tesouro atrasada")
    assert texto.index("tesouro atrasada") < texto.index("cotahist em dia")
    assert "AAAA3 66,1% 15,0%" in texto


def test_bloqueio_aparece_uma_vez_e_antes_dos_incidentes(exemplo):
    incidente = {
        "nivel": "incidente", "tipo": "fonte", "origem": "focus", "motivo": "m1",
        "idade_dias": 9, "contagem": 3,
    }  # fmt: skip
    bloqueio = incidente | {"nivel": "bloqueio", "tipo": "backup", "motivo": "m2"}
    _reescrever_digest(
        exemplo[1], incidentes=[incidente, bloqueio], bloqueios=["m2", "m3"]
    )
    texto = _texto(_tela(_cliente(*exemplo), "/"))
    assert "com 3 problemas abertos" in texto
    assert texto.count("m2") == 1
    assert texto.index("m3") < texto.index("m2") < texto.index("m1")


def test_sem_digest_nao_diz_que_esta_tudo_bem(cliente, exemplo):
    (exemplo[1] / "digest" / f"{ULTIMO}.json").unlink()
    texto = _texto(_tela(cliente, "/"))
    assert "indisponíveis: digest do dia não encontrado" in texto
    assert "Nenhum bloqueio" not in texto
    assert "Nenhuma lente mudou" not in texto
    assert "6 Ativos analisados" in texto or "Ativos analisados 6" in texto


def test_risco_sem_quadro_mostra_o_motivo(cliente, exemplo):
    _reescrever_digest(exemplo[1], risco={"motivo": "cotação ausente: AAAA3"})
    texto = _texto(_tela(cliente, "/"))
    assert "Indisponível: cotação ausente: AAAA3." in texto
    _reescrever_digest(exemplo[1], risco={})
    assert "não gravado neste digest" in _texto(_tela(cliente, "/"))


def test_dia_que_falhou_sem_contagens_nao_mostra_zero(cliente, exemplo):
    _alterar(
        exemplo[0],
        "INSERT INTO fechamentos (dia, estado) VALUES ('2026-12-12', 'falhou')",
    )
    texto = _texto(_tela(cliente, "/?dia=2026-12-12"))
    assert "Este fechamento não terminou (falhou)" in texto
    assert "Indisponível: contagens do dia não gravadas." in texto
    padrao = _texto(_tela(cliente, "/"))
    assert "Há um fechamento mais recente, de 12/12/2026 (falhou)" in padrao


def test_fechamento_de_outro_dia_e_avisado(exemplo):
    texto = _texto(_tela(_cliente(*exemplo, hoje=date(2026, 12, 13)), "/"))
    assert "há 2 dias" in texto
    assert "Ainda não há fechamento de hoje. Os dados são de 11/12/2026." in texto
    assert "Ainda não há" not in _texto(_tela(_cliente(*exemplo), "/"))


# --- Lista -----------------------------------------------------------------------------------


def test_lista_mostra_falha_e_filtra(cliente):
    texto = _texto(_tela(cliente, "/ativos"))
    assert "6 de 6 ativos, em ordem alfabética" in texto
    assert "EEEE3 Falha RuntimeError: série fictícia ilegível" in texto
    assert "DDDD3 Sem lentes sem preço publicado antes de D" in texto
    html = _tela(cliente, "/ativos?busca=bb&situacao=com_valor")
    assert "1 de 6 ativos" in _texto(html)
    assert "/ativos/BBBB4?dia=" in html
    assert "/ativos/AAAA3?dia=" not in html
    assert "Nenhum ativo com esse filtro" in _tela(cliente, "/ativos?busca=zz")


# --- Ativo -----------------------------------------------------------------------------------


def test_ativo_mostra_avisos_antes_das_lentes_e_motivo_na_abstencao(cliente):
    html = _tela(cliente, "/ativos/AAAA3")
    texto = _texto(html)
    assert html.index("<h2>Avisos</h2>") < html.index("<h2>Lentes</h2>")
    assert leitura.MOTIVO_AVISOS in texto
    assert "Preço R$ 23,00 COTAHIST, pregão de 10/12/2026" in texto
    assert (
        "Graham R$ 26,50 em reais de dez/2025 +15,2% de distância ao preço Regime: sem taxa de desconto"
        in texto
    )
    assert "Gordon Sem valor. base acionária incompatível com o preço" in texto
    assert "atinge 6% (proventos de 12 meses em 6,3% do preço)" in texto
    assert "R$ 0,00" not in texto


@pytest.mark.parametrize(
    ("ticker", "trecho"),
    [
        ("EEEE3", "Falha: RuntimeError: série fictícia ilegível."),
        ("DDDD3", "Sem lentes: sem preço publicado antes de D."),
        ("ZZZZ3", f"Não analisado: {leitura.MOTIVO_NAO_ANALISADO}."),
    ],
)
def test_ativo_sem_lentes_tem_pagina_com_o_motivo(cliente, ticker, trecho):
    texto = _texto(_tela(cliente, f"/ativos/{ticker}"))
    assert trecho in texto
    assert "Preço não gravado" in texto
    assert "R$" not in texto


def test_ativo_so_com_abstencoes_nao_inventa_preco(cliente):
    texto = _texto(_tela(cliente, "/ativos/CCCC3"))
    assert "o fechamento só grava o preço junto de uma lente calculada" in texto
    assert "R$" not in texto


def test_divergencia_avisa_e_mostra_o_original(cliente, exemplo):
    with closing(sqlite3.connect(exemplo[0])) as conn:
        resultados.gravar_do_fechamento(
            conn, ticker="BBBB4", dia=exemplo_interface.ULTIMO, metodo="Bancos",
            versao=exemplo_interface.METODOS["Bancos"].version,
            execucao_id="fechamento:outra", proveniencia={},
            resultado={"valor": 40.0, "preco": 28.0},
        )  # fmt: skip
    texto = _texto(_tela(cliente, "/ativos/BBBB4"))
    assert "rodou mais de uma vez, com resultados diferentes" in texto
    assert texto.index("R$ 31,40") < texto.index("R$ 40,00")


def test_historico_da_lente_escolhida(cliente):
    html = _tela(cliente, "/ativos/AAAA3?lente=Gordon")
    historico = _texto(html[html.index('id="historico"') :])
    assert "Gordon: 4 registros" in historico
    assert "11/12/2026 sem valor sem valor base acionária" in historico
    assert "08/12/2026 R$ 18,20 −9,0%" in historico


# --- Segurança e erros -----------------------------------------------------------------------


def test_texto_gravado_e_escapado(exemplo):
    ataque = "<script>alert(1)</script>"
    _reescrever_digest(
        exemplo[1],
        bloqueios=[ataque],
        transicoes={
            "watchlist": [{"ticker": '"><b>', "lente": ataque, "tipo": ataque}],
            "universo": [],
        },
    )
    html = _tela(_cliente(*exemplo), "/")
    assert ataque not in html
    assert '"><b>' not in html
    assert "&lt;script&gt;" in html
    assert ataque not in _tela(_cliente(*exemplo), "/ativos?busca=<b>x")


def test_nenhum_modelo_desliga_o_escape_nem_busca_na_internet():
    modelos = list((PASTA / "templates").glob("*.html"))
    assert len(modelos) >= 6
    for arquivo in [*modelos, PASTA / "static/estilo.css", PASTA / "static/conexao.js"]:
        texto = arquivo.read_text("utf-8")
        assert not re.search(r"\|\s*safe|autoescape|https?://|style=|onclick", texto)


@pytest.mark.parametrize("rota", [*PAGINAS, "/api/v1/fechamentos", "/ativos/xx"])
def test_politica_de_conteudo_em_toda_resposta(cliente, rota):
    politica = cliente.get(rota).headers["content-security-policy"]
    assert "default-src 'none'" in politica
    assert "unsafe" not in politica


@pytest.mark.parametrize(
    ("rota", "codigo"),
    [
        ("/ativos/PETR4'--", 422), ("/?dia=ontem", 422), ("/ativos?situacao=x", 422),
        ("/ativos?busca=12345678901", 422), ("/?dia=2020-01-01", 404), ("/nada", 404),
    ],
)  # fmt: skip
def test_erro_da_tela_em_html_e_da_api_em_json(cliente, rota, codigo):
    assert "Voltar ao resumo" in _tela(cliente, rota, codigo)
    parcial = _tela(cliente, rota, codigo, headers={"HX-Request": "true"})
    assert "<html" not in parcial
    assert 'role="alert"' in parcial
    da_api = cliente.get("/api/v1/fechamentos/2020-01-01")
    assert (da_api.status_code, "detail" in da_api.json()) == (404, True)
    assert "detail" in cliente.get("/api/v1/fechamentos/ontem").json()
    assert "detail" in cliente.get("/api/v1/nada").json()


def test_banco_ausente_mostra_pagina_de_erro(tmp_path):
    cliente = _cliente(tmp_path / "nao.db", tmp_path)
    assert "Banco indisponível" in _tela(cliente, "/", 503)
    assert "detail" in cliente.get("/api/v1/fechamentos").json()


def test_telas_so_aceitam_leitura(cliente):
    for rota in PAGINAS[:3]:
        assert cliente.post(rota).status_code == 405


def test_telas_sem_rotulo_agregado_nem_sugestao(cliente):
    proibidas = r"\b(compra|venda|score|pre[çc]o justo|fair value|nota)\b"
    for rota in PAGINAS:
        texto = _texto(_tela(cliente, rota)).lower()
        assert not re.search(proibidas, texto)
        assert "não use para decisão" in texto


# --- Desenhos --------------------------------------------------------------------------------


def _registro(dia, valor, preco=10.0, recalculo=False):
    return {
        "dia": dia, "valor": valor, "preco": preco, "recalculo": recalculo,
        "abstencao": "motivo" if valor is None else None,
    }  # fmt: skip


def test_grafico_interrompe_a_linha_no_dia_sem_valor():
    registros = [
        _registro("2026-12-11", 20.0),
        _registro("2026-12-11", 99.0, recalculo=True),
        _registro("2026-12-10", None),
        _registro("2026-12-09", 15.0),
        _registro("2026-12-08", 10.0),
    ]
    grafico = visao._grafico(registros)
    assert grafico["valor"] == "M0.00 95.00h0L33.33 50.00M100.00 5.00h0"
    assert (grafico["minimo"], grafico["maximo"]) == (10.0, 20.0)
    assert (grafico["primeiro"], grafico["ultimo"]) == ("2026-12-08", "2026-12-11")
    assert visao._grafico(registros[:3]) is None
    assert visao._grafico([]) is None


def test_regua_poe_o_preco_no_meio_e_usa_uma_escala_so():
    def posicoes(*distancias):
        lentes = [{"distancia": d, "abstencao": None} for d in distancias]
        return [x["regua"] for x in visao._com_regua(lentes)]

    assert posicoes(0.0, 10.0, -20.0) == [50, 72.5, 5]
    assert posicoes(-50.0, 100.0) == [27.5, 95]
    assert posicoes(None, float("nan")) == [None, None]
    assert visao._com_regua([{"distancia": 5.0, "abstencao": "x"}])[0]["regua"] is None


def test_barra_de_cobertura_soma_o_todo():
    assert visao._barra(1, 2, 1) == {"calculada": 25.0, "falhou": 50.0}
    assert visao._barra(None, 0, None) is None


def test_ativo_desenha_regua_e_historico_so_com_valor(cliente):
    html = _tela(cliente, "/ativos/AAAA3?lente=Graham")
    assert html.count('class="regua"') == 2
    assert 'class="grafico"' in html
    vazio = _tela(cliente, "/ativos/CCCC3")
    assert 'class="regua"' not in vazio
    assert 'class="grafico"' not in vazio


# --- Formatos --------------------------------------------------------------------------------


@pytest.mark.parametrize("valor", [None, float("nan"), float("inf"), "3", True])
def test_ausencia_nunca_vira_zero(valor):
    for formato in (visao.numero, visao.reais, visao.pontos_pct, visao.razao_pct):
        assert formato(valor) == visao.NAO_INFORMADO


def test_formatos_em_portugues():
    assert visao.reais(1234567.891) == "R$ 1.234.567,89"
    assert visao.numero(-3.5, 1) == "−3,5"
    assert visao.pontos_pct(12.34) == "+12,3%"
    assert visao.pontos_pct(0.04) == "0,0%"
    assert visao.razao_pct(0.155) == "15,5%"
    assert visao.data("2026-12-11") == "11/12/2026"
    assert visao.data(None) == visao.NAO_INFORMADO
    assert [visao.idade(n) for n in (0, 1, 5)] == ["hoje", "há 1 dia", "há 5 dias"]


def test_regimes_dos_metodos_tem_texto():
    from sentinela.methods.base import Regime

    assert {r.value for r in Regime} == set(visao.REGIMES)


def test_eventos_do_digest_tem_texto():
    from sentinela.reports import digest

    codigos = {
        digest.E1, digest.E2, digest.E3, digest.E5_ENTRA, digest.E5_SAI,
        digest.E6_ENTRA, digest.E6_SAI, digest.VERSAO_NOVA,
    }  # fmt: skip
    assert codigos == set(visao.EVENTOS)


def test_todo_tipo_de_incidente_do_fechamento_tem_nome_na_tela():
    import inspect

    from sentinela.services import fechamento
    from sentinela.web import visao

    gravados = set(re.findall(r'"tipo": "(\w+)"', inspect.getsource(fechamento)))
    assert gravados
    assert gravados <= set(visao.TIPOS)


def test_data_da_moeda_ao_lado_do_valor_e_resultado_antigo_sem_ela(cliente):
    nota = "sem correção pela inflação até a data do preço"
    novo = _texto(_tela(cliente, "/ativos/AAAA3?lente=Graham"))
    assert "Graham R$ 26,50 em reais de dez/2025 +15,2%" in novo
    assert "Bazin R$ 24,00 preço-limite informativo" in novo
    assert nota in novo
    # no histórico, só os dois dias novos têm a data
    assert "11/12/2026 R$ 26,50 em reais de dez/2025 +15,2%" in novo
    assert re.search(r"09/12/2026 R\$ 26,50 \+", novo)
    antigo = _texto(_tela(cliente, "/ativos/AAAA3?dia=2026-12-09&lente=Bazin"))
    assert "Graham R$ 26,50 +" in antigo
    assert "em reais de" not in antigo
    assert nota not in antigo


@pytest.mark.parametrize(
    ("gravado", "abstencao", "mostrado"),
    [
        ("2026-01-31", None, "em reais de jan/2026"),
        ("dez 2025", None, "em reais de dez 2025"),
        (None, None, None),
        ("2025-12-31", "sem insumo", None),
    ],
)
def test_data_da_moeda_por_registro(gravado, abstencao, mostrado):
    lido = visao.registro(
        {
            "dia": "2026-12-11", "lente": "Graham", "versao": "2.1.0", "tipo": "original",
            "abstencao": abstencao, "hash_resultado": "h", "execucao_id": "e",
            "resultado": {"valor": 10.0, "moeda_base": gravado},
        }
    )  # fmt: skip
    assert lido["moeda"] == mostrado
