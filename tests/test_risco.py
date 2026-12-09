"""Risco descritivo da carteira (F4-7; ficha `docs/metodologia/risco.md`, §5).

Somente valores sintéticos: tickers, CNPJs, quantidades e preços inventados.
"""

from __future__ import annotations

import json
import math
import random
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from statistics import correlation, stdev
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from sentinela import cli
from sentinela.data.store import migracoes
from sentinela.reports import digest
from sentinela.services import fechamento, risco
from sentinela.services.risco import Posicao

D = date(2026, 12, 8)
EMISSOR = "11.111.111/0001-11"


def _p(ticker, valor, *, classe="STOCK", setor="Setor A", cnpj=None, preco=1.0, dia=D):
    return Posicao(ticker, valor / preco, preco, dia, classe, setor, cnpj)


# --- Concentração ------------------------------------------------------------------------------


def test_exemplo_da_ficha_grupo_do_mesmo_emissor():
    """40, 35 e 25 somam 100; as duas primeiras do mesmo emissor: grupo de 75% > 25%."""
    quadro = risco.concentracao(
        [
            _p("AAAA3", 40, cnpj=EMISSOR),
            _p("AAAA4", 35, cnpj=EMISSOR),
            _p("BBBB3", 25, cnpj="22.222.222/0001-22", setor="Setor B"),
        ]
    )
    assert quadro["motivo"] is None
    assert quadro["valor_total"] == pytest.approx(100)
    assert quadro["pesos"]["grupo"] == pytest.approx(
        {EMISSOR: 0.75, "22.222.222/0001-22": 0.25}
    )
    alertas = {(a["dimensao"], a["categoria"]): a["peso"] for a in quadro["alertas"]}
    # grupo de 25% exatos fica sem alerta (igualdade); ativo: 40% e 35% acima de 15%, 25% também
    assert alertas == pytest.approx(
        {
            ("grupo", EMISSOR): 0.75,
            ("ativo", "AAAA3"): 0.40,
            ("ativo", "AAAA4"): 0.35,
            ("ativo", "BBBB3"): 0.25,
            ("classe", "STOCK"): 1.0,
            ("setor", "Setor A"): 0.75,
        }
    )
    assert quadro["data_preco"] == D.isoformat()


def test_cotacao_faltante_abstem_o_quadro():
    quadro = risco.concentracao(
        [_p("AAAA3", 40), Posicao("BBBB3", 10, None, D, "STOCK", "Setor A", None)]
    )
    assert quadro == {
        "motivo": "cotação ausente no pregão do corte: BBBB3",
        "fora_do_escopo": [],
    }


def test_cotacao_de_outro_pregao_abstem():
    quadro = risco.concentracao(
        [_p("AAAA3", 40), _p("BBBB3", 60, dia=D - timedelta(days=1))]
    )
    assert quadro["motivo"] == "cotações de pregões diferentes no corte"


def test_grupo_desconhecido_fica_indeterminado_e_sem_alerta():
    quadro = risco.concentracao(
        [
            _p("AAAA3", 40, cnpj=EMISSOR),
            _p("AAAA4", 35, cnpj=EMISSOR),
            _p("CCCC3", 25, cnpj=None, setor=None, classe="STOCK"),
        ]
    )
    grupo = quadro["pesos"]["grupo"]
    assert grupo == pytest.approx({EMISSOR: 0.75, risco.GRUPO_NAO_DEMONSTRADO: 0.25})
    assert quadro["pesos"]["setor"][risco.SETOR_NAO_DEMONSTRADO] == pytest.approx(0.25)
    categorias = {a["categoria"] for a in quadro["alertas"]}
    assert risco.GRUPO_NAO_DEMONSTRADO not in categorias
    assert risco.SETOR_NAO_DEMONSTRADO not in categorias
    assert EMISSOR in categorias


def test_indeterminada_acima_do_limite_nao_alerta():
    quadro = risco.concentracao(
        [_p("AAAA3", 50, setor=None, cnpj=None), _p("BBBB3", 50, setor=None, cnpj=None)]
    )
    assert {a["dimensao"] for a in quadro["alertas"]} == {"ativo", "classe"}


def test_limite_exato_sem_alerta_e_logo_acima_com_alerta():
    iguais = risco.concentracao(
        [_p(f"T{i:03d}3", 15, setor=f"S{i}", cnpj=f"C{i}") for i in range(4)]
        + [_p("RRRR3", 40, setor="SR", cnpj="CR")]
    )
    ativos = {a["categoria"] for a in iguais["alertas"] if a["dimensao"] == "ativo"}
    assert ativos == {"RRRR3"}  # 15% exatos ficam sem alerta
    acima = risco.concentracao([_p("AAAA3", 15.01), _p("BBBB3", 84.99)])
    assert {a["categoria"] for a in acima["alertas"] if a["dimensao"] == "ativo"} == {
        "AAAA3",
        "BBBB3",
    }


def test_controlador_comum_com_cnpjs_distintos_nao_agrupa():
    """O agrupamento vai só até o emissor (mesmo CNPJ); controlador comum é Fase 5."""
    quadro = risco.concentracao(
        [
            _p("AAAA3", 20, cnpj="C1", setor="S1"),
            _p("BBBB3", 20, cnpj="C2", setor="S2"),
            _p("CCCC3", 20, cnpj="C3", setor="S3"),
            _p("DDDD3", 20, cnpj="C4", setor="S4"),
            _p("EEEE3", 20, cnpj="C5", setor="S5"),
        ]
    )
    assert [a for a in quadro["alertas"] if a["dimensao"] == "grupo"] == []


def test_unit_sem_dupla_contagem():
    """A unit é o instrumento: entra uma vez, com o emissor das ações, sem somar componentes."""
    quadro = risco.concentracao(
        [
            _p("AAAA11", 30, classe="UNIT", cnpj=EMISSOR),
            _p("AAAA3", 10, cnpj=EMISSOR),
            _p("BBBB3", 60, cnpj="C2", setor="Setor B"),
        ]
    )
    assert quadro["pesos"]["ativo"] == pytest.approx(
        {"AAAA11": 0.30, "AAAA3": 0.10, "BBBB3": 0.60}
    )
    assert quadro["pesos"]["grupo"][EMISSOR] == pytest.approx(0.40)
    assert quadro["pesos"]["classe"] == pytest.approx({"STOCK": 0.70, "UNIT": 0.30})


def test_lotes_da_mesma_identidade_sao_somados():
    quadro = risco.concentracao([_p("AAAA3", 30), _p("AAAA3", 30), _p("BBBB3", 40)])
    assert quadro["pesos"]["ativo"] == pytest.approx({"AAAA3": 0.6, "BBBB3": 0.4})


def test_lotes_com_corte_divergente_abstem():
    quadro = risco.concentracao([_p("AAAA3", 30), _p("AAAA3", 30, preco=2.0)])
    assert quadro["motivo"] == "lotes do mesmo ativo com corte divergente: AAAA3"


@pytest.mark.parametrize("quantidade", [0, math.nan, math.inf, -math.inf, True])
def test_quantidade_invalida_abstem(quantidade):
    quadro = risco.concentracao(
        [Posicao("AAAA3", quantidade, 10.0, D, "STOCK", "S", "C")]
    )
    assert quadro["motivo"] == "quantidade não positiva ou não finita: AAAA3"


@pytest.mark.parametrize("preco", [0, -2.0, math.nan, math.inf])
def test_preco_invalido_abstem(preco):
    quadro = risco.concentracao([Posicao("AAAA3", 10, preco, D, "STOCK", "S", "C")])
    assert quadro["motivo"] == "cotação ausente no pregão do corte: AAAA3"


def test_fora_do_escopo_informado_e_fora_do_denominador():
    quadro = risco.concentracao(
        [_p("AAAA3", 50), _p("BBBB3", 50), _p("ETFX11", 900, classe="ETF")]
    )
    assert quadro["valor_total"] == pytest.approx(100)
    assert quadro["fora_do_escopo"] == [
        {
            "ticker": "ETFX11",
            "classe": "ETF",
            "motivo": "fora do escopo da primeira versão (ações, units e FIIs)",
        }
    ]
    assert risco.concentracao([_p("ETFX11", 10, classe="ETF")])["motivo"] == (
        "carteira sem posição no escopo"
    )
    assert risco.concentracao([])["motivo"] == "carteira sem posição no escopo"


def test_limites_aprovados_da_ficha():
    assert risco.LIMITES == {
        "ativo": 0.15,
        "classe": 0.70,
        "setor": 0.35,
        "grupo": 0.25,
    }


