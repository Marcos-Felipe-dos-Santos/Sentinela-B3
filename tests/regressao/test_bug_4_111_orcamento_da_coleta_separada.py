"""D27 do BUG-4-111: a coleta separada tinha o mesmo prazo de 900 s do fechamento.

D11 de 18/12/2026: as coletas das 14h00 e 20h00 têm 1500 s e 300 requisições; o fechamento
mantém 900 s.
"""

import json
from types import SimpleNamespace

import pytest

from sentinela.cli import _fontes_reais
from sentinela.services import proventos_semanais
from tests import test_fechamento
from tests.regressao.test_bug_4_99_coleta_proventos_separada import (
    _ligar,
    _proventos,
    ambiente,  # noqa: F401 - fixture
)
from tests.regressao.test_pre_piloto_proventos import B3
from tests.test_fechamento import D, _as_of

conn = test_fechamento.conn


@pytest.fixture
def orcamentos(monkeypatch):
    vistos = []
    original = proventos_semanais.Fila

    def fila(*args, **kwargs):
        criada = original(*args, **kwargs)
        vistos.append((criada.limite_requisicoes, criada.limite_segundos))
        return criada

    monkeypatch.setattr(proventos_semanais, "Fila", fila)
    return vistos


def test_coleta_separada_tem_1500_s(ambiente, monkeypatch, orcamentos):  # noqa: F811
    _ligar(monkeypatch, B3())
    assert _proventos(ambiente) == 0
    assert orcamentos == [(300, 1500)]


def test_fechamento_mantem_900_s(conn, tmp_path, orcamentos):
    indice = tmp_path / "indice.json"
    indice.write_text(
        json.dumps({"registros": {"TES13": {"classe": "STOCK", "cd_cvm": 1}}})
    )
    args = SimpleNamespace(saida=tmp_path, brutos=tmp_path / "brutos", indice=indice)
    _fontes_reais(conn, args, D, _as_of(), [])
    assert orcamentos == [(300, 900)]
