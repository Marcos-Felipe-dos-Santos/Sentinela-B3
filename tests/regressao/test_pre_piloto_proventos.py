"""Recuperação de ciclo perdido ou parcial sem antecipar a aquisição dos proventos."""

import base64
import json
from datetime import date, timedelta

import pytest

from sentinela.data.providers import b3_proventos
from sentinela.services import fechamento, proventos_semanais
from tests import test_fechamento
from tests.test_fechamento import _as_of, _executar

conn = test_fechamento.conn


class B3:
    def __init__(self, *, fora=(), incompleta=False):
        self.fora = fora
        self.incompleta = incompleta
        self.codigos = []

    def __call__(self, url):
        _, metodo, codificado = url.rsplit("/", 2)
        parametros = json.loads(base64.b64decode(codificado))
        if metodo == "GetDetail":
            codigo = int(parametros["codeCVM"])
            self.codigos.append(codigo)
            if codigo in self.fora:
                raise OSError("B3 indisponível")
            corpo = {
                "tradingName": f"TESTE {codigo}",
                "issuingCompany": f"TES{codigo}",
                "codeCVM": codigo,
                "otherCodes": [{"isin": "BRTES1ACNOR1"}],
            }
        elif metodo == "GetListedCashDividends":
            paginas = 2 if self.incompleta and parametros["pageNumber"] == 1 else 1
            corpo = {"results": [], "page": {"totalRecords": 0, "totalPages": paginas}}
        else:
            corpo = [{"stockDividends": [], "cashDividends": []}]
        return corpo, {"url": url, "sha256": "hash-simulado"}


def _ciclo(conn, dia, b3, universo=(1, 2), limite=300):
    inicio = _as_of(dia)
    return proventos_semanais.Ciclo(
        conn, fechamento.ultima_segunda(dia).isoformat(), universo,
        f"índice sintético de {dia}", inicio, b3, limite_requisicoes=limite,
        relogio=lambda: inicio + timedelta(seconds=2),
    )


def _fechar(conn, tmp_path, dia, ciclo):
    fontes = fechamento.fontes_padrao(
        conn, backfill=None, provedor_macro=None, obter_indice=lambda: None,
        dia=dia, coleta=ciclo.inicio, universo_cvm=ciclo.universo,
        watchlist_cvm=[2], ciclo_proventos=ciclo,
    )
    return _executar(
        conn, tmp_path, dia=dia, fontes=[f for f in fontes if f.nome.startswith("proventos_")]
    )


def test_retomar_segunda_perdida(conn, tmp_path):
    terca = date(2026, 12, 8)
    b3 = B3()
    ciclo = _ciclo(conn, terca, b3)
    resultado = _fechar(conn, tmp_path, terca, ciclo)
    registro = resultado.saude["proventos_universo"]
    assert registro["estado"] == fechamento.OK
    assert registro["tolerancia"] == 7
    assert registro["atraso"] == 0
    assert resultado.saude["proventos_watchlist"]["resumo"] == {"emissores": 1}
    assert resultado.saude["proventos_watchlist"]["tolerancia"] == 1
    assert registro["ultima_coleta_ok"] == ciclo.relogio().isoformat()
    assert b3.codigos == [1, 2]  # inclui a watchlist, sem nova consulta
    assert conn.execute("SELECT segunda, origem FROM proventos_ciclos").fetchall() == [
        ("2026-12-07", "índice sintético de 2026-12-08")
    ]
    assert conn.execute("SELECT coleta FROM proventos_coletas").fetchall() == [
        (ciclo.relogio().isoformat(),), (ciclo.relogio().isoformat(),)
    ]
    assert b3_proventos.proventos_ate(conn, "TES1", terca)["abstencao"] == (
        b3_proventos.MOTIVO_PROVENTO_SEM_COLETA
    )
    assert ciclo.coletar()["emissores"] == 2
    assert b3.codigos == [1, 2]