# --- Volatilidade, drawdown e correlação --------------------------------------------------------


def _dias(n, inicio=date(2020, 1, 1)):
    return [inicio + timedelta(days=i) for i in range(n)]


def _serie(valores, inicio=date(2020, 1, 1)):
    return list(zip(_dias(len(valores), inicio), valores, strict=True))


def test_oraculo_da_volatilidade_com_o_minimo_reduzido(monkeypatch):
    """+10%, −10%, 0%: desvio amostral de 10% e volatilidade anual ≈ 158,75%."""
    monkeypatch.setattr(risco, "MIN_RETORNOS", 3)
    resultado = risco.volatilidade(_serie([0.10, -0.10, 0.0]))
    assert resultado["valor"] == pytest.approx(0.10 * math.sqrt(252))
    assert resultado["valor"] == pytest.approx(1.5875, abs=5e-5)
    assert resultado["n"] == 3


def test_oraculo_do_drawdown_com_o_minimo_reduzido(monkeypatch):
    """A riqueza vai de 1 a 1,10 e termina em 0,99: drawdown máximo de −10%."""
    monkeypatch.setattr(risco, "MIN_RETORNOS", 3)
    resultado = risco.drawdown(_serie([0.10, -0.10, 0.0]))
    assert resultado["valor"] == pytest.approx(-0.10)
    assert resultado["intervalo"] == ["2020-01-01", "2020-01-03"]


def test_drawdown_conta_a_queda_desde_a_riqueza_inicial(monkeypatch):
    monkeypatch.setattr(risco, "MIN_RETORNOS", 2)
    assert risco.drawdown(_serie([-0.2, 0.1]))["valor"] == pytest.approx(-0.2)
    assert risco.drawdown(_serie([0.1, 0.1]))["valor"] == 0.0


def test_minimo_de_504_retornos():
    quase = _serie([0.01, -0.01] * 251 + [0.01])  # 503
    assert (
        risco.volatilidade(quase)["motivo"]
        == "retornos válidos insuficientes: 503 < 504"
    )
    assert risco.drawdown(quase)["motivo"] == "janela contínua insuficiente: 503 < 504"
    completo = _serie([0.01, -0.01] * 252)
    assert risco.volatilidade(completo)["n"] == 504
    assert risco.drawdown(completo)["n"] == 504


def test_retorno_ausente_permanece_ausente():
    valores = [0.01, -0.01] * 300
    valores[100] = None
    serie = _serie(valores)
    vol = risco.volatilidade(serie)
    assert vol["n"] == 599
    assert vol["cobertura"]["validos"] == 599
    assert vol["cobertura"]["pregoes"] == 600
    assert risco.drawdown(serie)["motivo"] == "lacuna interna na janela do drawdown"


def test_drawdown_aceita_lacunas_nas_pontas():
    valores = [None] * 5 + [0.01, -0.02] * 260 + [None]
    resultado = risco.drawdown(_serie(valores))
    assert resultado["motivo"] is None
    assert resultado["n"] == 520
    assert resultado["intervalo"][0] == "2020-01-06"


def test_correlacao_pela_intersecao_sem_preencher():
    gerador = random.Random(7)
    a = _serie([gerador.gauss(0, 0.01) for _ in range(600)])
    b = [(d, 2 * r + 0.001) for d, r in a]
    assert risco.correlacao(a, b)["valor"] == pytest.approx(1.0)
    c = [(d, -r) for d, r in a]
    assert risco.correlacao(a, c)["valor"] == pytest.approx(-1.0)
    lacunas = [(d, None if i % 6 == 0 else r) for i, (d, r) in enumerate(b)]
    resultado = risco.correlacao(a, lacunas)
    assert resultado["n"] == 500
    assert resultado["motivo"] == "pares válidos insuficientes: 500 < 504"
    assert resultado["janela"] == [a[1][0].isoformat(), a[-1][0].isoformat()]


def test_correlacao_variancia_nula_e_valor_conhecido():
    a = _serie([0.01] * 600)
    b = _serie([(-1) ** i * 0.01 for i in range(600)])
    assert risco.correlacao(a, b)["motivo"] == "variância nula numa das séries"
    x = _serie([(-1) ** i * 0.01 for i in range(600)])
    y = _serie([0.01 if i % 4 < 2 else -0.01 for i in range(600)])
    assert risco.correlacao(x, y)["valor"] == pytest.approx(0.0, abs=1e-12)


def test_serie_da_carteira_so_com_todas_cobertas():
    dias = _dias(3)
    retornos = {
        "AAAA3": list(zip(dias, [0.10, 0.02, None], strict=True)),
        "BBBB3": list(zip(dias, [-0.10, None, 0.03], strict=True)),
    }
    serie = risco.serie_carteira({"AAAA3": 0.6, "BBBB3": 0.4}, retornos, dias)
    assert serie[0] == (dias[0], pytest.approx(0.6 * 0.10 + 0.4 * -0.10))
    assert serie[1:] == [(dias[1], None), (dias[2], None)]


# --- Sensibilidade a juros ---------------------------------------------------------------------


def _semanas(n):
    return [date(2020, 1, 3) + timedelta(weeks=i) for i in range(n)]


def test_regressao_recupera_coeficientes_conhecidos():
    """Δ taxa e benchmark independentes; resposta = 0,001 − 0,03·Δtaxa + 0,8·bench."""
    gerador = random.Random(11)
    semanas = _semanas(160)
    dtaxa = [(s, gerador.uniform(-0.3, 0.3)) for s in semanas]
    bench = [(s, gerador.gauss(0, 0.02)) for s in semanas]
    retorno = [
        (s, 0.001 - 0.03 * dt + 0.8 * b)
        for (s, dt), (_, b) in zip(dtaxa, bench, strict=True)
    ]
    resultado = risco.sensibilidade(retorno, dtaxa, [bench])
    assert resultado["coeficiente_pp"] == pytest.approx(-3.0)
    assert resultado["r2"] == pytest.approx(1.0)
    assert resultado["n"] == 156  # as últimas 156 semanas
    assert resultado["janela"] == [semanas[4].isoformat(), semanas[-1].isoformat()]


def test_regressao_singular_e_minimo_de_semanas():
    semanas = _semanas(120)
    dtaxa = [(s, 0.1 * (i % 3)) for i, s in enumerate(semanas)]
    colinear = [(s, 2 * v) for s, v in dtaxa]
    retorno = [(s, 0.01 * (i % 5)) for i, s in enumerate(semanas)]
    assert risco.sensibilidade(retorno, dtaxa, [colinear])["motivo"] == (
        "regressão singular: posto incompleto"
    )
    constante = [(s, 0.2) for s in semanas]
    assert risco.sensibilidade(retorno, constante, [])["motivo"] == (
        "variância nula da taxa real"
    )
    curta = retorno[:103]
    assert risco.sensibilidade(curta, dtaxa, [])["motivo"] == (
        "semanas válidas insuficientes: 103 < 104"
    )


def test_ultimo_pregao_da_semana_e_retorno_semanal_sem_lacuna():
    dias = [date(2026, 11, 30) + timedelta(days=i) for i in range(12) if (i % 7) < 5]
    fechamentos = risco.ultimos_da_semana(dias)
    assert fechamentos == [date(2026, 12, 4), date(2026, 12, 11)]
    serie = [(d, 0.01) for d in dias]
    assert risco.semanal(serie, fechamentos) == [
        (date(2026, 12, 11), pytest.approx(1.01**5 - 1))
    ]
    serie[7] = (serie[7][0], None)
    assert risco.semanal(serie, fechamentos) == [(date(2026, 12, 11), None)]


def test_variacao_da_taxa_exige_cesta_comparavel():
    a, b, c = date(2026, 11, 27), date(2026, 12, 4), date(2026, 12, 11)
    taxas = {a: (7.0, "k1"), b: (7.25, "k1"), c: (7.5, "k2")}
    assert risco.variacao_da_taxa(taxas, [a, b, c]) == [
        (b, pytest.approx(0.25)),
        (c, None),
    ]
    assert risco.variacao_da_taxa({a: (7.0, "k1")}, [a, b]) == [(b, None)]


# --- Camada de dados (banco sintético) -----------------------------------------------------------


CABECALHO_TESOURO = (
    "Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;Taxa Venda Manha;"
    "PU Compra Manha;PU Venda Manha;PU Base Manha"
)


@pytest.fixture
def conn():
    conexao = sqlite3.connect(":memory:")
    migracoes.aplicar(conexao)
    yield conexao
    conexao.close()


