"""BUG-4-117: o BCB vira o ano sem publicar a agenda do Focus, e a edição devida some.

Conferido em 24/12/2026: a agenda de 2027 vem com `{"conteudo": []}`. A última edição conhecida
fica em 28/12, com 8 dias em 05/01 (tolerância de 7): incidente em todo fechamento, e a leitura
segue com a edição velha sem avisar. A inferência dá só a data da edição; o valor continua vindo
das linhas da pesquisa no BCB, e sem elas a leitura se abstém.
"""

import json
import sqlite3
from contextlib import closing
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace

import pytest

from sentinela.data.providers import macro
from sentinela.data.store import migracoes
from sentinela.services import fechamento

PIB = {"2026-12-18": 1.8, "2026-12-24": 1.9, "2026-12-31": 2.0, "2027-01-08": 2.1}


def _em(ano, mes, dia, hora=8, minuto=0):
    return datetime(ano, mes, dia, hora, minuto, tzinfo=macro.FUSO)


def _agenda(*publicacoes):
    return json.dumps(
        {"conteudo": [{"evento": "Relatório Focus", "dataEvento": p} for p in publicacoes]}
    )


class _BCB:
    """Agenda por ano e linhas do Focus só nas pesquisas já publicadas."""

    def __init__(self):
        self.agendas = {
            2026: _agenda("2026-12-21T11:30:00Z", "2026-12-28T11:30:00Z"),
            2027: _agenda(),
        }
        self.publicadas = set(PIB)

    def baixar(self, url, instante):
        if "sitebcb/calendario" in url:
            ano = next((a for a in self.agendas if f"{a}-01-01" in url), None)
            conteudo = self.agendas.get(ano, _agenda())
        else:
            linhas = [
                {"Indicador": "PIB Total", "Data": p, "DataReferencia": "2030",
                 "Mediana": PIB[p], "baseCalculo": 0}
                for p in sorted(self.publicadas) if p in url
            ]  # fmt: skip
            conteudo = json.dumps({"value": linhas})
        return macro.SnapshotMacro(conteudo, url, instante.isoformat(), "a" * 64)


@pytest.fixture
def bcb():
    return _BCB()


@pytest.fixture
def provedor(tmp_path, monkeypatch, bcb):
    provedor = macro.MacroProvider(cache_dir=tmp_path)
    monkeypatch.setattr(provedor, "baixar", bcb.baixar)
    return provedor


@pytest.fixture
def conn():
    with closing(sqlite3.connect(":memory:")) as banco:
        migracoes.aplicar(banco)
        yield banco


def _fechar(conn, provedor, coleta):
    dia = coleta.date()
    fontes = fechamento.fontes_padrao(
        conn, backfill=SimpleNamespace(estado={}), provedor_macro=provedor,
        obter_indice=lambda: None, dia=dia, coleta=coleta, universo_cvm=[], watchlist_cvm=[],
        sgs_incremental=True,
    )  # fmt: skip
    focus = next(f for f in fontes if f.nome == "focus")
    saude, ocorrencias = fechamento.coletar_e_medir(conn, [focus], dia, coleta)
    return saude["focus"], [o for o in ocorrencias if o["nivel"] == fechamento.INCIDENTE]


@pytest.mark.parametrize(
    ("coleta", "atraso", "pesquisa"),
    [
        (_em(2027, 1, 4), 7, "2026-12-24"),  # antes das 8h30: vale a de 28/12
        (_em(2027, 1, 5), 1, "2026-12-31"),
        (_em(2027, 1, 11), 7, "2026-12-31"),
        (_em(2027, 1, 12), 1, "2027-01-08"),
    ],
)
def test_fechamento_de_janeiro_sem_a_agenda_do_ano(conn, provedor, coleta, atraso, pesquisa):
    saude, incidentes = _fechar(conn, provedor, coleta)
    assert incidentes == []
    assert saude["atraso"] == atraso
    do_banco = macro._pib_do_banco(conn, coleta)
    assert (do_banco.get("pesquisa"), do_banco.get("valor")) == (pesquisa, PIB[pesquisa] / 100)
    direto = provedor.pib(coleta)
    assert (direto["pesquisa"], direto["valor"]) == (pesquisa, PIB[pesquisa] / 100)
    assert do_banco["proxima_publicacao"] == direto["proxima_publicacao"] is not None


