"""D27, D1 de 16/12: uma segunda-feira perdida não apaga a confirmação anterior."""

import json
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest
from requests.exceptions import ReadTimeout

from scripts.backfill_fase3 import Backfill
from sentinela.cli import _fontes_reais
from sentinela.data.providers import b3_proventos
from sentinela.data.store import migracoes
from sentinela.services import fechamento, proventos_semanais
from tests import test_fechamento
from tests.regressao.test_pre_piloto_proventos import B3, _ciclo
from tests.test_fechamento import _as_of, _executar

conn = test_fechamento.conn


def test_semana_muda_sem_perder_cobertura(conn, tmp_path, monkeypatch):
    indice = tmp_path / "indice.json"
    indice.write_text(
        json.dumps(
            {
                "registros": {
                    f"TES{i}3": {"classe": "STOCK", "cd_cvm": i} for i in range(1, 11)
                }
            }
        )
    )
    args = SimpleNamespace(saida=tmp_path, brutos=tmp_path / "brutos", indice=indice)
    sexta = date(2026, 12, 11)
    terca = date(2026, 12, 15)
    coletar = b3_proventos.coletar

    def com_relogio(codigo, inicio, obter, *, relogio):
        return coletar(
            codigo, inicio, obter, relogio=lambda: inicio + timedelta(seconds=2)
        )

    monkeypatch.setattr(b3_proventos, "coletar", com_relogio)
    for dia, b3 in ((sexta, B3()), (terca, B3(fora=range(1, 11)))):
        monkeypatch.setattr(
            Backfill, "_obter_pausado", lambda self, url, b3=b3: b3(url)
        )
        fontes = _fontes_reais(conn, args, dia, _as_of(dia), [])
        resultado = _executar(
            conn,
            tmp_path,
            dia=dia,
            fontes=[fonte for fonte in fontes if fonte.nome == "proventos_universo"],
        )
    saude = resultado.saude["proventos_universo"]
    assert saude["estado"] == "ok"
    assert saude["resumo"]["cobertura_pct"] == 100
    assert [i["origem"] for i in resultado.avisos if i["tipo"] == "fonte"] == [
        "proventos_universo"
    ]


@pytest.mark.parametrize(
    ("confirmados", "estado", "nivel"),
    [
        (0, "falha", "incidente"),
        (74, "falha", "incidente"),
        (75, "atrasada", "aviso"),
        (89, "atrasada", "aviso"),
        (90, "ok", None),
        (100, "ok", None),
    ],
)
def test_limiares_exatos(confirmados, estado, nivel):
    dia = date(2026, 12, 14)
    fonte = fechamento.Fonte(
        "proventos_universo",
        dict,
        lambda _: True,
        lambda _: None,
        lambda d: d,
        14,
        cobertura_emissores=lambda _: (confirmados, 100, None),
    )
    registro = {}
    ocorrencias = fechamento._saude_proventos(fonte, dia, registro, None)
    assert registro["estado"] == estado
    assert registro["resumo"]["cobertura_pct"] == confirmados
    assert [i["nivel"] for i in ocorrencias] == ([nivel] if nivel else [])


def test_migra_ambos_os_ciclos_preservando_tentativas_e_confirmacao(tmp_path):
    import sqlite3
    from contextlib import closing
    from shutil import copyfile

    dire = tmp_path / "migracoes"
    dire.mkdir()
    for versao, arquivo in migracoes.listar():
        if versao <= 17:
            copyfile(arquivo, dire / arquivo.name)
    with closing(sqlite3.connect(":memory:")) as banco:
        banco.execute("PRAGMA foreign_keys = ON")
        migracoes.aplicar(banco, dire)
        primeira = _ciclo(banco, date(2026, 12, 7), B3(fora=(2,)))
        segunda = _ciclo(banco, date(2026, 12, 14), B3(fora=(2,)), universo=(1, 2, 3))
        for ciclo in (primeira, segunda):
            with pytest.raises(RuntimeError, match="B3 indisponível"):
                ciclo.coletar()
        fonte_1 = segunda.relogio().isoformat()
        assert 18 in migracoes.aplicar(banco)
        assert banco.execute("PRAGMA foreign_key_check").fetchall() == []
        assert banco.execute(
            "SELECT cd_cvm, tentativas, coleta FROM proventos_fila ORDER BY cd_cvm"
        ).fetchall() == [(1, 2, fonte_1), (2, 2, None), (3, 1, fonte_1)]