def _cotacao(conn, ticker, dia, preco, fator=1):
    conn.execute(
        "INSERT INTO precos (data, codigo_negociacao, tipo_mercado, codbdi, abertura_centavos, "
        "maxima_centavos, minima_centavos, media_centavos, fechamento_centavos, "
        "negocios, quantidade, volume_centavos, fator_cotacao, fonte, coleta, hash_sha256) "
        "VALUES (?, ?, '010', '02', 1, 1, 1, 1, ?, 1, 1, 1, ?, 'f', 'c', 'h')",
        (dia.isoformat(), ticker, round(preco * 100 * fator), fator),
    )


def _carteira(conn, *posicoes):
    for ticker, quantidade in posicoes:
        conn.execute(
            "INSERT INTO carteira_real (ticker, quantidade, preco_medio, data_aporte) "
            "VALUES (?, ?, 1.0, '2020-01-01')",
            (ticker, quantidade),
        )


class _Indice:
    def __init__(self, **registros):
        self.registros = registros

    def buscar(self, ticker):
        return self.registros.get(ticker)


def _registro(classe="STOCK", setor="Setor A", cnpj=EMISSOR):
    return SimpleNamespace(classe=classe, setor=setor, cnpj=cnpj)


def test_pregoes_encerrados_antes_de_d(conn):
    for dia in (date(2026, 12, 3), date(2026, 12, 4), D):
        _cotacao(conn, "AAAA3", dia, 10.0)
    _cotacao(conn, "BBBB3", date(2026, 12, 7), 10.0)
    assert risco.pregoes_do_banco(conn, D) == [
        date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 7),
    ]  # fmt: skip
    assert risco.pregoes_do_banco(conn, D, 2) == [date(2026, 12, 4), date(2026, 12, 7)]


def test_carteira_do_banco_sem_tabela_e_com_erro():
    vazio = sqlite3.connect(":memory:")
    assert risco.carteira_do_banco(vazio) == []
    vazio.close()
    fechado = sqlite3.connect(":memory:")
    fechado.close()
    with pytest.raises(sqlite3.ProgrammingError):
        risco.carteira_do_banco(fechado)


def test_concentracao_do_banco_com_o_preco_do_corte(conn):
    pregao = date(2026, 12, 7)
    _cotacao(conn, "AAAA3", pregao, 40.0)
    _cotacao(conn, "AAAA3", D, 99.0)  # pregão de D não está encerrado no corte
    _cotacao(conn, "BBBB3", pregao, 6.0, fator=1000)  # cotação por lote: preço por ação
    _carteira(conn, ("aaaa3", 1), ("BBBB3", 10))
    indice = _Indice(AAAA3=_registro(), BBBB3=_registro(setor="Setor B", cnpj="C2"))
    quadro = risco.concentracao_do_banco(conn, D, indice)
    assert quadro["data_preco"] == pregao.isoformat()
    assert quadro["pesos"]["ativo"] == pytest.approx({"AAAA3": 0.4, "BBBB3": 0.6})
    assert risco.concentracao_do_banco(conn, pregao, indice)["motivo"] == (
        "cotação ausente no pregão do corte: AAAA3"
    )


def test_concentracao_do_banco_sem_carteira_e_sem_identidade(conn):
    assert risco.concentracao_do_banco(conn, D, _Indice()) == {
        "motivo": risco.MOTIVO_SEM_CARTEIRA,
        "fora_do_escopo": [],
    }
    _cotacao(conn, "AAAA3", date(2026, 12, 7), 10.0)
    _carteira(conn, ("AAAA3", 1))
    # sem vínculo no índice em D, o ativo fica no denominador como resíduo com peso (ficha §1)
    quadro = risco.concentracao_do_banco(conn, D, _Indice())
    assert quadro["motivo"] is None
    assert quadro["fora_do_escopo"] == []
    assert quadro["pesos"]["classe"] == {risco.CLASSE_NAO_DEMONSTRADA: 1.0}
    assert quadro["pesos"]["grupo"] == {risco.GRUPO_NAO_DEMONSTRADO: 1.0}
    assert [a["dimensao"] for a in quadro["alertas"]] == ["ativo"]
    assert risco.concentracao_do_banco(conn, D, None, retroativo=True) == {
        "motivo": risco.MOTIVO_RETROATIVO,
        "fora_do_escopo": [],
    }


def test_posicao_vendida_fica_fora_com_motivo():
    quadro = risco.concentracao(
        [
            _p("AAAA3", 60),
            _p("BBBB3", 40),
            Posicao("CCCC3", -10, 5.0, D, "STOCK", "S", "C"),
        ]
    )
    assert quadro["valor_total"] == pytest.approx(100)
    assert quadro["fora_do_escopo"] == [
        {"ticker": "CCCC3", "classe": "STOCK", "motivo": risco.MOTIVO_VENDIDA}
    ]


def test_produto_que_zera_abstem():
    quadro = risco.concentracao(
        [Posicao("AAAA3", 1e-200, 1e-200, D, "STOCK", "S", "C")]
    )
    assert quadro["motivo"] == "valor total da carteira não representável"


def test_retornos_do_ibovespa_entre_pregoes_adjacentes(conn):
    dias = [date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 7)]
    for dia, valor in zip(dias, [100.0, 110.0, None, 121.0], strict=True):
        if valor is not None:
            conn.execute(
                "INSERT INTO benchmarks VALUES ('IBOV', ?, ?, ?, 'f', 'c', 'h')",
                (dia.isoformat(), valor, str(valor)),
            )
    assert risco.retornos_do_ibovespa(conn, dias) == [
        (dias[1], pytest.approx(0.10)), (dias[2], None), (dias[3], None),
    ]  # fmt: skip


def test_retornos_totais_contam_os_motivos():
    pregoes = [date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 4)]
    chamadas = []

    def calcular(ticker, cnpj, inicio, fim):
        chamadas.append((ticker, cnpj, inicio, fim))
        if fim == pregoes[1]:
            return {"retorno": 0.02, "abstencao": None}
        return {"retorno": None, "abstencao": "evento em ações sem prova no horizonte"}

    serie, motivos = risco.retornos_totais(calcular, "AAAA3", EMISSOR, pregoes)
    assert serie == [(pregoes[1], 0.02), (pregoes[2], None)]
    assert motivos == {"evento em ações sem prova no horizonte": 1}
    assert chamadas[0] == ("AAAA3", EMISSOR, pregoes[0], pregoes[1])


def _tesouro(conn, data_base, taxas, coleta="2026-12-08T03:00:00+00:00"):
    for (tipo, vencimento), taxa in taxas.items():
        linha = f"{tipo};{vencimento};{data_base:%d/%m/%Y};{taxa};{taxa};1000,00;990,00;990,00"
        conn.execute(
            "INSERT INTO series_macro VALUES (?, ?, NULL, NULL, ?, 'f', ?, 'h')",
            (
                f"tesouro|{tipo}|{vencimento}",
                data_base.isoformat(),
                json.dumps({"cabecalho": CABECALHO_TESOURO, "linha": linha}),
                coleta,
            ),
        )


def test_ntnb_por_pregao_media_da_cesta_e_chave(conn):
    a, b = date(2026, 11, 27), date(2026, 12, 4)
    cesta = (
        ("Tesouro IPCA+", "15/05/2045"),
        ("Tesouro IPCA+ com Juros Semestrais", "15/08/2050"),
    )
    _tesouro(conn, a, {cesta[0]: "6,50", cesta[1]: "6,70"})
    _tesouro(conn, b, {cesta[0]: "6,80"})  # um título a menos: outra cesta
    taxas = risco.ntnb_por_pregao(conn, D, [a, b, date(2026, 12, 3)])
    assert set(taxas) == {a, b}
    assert taxas[a][0] == pytest.approx(6.60)
    assert taxas[b][0] == pytest.approx(6.80)
    assert taxas[a][1] != taxas[b][1]
    assert (
        risco.ntnb_por_pregao(conn, a, [a]) == {}
    )  # data-base de D fica fora do corte
    vazio = sqlite3.connect(":memory:")
    migracoes.aplicar(vazio)
    assert risco.ntnb_por_pregao(vazio, D, [a]) == {}
    vazio.close()


def test_avaliar_sem_carteira(conn):
    relatorio = risco.avaliar(conn, D, _Indice(), calcular_retorno=None)
    assert relatorio["concentracao"]["motivo"] == risco.MOTIVO_SEM_CARTEIRA
    assert relatorio["carteira"] == {"motivo": risco.MOTIVO_SEM_CARTEIRA}
    assert relatorio["versao"] == risco.VERSAO


