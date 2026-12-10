"""BUG-4-86 (G2): saúde usa a data do dado e universo vazio de proventos falha."""

import sqlite3
from contextlib import closing
from datetime import date

import pytest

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


@pytest.mark.parametrize("rede_falha", [False, True])
def test_atualizacao_forcada_do_indice_ignora_ttl_sem_reserva(tmp_path, monkeypatch, rede_falha):
    import requests

    from sentinela.data.referencia import fontes
    from tests.test_referencia_fontes import (
        AGORA,
        CAD_CSV,
        FCA_CSV,
        INFORME_CSV,
        _baixado_em,
        _cotacao,
        _http,
        _Resposta,
        _salvo,
        _zip_com,
    )

    indice = _salvo(tmp_path)
    _baixado_em(indice, AGORA)
    anterior = indice.read_bytes()
    cadastro = tmp_path / "fontes" / "cad_cia_aberta.csv"
    cadastro.parent.mkdir()
    cadastro.write_text("cache antigo", encoding="utf-8")
    _baixado_em(cadastro, AGORA)
    consultas = []

    def obter(url, timeout):
        consultas.append(url)
        if url == fontes.URL_CADASTRO:
            if rede_falha:
                raise requests.ConnectionError("rede simulada indisponível")
            return _Resposta("\n".join(";".join(linha) for linha in CAD_CSV).encode("latin-1"))
        if "2025" in url:
            return _Resposta(erro=_http(404))
        if "fca" in url:
            return _Resposta(_zip_com("fca_cia_aberta_valor_mobiliario_2026.csv", FCA_CSV))
        return _Resposta(_zip_com("inf_mensal_fii_geral_2026.csv", INFORME_CSV))

    def mes(ano, mes, agora, pasta, *, permitir_cache_antigo):
        assert permitir_cache_antigo is False
        caminho = pasta / f"{ano}-{mes}.zip"
        caminho.parent.mkdir(exist_ok=True)
        caminho.write_bytes(_zip_com("dados.csv", [["a"]]))
        return caminho

    monkeypatch.setattr(fontes.requests, "get", obter)
    monkeypatch.setattr(fontes.b3_cotahist, "baixar_mes", mes)
    monkeypatch.setattr(fontes.b3_cotahist, "ler_zip", lambda _: [_cotacao()])
    if rede_falha:
        with pytest.raises(requests.ConnectionError, match="rede simulada indisponível"):
            fontes.obter_indice(AGORA, tmp_path, atualizar=True)
        assert indice.read_bytes() == anterior
        assert cadastro.read_text(encoding="utf-8") == "cache antigo"
    else:
        novo = fontes.obter_indice(AGORA, tmp_path, atualizar=True)
        assert novo.gerado_em == AGORA.date().isoformat()
        assert indice.read_bytes() != anterior
    assert consultas[0] == fontes.URL_CADASTRO
