"""Banco e digest fictícios para desenvolver a interface (Fase 7).

    python -m scripts.exemplo_interface <pasta nova> [--sem-fii]

Tickers, valores e carteira são inventados. Quem grava é o próprio `fechamento.executar`, com
análise e fontes de mentira, para a interface ler o formato de produção: se o fechamento mudar o
formato, os testes da API acusam. O relatório de risco sai do próprio `risco.avaliar`, sobre séries
sorteadas com semente fixa. Recusa pasta que já existe.
"""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from datetime import date, datetime, timedelta
from functools import cache, partial
from pathlib import Path
from types import SimpleNamespace

from sentinela.data.store import migracoes
from sentinela.methods.bancos import Bancos
from sentinela.methods.bazin import Bazin
from sentinela.methods.fii_yield import FiiYield
from sentinela.methods.gordon import Gordon
from sentinela.methods.graham import Graham
from sentinela.methods.lynch import Lynch
from sentinela.services import fechamento, risco

DIAS = (date(2026, 12, 8), date(2026, 12, 9), date(2026, 12, 10), date(2026, 12, 11))
ULTIMO = DIAS[-1]
METODOS = {m.nome: m for m in (Graham, Bazin, Lynch, Gordon, Bancos, FiiYield)}
RENDIMENTO_FII = FiiYield.nome
VIGIADOS = ("AAAA3", "FFFF11")
CARTEIRA = {"AAAA3": (100, 18.5), "FFFF11": (12, 101.3)}  # quantidade e preço médio
# Sem FII, as medidas da carteira inteira também são calculadas (ficha de risco, §4).
CARTEIRA_SEM_FII = {"AAAA3": (100, 18.5), "BBBB4": (60, 26.4), "CCCC3": (300, 3.4)}
IDENTIDADES = {
    "AAAA3": SimpleNamespace(classe="STOCK", setor="Indústria", cnpj="cnpj-a"),
    "BBBB4": SimpleNamespace(classe="STOCK", setor="Bancos", cnpj="cnpj-b"),
    "CCCC3": SimpleNamespace(classe="STOCK", setor="Comércio", cnpj="cnpj-c"),
    "FFFF11": SimpleNamespace(classe="FII", setor="Logística", cnpj="cnpj-f"),
}


def _lente(nome: str, valor: float | None, preco: float, motivo: str | None = None):
    lente = {
        "versao": METODOS[nome].version,
        "valor": valor,
        "abstencao": motivo,
        "regime": METODOS[nome].regime.value,
        "janela": {}
        if valor is None
        else {"exercicios": [2021, 2022, 2023, 2024, 2025]},
        "premissas": ["premissa fictícia"],
        "unidade": "BRL",
        "distancia_ao_preco_pct": None if valor is None else 100 * (valor / preco - 1),
        "preco": preco,
        "fonte_preco": "COTAHIST",
    }
    if nome == "Bazin":
        lente |= {
            "tipo_valor": "preço-limite informativo",
            "criterio_6pct": None if valor is None else "atinge 6%",
            "criterio_motivo": motivo,
        }
        if valor is not None:
            lente["dy_bruto_12m"] = 0.06 * valor / preco
    return lente


def _resultado(dia: date, lentes: dict, erro: str | None = None):
    data_preco = fechamento.dia_util_anterior(dia).isoformat()
    for lente in lentes.values():
        lente["data_preco"] = data_preco
    return SimpleNamespace(
        raw={"lentes": lentes, "fonte_preco": "COTAHIST", "data_preco": data_preco},
        error=erro,
    )


def _preco_da_aaaa3(dia: date) -> float:
    """Fechamento fictício do pregão anterior a `dia`, igual na análise, no banco e no risco."""
    return 20.0 + DIAS.index(dia)


def _preco(ticker: str, dia: date) -> float:
    fixos = {"BBBB4": 28.0, "CCCC3": 3.1, "FFFF11": 98.5}
    return _preco_da_aaaa3(dia) if ticker == "AAAA3" else fixos[ticker]