def _mercado(conn, n, tickers):
    dias = []
    dia = date(2024, 1, 1)
    while len(dias) < n:
        if fechamento.eh_pregao(dia):
            dias.append(dia)
        dia += timedelta(days=1)
    gerador = random.Random(3)
    nivel = 100.0
    for dia in dias:
        nivel *= 1 + gerador.gauss(0, 0.01)
        conn.execute(
            "INSERT INTO benchmarks VALUES ('IBOV', ?, ?, ?, 'f', 'c', 'h')",
            (dia.isoformat(), nivel, str(nivel)),
        )
        for ticker in tickers:
            _cotacao(conn, ticker, dia, 10.0)
    return dias


def test_avaliar_com_acoes_e_fii(conn, monkeypatch):
    monkeypatch.setattr(risco, "MIN_RETORNOS", 20)
    monkeypatch.setattr(risco, "MIN_SEMANAS", 3)
    dias = _mercado(conn, 40, ["AAAA3", "BBBB3", "FFFF11"])
    _carteira(conn, ("AAAA3", 3), ("BBBB3", 1))
    indice = _Indice(AAAA3=_registro(), BBBB3=_registro(setor="Setor B", cnpj="C2"),
                     FFFF11=_registro(classe="FII", setor=None, cnpj="C9"))  # fmt: skip
    gerador = random.Random(5)
    retornos = {}

    def calcular(ticker, cnpj, inicio, fim):
        valor = retornos.setdefault((ticker, fim), gerador.gauss(0, 0.02))
        return {"retorno": valor, "abstencao": None}

    dia = dias[-1] + timedelta(days=1)
    relatorio = risco.avaliar(conn, dia, indice, calcular_retorno=calcular)
    assert relatorio["janela"] == {
        "pregoes": 40, "inicio": dias[0].isoformat(), "fim": dias[-1].isoformat(),
    }  # fmt: skip
    ativo = relatorio["ativos"]["AAAA3"]
    assert ativo["volatilidade"]["n"] == 39
    assert ativo["volatilidade"]["valor"] == pytest.approx(
        stdev_de([retornos["AAAA3", d] for d in dias[1:]]) * math.sqrt(252)
    )
    assert relatorio["correlacoes"]["AAAA3|BBBB3"]["n"] == 39
    carteira = relatorio["carteira"]
    esperado = [
        0.75 * retornos["AAAA3", d] + 0.25 * retornos["BBBB3", d] for d in dias[1:]
    ]
    assert carteira["volatilidade"]["valor"] == pytest.approx(
        stdev_de(esperado) * math.sqrt(252)
    )
    assert carteira["correlacao_ifix"] is None
    assert carteira["sensibilidade_juros"]["motivo"].startswith("semanas válidas")

    _carteira(conn, ("FFFF11", 2))
    misto = risco.avaliar(conn, dia, indice, calcular_retorno=calcular)
    fii = misto["ativos"]["FFFF11"]
    assert fii["rotulo"] == risco.ROTULO_FII
    assert fii["volatilidade"] == {"motivo": risco.MOTIVO_COTA_FII}
    assert fii["correlacao_ibovespa"] == {"motivo": risco.MOTIVO_SEM_IFIX}
    assert misto["carteira"]["correlacao_ifix"] == {"motivo": risco.MOTIVO_SEM_IFIX}
    assert misto["carteira"]["volatilidade"]["motivo"].startswith("retornos válidos")
    assert risco.ROTULO_FII in misto["carteira"]["rotulo"]
    assert misto["carteira"]["sensibilidade_juros"]["motivo"].startswith(
        "benchmark exigido ausente"
    )


def stdev_de(valores):
    return stdev(valores)


# --- Digest: seção de risco e E6 pelo histórico -------------------------------------------------


def _quadro(pesos_ativo, *, motivo=None, dia="2026-12-07"):
    if motivo:
        return {"motivo": motivo, "fora_do_escopo": []}
    pesos = {"ativo": pesos_ativo, "classe": {"STOCK": 1.0},
             "setor": {risco.SETOR_NAO_DEMONSTRADO: 1.0}, "grupo": {"C1": 1.0}}  # fmt: skip
    return {
        "motivo": None, "data_preco": dia, "valor_total": 100.0, "pesos": pesos,
        "alertas": [
            {"dimensao": "ativo", "categoria": c, "peso": p, "limite": 0.15}
            for c, p in pesos_ativo.items() if p > 0.15
        ],
        "limites": dict(risco.LIMITES), "fora_do_escopo": [],
    }  # fmt: skip


def test_secao_de_risco_gera_o_e6_pelo_historico(tmp_path):
    dias = [date(2026, 12, i) for i in (1, 2, 3, 4, 7, 8)]
    pesos = [0.15, 0.154, 0.145, None, 0.139, 0.16]
    secoes = []
    for dia, peso in zip(dias, pesos, strict=True):
        quadro = (
            _quadro(None, motivo="cotação ausente no pregão do corte: AAAA3")
            if peso is None
            else _quadro({"AAAA3": peso, "BBBB3": 1 - peso})
        )
        secoes.append(digest.secao_de_risco(quadro, dia, tmp_path))
    eventos = [(s["eventos"], d) for s, d in zip(secoes, dias, strict=True)]
    tipos = {
        d.isoformat(): [(e["tipo"], e["categoria"]) for e in ev] for ev, d in eventos
    }
    assert tipos["2026-12-01"] == []  # o primeiro quadro só fixa o estado
    assert ("E6_concentracao_acima", "AAAA3") in tipos["2026-12-02"]
    assert tipos["2026-12-03"] == []  # 14,5%: o alerta continua
    assert secoes[3]["motivo"] == "cotação ausente no pregão do corte: AAAA3"
    assert tipos["2026-12-02"] == [("E6_concentracao_acima", "AAAA3")]
    # a volta depois da suspensão reavalia pela regra: 13,9% fica sem alerta e sem evento de
    # saída (o estado suspenso não é alerta); o que volta acima do limite entra de novo
    assert sorted(tipos["2026-12-07"]) == [
        ("E6_concentracao_acima", "BBBB3"),
        ("E6_concentracao_acima", "C1"),
        ("E6_concentracao_acima", "STOCK"),
    ]
    assert tipos["2026-12-08"] == [("E6_concentracao_acima", "AAAA3")]
    # categoria «não demonstrada» nunca alerta, nem no E6
    assert all(
        e["categoria"] != risco.SETOR_NAO_DEMONSTRADO for ev, _ in eventos for e in ev
    )
    # o mesmo D de novo substitui o quadro do dia, sem duplicar evento
    de_novo = digest.secao_de_risco(
        _quadro({"AAAA3": 0.16, "BBBB3": 0.84}), dias[-1], tmp_path
    )
    assert de_novo["eventos"] == secoes[-1]["eventos"]
    assert sorted(p.name for p in tmp_path.glob("*.json")) == [
        f"{d.isoformat()}.json" for d in dias
    ]


def test_secao_de_risco_saida_e_posicao_vendida(tmp_path):
    digest.secao_de_risco(
        _quadro({"AAAA3": 0.2, "BBBB3": 0.8}), date(2026, 12, 1), tmp_path
    )
    digest.secao_de_risco(
        _quadro({"AAAA3": 0.2, "BBBB3": 0.8}), date(2026, 12, 2), tmp_path
    )
    secao = digest.secao_de_risco(_quadro({"BBBB3": 1.0}), date(2026, 12, 3), tmp_path)
    assert [(e["tipo"], e["categoria"], e["peso"]) for e in secao["eventos"]] == [
        ("E6_concentracao_normal", "AAAA3", 0.0)
    ]
    (tmp_path / "anotacao.json").write_text("{}", encoding="utf-8")
    (tmp_path / "2026-13-01.json").write_text("{}", encoding="utf-8")
    futuro = _quadro({"AAAA3": 0.9, "BBBB3": 0.1})
    digest.secao_de_risco(futuro, date(2026, 12, 9), tmp_path)
    antes = digest.secao_de_risco(_quadro({"BBBB3": 1.0}), date(2026, 12, 3), tmp_path)
    assert antes["eventos"] == secao["eventos"]  # o quadro de depois de D não entra


