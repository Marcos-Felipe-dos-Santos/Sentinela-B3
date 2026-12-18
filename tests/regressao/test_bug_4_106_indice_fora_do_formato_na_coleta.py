"""D27, BUG-4-106: índice com JSON válido e estrutura inválida escapava do resumo da coleta.

Auditoria Codex 14 (17/12/2026, ressalva): raiz `[]`, `registros` como lista e registro nulo
davam `AttributeError` na CLI de coleta, sem o resumo JSON. Agora saem com 2 e o motivo, sem
consultar a B3.
"""

import json
import sqlite3
from contextlib import closing
from datetime import datetime

import pytest

from sentinela.data.store import migracoes
from tests.regressao.test_bug_4_99_coleta_proventos_separada import _ligar, _proventos
from tests.regressao.test_pre_piloto_proventos import B3


@pytest.fixture
def ambiente(tmp_path):
    banco = tmp_path / "sentinela_store.db"
    with closing(sqlite3.connect(banco)) as conn:
        migracoes.aplicar(conn)
    indice = tmp_path / "referencia" / "indice.json"
    indice.parent.mkdir()
    return banco, indice, tmp_path


@pytest.mark.parametrize(
    ("conteudo", "motivo"),
    [
        ([], "índice fora do formato: a raiz não é um objeto"),
        ({"registros": []}, "índice fora do formato: `registros` não é um objeto"),
        (
            {"registros": {"TES13": None}},
            "índice fora do formato: o registro TES13 não é um objeto",
        ),
        (
            {"registros": {"TES13": {"classe": "STOCK", "cd_cvm": 1}, "TES23": []}},
            "índice fora do formato: o registro TES23 não é um objeto",
        ),
        ("texto", "índice fora do formato: a raiz não é um objeto"),
        *[
            (
                {"registros": {"TES13": {"classe": "STOCK", "cd_cvm": codigo}}},
                "índice fora do formato: o código CVM de TES13 não é inteiro",
            )
            for codigo in ([], {}, True, 1.5, 1e999, "abc", "")
        ],
    ],
)
def test_estrutura_invalida_sai_com_2_e_motivo(
    ambiente, monkeypatch, capsys, conteudo, motivo
):
    b3 = B3()
    _ligar(monkeypatch, b3)
    ambiente[1].write_text(json.dumps(conteudo))
    assert _proventos(ambiente) == 2
    saida = json.loads(capsys.readouterr().out)
    inicio, fim = (datetime.fromisoformat(saida.pop(c)) for c in ("inicio", "fim"))
    assert inicio <= fim
    assert saida == {
        "dia": inicio.date().isoformat(),
        "estado": "falhou",
        "motivo": f"ValueError: {motivo}",
    }
    assert b3.codigos == []


def test_indice_sem_registros_continua_universo_vazio(ambiente, monkeypatch, capsys):
    _ligar(monkeypatch, B3())
    ambiente[1].write_text("{}")
    assert _proventos(ambiente) == 2
    assert (
        json.loads(capsys.readouterr().out)["motivo"] == "universo de emissores vazio"
    )


def test_indice_ausente_continua_universo_vazio(ambiente, monkeypatch, capsys):
    _ligar(monkeypatch, B3())
    assert not ambiente[1].exists()
    assert _proventos(ambiente) == 2
    assert (
        json.loads(capsys.readouterr().out)["motivo"] == "universo de emissores vazio"
    )


def test_indice_vazio_continua_universo_vazio(ambiente, monkeypatch, capsys):
    _ligar(monkeypatch, B3())
    ambiente[1].write_bytes(b"")
    assert _proventos(ambiente) == 2
    assert (
        json.loads(capsys.readouterr().out)["motivo"] == "universo de emissores vazio"
    )


def test_indice_valido_segue_para_a_coleta(ambiente, monkeypatch, capsys):
    b3 = B3()
    _ligar(monkeypatch, b3)
    registros = {"TES13": {"classe": "STOCK", "cd_cvm": 1}}
    ambiente[1].write_text(json.dumps({"registros": registros}))
    assert _proventos(ambiente) == 0
    assert json.loads(capsys.readouterr().out)["confirmados_na_fila"] == 1
    assert b3.codigos == [1]


@pytest.mark.parametrize("codigo", [1, "1", " 1 ", None])
def test_codigo_cvm_inteiro_ou_nulo_passa(ambiente, monkeypatch, capsys, codigo):
    b3 = B3()
    _ligar(monkeypatch, b3)
    registros = {"TES13": {"classe": "STOCK", "cd_cvm": codigo}}
    ambiente[1].write_text(json.dumps({"registros": registros}))
    esperado = 2 if codigo is None else 0  # sem código, o universo fica vazio
    assert _proventos(ambiente) == esperado
    assert b3.codigos == ([] if codigo is None else [1])
