"""BUG-4B-11: Gordon e Bancos calculavam na base antiga depois de um desdobramento.

Revisão independente de 27/12/2026: a prova da base compara a DFP com o último documento entregue.
Entre o evento e o documento que o mostra, a razão é 1, e o provento e o VPA por ação da base
antiga eram comparados com o preço novo.
"""

from datetime import UTC, datetime

import pytest

from sentinela.data import gordon_cvm
from tests.apoio_bancos import enriquecer_bancos
from tests.regressao.test_bug_4b_06_graham_na_base_do_preco import ISIN, _evento
from tests.test_gordon_cvm import _dados

AS_OF = datetime(2026, 10, 20, 15, tzinfo=UTC)


def _entradas(modelo, *eventos, chave="proventos_b3", ultimo="2026-06-30", razao=None):
    d = _dados() if modelo == "empresa" else enriquecer_bancos({})
    d["base_acionaria_gordon"]["proveniencia"].update(
        periodo_referencia=ultimo, data_entrega="2026-08-10"
    )
    if razao is not None:
        d["base_acionaria_gordon"]["razao"] = razao
    d |= {"especie": "ON", "data_preco": "2026-10-19"}
    d[chave] = {
        "coleta": AS_OF.isoformat(), "isins_emissor": [ISIN], "eventos_acoes": list(eventos),
        "proveniencia": {"fonte": "B3 sintética"},
    }  # fmt: skip
    if chave != "proventos_b3":
        d["proventos_b3"] = {"abstencao": "fora do escopo do Bazin: modelo banco"}
    return gordon_cvm.entradas(d, AS_OF, modelo=modelo)


CASOS = pytest.mark.parametrize(
    ("modelo", "chave"), [("empresa", "proventos_b3"), ("banco", "eventos_acoes_b3")]
)


@CASOS
@pytest.mark.parametrize("fator", ["400", "20"])
def test_evento_depois_do_ultimo_documento_abstem(modelo, chave, fator):
    evento = _evento(fator=fator, com="15/09/2026", approvedOn="01/09/2026")
    assert _entradas(modelo, evento, chave=chave) == gordon_cvm.Abstencao(
        gordon_cvm.MOTIVO_EVENTO_POSTERIOR
    )


@CASOS
@pytest.mark.parametrize(
    "eventos",
    [
        (),
        (_evento(com="28/04/2026"),),  # o documento de 30/06 já o mostra
        (_evento("BONIFICACAO", "5", com="15/09/2026", approvedOn="01/09/2026"),),  # tolerância
        (_evento(com="20/10/2026", approvedOn="01/09/2026"),),  # o preço ainda não mudou
    ],
    ids=["sem_evento", "antes_do_documento", "bonificacao_de_5", "depois_do_preco"],
)
def test_sem_evento_relevante_segue_calculando(modelo, chave, eventos):
    assert isinstance(_entradas(modelo, *eventos, chave=chave), dict)


@CASOS
@pytest.mark.parametrize(("razao", "abstem"), [(1.08, True), (1.0, False)])
def test_a_tolerancia_soma_os_dois_trechos(modelo, chave, razao, abstem):
    """Duas bonificações de 8%, uma antes e outra depois do último documento."""
    evento = _evento("BONIFICACAO", "8", com="15/09/2026", approvedOn="01/09/2026")
    r = _entradas(modelo, evento, chave=chave, razao=razao)
    assert isinstance(r, gordon_cvm.Abstencao) is abstem
