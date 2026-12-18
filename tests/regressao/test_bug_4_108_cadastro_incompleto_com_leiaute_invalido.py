"""D27, BUG-4-108: cadastro incompleto e malformado ao mesmo tempo virava rejeição definitiva.

Auditoria Codex 15 (18/12/2026), F4-P11 reaberto: com `tradingName: null` e `otherCodes: {}`,
ou com `issuingCompany: ""` e `codeCVM: "ilegivel"`, a rejeição antecipada por falta de nome ou
emissor ocorria antes da conferência do código CVM e dos ISINs. Saída 0, um rejeitado e
cobertura de 100% num universo de um emissor. A conferência de todos os campos do cadastro
vem antes de qualquer rejeição; o cadastro inteiro vazio (`{}`, a resposta da B3 para quem
não tem cadastro) continua rejeição legítima.
"""

import json
import sqlite3
from contextlib import closing

import pytest

from sentinela.data.store import migracoes
from tests import test_fechamento
from tests.regressao.test_bug_4_99_coleta_proventos_separada import _ligar, _proventos
from tests.regressao.test_bug_4_101_rejeicao_definitiva_na_saude import (
    CODIGO,
    DIA,
    ISINS,
    _fila,
    _fontes,
    _recusada,
    _rejeicoes,
)
from tests.test_fechamento import _executar

conn = test_fechamento.conn

CENARIOS = [
    ({"tradingName": None, "otherCodes": {}}, ISINS),
    ({"issuingCompany": "", "codeCVM": "ilegivel"}, CODIGO),
]


@pytest.mark.parametrize(("detalhe", "motivo"), CENARIOS)
def test_falha_de_leiaute_sem_rejeicao(conn, detalhe, motivo):
    fila = _fila(conn, [1], _recusada(detalhe=detalhe))
    resumo = fila.coletar()
    assert (resumo["falhas"], resumo["rejeitados"]) == ({"1": motivo}, {})
    assert _rejeicoes(conn) == []
    assert fila.rejeitados(DIA) == (0, None)


@pytest.mark.parametrize(("detalhe", "motivo"), CENARIOS)
def test_nao_contribui_para_a_cobertura(conn, tmp_path, detalhe, motivo):
    fila = _fila(conn, [1], _recusada(detalhe=detalhe))
    resultado = _executar(conn, tmp_path, dia=DIA, fontes=_fontes(conn, fila))
    saude = resultado.saude["proventos_universo"]
    resumo = saude["resumo"]
    assert (resumo["cobertura_pct"], resumo["rejeitados_recentes"]) == (0, 0)
    assert resumo["falhas"] == {"1": motivo}
    assert saude["estado"] == "falha"


@pytest.fixture
def um_emissor(tmp_path):
    banco = tmp_path / "sentinela_store.db"
    with closing(sqlite3.connect(banco)) as nova:
        migracoes.aplicar(nova)
    indice = tmp_path / "referencia" / "indice.json"
    indice.parent.mkdir()
    indice.write_text(
        json.dumps({"registros": {"TES13": {"classe": "STOCK", "cd_cvm": 1}}})
    )
    return banco, indice, tmp_path


def _contar_rejeicoes(banco):
    with closing(sqlite3.connect(banco)) as leitura:
        return leitura.execute(
            "SELECT count(*) FROM proventos_fila WHERE rejeicao IS NOT NULL"
        ).fetchone()[0]


@pytest.mark.parametrize(("detalhe", "motivo"), CENARIOS)
def test_coleta_de_um_emissor_sai_com_2(
    um_emissor, monkeypatch, capsys, detalhe, motivo
):
    _ligar(monkeypatch, _recusada(detalhe=detalhe))
    assert _proventos(um_emissor) == 2
    saida = json.loads(capsys.readouterr().out)
    assert saida["falhas"] == {"1": motivo}
    assert saida["rejeitados"] == {}
    assert _contar_rejeicoes(um_emissor[0]) == 0


def test_cadastro_vazio_continua_rejeicao(um_emissor, monkeypatch, capsys):
    """Controle: `{}` é a resposta da B3 para quem não tem cadastro."""

    def sem_cadastro(url):
        corpo, fonte = _recusada()(url)
        return ({} if "/GetDetail/" in url else corpo), fonte

    _ligar(monkeypatch, sem_cadastro)
    assert _proventos(um_emissor) == 0
    saida = json.loads(capsys.readouterr().out)
    assert (list(saida["rejeitados"]), saida["falhas"]) == (["1"], {})
    assert _contar_rejeicoes(um_emissor[0]) == 1


def test_other_codes_objeto_em_cadastro_completo_continua_falha(conn):
    """Controle do BUG-4-103: `otherCodes: {}` com nome e emissor é falha, não rejeição."""
    fila = _fila(conn, [1], _recusada(detalhe={"otherCodes": {}}))
    resumo = fila.coletar()
    assert (resumo["falhas"], resumo["rejeitados"]) == ({"1": ISINS}, {})
    assert _rejeicoes(conn) == []