def test_digest_com_risco_no_markdown(tmp_path):
    secao = digest.secao_de_risco(
        _quadro({"AAAA3": 0.2, "BBBB3": 0.8}), date(2026, 12, 1), tmp_path
    )
    secao["fora_do_escopo"] = [{"ticker": "ETFX11", "classe": "ETF", "motivo": "fora"}]
    conteudo = digest.montar(
        dia=date(2026, 12, 1), estado={"estado": "concluido"}, bloqueios=[], incidentes=[],
        avisos=[], saude={}, eventos=[], estados={}, watchlist=[], contagens={},
        pregao=True, risco=secao,
    )  # fmt: skip
    texto = digest.markdown(conteudo)
    assert "- cotações do pregão de 2026-12-07" in texto
    assert "- ALERTA: ativo · AAAA3 · 20.00% (limite 15%)" in texto
    assert "- ALERTA: ativo · BBBB3 · 80.00% (limite 15%)" in texto
    assert "- fora do escopo: ETFX11 (fora)" in texto
    vazio = dict(secao, alertas=[], fora_do_escopo=[])
    vazio["eventos"] = [{"tipo": "E6_concentracao_acima", "dimensao": "grupo",
                         "categoria": "C1", "peso": 0.3, "dia": "2026-12-01"}]  # fmt: skip
    conteudo["risco"] = vazio
    texto = digest.markdown(conteudo)
    assert "- nenhuma concentração acima do limite" in texto
    assert "- E6_concentracao_acima: grupo · C1 · 30.00%" in texto


# --- Fechamento e CLI ----------------------------------------------------------------------------


FUSO = ZoneInfo("America/Sao_Paulo")


def _fechar(conn, saida, **kw):
    as_of = datetime(D.year, D.month, D.day, 7, tzinfo=FUSO)
    return fechamento.executar(
        conn, as_of=as_of, agora=as_of, tickers=[], analisar=lambda t: None,
        fontes=(), saida=saida, **kw,
    )  # fmt: skip


def test_fechamento_leva_a_concentracao_ao_digest(conn, tmp_path):
    vistos = []

    def quadro(dia):
        vistos.append(dia)
        return _quadro({"AAAA3": 0.2, "BBBB3": 0.8})

    execucao = _fechar(conn, tmp_path, risco=quadro)
    assert vistos == [D]
    assert execucao.bloqueios == []
    conteudo = json.loads((tmp_path / "digest" / f"{D}.json").read_text("utf-8"))
    assert [a["categoria"] for a in conteudo["risco"]["alertas"]] == ["AAAA3", "BBBB3"]
    assert conteudo["risco"]["motivo"] is None
    gravado = json.loads((tmp_path / "risco" / f"{D}.json").read_text("utf-8"))
    assert gravado["pesos"]["ativo"] == {"AAAA3": 0.2, "BBBB3": 0.8}


def test_fechamento_com_falha_do_risco_e_saida_ilegivel(conn, tmp_path):
    def quebra(dia):
        raise sqlite3.OperationalError("disk I/O error")

    _fechar(conn, tmp_path, risco=quebra)
    conteudo = json.loads((tmp_path / "digest" / f"{D}.json").read_text("utf-8"))
    assert (
        conteudo["risco"]["motivo"] == "risco da carteira indisponível: disk I/O error"
    )
    assert conteudo["risco"]["alertas"] == []
    outra = tmp_path / "outra"
    outra.mkdir()
    (outra / "risco").write_text("arquivo no lugar da pasta", encoding="utf-8")
    execucao = _fechar(conn, outra, risco=lambda dia: _quadro({"AAAA3": 1.0}))
    assert any(b.startswith("saída ilegível") for b in execucao.bloqueios)
    sem = _fechar(conn, tmp_path / "sem")
    assert sem.bloqueios == []
    conteudo = json.loads(
        (tmp_path / "sem" / "digest" / f"{D}.json").read_text("utf-8")
    )
    assert conteudo["risco"] == {"motivo": digest.RISCO_NAO_AVALIADO}


def test_comando_risco_sem_banco(tmp_path, capsys):
    assert cli.main(["risco", "--banco", str(tmp_path / "nada.db")]) == 1
    assert "banco não encontrado" in capsys.readouterr().err


def test_comando_risco_grava_so_em_outputs_e_nao_escreve_no_banco(
    tmp_path, monkeypatch, capsys
):
    hoje = datetime.now(FUSO).date()
    banco = tmp_path / "banco.db"
    with closing(sqlite3.connect(banco)) as conexao:
        migracoes.aplicar(conexao)
        _cotacao(conexao, "AAAA3", fechamento.dia_util_anterior(hoje), 10.0)
        _carteira(conexao, ("AAAA3", 2))
        conexao.commit()
    antes = banco.read_bytes()
    pedidos = []
    monkeypatch.setattr(
        risco, "indice_do_banco",
        lambda conexao, dia: pedidos.append(dia) or _Indice(AAAA3=_registro()),
    )  # fmt: skip
    monkeypatch.setattr(
        risco, "retorno_do_backtest",
        lambda conexao, dia: lambda *a: {"retorno": None, "abstencao": "x"},
    )  # fmt: skip
    saida = tmp_path / "saida"
    assert cli.main(["risco", "--banco", str(banco), "--ate", hoje.isoformat(),
                     "--saida", str(saida)]) == 0  # fmt: skip
    impresso = json.loads(capsys.readouterr().out)
    arquivo = saida / "risco" / f"relatorio-{hoje.isoformat()}.json"
    assert impresso == {
        "arquivo": str(arquivo),
        "dia": hoje.isoformat(),
        "motivo": None,
    }
    relatorio = json.loads(arquivo.read_text("utf-8"))
    assert relatorio["concentracao"]["pesos"]["ativo"] == {"AAAA3": 1.0}
    assert pedidos == [hoje]
    # D passado: a carteira do banco não tem histórico datado, o quadro abstém
    assert cli.main(["risco", "--banco", str(banco), "--ate", "2026-12-07",
                     "--saida", str(saida)]) == 0  # fmt: skip
    assert json.loads(capsys.readouterr().out)["motivo"] == risco.MOTIVO_RETROATIVO
    assert banco.read_bytes() == antes


# --- Reforço: igualdade completa dos quadros (mutação) -------------------------------------------


