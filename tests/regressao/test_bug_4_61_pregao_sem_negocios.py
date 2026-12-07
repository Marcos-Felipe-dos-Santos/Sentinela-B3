"""BUG-4-61 (F4-C52): o mercado à vista precisa ter negócio para provar pregão."""

import sqlite3
import zipfile
from contextlib import closing
from datetime import date

import pytest
from test_calendario_proventos import COLETA, _cabecalho
from test_cotahist import _linha

from sentinela.data import fii_elegibilidade as fe
from sentinela.data import proventos_b3 as pb
from sentinela.data.providers import b3_cotahist
from sentinela.data.store import migracoes

INICIO = date(2026, 11, 10)
FIM = date(2026, 11, 12)
D = date(2026, 11, 13)


@pytest.mark.parametrize("negocios", [0, 1])
@pytest.mark.parametrize("dia", [None, D], ids=["sem-corte", "historico"])
def test_so_dia_com_negocio_de_outro_ativo_exige_fechamento_do_fundo(
    tmp_path, dia, negocios
):
    arquivo = tmp_path / "COTAHIST_A2026.ZIP"
    linhas = [
        _cabecalho(2026, FIM),
        _linha(DATA="20261110", TOTNEG="00001"),
        _linha(DATA="20261111", TOTNEG=f"{negocios:05d}"),
        _linha(DATA="20261112", TOTNEG="00001"),
    ]
    with zipfile.ZipFile(arquivo, "w") as zip_anual:
        zip_anual.writestr("COTAHIST_A2026.TXT", "\n".join(linhas))
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        b3_cotahist.carregar(conn, arquivo, fonte="b3", coleta=COLETA)
        calendario = pb.calendario_do_banco(conn, INICIO, FIM, dia=dia)
    ini, fim = INICIO.isoformat(), FIM.isoformat()
    esperados = [ini, "2026-11-11", fim] if negocios else [ini, fim]
    assert calendario["pregoes"] == esperados
    if dia is None:
        return
    cobertura = fe.cobertura_de_precos(
        calendario, {ini: [80.0], fim: [80.0]}, ancora=ini, preco=80.0, data_preco=fim
    )
    if negocios:
        assert isinstance(cobertura, fe.Abstencao), cobertura
        assert fe.CAUSA_SEM_NEGOCIO in cobertura.motivo
    else:
        assert cobertura["pregoes"] == 1