def test_edicao_inferida_leva_aviso_e_a_oficial_nao(conn, provedor):
    _fechar(conn, provedor, _em(2027, 1, 4))
    _fechar(conn, provedor, _em(2027, 1, 5))
    for pib in (macro._pib_do_banco(conn, _em(2027, 1, 5)), provedor.pib(_em(2027, 1, 5))):
        assert pib["calendario"]["aviso"] == macro.AVISO_EDICAO_INFERIDA
        assert "2027-01-01" in pib["calendario"]["fonte"]
    for pib in (macro._pib_do_banco(conn, _em(2027, 1, 4)), provedor.pib(_em(2027, 1, 4))):
        assert pib["calendario"]["aviso"] is None
        assert "2026-01-01" in pib["calendario"]["fonte"]


def test_edicao_inferida_sem_linhas_no_bcb_abstem_e_vira_incidente(conn, provedor, bcb):
    bcb.publicadas.discard("2026-12-31")
    _fechar(conn, provedor, _em(2027, 1, 4))
    saude, incidentes = _fechar(conn, provedor, _em(2027, 1, 5))
    assert saude["atraso"] == 8 and len(incidentes) == 1
    motivo = "edição Focus devida indisponível"
    assert macro._pib_do_banco(conn, _em(2027, 1, 5)) == {"abstencao": motivo}
    with pytest.raises(ValueError, match=motivo):
        provedor.pib(_em(2027, 1, 5))


def test_agenda_oficial_que_chega_depois_substitui_a_inferida(conn, provedor, bcb):
    _fechar(conn, provedor, _em(2027, 1, 5))
    bcb.agendas[2027] = _agenda("2027-01-05T11:30:00Z", "2027-01-11T11:30:00Z")
    _fechar(conn, provedor, _em(2027, 1, 6))
    pib = macro._pib_do_banco(conn, _em(2027, 1, 6))
    assert pib["publicacao"] == "2027-01-05T11:30:00+00:00"
    assert pib["calendario"]["aviso"] is None
    assert pib["proxima_publicacao"] == "2027-01-11T11:30:00+00:00"


def test_com_edicao_oficial_no_ano_nada_e_inferido(provedor, bcb):
    bcb.agendas[2027] = _agenda("2027-01-04T11:30:00Z")
    pib = provedor.pib(_em(2027, 1, 12))
    assert pib["pesquisa"] == "2026-12-31"
    assert pib["calendario"]["aviso"] is None


def test_inferencia_reproduz_a_agenda_oficial_de_2026_inteira():
    """As 52 edições da agenda do BCB de 2026, conferida em 24/12/2026."""
    fora_da_segunda = {
        _em(2026, 2, 18, 14), _em(2026, 9, 8, 8, 30), _em(2026, 10, 13, 8, 30),
        _em(2026, 11, 3, 8, 30),
    }  # fmt: skip
    feriados = {date(2026, 2, 16), date(2026, 9, 7), date(2026, 10, 12), date(2026, 11, 2)}
    segundas = (date(2026, 1, 5) + timedelta(weeks=i) for i in range(52))
    oficial = fora_da_segunda | {
        datetime.combine(d, time(8, 30), macro.FUSO) for d in segundas if d not in feriados
    }
    dezembro = {date(2025, 12, 26): _em(2025, 12, 29, 8, 30)}
    fim_do_ano = _em(2026, 12, 31)
    inferidas = macro.edicoes_focus_inferidas(dezembro, fim_do_ano, fim_do_ano)
    assert len(inferidas) == 52
    assert set(inferidas.values()) == oficial


def test_nao_infere_fora_do_ano_da_coleta_nem_sem_edicao_anterior():
    dezembro = {date(2025, 12, 26): _em(2025, 12, 29, 8, 30)}
    assert macro.edicoes_focus_inferidas(dezembro, _em(2026, 12, 1), _em(2027, 1, 5)) == {}
    assert macro.edicoes_focus_inferidas({}, _em(2027, 1, 5), _em(2027, 1, 5)) == {}
