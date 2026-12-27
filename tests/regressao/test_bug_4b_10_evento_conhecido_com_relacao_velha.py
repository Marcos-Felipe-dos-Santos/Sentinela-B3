"""BUG-4B-10: a coleta velha de proventos apagava um desdobramento que o banco já conhecia.

Revisão independente de 27/12/2026: com a relação da B3 velha ou recusada (F4B-06), o fator até o
preço voltava a 1, e Graham e Lynch saíam na base antiga (VPA 20 em vez de 4 no 1:5). A
conferência pelas ações do último documento só rodava quando o Gordon não se abstinha.
"""

import sqlite3
from contextlib import closing
from datetime import date, timedelta

import pytest
from test_bloco_bazin_historico import _pregoes
from test_eventos_societarios import COLETA, _obter

from sentinela.data import acoes_cvm, gordon_cvm
from sentinela.data import fatores_acoes_b3 as fa
from sentinela.data.janelas_fundamentais import entradas
from sentinela.data.providers import b3_proventos
from sentinela.data.store import migracoes
from sentinela.services import historico
from tests.regressao.test_bug_4b_06_graham_na_base_do_preco import (
    AS_OF,
    ISIN,
    _dados,
    _evento,
)
from tests.test_market_cvm_contratos_2c import _ind, _motor

VELHA = "relação de proventos velha"


def _com_conhecidos(*eventos, **campos):
    d = _dados(abstencao=VELHA) | campos
    d["eventos_acoes_b3"] = {
        "eventos_acoes": list(eventos),
        "isins_emissor": [ISIN],
        "coleta": AS_OF.isoformat(),
        "proveniencia": {"fonte": "B3 sintética"},
    }
    return d


def _recente(razao, ate="2026-06-30"):
    return {"razao": razao, "proveniencia": {"periodo_referencia": ate}}


def test_desdobramento_conhecido_vale_com_a_relacao_velha():
    d = _com_conhecidos(_evento(), acoes_do_documento_recente=_recente(5.0))
    r = entradas(d, AS_OF)
    assert r["graham"]["vpa"] == pytest.approx(4)
    assert r["graham"]["lpa"] == pytest.approx(0.64)
    aviso = f"evento em ações entre a DFP e o preço não conferido: {VELHA}"
    assert aviso in r["graham"]["avisos"] and aviso in r["lynch"]["avisos"]


def test_evento_conhecido_dentro_da_serie_tambem_vale():
    d = _com_conhecidos(_evento(fator="100", com="15/03/2024", approvedOn="01/03/2024"))
    for e in d["serie_cvm"]["exercicios"][3:]:
        e["acoes"], e["lucro_controladores"] = 200, 200.0 * e["lpa"]
    esperado = (1.2 / 2 + 2.3 / 2 + 3.3 / 2 + 4.2 + 5) / 5
    assert entradas(d, AS_OF)["graham"]["lpa"] == pytest.approx(esperado)


def test_oferta_de_acoes_abstem_mesmo_sem_o_gordon():
    d = _dados() | {"acoes_do_documento_recente": _recente(1.24)}
    r = entradas(d, AS_OF)
    assert r["graham"]["abstencao"] == r["lynch"]["abstencao"] == fa.MOTIVO_BASE_DO_PRECO


def test_acoes_que_nao_se_comparam_abstem():
    d = _dados() | {"acoes_do_documento_recente": _recente(None)}
    r = entradas(d, AS_OF)
    assert r["graham"]["abstencao"] == r["lynch"]["abstencao"] == fa.MOTIVO_BASE_NAO_CONFERIDA


def _composicao(on):
    return acoes_cvm.Composicao(on, 0.0, 0.0, 0.0, 0.0, "2025-12-31", "1")


