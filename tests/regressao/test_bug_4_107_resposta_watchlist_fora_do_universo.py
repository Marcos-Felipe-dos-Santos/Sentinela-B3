"""D27, BUG-4-107: resposta definitiva só da watchlist fora do universo saía como falha.

Auditoria Codex 14 (17/12/2026, ressalva): a coleta separada comparava só as últimas respostas
dos emissores do universo. A confirmação ou a rejeição de um emissor da watchlist fora do
universo era gravada, mas a coleta saía com 2 (`sem_confirmacao`). Agora sai com 0, com o
denominador do universo preservado.
"""

import json
import sqlite3
from contextlib import closing

import pytest
from requests.exceptions import ReadTimeout

from sentinela.data.store import migracoes
from tests.regressao.test_bug_4_99_coleta_proventos_separada import _ligar, _proventos
from tests.regressao.test_bug_4_101_rejeicao_definitiva_na_saude import B3Mista

UNIVERSO = (1, 2)
FORA = 9  # BDR: entra na watchlist, não no universo de ações e units


@pytest.fixture
def ambiente(tmp_path):
    banco = tmp_path / "sentinela_store.db"
    with closing(sqlite3.connect(banco)) as conn:
        migracoes.aplicar(conn)
    indice = tmp_path / "referencia" / "indice.json"
    indice.parent.mkdir()
    registros = {f"TES{i}3": {"classe": "STOCK", "cd_cvm": i} for i in UNIVERSO}
    registros["TESX34"] = {"classe": "BDR", "cd_cvm": FORA}
    indice.write_text(json.dumps({"registros": registros}))
    lista = tmp_path / "watchlist.txt"
    lista.write_text("TESX34\n")
    return banco, indice, tmp_path


def _sem_universo(**opcoes):
    erros = {c: ReadTimeout("simulado") for c in UNIVERSO}
    return B3Mista(erros=erros | opcoes.pop("erros", {}), **opcoes)


def _coleta(ambiente):
    return _proventos(ambiente, "--watchlist", str(ambiente[2] / "watchlist.txt"))


@pytest.mark.parametrize(
    ("b3", "coleta", "rejeicao"),
    [
        (_sem_universo(), True, False),
        (_sem_universo(sem_cadastro=[FORA]), False, True),
    ],
)
def test_resposta_so_da_watchlist_fora_do_universo_sai_com_0(
    ambiente, monkeypatch, capsys, b3, coleta, rejeicao
):
    _ligar(monkeypatch, b3)
    assert _coleta(ambiente) == 0
    saida = json.loads(capsys.readouterr().out)
    assert saida["estado"] == "concluida"
    assert (saida["emissores"], saida["cobertura_pct"]) == (2, 0)
    assert (saida["confirmados_recentes"], saida["rejeitados_recentes"]) == (0, 0)
    with closing(sqlite3.connect(ambiente[0])) as conn:
        linha = conn.execute(
            "SELECT coleta IS NOT NULL, rejeicao IS NOT NULL FROM proventos_fila "
            "WHERE cd_cvm = ?",
            (FORA,),
        ).fetchone()
    assert linha == (coleta, rejeicao)


def test_sem_resposta_nenhuma_continua_saindo_com_2(ambiente, monkeypatch, capsys):
    _ligar(monkeypatch, _sem_universo(erros={FORA: ReadTimeout("simulado")}))
    assert _coleta(ambiente) == 2
    assert json.loads(capsys.readouterr().out)["estado"] == "sem_confirmacao"


def test_resposta_antiga_da_watchlist_nao_conta_de_novo(ambiente, monkeypatch, capsys):
    _ligar(monkeypatch, _sem_universo())
    assert _coleta(ambiente) == 0
    capsys.readouterr()
    _ligar(monkeypatch, _sem_universo(erros={FORA: ReadTimeout("simulado")}))
    assert _coleta(ambiente) == 2
    assert json.loads(capsys.readouterr().out)["estado"] == "sem_confirmacao"