def _texto_json(dados):
    return json.dumps(dados, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def test_quadro_completo_de_concentracao():
    quadro = risco.concentracao(
        [
            _p("AAAA3", 60, cnpj="C1"),
            _p("BBBB3", 40, cnpj="C2", setor="Setor B"),
            _p("ETFX11", 5, classe="ETF"),
        ]
    )
    fora = [{"ticker": "ETFX11", "classe": "ETF",
             "motivo": "fora do escopo da primeira versão (ações, units e FIIs)"}]  # fmt: skip
    assert quadro == {
        "motivo": None,
        "data_preco": D.isoformat(),
        "valor_total": pytest.approx(100.0),
        "pesos": {
            "ativo": {"AAAA3": pytest.approx(0.6), "BBBB3": pytest.approx(0.4)},
            "classe": {"STOCK": pytest.approx(1.0)},
            "setor": {"Setor A": pytest.approx(0.6), "Setor B": pytest.approx(0.4)},
            "grupo": {"C1": pytest.approx(0.6), "C2": pytest.approx(0.4)},
        },
        "alertas": [
            {"dimensao": "ativo", "categoria": "AAAA3", "peso": pytest.approx(0.6),
             "limite": 0.15},
            {"dimensao": "ativo", "categoria": "BBBB3", "peso": pytest.approx(0.4),
             "limite": 0.15},
            {"dimensao": "classe", "categoria": "STOCK", "peso": pytest.approx(1.0),
             "limite": 0.70},
            {"dimensao": "setor", "categoria": "Setor A", "peso": pytest.approx(0.6),
             "limite": 0.35},
            {"dimensao": "setor", "categoria": "Setor B", "peso": pytest.approx(0.4),
             "limite": 0.35},
            {"dimensao": "grupo", "categoria": "C1", "peso": pytest.approx(0.6),
             "limite": 0.25},
            {"dimensao": "grupo", "categoria": "C2", "peso": pytest.approx(0.4),
             "limite": 0.25},
        ],
        "limites": risco.LIMITES,
        "fora_do_escopo": fora,
    }  # fmt: skip
    for posicoes, motivo in (
        ([_p("ETFX11", 5, classe="ETF"), Posicao("AAAA3", 1, math.nan, D, "STOCK", "S", "C")],
         "cotação ausente no pregão do corte: AAAA3"),
        ([_p("ETFX11", 5, classe="ETF"), _p("AAAA3", 1), _p("BBBB3", 1, dia=date(2026, 1, 2))],
         "cotações de pregões diferentes no corte"),
        ([_p("ETFX11", 5, classe="ETF"), _p("AAAA3", 1), _p("AAAA3", 1, cnpj="X")],
         "lotes do mesmo ativo com corte divergente: AAAA3"),
        ([_p("ETFX11", 5, classe="ETF"), Posicao("AAAA3", 1e308, 1e308, D, "STOCK", "S", "C")],
         "valor total da carteira não representável"),
    ):  # fmt: skip
        assert risco.concentracao(posicoes) == {
            "motivo": motivo,
            "fora_do_escopo": fora,
        }


@pytest.mark.parametrize(
    ("campo", "valor"), [("classe", "UNIT"), ("setor", "Outro"), ("cnpj", "Outro")]
)
def test_lotes_divergem_em_cada_campo_da_identidade(campo, valor):
    base = {"ticker": "AAAA3", "quantidade": 1, "preco": 1.0, "data_preco": D,
            "classe": "STOCK", "setor": "S", "cnpj": "C"}  # fmt: skip
    outro = Posicao(**{**base, campo: valor})
    quadro = risco.concentracao([Posicao(**base), outro])
    assert quadro["motivo"] == "lotes do mesmo ativo com corte divergente: AAAA3"


def test_agregar_soma_e_mantem_a_identidade_depois_de_um_fora_do_escopo():
    validas, fora, motivo = risco.agregar(
        [
            _p("ETFX11", 5, classe="ETF"),
            _p("AAAA3", 2, cnpj="C", setor="S"),
            _p("AAAA3", 3, cnpj="C", setor="S"),
        ]
    )
    assert motivo is None
    assert [f["ticker"] for f in fora] == ["ETFX11"]
    assert validas == [Posicao("AAAA3", 5.0, 1.0, D, "STOCK", "S", "C")]


def test_coberturas_e_abstencoes_completas():
    vazio = risco.volatilidade([])
    cobertura_vazia = {"pregoes": 0, "validos": 0, "proporcao": 0.0, "inicio": None,
                       "fim": None}  # fmt: skip
    assert vazio == {"motivo": "retornos válidos insuficientes: 0 < 504",
                     "cobertura": cobertura_vazia}  # fmt: skip
    assert risco.drawdown([]) == {"motivo": "sem retorno válido na janela",
                                  "cobertura": cobertura_vazia}  # fmt: skip
    serie = _serie([None, 0.01, None, 0.02, 0.03, None])
    esperado = {"pregoes": 6, "validos": 3, "proporcao": 0.5, "inicio": "2020-01-02",
                "fim": "2020-01-05"}  # fmt: skip
    assert risco.volatilidade(serie) == {
        "motivo": "retornos válidos insuficientes: 3 < 504",
        "cobertura": esperado,
    }
    assert risco.drawdown(serie) == {
        "motivo": "lacuna interna na janela do drawdown",
        "cobertura": esperado,
    }
    curta = _serie([0.01, 0.02])
    assert risco.drawdown(curta)["cobertura"]["proporcao"] == 1.0
    assert risco.drawdown(curta) == {
        "motivo": "janela contínua insuficiente: 2 < 504",
        "cobertura": {"pregoes": 2, "validos": 2, "proporcao": 1.0,
                      "inicio": "2020-01-01", "fim": "2020-01-02"},
    }  # fmt: skip


def test_resultados_completos_de_volatilidade_drawdown_e_correlacao(monkeypatch):
    monkeypatch.setattr(risco, "MIN_RETORNOS", 3)
    serie = _serie([0.10, -0.10, 0.0])
    cobertura = {"pregoes": 3, "validos": 3, "proporcao": 1.0, "inicio": "2020-01-01",
                 "fim": "2020-01-03"}  # fmt: skip
    assert risco.volatilidade(serie) == {
        "motivo": None, "valor": pytest.approx(0.1 * math.sqrt(252)), "n": 3,
        "cobertura": cobertura,
    }  # fmt: skip
    assert risco.drawdown(serie) == {
        "motivo": None, "valor": pytest.approx(-0.1), "n": 3,
        "intervalo": ["2020-01-01", "2020-01-03"], "cobertura": cobertura,
    }  # fmt: skip
    outra = _serie([0.05, -0.02, 0.01])
    assert risco.correlacao(serie, outra) == {
        "motivo": None,
        "valor": pytest.approx(correlation([0.10, -0.10, 0.0], [0.05, -0.02, 0.01])),
        "n": 3,
        "janela": ["2020-01-01", "2020-01-03"],
    }  # fmt: skip
    assert risco.correlacao(serie, _serie([0.01] * 3)) == {
        "motivo": "variância nula numa das séries", "n": 3,
        "janela": ["2020-01-01", "2020-01-03"],
    }  # fmt: skip
    assert risco.correlacao(serie, _serie([0.01, 0.02])) == {
        "motivo": "pares válidos insuficientes: 2 < 3", "n": 2,
        "janela": ["2020-01-01", "2020-01-02"],
    }  # fmt: skip


def test_sensibilidade_completa_com_ruido_e_sem_variancia_do_retorno(monkeypatch):
    monkeypatch.setattr(risco, "MIN_SEMANAS", 4)
    semanas = _semanas(6)
    dtaxa = list(zip(semanas, [0.1, -0.2, 0.3, 0.0, 0.1, 0.2], strict=True))
    retorno = list(zip(semanas, [0.01, 0.03, -0.02, 0.0, 0.015, -0.01], strict=True))
    import numpy as np

    x = np.array([[1.0, v] for _, v in dtaxa])
    y = np.array([v for _, v in retorno])
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    r2 = 1 - float(np.sum((y - x @ beta) ** 2)) / float(np.sum((y - y.mean()) ** 2))
    assert risco.sensibilidade(retorno, dtaxa, []) == {
        "motivo": None, "coeficiente_pp": pytest.approx(beta[1] * 100),
        "r2": pytest.approx(r2), "n": 6,
        "janela": [semanas[0].isoformat(), semanas[-1].isoformat()],
        "aviso": ("associação histórica descritiva, com risco de confundimento e mudança de "
                  "regime; sem uso em valuation ou no limiar de concentração"),
    }  # fmt: skip
    plano = [(s, 0.01) for s in semanas]
    assert risco.sensibilidade(plano, dtaxa, [])["r2"] is None
    dois_valores = [(s, 0.1 * (i % 2)) for i, s in enumerate(semanas)]
    assert risco.sensibilidade(retorno, dois_valores, [])["motivo"] is None
    assert risco.sensibilidade(retorno[:4], dtaxa, [])["n"] == 4
    assert risco.sensibilidade(retorno[:3], dtaxa, []) == {
        "motivo": "semanas válidas insuficientes: 3 < 4",
        "n": 3,
    }
    constante = [(s, 0.2) for s in semanas]
    assert risco.sensibilidade(retorno, constante, []) == {
        "motivo": "variância nula da taxa real",
        "n": 6,
    }
    assert risco.sensibilidade(retorno, dtaxa, [[(s, 2 * v) for s, v in dtaxa]]) == {
        "motivo": "regressão singular: posto incompleto",
        "n": 6,
    }


def test_series_auxiliares_continuam_depois_da_lacuna():
    dias = [date(2026, 11, 23) + timedelta(days=i) for i in range(19) if (i % 7) < 5]
    fechamentos = risco.ultimos_da_semana(dias)
    serie = [(d, None if d == dias[1] else 0.01) for d in dias]
    assert risco.semanal(serie, fechamentos) == [
        (fechamentos[1], pytest.approx(1.01**5 - 1)),
        (fechamentos[2], pytest.approx(1.01**5 - 1)),
    ]
    a, b, c = fechamentos
    assert risco.variacao_da_taxa({a: (7.0, "k"), b: (math.nan, "k"), c: (7.5, "k")},
                                  fechamentos) == [(b, None), (c, None)]  # fmt: skip
    assert risco.variacao_da_taxa({a: (math.nan, "k"), b: (7.0, "k"), c: (7.5, "k")},
                                  fechamentos) == [(b, None), (c, pytest.approx(0.5))]  # fmt: skip
    vazio = sqlite3.connect(":memory:")
    assert risco.retornos_do_ibovespa(vazio, []) == []
    vazio.close()


def test_retornos_totais_motivo_padrao_e_contagem():
    pregoes = [date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)]
    serie, motivos = risco.retornos_totais(
        lambda *a: {"retorno": None, "abstencao": None}, "AAAA3", None, pregoes
    )
    assert serie == [(pregoes[1], None), (pregoes[2], None)]
    assert motivos == {"retorno indisponível": 2}