def test_ordem_prioridade_orcamento_e_corte(conn):
    sexta = date(2026, 12, 11)
    hoje = date(2026, 12, 15)
    fila = proventos_semanais.Fila(
        conn,
        [2],
        _as_of(sexta),
        B3(),
        relogio=lambda: _as_of(sexta),
    )
    assert fila.coletar()["requisicoes"] == 3
    b3 = B3()
    fila = proventos_semanais.Fila(
        conn,
        [1, 2, 3],
        _as_of(hoje),
        b3,
        limite_requisicoes=9,
        relogio=lambda: _as_of(hoje),
    )
    assert fila.watchlist([3]) == {"emissores": 1}
    assert fila.coletar() == {
        "confirmados_na_fila": 2,
        "requisicoes": 9,
        "rejeitados": {},
        "falhas": {},
    }
    assert b3.codigos == [3, 1, 2]
    assert b3_proventos.proventos_ate(conn, "TES1", hoje)["abstencao"] == (
        b3_proventos.MOTIVO_PROVENTO_SEM_COLETA
    )
    recentes, total, ultima = fila.cobertura(hoje)
    assert (recentes, total, datetime.fromisoformat(ultima)) == (3, 3, _as_of(hoje))


def test_limite_timeout_ordenacao_dos_nunca_confirmados(conn):
    chamadas = []

    def timeout(url):
        chamadas.append(url)
        raise ReadTimeout("simulado")

    inicio = _as_of()
    fila = proventos_semanais.Fila(conn, [1, 2, 3, 4, 5], inicio, timeout)
    resumo = fila.coletar()
    assert set(resumo["falhas"]) == {"1", "2", "3"}
    assert resumo["requisicoes"] == len(chamadas) == 3
    b3 = B3()
    nova = proventos_semanais.Fila(conn, [1, 2, 3, 4, 5], inicio, b3)
    assert nova.coletar()["confirmados_na_fila"] == 5
    assert b3.codigos == [4, 5, 1, 2, 3]


def test_watchlist_compartilha_limite_e_b3_fora_vira_aviso(conn, tmp_path):
    dia = date(2026, 12, 11)
    b3 = B3()
    fila = proventos_semanais.Fila(
        conn,
        range(1, 11),
        _as_of(dia),
        b3,
        relogio=lambda: _as_of(dia),
        limite_requisicoes=30,
    )
    assert fila.watchlist([10]) == {"emissores": 1}
    assert fila.coletar()["requisicoes"] == 30
    assert b3.codigos == [10, *range(1, 10)]

    def timeout(_url):
        raise ReadTimeout("simulado")

    dia = date(2026, 12, 14)
    fila = proventos_semanais.Fila(conn, range(1, 11), _as_of(dia), timeout)
    fontes = fechamento.fontes_padrao(
        conn,
        backfill=None,
        provedor_macro=None,
        obter_indice=lambda: None,
        dia=dia,
        coleta=fila.inicio,
        universo_cvm=fila.universo,
        watchlist_cvm=[8, 9, 10],
        fila_proventos=fila,
    )
    resultado = _executar(
        conn,
        tmp_path,
        dia=dia,
        fontes=[fonte for fonte in fontes if fonte.nome.startswith("proventos_")],
    )
    assert resultado.estado == "concluido"
    assert resultado.saude["proventos_universo"]["resumo"]["requisicoes"] == 3
    assert {(a["origem"], a["nivel"]) for a in resultado.avisos} == {
        ("proventos_watchlist", "aviso"),
    }


