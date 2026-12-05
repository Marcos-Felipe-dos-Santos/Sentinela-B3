"""BUG-4-55 (auditoria Codex 11, bloqueador do F4-D14; F4-C46).

`CVMProvider._abertura_individual`, a prova de abertura do ROE da cascata (D5, ficha de bancos),
filtrava o BPA individual pelo documento e pelo `PENÚLTIMO`, mas aceitava qualquer
`DT_FIM_EXERC`: um zero no saldo de 31/12/2022 provava a abertura da DFP de 31/12/2024, cuja
abertura é 31/12/2023. O Gordon e o PL inicial já exigiam a data. A data errada mantém lucro e PL
de fechamento e abstém o ROE; a data certa libera.

DFP no leiaute oficial pelo produtor histórico, com as linhas da BRAP3 da ficha F4-D01d (ver
`tests/test_demonstracoes_individuais.py`).
"""

import sqlite3
from contextlib import closing

import pytest
from test_demonstracoes_individuais import (
    D_EMPRESA,
    EMPRESA,
    LUCRO_EMPRESA,
    PL_EMPRESA,
    _exercicio,
    _linhas_empresa,
    _provedor,
)

from sentinela.data import individuais


def _com_bpa_de_abertura_em(fim):
    return [
        (d, o, i, fim if (d, o) == ("BPA_ind", "PENÚLTIMO") else f, c, n, v)
        for d, o, i, f, c, n, v in _linhas_empresa()
    ]


def _ind(tmp_path, linhas):
    with closing(sqlite3.connect(":memory:")) as conn:
        provedor = _provedor(conn, tmp_path, EMPRESA, linhas, D_EMPRESA)
        return _exercicio(provedor, EMPRESA, D_EMPRESA)


def test_bpa_de_abertura_de_outra_data_abstem_o_roe(tmp_path):
    ind = _ind(tmp_path, _com_bpa_de_abertura_em("2022-12-31"))

    assert ind["roe"] is None
    assert ind["roe_motivo"] == individuais.MOTIVO_ABERTURA_NAO_DEMONSTRADA
    assert ind["pl_controladores"] == PL_EMPRESA  # o fechamento continua
    assert ind["lucro_controladores"] == LUCRO_EMPRESA


def test_bpa_de_abertura_na_data_certa_libera_o_roe(tmp_path):
    ind = _ind(tmp_path, _com_bpa_de_abertura_em("2023-12-31"))

    assert ind["roe"] == pytest.approx(LUCRO_EMPRESA / PL_EMPRESA)
    assert ind["roe_motivo"] is None