@pytest.mark.parametrize(
    ("final", "ultima", "razao"),
    [
        (1000.0, 5000.0, 5.0),
        (1000.0, 1_240_000.0, 1.24),  # um em mil, outro em unidade
        (2_000_000.0, 1000.0, 0.5),
        (1000.0, 0.0, None),
    ],
)
def test_razao_nao_depende_da_escala_informada(final, ultima, razao):
    assert gordon_cvm.razao_de_acoes(_composicao(final), _composicao(ultima)) == (
        None if razao is None else pytest.approx(razao)
    )


def test_cascata_compara_as_acoes_mesmo_com_o_gordon_abstido(monkeypatch):
    ind = _ind(composicao_capital=_composicao(1000.0))
    motor = _motor(monkeypatch, ind)
    motor.cvm.gordon_do_documento = lambda *a: {"abstencao": "DVA indisponível"}
    ultima = _composicao(5000.0)
    prov = {"periodo_referencia": "2026-06-30"}
    motor.cvm.composicao_mais_recente = lambda *a: {"composicao": ultima, "proveniencia": prov}
    dados = {"cd_cvm": 9999, "preco_atual": 20.0, "especie": "ON", "classe_ativo": "STOCK"}
    motor._buscar_cvm("TSTA3", dados)
    assert dados["acoes_do_documento_recente"] == {
        "razao": pytest.approx(5), "proveniencia": prov, "motivo": None,
    }  # fmt: skip


@pytest.fixture
def conn(tmp_path):
    with closing(sqlite3.connect(":memory:")) as conexao:
        migracoes.aplicar(conexao)
        relacao = b3_proventos.coletar(8133, COLETA, _obter())
        b3_proventos.gravar_proventos(conexao, relacao, 8133)
        b3_proventos.gravar_eventos(conexao, relacao, 8133)
        _pregoes(conexao, tmp_path, ["20260701", "20261020"])
        yield conexao


def test_banco_devolve_os_eventos_com_a_relacao_velha(conn):
    dia = COLETA.date() + timedelta(days=60)
    lida = {"ticker": "LREN4", "cd_cvm": 8133}  # a fixture prova a PN pelo pregão
    assert "não cobre a janela" in b3_proventos.relacao_ate(conn, "LREN", dia, **lida)["abstencao"]
    bloco = b3_proventos.eventos_conhecidos(conn, "LREN", dia, **lida, cnpj=None)
    rotulos = {e["label"] for e in bloco["eventos_acoes"]}
    assert {"DESDOBRAMENTO", "BONIFICACAO"} <= rotulos and bloco["isins_emissor"]


def test_banco_nao_devolve_evento_futuro_nem_de_outro_emissor(conn):
    # A bonificação de 10% foi aprovada em 11/12/2024.
    campos = {"ticker": "LREN3", "cnpj": None}
    antes = b3_proventos.eventos_conhecidos(
        conn, "LREN", date(2024, 12, 11), cd_cvm=8133, **campos
    )
    assert "11/12/2024" not in {e["approvedOn"] for e in antes["eventos_acoes"]}
    dia = date(2026, 12, 1)
    assert b3_proventos.eventos_conhecidos(conn, "LREN", dia, cd_cvm=9999, **campos) is None
    assert b3_proventos.eventos_conhecidos(conn, "LREN", dia, cd_cvm=None, **campos) is None


@pytest.mark.parametrize("modelo", ["empresa", "banco"])
def test_motor_do_fechamento_entrega_os_eventos_conhecidos(conn, modelo):
    motor = historico.MotorHistorico.__new__(historico.MotorHistorico)
    motor.conn, motor.dia = conn, COLETA.date() + timedelta(days=60)
    dados = {
        "classe_ativo": "STOCK", "modelo_bpp": modelo, "cd_cvm": 8133,
        "fonte_preco": historico.FONTE_PRECO, "fechamentos_brutos": {"2026-12-01": 20.0},
    }  # fmt: skip
    motor._buscar_proventos_b3("LREN3", dados)
    assert set(dados["proventos_b3"]) == {"abstencao"}
    assert dados["eventos_acoes_b3"]["eventos_acoes"]
