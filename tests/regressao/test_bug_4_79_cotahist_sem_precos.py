"""BUG-4-79 (C5): sucesso no download sem cotações não prova cobertura."""

import sqlite3
from contextlib import closing

from sentinela.data.providers import b3_cotahist
from sentinela.data.store import migracoes
from sentinela.services import fechamento
from tests.test_cotahist import _linha
from tests.test_fechamento import D, _as_of, _Backfill, _fontes_padrao


def test_coleta_cotahist_sem_precos_nao_reporta_cobertura(tmp_path, monkeypatch):
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        fontes, _ = _fontes_padrao(
            conn, monkeypatch, backfill=_Backfill(brutos=tmp_path), dia=D
        )
        monkeypatch.setattr(
            b3_cotahist,
            "carregar",
            lambda *_args, **_kwargs: {
                "hash_sha256": "h",
                "ja_carregado": False,
                "inseridas": 0,
                "repetidas": 0,
                "total_conflitos": 0,
                "total_recusadas": 1,
            },
        )

        saude, ocorrencias = fechamento.coletar_e_medir(
            conn, [fontes["cotahist"]], D, _as_of()
        )

    registro = saude["cotahist"]
    assert registro["ultima_data_coberta"] is None
    assert registro["ultima_coleta_ok"] is None
    assert registro["estado"] == "falha"
    assert "sem cotações" in registro["motivo"]
    assert ocorrencias[0]["nivel"] == "incidente"


def test_zip_sem_trailer_e_invalido_mesmo_com_header_datado(tmp_path):
    import zipfile

    import pytest

    caminho = tmp_path / "sem_trailer.zip"
    with zipfile.ZipFile(caminho, "w") as arquivo:
        arquivo.writestr("COTAHIST.TXT", "00" + " " * 21 + "20261208\n01linha\n")
    assert b3_cotahist.data_de_geracao(caminho) == "2026-12-08"
    with pytest.raises(ValueError, match="^COTAHIST sem trailer 99$"):
        b3_cotahist.verificar_estrutura(caminho)


def test_zip_integro_aceita_linhas_vazias_antes_e_depois_do_trailer(tmp_path):
    import zipfile

    caminho = tmp_path / "cotahist.zip"
    cabecalho = ("00" + " " * 21 + "20261208").ljust(245)
    trailer = (f"99{cabecalho[2:31]}00000000003").ljust(245)
    conteudo = "\r\n".join((cabecalho, "", _linha(DATA="20261208"), trailer, " \t", ""))
    with zipfile.ZipFile(caminho, "w") as arquivo:
        arquivo.writestr("COTAHIST.TXT", conteudo.encode("latin-1"))

    b3_cotahist.verificar_estrutura(caminho)

    (cotacao,) = b3_cotahist.ler_zip(caminho)
    assert cotacao.data.isoformat() == "2026-12-08"
    assert cotacao.codigo_negociacao == "TST3"


def test_zip_sem_header_nao_passa_so_com_trailer(tmp_path):
    import zipfile

    import pytest

    caminho = tmp_path / "sem_header.zip"
    with zipfile.ZipFile(caminho, "w") as arquivo:
        arquivo.writestr("COTAHIST.TXT", "01cotação\n99trailer\n")
    with pytest.raises(ValueError, match="^COTAHIST sem cabeçalho 00 com data válida$"):
        b3_cotahist.verificar_estrutura(caminho)
