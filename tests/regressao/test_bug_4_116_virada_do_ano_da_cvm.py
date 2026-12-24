"""BUG-4-116: na virada do ano o fechamento só pede os ZIPs da CVM do ano novo.

Revisão de 22/12/2026 (P2 e F1). Desde 01/01/2027, DFP, ITR, FCA, FRE e Informe eram pedidos só
com o ano de D: os arquivos de 2027 dão 404 e as cinco fontes viram incidente em 04/01. E os de
2026, onde a CVM publica as DFPs do exercício de 2026 e o Informe de dezembro, deixavam de ser
baixados. O fechamento baixa o ano anterior e o corrente; o 404 do ano corrente só é aceito
enquanto nenhum arquivo dele foi carregado.
"""

import sqlite3
from contextlib import closing
from datetime import date, datetime

import pytest
import requests

from scripts.backfill_fase3 import Backfill, Fontes
from sentinela.data.providers import macro
from sentinela.data.store import migracoes
from sentinela.services import fechamento
from tests.test_fechamento import _Backfill

FAMILIAS = {
    "dfp": "DFP",
    "itr": "ITR",
    "fca": "FCA",
    "fre": "FRE",
    "fii_informe": "FII_INFORME",
}
DIA = date(2027, 1, 4)
COLETA = datetime(2027, 1, 4, 8, 0, tzinfo=macro.FUSO)


@pytest.fixture
def conn():
    with closing(sqlite3.connect(":memory:")) as banco:
        migracoes.aplicar(banco)
        yield banco


class _Cvm(_Backfill):
    """CVM falsa: `status` diz o código HTTP dos anos que falham."""

    def __init__(self, status):
        super().__init__()
        self.status = status

    def _zip(self, familia, ano):
        self.chamadas.append((familia, ano))
        if ano in self.status:
            resposta = requests.Response()
            resposta.status_code = self.status[ano]
            raise requests.HTTPError(
                f"{self.status[ano]} {familia}_{ano}", response=resposta
            )
        return {"arquivos": [f"{familia}_{ano}"], "resumo": {"ja_carregado": False}}


def _fontes(conn, backfill, dia=DIA, coleta=COLETA):
    fontes = fechamento.fontes_padrao(
        conn, backfill=backfill, provedor_macro=None, obter_indice=lambda: None,
        dia=dia, coleta=coleta, universo_cvm=[], watchlist_cvm=[],
    )  # fmt: skip
    return {f.nome: f for f in fontes if f.nome in FAMILIAS}


def _carga(conn, familia, ano, nome="{prefixo}_{ano}.zip"):
    arquivo = nome.format(prefixo=familia.lower(), ano=ano)
    conn.execute(
        "INSERT INTO cargas_arquivo VALUES (?, ?, ?, ?, ?, 0, '{}')",
        (f"h-{familia}-{ano}", familia, arquivo, f"https://dados.cvm.gov.br/{arquivo}",
         "2026-12-31T11:00:00+00:00"),
    )  # fmt: skip


def test_ano_novo_sem_arquivo_na_cvm_nao_abre_incidente(conn):
    backfill = _Cvm({2027: 404})
    fontes = _fontes(conn, backfill)
    saude, ocorrencias = fechamento.coletar_e_medir(
        conn, list(fontes.values()), DIA, COLETA
    )
    assert {nome: r["estado"] for nome, r in saude.items()} == dict.fromkeys(
        FAMILIAS, "ok"
    )
    assert ocorrencias == []
    assert backfill.chamadas == [
        (f, ano) for f in FAMILIAS.values() for ano in (2026, 2027)
    ]
    assert "ainda não publicado" in str(saude["dfp"]["resumo"]["2027"])


def test_os_dois_anos_sao_baixados_e_a_segunda_execucao_do_dia_reaproveita(conn):
    backfill = _Cvm({})
    dfp = _fontes(conn, backfill)["dfp"]
    assert {ano: r["arquivos"] for ano, r in dfp.coletar().items()} == {
        "2026": ["DFP_2026"], "2027": ["DFP_2027"],
    }  # fmt: skip
    assert dfp.coletar() == {"etapa_ja_feita_em_d": "DFP:2026, DFP:2027"}
    assert backfill.chamadas == [("DFP", 2026), ("DFP", 2027)]


@pytest.mark.parametrize(
    ("status", "motivo"),
    [
        ({2026: 404, 2027: 404}, "2026"),  # o ano anterior tem de existir
        ({2027: 500}, "2027"),  # só o 404 é ausência declarada
        ({2026: 503}, "2026"),
    ],
)
def test_outra_falha_continua_falha(conn, status, motivo):
    backfill = _Cvm(status)
    dfp = _fontes(conn, backfill)["dfp"]
    with pytest.raises(RuntimeError, match=motivo):
        dfp.coletar()
    assert backfill.chamadas == [
        ("DFP", 2026),
        ("DFP", 2027),
    ]  # um ano não impede o outro


def test_404_de_ano_ja_carregado_e_falha(conn):
    _carga(conn, "DFP", 2027)
    fontes = _fontes(conn, _Cvm({2027: 404}))
    with pytest.raises(RuntimeError, match="2027"):
        fontes["dfp"].coletar()
    # a carga de uma família não vale para outra
    assert "ainda não publicado" in str(fontes["itr"].coletar()["2027"])


def test_carga_do_ano_anterior_nao_conta_como_do_ano_novo(conn):
    _carga(conn, "DFP", 2026)
    fontes = _fontes(conn, _Cvm({2027: 404}))
    assert "ainda não publicado" in str(fontes["dfp"].coletar()["2027"])


def test_backfill_real_aceita_o_404_do_ano_novo(conn, tmp_path):
    """O 404 atravessa o `Backfill` real (savepoint, estado e relatório) sem virar falha."""

    def baixar(url, destino):
        resposta = requests.Response()
        resposta.status_code = 404
        raise requests.HTTPError(f"404 {url}", response=resposta)

    backfill = Backfill(
        conn, tmp_path / "brutos", tmp_path / "saida",
        Fontes(baixar=baixar, agora=lambda: COLETA, dormir=lambda _: None), de=2027, ate=2027,
    )  # fmt: skip
    dfp = _fontes(conn, backfill)["dfp"]
    with pytest.raises(RuntimeError, match="2026") as erro:
        dfp.coletar()
    assert "'2027'" not in str(erro.value)
    assert backfill.estado == {"DFP:2027": "ok"}
    assert "falha" in backfill.relatorio[0]
    assert "ainda não publicado" in backfill.relatorio[1]["lacuna"]
