"""B3 simulada e dados do ciclo semanal legado para os testes da fila e das migrações.

Os testes do `Ciclo` saíram com ele em 18/12/2026 (decisão do Marcos, F4-P19).
"""

import base64
import json
import sqlite3
from datetime import date, timedelta

import pytest

from sentinela.data.providers import b3_proventos
from sentinela.services import fechamento, proventos_semanais
from tests import test_fechamento
from tests.test_fechamento import _as_of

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


def _legado(conn, dia, b3, universo=(1, 2)):
    """Grava as linhas do ciclo semanal legado, retirado em 18/12/2026, para as migrações.

    Uma tentativa por emissor, como o `Ciclo.coletar` gravava com orçamento folgado: a relação
    confirmada fica em `proventos_ciclo_emissores` e nas tabelas de proventos; a recusada, sem
    coleta. Devolve o instante da coleta.
    """
    inicio = _as_of(dia)
    instante = inicio + timedelta(seconds=2)
    segunda = fechamento.ultima_segunda(dia).isoformat()
    codigos = sorted(set(universo))
    with conn:
        conn.execute(
            "INSERT INTO proventos_ciclos (segunda, origem, iniciado) VALUES (?, ?, ?)",
            (segunda, f"índice sintético de {dia}", inicio.isoformat()),
        )
    completos = 0
    for codigo in codigos:
        try:
            relacao = proventos_semanais._coletar_relacao(
                codigo, inicio, b3, lambda: instante
            )
            proventos_semanais._validar(relacao)
        except (OSError, ValueError):
            relacao = None
        with conn:
            conn.execute(
                "INSERT INTO proventos_ciclo_emissores (segunda, cd_cvm, tentativas, emissor, "
                "coleta) VALUES (?, ?, 1, ?, ?)",
                (
                    segunda,
                    codigo,
                    relacao and relacao.emissor,
                    relacao and relacao.coleta,
                ),
            )
            if relacao is not None:
                proventos_semanais._gravar_relacao(conn, codigo, relacao)
                completos += 1
    if completos == len(codigos):
        with conn:
            conn.execute(
                "UPDATE proventos_ciclos SET concluido = ? WHERE segunda = ?",
                (instante.isoformat(), segunda),
            )
    return instante.isoformat()


def _fila(conn, universo=(1,)):
    inicio = _as_of(date(2026, 12, 7))
    return proventos_semanais.Fila(
        conn, universo, inicio, B3(), relogio=lambda: inicio + timedelta(seconds=2)
    )


def test_interrupcao_reverte_carga_e_confirmacao_da_fila(conn, monkeypatch):
    """Portado do `Ciclo` (F4-P19): a confirmação e a carga entram juntas ou não entram."""
    conn.execute("PRAGMA foreign_keys = ON")
    original = b3_proventos.gravar_proventos

    def interromper(*args):
        original(*args)
        raise KeyboardInterrupt

    monkeypatch.setattr(b3_proventos, "gravar_proventos", interromper)
    with pytest.raises(KeyboardInterrupt):
        _fila(conn).coletar()
    assert not conn.in_transaction
    assert conn.execute("SELECT coleta FROM proventos_fila").fetchall() == [(None,)]
    assert conn.execute("SELECT COUNT(*) FROM proventos_coletas").fetchone() == (0,)
    monkeypatch.setattr(b3_proventos, "gravar_proventos", original)
    assert _fila(conn).coletar()["confirmados_na_fila"] == 1
    assert not conn.execute("PRAGMA foreign_key_check").fetchall()


def test_confirmacao_recusada_pelo_banco_nao_deixa_carga(conn):
    """Portado do `Ciclo` (F4-P19): falha ao gravar a confirmação desfaz a carga."""
    with conn:
        conn.execute(
            "CREATE TRIGGER rejeitar_confirmacao BEFORE UPDATE OF coleta ON proventos_fila "
            "BEGIN SELECT RAISE(ABORT, 'falha simulada'); END"
        )
    with pytest.raises(sqlite3.IntegrityError, match="falha simulada"):
        _fila(conn).coletar()
    assert conn.execute("SELECT COUNT(*) FROM proventos_coletas").fetchone() == (0,)
