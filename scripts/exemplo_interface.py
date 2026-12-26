"""Banco e digest fictícios para desenvolver a interface (Fase 7).

    python -m scripts.exemplo_interface <pasta nova>

Tickers, valores e carteira são inventados. Quem grava é o próprio `fechamento.executar`, com
análise e fontes de mentira, para a interface ler o formato de produção: se o fechamento mudar o
formato, os testes da API acusam. Recusa pasta que já existe.
"""

from __future__ import annotations

import argparse
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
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


def _analise(dia: date):
    """Um caso por ticker: calcula, passa a abster, só abstém, sem lentes e falha."""
    passo = DIAS.index(dia)
    base = "base acionária incompatível com o preço"

    def analisar(ticker: str):
        if ticker == "AAAA3":
            preco = 20.0 + passo
            return _resultado(dia, {
                "Graham": _lente("Graham", 26.5, preco),
                "Bazin": _lente("Bazin", 24.0, preco),
                "Lynch": _lente("Lynch", None, preco, "crescimento do LPA não positivo"),
                "Gordon": _lente("Gordon", None, preco, base)
                if passo >= 2 else _lente("Gordon", 18.2, preco),
            })  # fmt: skip
        if ticker == "BBBB4":
            return _resultado(dia, {"Bancos": _lente("Bancos", 31.4, 28.0)})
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


def _gravar_pregao(conn: sqlite3.Connection, pregao: date) -> None:
    """Uma linha de preço fictícia, para o digest saber que houve pregão."""
    with conn:
        conn.execute(
            "INSERT INTO precos (data, codigo_negociacao, tipo_mercado, codbdi, "
            "abertura_centavos, maxima_centavos, minima_centavos, media_centavos, "
            "fechamento_centavos, negocios, quantidade, volume_centavos, fator_cotacao, "
            "fonte, coleta, hash_sha256) "
            "VALUES (?, 'AAAA3', '010', '02', 2000, 2100, 1990, 2050, 2100, 10, 1000, "
            "2050000, 1, 'exemplo', 'exemplo', 'exemplo')",
            (pregao.isoformat(),),
        )


def _concentracao(dia: date) -> dict:
    pregao = fechamento.dia_util_anterior(dia)
    return risco.concentracao([
        risco.Posicao("AAAA3", 100, 21.0, pregao, "STOCK", "Setor A", "cnpj-a"),
        risco.Posicao("FFFF11", 10, 98.5, pregao, "FII", "Setor F", "cnpj-f"),
    ])  # fmt: skip


def gerar(pasta: Path) -> tuple[Path, Path]:
    """Cria `<pasta>/exemplo.db` e `<pasta>/outputs` e devolve os dois caminhos."""
    pasta.mkdir(parents=True)
    banco, saida = pasta / "exemplo.db", pasta / "outputs"
    with closing(sqlite3.connect(banco)) as conn:
        migracoes.aplicar(conn)
        for dia in DIAS:
            as_of = datetime(dia.year, dia.month, dia.day, 8, tzinfo=fechamento.FUSO)
            _gravar_pregao(conn, fechamento.dia_util_anterior(dia))
            fechamento.executar(
                conn, as_of=as_of, agora=as_of, tickers=TICKERS, analisar=_analise(dia),
                fontes=_fontes(dia), saida=saida, versao_codigo="0" * 40,
                watchlist=VIGIADOS, risco=_concentracao,
                relogio_fim=lambda fim=as_of + timedelta(minutes=50): fim,
            )  # fmt: skip
    return banco, saida


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m scripts.exemplo_interface")
    parser.add_argument("pasta", type=Path)
    banco, saida = gerar(parser.parse_args(argv).pasta)
    print(f"python -m sentinela.web --banco {banco} --saida {saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
