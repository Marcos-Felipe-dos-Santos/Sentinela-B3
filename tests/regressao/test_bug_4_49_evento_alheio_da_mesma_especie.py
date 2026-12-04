"""BUG-4-49 (auditoria Codex 8, ressalva do F4-C36; decisão (c) do Marcos de 04/12/2026).

O F4-C36 (BUG-4-46) passou a abster o retorno quando um evento em ações da mesma espécie do
ticker aparece sob outro ISIN sem vínculo oficial. A guarda comparava só ISIN e espécie: em raiz
reciclada, `eventos_ate` lê pela raiz e traz também o evento declarado exclusivamente pelo outro
emissor (outro código CVM), que derrubava um retorno antes calculável.
Regra: o evento declarado só por outro emissor da mesma raiz (pelo `cd_cvm`/`cd_cvms`) preserva
o retorno do controle sem evento; a declaração da própria companhia sob o ISIN novo sem vínculo
oficial continua abstendo (BUG-4-46). Sem código declarante, o evento continua abstendo.
"""

import sqlite3
from contextlib import closing

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import conn  # noqa: F401
from regressao.test_bug_4_46_evento_da_raiz_ligada_no_retorno import (
    BONIFICACAO,
    _EventosTrocados,
    _retorno,
)

from backtesting.backtest_pit import MOTIVO_EVENTO_SOB_OUTRO_ISIN
from sentinela.data.store import migracoes

ALHEIO = BONIFICACAO | {"cd_cvm": "99999", "data_ex": "2025-04-15"}
PROPRIO = BONIFICACAO | {"data_ex": "2025-04-15"}


def _controle(tmp_path):
    """O retorno do controle sem evento, num banco próprio."""
    pasta = tmp_path / "controle"
    pasta.mkdir()
    with closing(sqlite3.connect(":memory:")) as outro:
        migracoes.aplicar(outro)
        retorno, _ = _retorno(
            outro, pasta, com_evento=False,
            provedor=_EventosTrocados({"eventos": [], "sem_prova": []}),
        )  # fmt: skip
    assert retorno["retorno"] is not None
    return retorno["retorno"]


@pytest.mark.parametrize(
    "eventos",
    [
        {"eventos": [ALHEIO], "sem_prova": []},
        {
            "eventos": [ALHEIO | {"cd_cvm": None, "cd_cvms": ["99999", "77777"]}],
            "sem_prova": [],
        },
        {"eventos": [ALHEIO | {"data_ex": None}], "sem_prova": []},
        {"eventos": [], "sem_prova": [ALHEIO]},
    ],
    ids=["data-ex", "cd-cvms", "sem-data-ex", "sem-prova"],
)
def test_evento_so_de_outro_emissor_preserva_o_retorno(conn, tmp_path, eventos):  # noqa: F811
    controle = _controle(tmp_path)
    retorno, evidencia = _retorno(
        conn, tmp_path, com_evento=False, provedor=_EventosTrocados(eventos)
    )

    assert retorno.get("abstencao") is None, (retorno, evidencia)
    assert retorno["retorno"] == pytest.approx(controle)


@pytest.mark.parametrize(
    "evento",
    [
        PROPRIO,
        PROPRIO | {"cd_cvm": "018821"},  # zero à esquerda: o mesmo emissor
        PROPRIO | {"cd_cvm": None, "cd_cvms": ["99999", "18821"]},
        PROPRIO | {"cd_cvm": None},  # sem declarante: não se prova alheio
    ],
    ids=["proprio", "zero-a-esquerda", "entre-os-declarantes", "sem-declarante"],
)
def test_declaracao_da_propria_companhia_ou_sem_declarante_continua_abstendo(
    conn,  # noqa: F811
    tmp_path,
    evento,
):
    retorno, _ = _retorno(
        conn, tmp_path, com_evento=False,
        provedor=_EventosTrocados({"eventos": [evento], "sem_prova": []}),
    )  # fmt: skip

    assert retorno["retorno"] is None
    assert retorno["abstencao"] == MOTIVO_EVENTO_SOB_OUTRO_ISIN