def _analise(dia: date):
    """Um caso por ticker: calcula, passa a abster, só abstém, sem lentes e falha."""
    passo = DIAS.index(dia)
    base = "base acionária incompatível com o preço"

    # Os dois primeiros dias imitam os resultados antigos, gravados sem a data da moeda.
    moeda = {"moeda_base": "2025-12-31"} if passo >= 2 else {}

    def analisar(ticker: str):
        if ticker == "AAAA3":
            preco = _preco_da_aaaa3(dia)
            return _resultado(dia, {
                "Graham": _lente("Graham", 26.5, preco) | moeda,
                "Bazin": _lente("Bazin", 24.0, preco),
                "Lynch": _lente("Lynch", None, preco, "crescimento do LPA não positivo"),
                "Gordon": _lente("Gordon", None, preco, base)
                if passo >= 2 else _lente("Gordon", 18.2, preco),
            })  # fmt: skip
        if ticker == "BBBB4":
            return _resultado(dia, {"Bancos": _lente("Bancos", 31.4, 28.0) | moeda})
        if ticker == "CCCC3":
            motivo = "liquidez insuficiente: presença de 41% nos 63 pregões"
            return _resultado(
                dia, {n: _lente(n, None, 3.1, motivo) for n in ("Graham", "Bazin")}
            )
        if ticker == "DDDD3":
            return _resultado(dia, {}, "sem preço publicado antes de D")
        if ticker == "EEEE3":
            raise RuntimeError("série fictícia ilegível")
        return _resultado(dia, {RENDIMENTO_FII: _lente(RENDIMENTO_FII, 104.0, 98.5)})

    return analisar


TICKERS = ("AAAA3", "BBBB4", "CCCC3", "DDDD3", "EEEE3", "FFFF11")


def _fontes(dia: date) -> list[fechamento.Fonte]:
    def coletar_com_falha():
        raise OSError("fonte fictícia fora do ar")

    def fonte(nome, coletar, cobertura):
        return fechamento.Fonte(
            nome=nome, coletar=coletar, vence=lambda _: True, cobertura=lambda _: cobertura,
            esperada=fechamento.dia_util_anterior, tolerancia=1,
            atraso=fechamento.dias_uteis_de_atraso,
        )  # fmt: skip

    em_dia = fechamento.dia_util_anterior(dia)
    return [
        fonte("cotahist", lambda: {"linhas": 1}, em_dia),
        fonte("tesouro", lambda: {"linhas": 1}, fechamento.dia_util_anterior(em_dia)),
        fonte("focus", coletar_com_falha, date(2026, 11, 27)),
    ]


def _gravar_precos(
    conn: sqlite3.Connection, pregao: date, precos: Mapping[str, float]
) -> None:
    with conn:
        conn.executemany(
            "INSERT INTO precos (data, codigo_negociacao, tipo_mercado, codbdi, "
            "abertura_centavos, maxima_centavos, minima_centavos, media_centavos, "
            "fechamento_centavos, negocios, quantidade, volume_centavos, fator_cotacao, "
            "fonte, coleta, hash_sha256) "
            "VALUES (?1, ?2, '010', '02', ?3, ?3, ?3, ?3, ?3, 10, 1000, "
            "2050000, 1, 'exemplo', 'exemplo', 'exemplo')",
            [
                (pregao.isoformat(), t, round(100 * preco))
                for t, preco in precos.items()
            ],
        )


def _concentracao(carteira: Mapping[str, tuple[int, float]], dia: date) -> dict:
    pregao = fechamento.dia_util_anterior(dia)
    return risco.concentracao([
        risco.Posicao(
            t, qtd, _preco(t, dia), pregao,
            IDENTIDADES[t].classe, IDENTIDADES[t].setor, IDENTIDADES[t].cnpj,
        )
        for t, (qtd, _) in carteira.items()
    ])  # fmt: skip