def test_posicoes_do_banco_com_identidade_e_fator_nulo(conn):
    pregao = date(2026, 12, 7)
    _cotacao(conn, "AAAA3", pregao, 12.34)
    indice = _Indice(AAAA3=_registro(classe="UNIT", setor="S1", cnpj="C1"))
    assert risco.posicoes_do_banco(
        conn, [("AAAA3", 2), ("SEMP3", 1)], pregao, indice
    ) == [
        Posicao("AAAA3", 2, pytest.approx(12.34), pregao, "UNIT", "S1", "C1"),
        Posicao("SEMP3", 1, None, pregao, None, None, None),
    ]
    _carteira(conn, ("AAAA3", 2))
    assert risco.carteira_do_banco(conn) == [("AAAA3", 2)]
    _cotacao(conn, "AAAA3", date(2026, 12, 4), 10.0)
    assert (
        risco.concentracao_do_banco(conn, D, indice)["data_preco"] == pregao.isoformat()
    )


def test_ibovespa_le_ate_o_ultimo_pregao(conn):
    dias = [date(2026, 12, 3), date(2026, 12, 4)]
    for dia, valor in zip(dias, [100.0, 105.0], strict=True):
        conn.execute("INSERT INTO benchmarks VALUES ('IBOV', ?, ?, ?, 'f', 'c', 'h')",
                     (dia.isoformat(), valor, str(valor)))  # fmt: skip
    assert risco.retornos_do_ibovespa(conn, dias) == [(dias[1], pytest.approx(0.05))]


def test_cadastro_e_indice_do_banco(tmp_path, monkeypatch, conn):
    from sentinela.data.referencia import universo
    from sentinela.services import historico

    arquivo = tmp_path / "cad.csv"
    arquivo.write_bytes(
        "CNPJ_CIA;DENOM_SOCIAL;CD_CVM\nC1;PETRÓLEO;0001\n".encode("latin-1")
    )
    monkeypatch.setattr(historico, "CADASTRO", arquivo)
    cadastro = risco._cadastro()
    assert cadastro.to_dict("records") == [
        {"CNPJ_CIA": "C1", "DENOM_SOCIAL": "PETRÓLEO", "CD_CVM": "0001"}
    ]
    monkeypatch.setattr(historico, "CADASTRO", tmp_path / "nada.csv")
    assert list(risco._cadastro().columns) == [
        "CNPJ_CIA", "DENOM_SOCIAL", "SIT", "CD_CVM", "SETOR_ATIV", "CONTROLE_ACIONARIO",
    ]  # fmt: skip
    assert risco._cadastro().empty
    pedidos = []
    monkeypatch.setattr(universo, "indice_em",
                        lambda c, d, cad: pedidos.append((c, d, list(cad.columns))) or "I")  # fmt: skip
    assert risco.indice_do_banco(conn, D) == "I"
    assert pedidos == [(conn, D, list(risco._cadastro().columns))]


def test_avaliar_estrutura_completa_com_juros(conn, monkeypatch):
    monkeypatch.setattr(risco, "MIN_RETORNOS", 20)
    monkeypatch.setattr(risco, "MIN_SEMANAS", 3)
    dias = _mercado(conn, 60, ["AAAA3", "BBBB3", "CCCC3"])
    dia = dias[-1] + timedelta(days=1)
    fechamentos = risco.ultimos_da_semana(dias)
    cesta = ("Tesouro IPCA+", "15/05/2045")
    taxas_pp = {}
    for i, f in enumerate(fechamentos):
        taxa = 6.0 + 0.05 * ((i * 7) % 5)
        taxas_pp[f] = taxa
        _tesouro(conn, f, {cesta: f"{taxa:.2f}".replace(".", ",")})
    _carteira(conn, ("CCCC3", 99))  # o banco tem outra carteira: vale a passada
    indice = _Indice(AAAA3=_registro(cnpj="C1"), BBBB3=_registro(setor="S2", cnpj="C2"))
    gerador = random.Random(9)
    retornos, cnpjs = {}, []

    def calcular(ticker, cnpj, inicio, fim):
        cnpjs.append(cnpj)
        return {"retorno": retornos.setdefault((ticker, fim), gerador.gauss(0, 0.02))}

    relatorio = risco.avaliar(
        conn,
        dia,
        indice,
        calcular_retorno=calcular,
        carteira=[("AAAA3", 1), ("BBBB3", 1)],
    )
    assert set(cnpjs) == {"C1", "C2"}
    assert relatorio["fontes"] == {
        "precos": "COTAHIST (precos, mercado à vista)",
        "ibovespa": "B3 (benchmarks, IBOV)",
        "taxa_real": "Tesouro Direto (series_macro), cesta NTN-B da ficha 1.1",
        "retorno_total": "regra do backtest (backtesting.backtest_pit.retorno_total)",
    }
    assert list(relatorio["ativos"]) == ["AAAA3", "BBBB3"]
    assert list(relatorio["correlacoes"]) == ["AAAA3|BBBB3"]
    serie = [(d, retornos["AAAA3", d]) for d in dias[1:]]
    ibov = risco.retornos_do_ibovespa(conn, dias)
    assert fechamentos[-1] == date(2024, 3, 27)
    # À meia-noite do dia 28, a taxa-base de 27/03 ainda não foi publicada.
    delta = risco.variacao_da_taxa(
        {f: (v, "k") for f, v in taxas_pp.items() if f < fechamentos[-1]}, fechamentos
    )
    juros = risco.sensibilidade(
        risco.semanal(serie, fechamentos), [(d, v) for d, v in delta],
        [risco.semanal(ibov, fechamentos)],
    )  # fmt: skip
    assert juros["motivo"] is None
    assert relatorio["ativos"]["AAAA3"] == {
        "classe": "STOCK",
        "rotulo": "retorno total nominal em reais",
        "abstencoes_diarias": {},
        "volatilidade": risco.volatilidade(serie),
        "drawdown": risco.drawdown(serie),
        "correlacao_ibovespa": risco.correlacao(serie, ibov),
        "sensibilidade_juros": {**juros, "coeficiente_pp": pytest.approx(juros["coeficiente_pp"]),
                                "r2": pytest.approx(juros["r2"])},
    }  # fmt: skip
    carteira = [
        (d, 0.5 * retornos["AAAA3", d] + 0.5 * retornos["BBBB3", d]) for d in dias[1:]
    ]
    assert relatorio["carteira"]["rotulo"] == risco.ROTULO_CARTEIRA
    assert relatorio["carteira"]["drawdown"] == risco.drawdown(carteira)
    esperada = risco.correlacao(carteira, ibov)
    assert esperada["motivo"] is None
    assert relatorio["carteira"]["correlacao_ibovespa"] == {
        **esperada,
        "valor": pytest.approx(esperada["valor"]),
    }
    assert relatorio["carteira"]["volatilidade"] == {
        **risco.volatilidade(carteira),
        "valor": pytest.approx(risco.volatilidade(carteira)["valor"]),
    }
    assert relatorio["carteira"]["correlacao_ifix"] is None
    assert relatorio["carteira"]["sensibilidade_juros"]["motivo"] is None
    assert risco.avaliar(conn, dia, indice, calcular_retorno=calcular, carteira=[])[
        "concentracao"
    ] == {"motivo": risco.MOTIVO_SEM_CARTEIRA, "fora_do_escopo": []}


def test_avaliar_fii_completo(conn, monkeypatch):
    monkeypatch.setattr(risco, "MIN_RETORNOS", 3)
    dias = _mercado(conn, 8, ["AAAA3", "FFFF11", "GGGG11"])
    indice = _Indice(AAAA3=_registro(), FFFF11=_registro(classe="FII", cnpj="F1"),
                     GGGG11=_registro(classe="FII", cnpj="F2"))  # fmt: skip
    relatorio = risco.avaliar(
        conn, dias[-1] + timedelta(days=1), indice,
        calcular_retorno=lambda *a: {"retorno": 0.01},
        carteira=[("FFFF11", 1), ("GGGG11", 1), ("AAAA3", 1)],
    )  # fmt: skip
    assert relatorio["ativos"]["FFFF11"] == {
        "classe": "FII", "rotulo": risco.ROTULO_FII, "motivo": risco.MOTIVO_COTA_FII,
        "volatilidade": {"motivo": risco.MOTIVO_COTA_FII},
        "drawdown": {"motivo": risco.MOTIVO_COTA_FII},
        "correlacao_ibovespa": {"motivo": risco.MOTIVO_SEM_IFIX},
        "sensibilidade_juros": {"motivo": risco.MOTIVO_COTA_FII},
    }  # fmt: skip
    assert list(relatorio["ativos"]) == ["AAAA3", "FFFF11", "GGGG11"]
    assert relatorio["ativos"]["AAAA3"]["volatilidade"]["n"] == 7
    assert relatorio["correlacoes"]["FFFF11|GGGG11"]["n"] == 0
    assert relatorio["carteira"]["rotulo"] == (
        risco.ROTULO_CARTEIRA + "; FIIs: " + risco.ROTULO_FII
    )
    assert relatorio["carteira"]["volatilidade"]["cobertura"]["pregoes"] == 7