def test_parcial_retomada_e_virada_de_semana(conn):
    segunda = date(2026, 12, 7)
    falha = B3(fora=(2,))
    ciclo = _ciclo(conn, segunda, falha)
    with pytest.raises(RuntimeError, match="1/2 .*B3 indisponível"):
        ciclo.coletar()
    assert ciclo.ultima_conclusao() is None

    terca = segunda + timedelta(days=1)
    b3 = B3()
    retomada = _ciclo(conn, terca, b3, universo=(1, 3))
    assert retomada.coletar()["emissores"] == 2
    assert b3.codigos == [2]
    assert retomada.ultima_conclusao() == (retomada.relogio().isoformat(), segunda)
    assert retomada.emissores() == [1, 2]

    semana_seguinte = _ciclo(conn, segunda + timedelta(days=7), b3, universo=(3,))
    assert semana_seguinte.coletar()["emissores"] == 1
    assert b3.codigos == [2, 3]


def test_orcamento_deixa_pendentes_em_ordem_previsivel(conn):
    segunda = date(2026, 12, 7)
    b3 = B3()
    with pytest.raises(RuntimeError, match="1/2 .*3 requisições"):
        _ciclo(conn, segunda, b3, limite=3).coletar()
    assert b3.codigos == [1]
    assert _ciclo(conn, segunda + timedelta(days=1), b3, limite=3).coletar()["emissores"] == 2
    assert b3.codigos == [1, 2]


def test_paginacao_inconsistente_nao_confirma_vazio(conn):
    ciclo = _ciclo(conn, date(2026, 12, 7), B3(incompleta=True), universo=(1,))
    with pytest.raises(RuntimeError, match="paginação de proventos incompleta"):
        ciclo.coletar()
    assert ciclo.concluido() is None
    assert conn.execute("SELECT COUNT(*) FROM proventos_coletas").fetchone() == (0,)


def test_interrupcao_reverte_carga_e_checkpoint(conn, monkeypatch):
    conn.execute("PRAGMA foreign_keys = ON")
    original = b3_proventos.gravar_proventos

    def interromper(*args):
        original(*args)
        raise KeyboardInterrupt

    ciclo = _ciclo(conn, date(2026, 12, 7), B3(), universo=(1,))
    monkeypatch.setattr(b3_proventos, "gravar_proventos", interromper)
    with pytest.raises(KeyboardInterrupt):
        ciclo.coletar()
    assert not conn.in_transaction
    assert conn.execute("SELECT coleta FROM proventos_ciclo_emissores").fetchone() == (None,)
    assert conn.execute("SELECT COUNT(*) FROM proventos_coletas").fetchone() == (0,)
    assert ciclo.concluido() is None
    monkeypatch.setattr(b3_proventos, "gravar_proventos", original)
    assert ciclo.coletar()["emissores"] == 1
    assert not conn.execute("PRAGMA foreign_key_check").fetchall()


def test_checkpoint_recusado_nao_deixa_carga(conn):
    with conn:
        conn.execute(
            "CREATE TRIGGER rejeitar_checkpoint BEFORE UPDATE OF coleta ON proventos_ciclo_emissores "
            "BEGIN SELECT RAISE(ABORT, 'falha simulada'); END"
        )
    ciclo = _ciclo(conn, date(2026, 12, 7), B3(), universo=(1,))
    with pytest.raises(RuntimeError, match="falha simulada"):
        ciclo.coletar()
    assert conn.execute("SELECT COUNT(*) FROM proventos_coletas").fetchone() == (0,)


def test_watchlist_independente_da_coleta_semanal(conn):
    b3 = B3(fora=(1,))
    ciclo = _ciclo(conn, date(2026, 12, 7), b3, universo=(3,))
    assert ciclo.coletar() == {"emissores": 1, "requisicoes": 3, "ciclo": "2026-12-07"}
    with pytest.raises(RuntimeError, match=r"^1 de 3 emissores: \{'1': 'OSError: B3 indisponível'\}$"):
        ciclo.watchlist([1, 2, 3])
    assert b3.codigos == [3, 1, 2]
    assert ciclo.watchlist([3]) == {"emissores": 1}
    assert conn.execute("SELECT cd_cvm FROM proventos_coletas ORDER BY cd_cvm").fetchall() == [
        ("2",), ("3",)
    ]
    assert ciclo.concluido() == ciclo.relogio().isoformat()


