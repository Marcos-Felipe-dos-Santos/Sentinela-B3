"""BUG-4-42 (F4-C30; auditoria Codex 6; ficha F4-D01b, C2): unit legada sem ISIN da componente.

O F4-C21 (BUG-4-38) refaz a conferência também sobre a coleta válida quando o código CVM foi
conferido: a espécie analisada e as componentes exigidas da unit precisam de ISIN da companhia
no GetDetail. Mas `_identidade_com_o_pregao` volta antes dessa conferência quando a coleta não
tem complemento guardado (coleta anterior à migração 011): a unit cuja composição exige uma PN
sem ISIN da companhia passava na coleta legada e abstinha na coleta com complemento.

Regra (decisão do Marcos de 03/12/2026, auditoria Codex 6): na coleta válida sem complemento
guardado, a unit com componente exigida sem ISIN próprio abstém, com o mesmo motivo da coleta
com complemento; a unit com as componentes provadas continua passando. A coleta legada é
simulada sobre os produtores reais (`coletar`, `gravar_proventos`, COTAHIST e `proventos_ate`):
o complemento guardado é retirado depois da gravação.
"""

from datetime import date

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    CD_CVM,
    COLETA,
    ON,
    PN,
    UNIT,
    _complemento,
    _cotahist,
    _obter,
    _registros,
    conn,  # noqa: F401
)
from regressao.test_bug_4_38_especie_analisada_sem_isin_em_coleta_valida import (
    IDENTIDADE_COLETA,
    _ler,
)
from test_b3_identidade_emissor import IDENTIDADE

from sentinela.data.providers import b3_proventos

SEM_PN = f"{IDENTIDADE_COLETA}: {IDENTIDADE}: espécie PN analisada sem ISIN da companhia no GetDetail"


class _Legada:
    """Conexão que apaga o complemento logo depois da gravação (coleta anterior à 011)."""

    def __init__(self, conn):  # noqa: F811
        self._conn = conn

    def __getattr__(self, nome):
        return getattr(self._conn, nome)

    def execute(self, sql, *args):
        cursor = self._conn.execute(sql, *args)
        if sql.startswith("INSERT INTO proventos_complemento"):
            self._conn.execute(
                "DROP TRIGGER IF EXISTS proventos_complemento_sem_delete"
            )
            self._conn.execute("DELETE FROM proventos_complemento")
        return cursor


def _unit(conn, tmp_path, isins, legada):  # noqa: F811
    registros = [r for r in _registros() if r["typeStock"] != "PN" or PN in isins]
    complemento = [e for e in _complemento() if e["isinCode"] in isins]
    banco = _Legada(conn) if legada else conn
    lidos = _ler(
        banco,
        tmp_path,
        (registros, complemento, isins),
        "TAEE11",
        UNIT,
        acoes_por_unit={"ON": 1, "PN": 2},
    )
    guardados = conn.execute("SELECT COUNT(*) FROM proventos_complemento").fetchone()[0]
    assert guardados == (0 if legada else 1)
    return lidos


def test_unit_legada_com_componente_sem_isin_abstem(conn, tmp_path):  # noqa: F811
    assert _unit(conn, tmp_path, (ON, UNIT), legada=True) == {"abstencao": SEM_PN}


def test_unit_com_complemento_e_componente_sem_isin_abstem(conn, tmp_path):  # noqa: F811
    assert _unit(conn, tmp_path, (ON, UNIT), legada=False) == {"abstencao": SEM_PN}


@pytest.mark.parametrize("legada", [True, False], ids=["legada", "com-complemento"])
def test_unit_com_componentes_provadas_passa(conn, tmp_path, legada):  # noqa: F811
    lidos = _unit(conn, tmp_path, (ON, PN, UNIT), legada=legada)
    assert "abstencao" not in lidos, lidos
    assert {p["especie"] for p in lidos["proventos"]} == {"ON", "PN", "UNT"}


def test_legada_sem_composicao_segue_a_regra_de_base(conn, tmp_path):  # noqa: F811
    """Sem composição documentada não há componente exigida: vale a coleta (como antes)."""
    registros = [r for r in _registros() if r["typeStock"] != "PN"]
    complemento = [e for e in _complemento() if e["isinCode"] != PN]
    lidos = _ler(
        _Legada(conn), tmp_path, (registros, complemento, (ON, UNIT)), "TAEE11", UNIT
    )
    assert "abstencao" not in lidos, lidos
    assert b3_proventos.MOTIVO_COMPLEMENTO_NAO_GUARDADO not in str(lidos)


def test_legada_reprovada_mantem_o_motivo_gravado(conn, tmp_path):  # noqa: F811
    """Coleta legada reprovada (a linha PN da relação sem ISIN no GetDetail): fica o motivo
    gravado na coleta, sem trocar pelo da espécie exigida da unit."""
    registros = _registros()  # com a linha PN
    complemento = [e for e in _complemento() if e["isinCode"] != PN]
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter(registros, complemento, isins=(ON, UNIT)),
        relogio=lambda: COLETA,
    )
    assert relacao.identidade is not None
    banco = _Legada(conn)
    b3_proventos.gravar_proventos(banco, relacao, CD_CVM)
    _cotahist(conn, tmp_path)
    lidos = b3_proventos.proventos_ate(
        conn,
        "TAEE",
        date(2026, 11, 2),
        por_publicacao=True,
        ticker="TAEE11",
        cd_cvm=CD_CVM,
        acoes_por_unit={"ON": 1, "PN": 2},
    )
    assert lidos == {"abstencao": f"{IDENTIDADE_COLETA}: {relacao.identidade}"}
