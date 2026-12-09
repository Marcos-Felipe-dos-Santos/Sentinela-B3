"""BUG-4-86 (G2): saúde usa a data do dado e universo vazio de proventos falha."""

import sqlite3
from contextlib import closing
from datetime import date

from sentinela.data.store import migracoes
from sentinela.services import fechamento
from tests.test_fechamento import _as_of, _fonte, _fontes_padrao


def test_coleta_com_sucesso_sem_data_nao_inventa_cobertura():
    dia = date(2026, 12, 8)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        saude, ocorrencias = fechamento.coletar_e_medir(
            conn, [_fonte("macro_sem_evidencia")], dia, _as_of(dia)
        )
    assert saude["macro_sem_evidencia"]["ultima_data_coberta"] is None
    assert ocorrencias[0]["nivel"] == "incidente"


def test_proventos_sem_universo_gera_falha(monkeypatch):
    dia = date(2026, 12, 7)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        fontes, _ = _fontes_padrao(conn, monkeypatch, dia=dia, universo_cvm=[])
        saude, _ = fechamento.coletar_e_medir(
            conn, [fontes["proventos_universo"]], dia, _as_of(dia)
        )
    assert saude["proventos_universo"]["estado"] == "falha"


def test_coleta_macro_de_rotina_sinaliza_rede_fora_com_cache_recente(
    tmp_path, monkeypatch
):
    from datetime import timedelta
    from types import SimpleNamespace

    import pytest
    import requests

    from sentinela.data.providers import macro, tesouro

    instante = _as_of()
    monkeypatch.setattr(
        requests,
        "get",
        lambda *_args, **_kwargs: SimpleNamespace(
            text="[]", raise_for_status=lambda: None
        ),
    )
    provedor = macro.MacroProvider(tmp_path / "macro", atualizar=True)
    url = "https://example.test/serie"
    provedor.baixar(url, instante)

    def queda(*_args, **_kwargs):
        raise requests.ConnectionError("rede indisponível")

    monkeypatch.setattr(requests, "get", queda)
    with pytest.raises(requests.ConnectionError, match="rede indisponível"):
        provedor.baixar(url, instante + timedelta(minutes=5))

    pasta = tmp_path / "tesouro"
    pasta.mkdir()
    arquivo = pasta / "precotaxatesourodireto.csv"
    arquivo.write_text("cache prévio", encoding="utf-8")
    import os

    os.utime(arquivo, (instante.timestamp(), instante.timestamp()))
    with pytest.raises(requests.ConnectionError, match="rede indisponível"):
        tesouro.TesouroProvider(pasta, atualizar=True).baixar(
            instante + timedelta(minutes=5)
        )
    assert arquivo.read_text(encoding="utf-8") == "cache prévio"


def test_indice_falho_preserva_a_data_salva_e_tolerancia_oito(monkeypatch):
    from types import SimpleNamespace

    dia = date(2026, 12, 8)

    def indisponivel():
        raise OSError("rede indisponível")

    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        fontes = fechamento.fontes_padrao(
            conn,
            backfill=None,
            provedor_macro=None,
            obter_indice=indisponivel,
            indice_salvo=lambda: SimpleNamespace(gerado_em="2026-11-30T07:00:00-03:00"),
            dia=dia,
            coleta=_as_of(dia),
            universo_cvm=[],
            watchlist_cvm=[],
        )
        saude, ocorrencias = fechamento.coletar_e_medir(
            conn, [f for f in fontes if f.nome == "referencia"], dia, _as_of(dia)
        )
    referencia = saude["referencia"]
    assert referencia["estado"] == "falha"
    assert referencia["tolerancia"] == referencia["atraso"] == 8
    assert referencia["ultima_data_coberta"] == "2026-11-30"
    assert [o["nivel"] for o in ocorrencias] == ["aviso"]
