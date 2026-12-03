"""BUG-4-26: o cenário da análise de hoje não pode depender do relógio da máquina.

O `cascata` do E2E (F4-A00) fixa o relógio do `market_engine` e do `config` no clique de
20/11/2026 e semeia os ZIPs da CVM com a coleta cinco minutos antes. A validade de sete
dias do cache (`cvm_download.is_fresh`) seguia o relógio real: a partir de 27/11/2026 o
cache vencia, a borda devolvia 404 aos ZIPs e as lentes se abstinham. Aqui o relógio da
máquina fica oito dias depois do clique; as asserções são as do próprio E2E.
"""

from datetime import datetime, timedelta

import pytest
import test_analise_de_hoje_e2e as e2e
from regressao.test_bug_3_63_coleta_da_execucao_apos_o_as_of import AGORA

import cvm_download

cascata = e2e.cascata
borda = e2e.borda

# Hora local ingênua, como `datetime.now()` sem fuso.
MAQUINA = (AGORA + timedelta(days=8)).astimezone().replace(tzinfo=None)


@pytest.fixture
def maquina_depois_da_validade(monkeypatch):
    """Relógio da máquina além dos sete dias do cache; o cenário deve sobrepô-lo.

    Vem antes de `cascata` nos argumentos dos testes: os fixtures montam nessa ordem.
    """

    class Maquina(datetime):
        @classmethod
        def now(cls, tz=None):
            return MAQUINA.astimezone(tz) if tz else MAQUINA

    monkeypatch.setattr(cvm_download, "datetime", Maquina)


@pytest.mark.parametrize("ticker", e2e.MATRIZ)
def test_matriz_de_hoje_nao_depende_do_relogio_da_maquina(
    maquina_depois_da_validade, cascata, borda, ticker
):
    e2e.test_lentes_da_analise_de_hoje(cascata, borda, ticker)


def test_fii_sem_dy_nao_depende_do_relogio_da_maquina(
    maquina_depois_da_validade, cascata, borda, monkeypatch
):
    e2e.test_fii_de_hoje_com_informe_valido_e_sem_dy_da_cascata(
        cascata, borda, monkeypatch
    )
