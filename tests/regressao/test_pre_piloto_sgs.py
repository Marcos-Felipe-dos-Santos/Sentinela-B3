"""O fechamento recupera falhas transitórias do SGS sem avançar cobertura fictícia."""

from datetime import UTC, date, datetime

import pytest
import requests

from sentinela.data.providers import macro, sgs_fechamento
from tests import test_fechamento

conn = test_fechamento.conn

COLETA = datetime(2026, 12, 11, 10, tzinfo=UTC)


def test_502_seguido_de_200(conn, monkeypatch, tmp_path):
    chamadas = []

    def get(url, **kwargs):
        chamadas.append(url)
        resposta = requests.Response()
        resposta.status_code = 502 if len(chamadas) == 1 else 200
        resposta._content = b'[{"data":"09/12/2026","valor":"0.05"}]'
        resposta.url = url
        return resposta

    monkeypatch.setattr(macro.requests, "get", get)
    monkeypatch.setitem(macro.macro_por_data.INICIO_SERIE, 12, date(2026, 12, 9))
    provedor = macro.MacroProvider(tmp_path, atualizar=True)
    monkeypatch.setattr(sgs_fechamento, "sleep", lambda _: None)
    sgs_fechamento.atualizar(conn, provedor, 12, date(2026, 12, 9), COLETA)
    assert len(chamadas) == 2
    assert conn.execute("SELECT data FROM benchmarks").fetchall() == [("2026-12-09",)]


@pytest.mark.parametrize(("falha", "tentativas"), [(502, 3), (404, 1), ("timeout", 3)])
def test_falha_sgs_nao_avanca_cobertura(conn, monkeypatch, tmp_path, falha, tentativas):
    chamadas = []
    esperas = []

    def get(url, *, timeout):
        chamadas.append(timeout)
        if falha == "timeout":
            raise requests.Timeout("teste")
        resposta = requests.Response()
        resposta.status_code = falha
        resposta.url = url
        return resposta

    monkeypatch.setattr(macro.requests, "get", get)
    monkeypatch.setattr(sgs_fechamento, "sleep", esperas.append)
    monkeypatch.setattr(sgs_fechamento, "uniform", lambda *_: 0.25)
    provedor = macro.MacroProvider(tmp_path, atualizar=True)
    with pytest.raises(requests.RequestException):
        sgs_fechamento.atualizar(conn, provedor, 12, date(2026, 12, 9), COLETA)
    assert chamadas == [15] * tentativas
    assert esperas == ([1.25, 2.25] if tentativas == 3 else [])
    assert conn.execute("SELECT COUNT(*) FROM benchmarks").fetchone() == (0,)
    assert conn.execute("SELECT COUNT(*) FROM sgs_janelas").fetchone() == (0,)
    assert conn.execute("SELECT COUNT(*) FROM sgs_revisoes").fetchone() == (0,)


def test_selic_historico_incremental_lacuna_e_revisao(conn, monkeypatch, tmp_path):
    import hashlib
    import json
    from datetime import timedelta
    from urllib.parse import parse_qs, urlsplit

    chamadas = []
    inicio = date(2014, 12, 1)

    def get(url, **kwargs):
        parametros = parse_qs(urlsplit(url).query)
        de, ate = [
            macro.macro_por_data.data_sgs(parametros[chave][0])
            for chave in ("dataInicial", "dataFinal")
        ]
        chamadas.append((de, ate))
        assert (ate - de).days <= 3660
        resposta = requests.Response()
        resposta.status_code = 200
        resposta._content = json.dumps([
            {"data": (de + timedelta(days=i)).strftime("%d/%m/%Y"), "valor": "12.0"}
            for i in range((ate - de).days + 1)
            if de == ate or de + timedelta(days=i) != date(2025, 5, 1)
        ]).encode()
        resposta.url = url
        return resposta

    monkeypatch.setattr(macro.requests, "get", get)
    monkeypatch.setitem(macro.macro_por_data.INICIO_SERIE, 432, inicio)
    provedor = macro.MacroProvider(tmp_path, atualizar=True)

    def atualizar(instante):
        fim = instante.date() - timedelta(days=1)
        return sgs_fechamento.atualizar(
            conn, provedor, 432, fim, instante, relogio=lambda: instante + timedelta(seconds=1)
        )

    assert atualizar(COLETA)["revisao_historica"]
    assert len(chamadas) == 3
    assert conn.execute("SELECT MIN(data), MAX(data) FROM series_macro").fetchone() == (
        inicio.isoformat(), "2026-12-10"
    )
    fonte, instante, resumo = conn.execute(
        "SELECT fonte, coleta, hash_sha256 FROM sgs_janelas WHERE fim = ?", ("2026-12-10",)
    ).fetchone()
    assert instante == COLETA.replace(second=1).isoformat()
    assert resumo == hashlib.sha256(get(fonte)._content).hexdigest()

    chamadas.clear()
    assert not atualizar(COLETA + timedelta(days=1))["revisao_historica"]
    assert chamadas == [(date(2026, 11, 12), date(2026, 12, 11)),
                        (date(2025, 5, 1), date(2025, 5, 1))]
    chamadas.clear()
    atualizar(COLETA + timedelta(days=2))
    assert chamadas == [(date(2026, 11, 13), date(2026, 12, 12))]
    assert atualizar(COLETA.replace(year=2027, month=1))["revisao_historica"]
    assert conn.execute("SELECT mes FROM sgs_revisoes ORDER BY mes").fetchall() == [
        ("2026-12",), ("2027-01",)
    ]