def test_confirma_velhice_e_nao_ultrapassa_prazo(conn, monkeypatch):
    dia = date(2026, 12, 15)
    b3 = B3()
    for codigo, idade in ((1, 15), (2, 14), (3, -1)):
        inicio = _as_of(dia - timedelta(days=idade))
        fila = proventos_semanais.Fila(
            conn, [codigo], inicio, b3, relogio=lambda inicio=inicio: inicio
        )
        assert fila.coletar()["confirmados_na_fila"] == 1
    fila = proventos_semanais.Fila(conn, [1, 2, 3], _as_of(dia), b3)
    assert fila.cobertura(dia)[:2] == (1, 3)

    instantes = iter((0, 0, 0, 900, 900))
    monkeypatch.setattr(proventos_semanais, "monotonic", lambda: next(instantes))
    fila = proventos_semanais.Fila(conn, [4], _as_of(dia), b3)
    assert fila.coletar() == {
        "confirmados_na_fila": 0,
        "requisicoes": 1,
        "rejeitados": {},
        "falhas": {"4": "TimeoutError: orçamento de proventos esgotado"},
    }


@pytest.mark.parametrize("total", [0, 10])
def test_saude_preserva_metadados_e_motivo_de_transporte(total):
    dia = date(2026, 12, 15)
    observado = _as_of(dia).isoformat()
    fonte = fechamento.Fonte(
        "proventos_universo",
        dict,
        lambda _: True,
        lambda _: dia,
        lambda d: d,
        14,
        cobertura_emissores=lambda _: (total, total, observado if total else None),
    )
    registro = {"motivo": "ReadTimeout: simulado"}
    (aviso,) = fechamento._saude_proventos(fonte, dia, registro, dia)
    assert registro == {
        "estado": "ok" if total else "falha",
        "ultima_coleta_ok": observado if total else None,
        "esperada": "2026-12-15",
        "atraso": None,
        "ultima_data_coberta": "2026-12-15",
        "tolerancia": 14,
        "resumo": {
            "confirmados_recentes": total,
            "emissores": total,
            "cobertura_pct": 100.0 if total else 0,
        },
        "motivo": f"{total}/{total} emissores confirmados nos últimos 14 dias. ReadTimeout: simulado",
    }
    assert aviso == {
        "nivel": "aviso" if total else "incidente",
        "tipo": "fonte",
        "origem": "proventos_universo",
        "motivo": registro["motivo"],
    }


def test_watchlist_preserva_motivos_e_nao_duplica_tentativa(conn):
    inicio = _as_of()
    b3 = B3(fora=(1,))
    fila = proventos_semanais.Fila(conn, [1, 2], inicio, b3, limite_requisicoes=1)
    with pytest.raises(RuntimeError) as erro:
        fila.watchlist([1, 2, 3])
    assert str(erro.value) == (
        "3 de 3 emissores: {'1': 'OSError: B3 indisponível', "
        "'2': 'limite da coleta de proventos atingido', '3': 'limite da coleta de proventos atingido'}"
    )
    assert fila._pendentes() == [2]
    assert fila.coletar()["requisicoes"] == 1
    assert b3.codigos == [1]


def test_cobertura_usa_meia_noite_de_sao_paulo(conn):
    dia = date(2026, 12, 15)
    b3 = B3()
    for codigo, momento in (
        (1, _as_of(dia - timedelta(days=14), 0) - timedelta(minutes=1)),
        (2, _as_of(dia, 23)),
    ):
        fila = proventos_semanais.Fila(
            conn, [codigo], momento, b3, relogio=lambda momento=momento: momento
        )
        fila.coletar()
    fila = proventos_semanais.Fila(conn, [1, 2], _as_of(dia), b3)
    assert fila.cobertura(dia)[:2] == (1, 2)


def test_pagina_malformada_falha_so_no_emissor(conn):
    b3 = B3()

    def obter(url):
        corpo, fonte = b3(url)
        if b3.codigos == [1] and "GetListedCashDividends" in url:
            return {"results": [], "page": [1]}, fonte
        return corpo, fonte

    instante = _as_of()
    fila = proventos_semanais.Fila(
        conn, [1, 2], instante, obter, relogio=lambda: instante
    )
    resumo = fila.coletar()
    assert resumo["confirmados_na_fila"] == 1
    assert resumo["falhas"]["1"].startswith("AttributeError:")
    assert b3.codigos == [1, 2]
