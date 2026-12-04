"""BUG-4-52 (achado no F4-D12c, 04/12/2026).

`CVMProvider._dados_por_acao` lia a DRE e a Composição do Capital no mesmo `try`: num ZIP da DFP
sem o CSV da composição (as DFP abertas de 2010 a 2019 não o trazem; o banco único só tem
composição desde 2020), a falta do CSV descartava também as linhas 3.99 da DRE, e o LPA básico
divulgado sumia do exercício. Regra vigente (F2A-36, D19): o LPA dos métodos é o divulgado na
DRE; a falta da composição só abstém as ações e o VPA, com o motivo próprio.

Fixture: a DFP aberta de 2019 de 00.776.574/0001-56 (`tests/fixtures/pit_cvm`), sem composição.
"""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime

from test_carga_cvm import DFP

from cvm_provider import CVMProvider
from sentinela.data.acoes_cvm import MOTIVO_SEM_COMPOSICAO
from sentinela.data.pit import carga_cvm, leitura
from sentinela.data.store import migracoes
from sentinela.services import historico

CD_CVM = 20990
D = datetime(2020, 6, 1, 15, tzinfo=UTC)  # as duas versões da DFP 2019 entregues antes
LPA_ON = -0.6794  # 3.99.01.01 da versão 2, como declarado


def test_zip_sem_composicao_mantem_as_linhas_do_lpa():
    linhas_399, composicao = CVMProvider()._dados_por_acao(DFP)

    assert composicao.empty
    basico = linhas_399[linhas_399["CD_CONTA"] == "3.99.01.01"]
    assert basico["VERSAO"].astype(str).tolist() == ["2"]  # a versão 1 não traz a linha
    assert basico["VL_CONTA"].astype(float).tolist() == [LPA_ON]


def test_pelo_produtor_historico_o_exercicio_tem_o_lpa_divulgado(tmp_path):
    """[e2e] ZIP oficial → `carga_cvm` → banco → `CVMProviderEm` → `calcular_indicadores`."""
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        carga_cvm.carregar(
            conn, DFP, tipo="DFP", fonte="cvm", coleta="2026-11-16T00:00:00+00:00"
        )
        provedor = historico.CVMProviderEm(conn, D, tmp_path, leitura.ESTRITO)
        ind = provedor.calcular_indicadores(CD_CVM, anos=1, ano_final=2019)[2019]

    assert ind["cvm_versao"] == "2"
    assert ind["lpa_basico_por_classe"] == {"ON": [LPA_ON]}
    assert ind["lpa_divulgado_por_especie"] == {"ON": LPA_ON}
    assert ind["composicao_capital"] is None
    assert ind["composicao_motivo"] == MOTIVO_SEM_COMPOSICAO
