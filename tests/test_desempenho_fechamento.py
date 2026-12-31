"""Leituras do mercado inteiro no fechamento: uma por fechamento, não uma por ativo.

Medição de 31/12/2026 em 35d8f8a: cada ativo relia os CSVs da CVM, 300 e 63 pregões de todos os
códigos, o CSV do Tesouro e o Informe de todos os fundos. Aqui se prova que a leitura é
compartilhada, ou filtrada no banco, e que o resultado é o mesmo da leitura repetida.
"""

import sqlite3
import zipfile
from contextlib import closing
from datetime import UTC, date, datetime, timedelta

import pandas as pd
import pytest
from test_carga_cvm import DFP
from test_series_macro import _gravar, provedor  # noqa: F401 - fixture
from test_taxa_real_data_passada import JANELA, D

import cvm_provider
from cvm_fii_provider import CVMFIIProvider
from sentinela.data import cache_leitura
from sentinela.data.pit import carga_cvm, remontagem, serie_ajustada
from sentinela.data.providers import b3_cotahist, macro, tesouro
from sentinela.data.store import migracoes
from sentinela.services import historico

AS_OF = datetime(2026, 11, 12, 15, tzinfo=UTC)
DEMONSTRACOES_POR_ZIP = 16
ZIPS_DO_FECHAMENTO = 9  # seis DFP e três ITR


@pytest.fixture
def conn():
    with closing(sqlite3.connect(":memory:")) as conexao:
        migracoes.aplicar(conexao)
        yield conexao


def _contar(monkeypatch, modulo, nome):
    chamadas = []
    original = getattr(modulo, nome)

    def contada(*args, **kwargs):
        chamadas.append((args, kwargs))
        return original(*args, **kwargs)

    monkeypatch.setattr(modulo, nome, contada)
    return chamadas


def test_serie_ajustada_filtra_o_codigo_no_banco(conn, monkeypatch):
    chamadas = _contar(monkeypatch, b3_cotahist, "cotacoes_ate")
    serie_ajustada.serie_do_banco(conn, "TSTE3", "TSTE", date(2026, 11, 12), 300)
    assert [kwargs.get("codigo") for _, kwargs in chamadas] == ["TSTE3"]


def test_liquidez_le_o_mercado_uma_vez_por_fechamento(conn, tmp_path, monkeypatch):
    banco = tmp_path / "banco.db"
    with closing(sqlite3.connect(banco)) as arquivo:
        migracoes.aplicar(arquivo)
        chamadas = _contar(monkeypatch, b3_cotahist, "cotacoes_ate")
        repetida: dict = {}
        historico.motor_do_banco(arquivo, AS_OF)._buscar_liquidez("TSTE3", repetida)
        historico.motor_do_banco(arquivo, AS_OF)._buscar_liquidez("TSTE3", {})
        assert len(chamadas) == 2  # fora do fechamento, cada motor lê o banco de novo
        chamadas.clear()
        with historico.indice_do_fechamento(banco, historico.dia_local(AS_OF)):
            for ticker in ("TSTE3", "TSTE4"):
                dados: dict = {}
                historico.motor_do_banco(arquivo, AS_OF)._buscar_liquidez(ticker, dados)
                assert dados == repetida
        assert len(chamadas) == 1


def test_tesouro_lido_uma_vez_com_o_mesmo_registro(conn, provedor, monkeypatch):  # noqa: F811
    _gravar(conn, provedor)
    sem_memoria = macro.registro_do_banco(conn, D, JANELA)
    assert "abstencao" not in sem_memoria
    chamadas = _contar(monkeypatch, tesouro, "ler_csv")
    memoria: dict = {}
    assert macro.registro_do_banco(conn, D, JANELA, memoria=memoria) == sem_memoria
    assert macro.registro_do_banco(conn, D, JANELA, memoria=memoria) == sem_memoria
    assert len(chamadas) == 1
    macro.registro_do_banco(conn, D + timedelta(minutes=1), JANELA, memoria=memoria)
    assert len(chamadas) == 2  # outro instante não reaproveita a cesta


def test_remontagem_busca_as_contas_pela_chave(conn, tmp_path):
    carga_cvm.carregar(conn, DFP, tipo="DFP", fonte="cvm", coleta="2026-11-11T12:00:00+00:00")
    consultas: list[str] = []
    conn.set_trace_callback(consultas.append)
    remontagem.zip_cia_em(conn, "DFP", 2019, AS_OF, tmp_path)
    conn.set_trace_callback(None)
    contas = [q for q in consultas if "conta_fixa" in q]
    assert contas
    for consulta in contas:
        (plano, *_) = conn.execute("EXPLAIN QUERY PLAN " + consulta).fetchall()
        assert "SEARCH demonstracoes" in plano[3] and "cnpj=?" in plano[3]


def test_memoria_guarda_todas_as_demonstracoes_do_fechamento(tmp_path):
    membros = [f"m{i}.csv" for i in range(DEMONSTRACOES_POR_ZIP * 5)]
    caminho = tmp_path / "a.zip"
    with zipfile.ZipFile(caminho, "w") as zf:
        for membro in membros:
            zf.writestr(membro, "A;B\n1;2\n")
    cache_leitura._csv_do_snapshot.cache_clear()
    for _ in range(2):  # a segunda passada é a do ativo seguinte
        for membro in membros:
            cache_leitura.ler_csv_zip(caminho, membro)
    info = cache_leitura._csv_do_snapshot.cache_info()
    cache_leitura._csv_do_snapshot.cache_clear()
    assert (info.misses, info.hits) == (len(membros), len(membros))
    assert cvm_provider._CACHE_MAX_ENTRADAS >= DEMONSTRACOES_POR_ZIP * ZIPS_DO_FECHAMENTO


def test_recorte_do_informe_converte_so_as_linhas_do_fundo(tmp_path, monkeypatch):
    caminho = tmp_path / "inf.zip"
    with zipfile.ZipFile(caminho, "w"):
        pass
    geral = pd.DataFrame(
        {
            "CNPJ_Fundo_Classe": [" 1 ", "2", None],
            "Data_Referencia": ["2026-09-01"] * 3,
            "Versao": ["1"] * 3,
            "Data_Entrega": ["2026-10-10"] * 3,
            "Codigo_ISIN": ["BRA", "BRB", "BRC"],
        }
    )
    fundo = CVMFIIProvider(cache_dir=str(tmp_path / "cache"))
    monkeypatch.setattr(fundo, "_tabela", lambda *a, **k: geral)
    convertidas = []
    original = pd.DataFrame.to_dict

    def to_dict(self, *args, **kwargs):
        convertidas.append(len(self))
        return original(self, *args, **kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_dict", to_dict)
    registro = {"Data_Referencia": "2026-09-01", "Versao": "1"}
    selecionados, motivos, _ = fundo._recorte_informe(
        caminho, "1", [registro], date(2026, 11, 12)
    )
    assert convertidas == [1]
    assert [r["Codigo_ISIN"] for r in selecionados] == ["BRA"] and motivos == {}