@cache
def _relatorio_de_risco(tickers: tuple[tuple[str, int], ...]) -> str:
    """O relatório de `ULTIMO`, com três anos de séries sorteadas num banco em memória."""
    sorteio = random.Random(7)
    pregoes = [fechamento.dia_util_anterior(ULTIMO)]
    while len(pregoes) < risco.JANELA_PREGOES:
        pregoes.append(fechamento.dia_util_anterior(pregoes[-1]))
    pregoes.reverse()
    pesos = {"AAAA3": (1.1, 0.012), "BBBB4": (0.9, 0.009), "CCCC3": (0.4, 0.022)}
    retornos, nivel, taxa = {}, 100_000.0, 6.0
    cabecalho = (
        "Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;Taxa Venda Manha;"
        "PU Compra Manha;PU Venda Manha;PU Base Manha"
    )
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        for pregao in pregoes:
            mercado, choque = sorteio.gauss(0.0004, 0.009), sorteio.gauss(0, 0.03)
            nivel, taxa = nivel * (1 + mercado), taxa + choque
            for ticker, (beta, ruido) in pesos.items():
                retornos[ticker, pregao] = (
                    beta * mercado - 0.04 * choque + sorteio.gauss(0, ruido)
                )
            _gravar_precos(conn, pregao, {t: _preco(t, ULTIMO) for t, _ in tickers})
            conn.execute(
                "INSERT INTO benchmarks VALUES ('IBOV', ?, ?, ?, 'exemplo', 'exemplo', 'exemplo')",
                (pregao.isoformat(), nivel, str(nivel)),
            )
            texto = f"{taxa:.2f}".replace(".", ",")
            linha = f"Tesouro IPCA+;15/05/2045;{pregao:%d/%m/%Y};{texto};{texto};1000,00;990,00;990,00"
            conn.execute(
                "INSERT INTO series_macro VALUES "
                "('tesouro|Tesouro IPCA+|15/05/2045', ?, NULL, NULL, ?, 'exemplo', ?, 'exemplo')",
                (
                    pregao.isoformat(), json.dumps({"cabecalho": cabecalho, "linha": linha}),
                    f"{ULTIMO.isoformat()}T03:00:00+00:00",
                ),
            )  # fmt: skip
        relatorio = risco.avaliar(
            conn, ULTIMO, SimpleNamespace(buscar=IDENTIDADES.get), carteira=tickers,
            calcular_retorno=lambda t, _cnpj, _de, ate: {"retorno": retornos[t, ate]},
        )  # fmt: skip
    return json.dumps(relatorio, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def gerar(
    pasta: Path, carteira: Mapping[str, tuple[int, float]] = CARTEIRA
) -> tuple[Path, Path]:
    """Cria `<pasta>/exemplo.db` e `<pasta>/outputs` e devolve os dois caminhos."""
    pasta.mkdir(parents=True)
    banco, saida = pasta / "exemplo.db", pasta / "outputs"
    with closing(sqlite3.connect(banco)) as conn:
        migracoes.aplicar(conn)
        with conn:
            conn.executemany(
                "INSERT INTO carteira_real VALUES (?, ?, ?, '2026-03-02')",
                [(t, qtd, medio) for t, (qtd, medio) in carteira.items()],
            )
        for dia in DIAS:
            as_of = datetime(dia.year, dia.month, dia.day, 8, tzinfo=fechamento.FUSO)
            # Por estes preços o digest sabe que houve pregão.
            _gravar_precos(
                conn,
                fechamento.dia_util_anterior(dia),
                {t: _preco(t, dia) for t in carteira},
            )
            fechamento.executar(
                conn, as_of=as_of, agora=as_of, tickers=TICKERS, analisar=_analise(dia),
                fontes=_fontes(dia), saida=saida, versao_codigo="0" * 40,
                watchlist=VIGIADOS, risco=partial(_concentracao, carteira),
                relogio_fim=lambda fim=as_of + timedelta(minutes=50): fim,
            )  # fmt: skip
    relatorio = saida / "risco" / f"relatorio-{ULTIMO.isoformat()}.json"
    relatorio.write_text(
        _relatorio_de_risco(tuple((t, qtd) for t, (qtd, _) in carteira.items())),
        encoding="utf-8",
    )
    return banco, saida


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m scripts.exemplo_interface")
    parser.add_argument("pasta", type=Path)
    parser.add_argument("--sem-fii", action="store_true", help="carteira só com ações")
    args = parser.parse_args(argv)
    banco, saida = gerar(args.pasta, CARTEIRA_SEM_FII if args.sem_fii else CARTEIRA)
    print(f"python -m sentinela.web --banco {banco} --saida {saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
