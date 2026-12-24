"""BUG-4-115: a pesquisa do Focus cai num feriado e a edição nunca é encontrada.

Revisão de 22/12/2026 (P1): a data da pesquisa era sempre a sexta anterior à publicação. Em
25/12/2026 e 01/01/2027, feriados, o BCB não tem linhas: a pesquisa fica no dia útil anterior.
Sem a pesquisa, a fonte `focus` vira incidente a partir de 29/12 e a leitura do banco se abstém
com «edição Focus devida indisponível», o que abstém Gordon e Bancos em todos os ativos. A API
do BCB confirma a regra no passado: 0 linhas em 25/12/2020, 01/01/2021 e 03/04/2026, e linhas em
24/12/2020, 31/12/2020 e 02/04/2026.
"""

import json
import sqlite3
from contextlib import closing
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from sentinela.data.providers import macro
from sentinela.data.store import migracoes
from sentinela.services import fechamento

DIA = date(2026, 12, 29)
COLETA = datetime(2026, 12, 29, 8, 0, tzinfo=macro.FUSO)
PUBLICACOES = ("2026-12-21T08:25:00-03:00", "2026-12-28T08:25:00-03:00")
COLETA_ANTIGA = "2026-12-23T23:00:00+00:00"


def _agenda(*publicacoes):
    return json.dumps(
        {
            "conteudo": [
                {"evento": "Relatório Focus", "dataEvento": p} for p in publicacoes
            ]
        }
    )


def _linha(pesquisa, mediana=2.0):
    return {
        "Indicador": "PIB Total", "Data": pesquisa, "DataReferencia": "2030",
        "Mediana": mediana, "baseCalculo": 0,
    }  # fmt: skip


@pytest.fixture
def conn():
    with closing(sqlite3.connect(":memory:")) as banco:
        migracoes.aplicar(banco)
        yield banco


@pytest.fixture
def provedor(tmp_path, monkeypatch):
    """BCB falso: só há linhas do Focus nos dias úteis em que ele de fato as publica."""
    provedor = macro.MacroProvider(cache_dir=tmp_path)

    def baixar(url, instante):
        if "sitebcb/calendario" in url:
            conteudo = _agenda(*PUBLICACOES) if "2026-01-01" in url else _agenda()
        else:
            pesquisa = next((p for p in ("2026-12-18", "2026-12-24") if p in url), None)
            conteudo = json.dumps({"value": [_linha(pesquisa)] if pesquisa else []})
        return macro.SnapshotMacro(conteudo, url, instante.isoformat(), "a" * 64)

    monkeypatch.setattr(provedor, "baixar", baixar)
    return provedor


def _gravar(conn, provedor):
    resumo = macro.gravar_series(
        conn, provedor, coleta=COLETA, datas=[DIA], familias=frozenset({"focus"})
    )
    assert isinstance(resumo["focus"], int), resumo


def _edicao_antiga(conn, publicacao=PUBLICACOES[1]):
    """A linha que o código anterior já gravou no banco: edição de 28/12 com pesquisa 25/12."""
    conn.execute(
        "INSERT INTO series_macro VALUES ('focus_edicao', '2026-12-25', NULL, ?, '{}', "
        "'agenda-antiga', ?, 'h')",
        (publicacao, COLETA_ANTIGA),
    )


@pytest.mark.parametrize(
    ("publicacao", "pesquisa"),
    [
        ("2026-12-28T08:25:00-03:00", date(2026, 12, 24)),  # Natal na sexta
        ("2027-01-04T08:25:00-03:00", date(2026, 12, 31)),  # Confraternização na sexta
        ("2026-04-06T08:25:00-03:00", date(2026, 4, 2)),  # Sexta-feira Santa
        ("2020-12-28T08:25:00-03:00", date(2020, 12, 24)),
        ("2026-12-21T08:25:00-03:00", date(2026, 12, 18)),  # controle: sexta útil
        (
            "2022-04-22T08:25:00-03:00",
            date(2022, 4, 14),
        ),  # publicada na sexta: a da semana antes
    ],
)
def test_pesquisa_e_o_ultimo_dia_util_ate_a_sexta_anterior(publicacao, pesquisa):
    assert list(macro.edicoes_focus(_agenda(publicacao))) == [pesquisa]


def test_edicao_de_28_12_e_lida_nos_dois_caminhos(conn, provedor):
    _gravar(conn, provedor)
    do_banco = macro._pib_do_banco(conn, COLETA)
    assert do_banco.get("pesquisa") == "2026-12-24", do_banco
    assert provedor.pib(COLETA)["pesquisa"] == "2026-12-24"


@pytest.mark.parametrize(
    "publicacao_antiga",
    [PUBLICACOES[1], "2026-12-28T08:00:00-03:00"],  # a mesma, e uma remarcada no dia
)
def test_linha_antiga_com_a_data_do_feriado_nao_esconde_a_edicao(
    conn, provedor, publicacao_antiga
):
    _edicao_antiga(conn, publicacao_antiga)
    _gravar(conn, provedor)
    do_banco = macro._pib_do_banco(conn, COLETA)
    assert do_banco.get("pesquisa") == "2026-12-24", do_banco
    assert "2026-01-01" in do_banco["calendario"]["fonte"]  # a agenda da linha nova


def test_fonte_focus_fica_em_dia_em_29_12(conn, provedor):
    _edicao_antiga(conn)
    fontes = fechamento.fontes_padrao(
        conn, backfill=SimpleNamespace(estado={}), provedor_macro=provedor,
        obter_indice=lambda: None, dia=DIA, coleta=COLETA, universo_cvm=[], watchlist_cvm=[],
        sgs_incremental=True,
    )  # fmt: skip
    focus = next(f for f in fontes if f.nome == "focus")
    saude, ocorrencias = fechamento.coletar_e_medir(conn, [focus], DIA, COLETA)
    assert focus.cobertura(conn) == date(2026, 12, 28)
    assert [o for o in ocorrencias if o["nivel"] == fechamento.INCIDENTE] == []
    assert saude["focus"]["atraso"] == 1