def test_codigo_divergente_no_getdetail_recusa_ciclo(conn):
    b3 = B3()

    def obter(url):
        corpo, fonte = b3(url)
        if "GetDetail" in url:
            corpo["codeCVM"] = 99
        return corpo, fonte

    ciclo = _ciclo(conn, date(2026, 12, 7), obter, universo=(1,))
    with pytest.raises(RuntimeError, match=r"1.*RejeicaoDefinitiva: identidade.*'\}$"):
        ciclo.coletar()
    assert ciclo.concluido() is None


def test_orcamento_de_tempo_interrompe_coleta_do_emissor(conn, monkeypatch):
    b3 = B3()
    ciclo = _ciclo(conn, date(2026, 12, 7), b3, universo=(1, 2))
    instantes = iter((0, 0, 0, 900, 900, 900))
    monkeypatch.setattr(proventos_semanais, "monotonic", lambda: next(instantes))
    with pytest.raises(RuntimeError, match=r"0/2.*1 requisições.*orçamento semanal de proventos esgotado"):
        ciclo.coletar()
    assert b3.codigos == [1]
    assert ciclo.concluido() is None
    assert conn.execute("SELECT * FROM proventos_coletas").fetchall() == []


def test_timeouts_seguidos_no_cadastro_preservam_retomada(conn) -> None:
    from requests.exceptions import ReadTimeout

    dia = date(2026, 12, 15)
    universo = tuple(range(1, 8))
    b3 = B3()
    chamadas = []

    def obter(url: str) -> tuple[object, dict]:
        if "/GetDetail/" in url:
            chamadas.append(url)
            if len(chamadas) != 3:
                raise ReadTimeout("cadastro")
        return b3(url)

    parcial = _ciclo(conn, dia, obter, universo)
    with pytest.raises(RuntimeError, match="1/7 emissores completos, 8 requisições"):
        parcial.coletar()
    assert len(chamadas) == 6
    assert parcial.concluido() is None
    assert b3.codigos == [3]
    recuperada = B3()
    seguinte = _ciclo(conn, dia + timedelta(days=1), recuperada, universo)
    assert seguinte.coletar()["emissores"] == 7
    assert recuperada.codigos == [7, 1, 2, 4, 5, 6]
    assert seguinte.concluido() == seguinte.relogio().isoformat()


def test_timeout_de_pagina_nao_interrompe_cadastros(conn) -> None:
    from requests.exceptions import ReadTimeout

    b3 = B3()

    def obter(url: str) -> tuple[object, dict]:
        if "/GetListedCashDividends/" in url:
            raise ReadTimeout("página")
        return b3(url)

    with pytest.raises(RuntimeError, match="0/4 emissores completos, 8 requisições"):
        _ciclo(conn, date(2026, 12, 15), obter, (1, 2, 3, 4)).coletar()
    assert b3.codigos == [1, 2, 3, 4]


def test_erro_distinto_interrompe_sequencia_e_preserva_motivos(conn) -> None:
    from requests.exceptions import ReadTimeout

    chamadas = []

    def obter(url: str) -> tuple[object, dict]:
        chamadas.append(url)
        if len(chamadas) == 3:
            raise OSError("conexão")
        raise ReadTimeout("cadastro")

    ciclo = _ciclo(conn, date(2026, 12, 15), obter, tuple(range(1, 8)))
    with pytest.raises(RuntimeError) as falha:
        ciclo.coletar()
    assert len(chamadas) == 6
    assert "'3': 'OSError: conexão'" in str(falha.value)
    assert "'6': 'ReadTimeout: cadastro'" in str(falha.value)


def test_orcamento_prevalece_sobre_limite_de_timeouts(conn) -> None:
    chamadas = []
    b3 = B3()

    def obter(url: str) -> tuple[object, dict]:
        chamadas.append(url)
        return b3(url)

    ciclo = _ciclo(conn, date(2026, 12, 15), obter, limite=1)
    assert list(ciclo.emissores()) == [1, 2]
    with pytest.raises(RuntimeError, match="TimeoutError: orçamento semanal de proventos esgotado"):
        ciclo.coletar()
    assert len(chamadas) == 1
    assert ciclo.concluido() is None
    assert conn.execute(
        "SELECT tentativas FROM proventos_ciclo_emissores ORDER BY cd_cvm"
    ).fetchall() == [(1,), (0,)]