def test_secao_de_risco_arquivo_limite_e_categoria_indeterminada(tmp_path):
    pasta = tmp_path / "a" / "b"
    abstido = {"motivo": "cotação ausente no pregão do corte: X", "fora_do_escopo": []}
    digest.secao_de_risco(abstido, date(2026, 12, 1), pasta)
    assert (pasta / "2026-12-01.json").read_text("utf-8") == _texto_json(abstido)
    quadro = _quadro({"AAAA3": 0.5, "BBBB3": 0.5})
    quadro["pesos"]["classe"] = {risco.CLASSE_NAO_DEMONSTRADA: 1.0}
    quadro["fora_do_escopo"] = [{"ticker": "ETFX11", "classe": "ETF", "motivo": "fora"}]
    digest.secao_de_risco(quadro, date(2026, 12, 2), pasta)
    seguinte = _quadro({"AAAA3": 0.5, "BBBB3": 0.5})
    seguinte["pesos"]["classe"] = {risco.CLASSE_NAO_DEMONSTRADA: 1.0}
    seguinte["pesos"]["grupo"] = {"C1": 0.1, "C2": 0.9}
    seguinte["fora_do_escopo"] = quadro["fora_do_escopo"]
    secao = digest.secao_de_risco(seguinte, date(2026, 12, 3), pasta)
    assert (pasta / "2026-12-03.json").read_text("utf-8") == _texto_json(seguinte)
    assert secao == {
        "motivo": None,
        "data_preco": "2026-12-07",
        "alertas": seguinte["alertas"],
        "eventos": [
            {"dimensao": "grupo", "categoria": "C1", "tipo": "E6_concentracao_normal",
             "dia": "2026-12-03", "peso": 0.1, "limite": 0.25},
            {"dimensao": "grupo", "categoria": "C2", "tipo": "E6_concentracao_acima",
             "dia": "2026-12-03", "peso": 0.9, "limite": 0.25},
        ],
        "fora_do_escopo": quadro["fora_do_escopo"],
    }  # fmt: skip
    (pasta / "2026-12-04-anotacao.json").write_text("{}", encoding="utf-8")
    (pasta / "2026-12-05.json").write_text(_texto_json(abstido), encoding="utf-8")
    depois = digest.secao_de_risco(seguinte, date(2026, 12, 6), pasta)
    # o arquivo com outro nome fica fora; a volta depois do quadro abstido de 05/12 reavalia
    assert sorted((e["categoria"], e["tipo"]) for e in depois["eventos"]) == [
        ("AAAA3", "E6_concentracao_acima"),
        ("BBBB3", "E6_concentracao_acima"),
        ("C2", "E6_concentracao_acima"),
    ]


def test_comando_risco_padroes_e_arquivo(tmp_path, monkeypatch, capsys):
    from sentinela.data.store import unico

    banco = tmp_path / "banco.db"
    with closing(sqlite3.connect(banco)) as conexao:
        migracoes.aplicar(conexao)
        conexao.commit()
    monkeypatch.setattr(unico, "caminho_padrao", lambda: str(banco))
    chamadas = []
    monkeypatch.setattr(risco, "indice_do_banco",
                        lambda c, d: chamadas.append(("indice", type(c), d)) or _Indice())  # fmt: skip
    monkeypatch.setattr(risco, "retorno_do_backtest",
                        lambda c, d: chamadas.append(("retorno", type(c), d)) or "R")  # fmt: skip
    vistos = []
    original = risco.avaliar

    def avaliar(conexao, dia, indice, *, calcular_retorno, retroativo):
        vistos.append((calcular_retorno, retroativo))
        relatorio = original(
            conexao,
            dia,
            indice,
            calcular_retorno=calcular_retorno,
            retroativo=retroativo,
        )
        relatorio["nota"] = "ação"
        return relatorio

    monkeypatch.setattr(risco, "avaliar", avaliar)
    saida = tmp_path / "saida"
    (saida / "risco").mkdir(parents=True)
    assert cli.main(["risco", "--saida", str(saida)]) == 0
    hoje = datetime.now(FUSO).date()
    assert chamadas == [("indice", sqlite3.Connection, hoje),
                        ("retorno", sqlite3.Connection, hoje)]  # fmt: skip
    assert vistos == [("R", False)]
    texto = capsys.readouterr().out
    assert texto == json.dumps(
        {"arquivo": str(saida / "risco" / f"relatorio-{hoje.isoformat()}.json"),
         "dia": hoje.isoformat(), "motivo": risco.MOTIVO_SEM_CARTEIRA},
        ensure_ascii=False,
    ) + "\n"  # fmt: skip
    arquivo = saida / "risco" / f"relatorio-{hoje.isoformat()}.json"
    relatorio = json.loads(arquivo.read_text("utf-8"))
    assert arquivo.read_text("utf-8") == _texto_json(relatorio)
    assert relatorio["nota"] == "ação"


def test_avaliar_classe_sem_vinculo_retroativo_e_corte_em_d(conn, monkeypatch):
    monkeypatch.setattr(risco, "MIN_RETORNOS", 3)
    dias = _mercado(conn, 8, ["AAAA3", "SEMV3"])
    _cotacao(
        conn, "AAAA3", dias[-1] + timedelta(days=1), 10.0
    )  # o pregão de D fica fora
    dia = dias[-1] + timedelta(days=1)
    fins = []

    def calcular(ticker, cnpj, inicio, fim):
        fins.append(fim)
        return {"retorno": 0.01}

    relatorio = risco.avaliar(conn, dia, _Indice(AAAA3=_registro()),
                              calcular_retorno=calcular,
                              carteira=[("AAAA3", 1), ("SEMV3", 1)])  # fmt: skip
    assert max(fins) == dias[-1] < dia  # nenhum retorno usa o pregão de D ou depois
    assert relatorio["ativos"]["SEMV3"] == {
        "classe": None, "motivo": risco.MOTIVO_CLASSE,
        "volatilidade": {"motivo": risco.MOTIVO_CLASSE},
        "drawdown": {"motivo": risco.MOTIVO_CLASSE},
        "correlacao_ibovespa": {"motivo": risco.MOTIVO_CLASSE},
        "sensibilidade_juros": {"motivo": risco.MOTIVO_CLASSE},
    }  # fmt: skip
    assert relatorio["concentracao"]["pesos"]["classe"] == {
        "STOCK": 0.5,
        risco.CLASSE_NAO_DEMONSTRADA: 0.5,
    }
    passado = risco.avaliar(conn, dia, _Indice(), calcular_retorno=calcular, retroativo=True,
                            carteira=[("AAAA3", 1)])  # fmt: skip
    assert passado["concentracao"] == {
        "motivo": risco.MOTIVO_RETROATIVO,
        "fora_do_escopo": [],
    }
    assert passado["carteira"] == {"motivo": risco.MOTIVO_RETROATIVO}


def test_retorno_do_backtest_delega_a_regra_do_backtest(conn, monkeypatch):
    from backtesting import backtest_pit

    dias = _mercado(conn, 5, ["AAAA3"])
    chamadas = []

    def retornos(self, ticker, cnpj, inicio, fim, datas, benchmarks, provedor):
        chamadas.append((ticker, cnpj, inicio, fim, list(datas), sorted(benchmarks)))
        return {"retorno": 0.03, "abstencao": None}, None, None, None, {}

    monkeypatch.setattr(backtest_pit.BacktestPIT, "_retornos", retornos)
    dia = dias[-1] + timedelta(days=1)
    calcular = risco.retorno_do_backtest(conn, dia)
    assert calcular("AAAA3", "C1", dias[0], dias[1]) == {
        "retorno": 0.03,
        "abstencao": None,
    }
    assert chamadas == [("AAAA3", "C1", dias[0], dias[1], dias, ["CDI", "IBOV"])]
