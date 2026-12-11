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
