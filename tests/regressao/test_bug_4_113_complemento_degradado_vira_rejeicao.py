"""D27 do BUG-4-113: complemento vazio e degradado virava rejeição definitiva e cobertura.

Na rodada das 14h00 de 18/12/2026, 6 dos 9 rejeitados saíram por «complemento sem proventos
para conferir», com o complemento lento, perto do timeout. D13 de 18/12/2026: essa rejeição só
é definitiva quando o complemento respondeu completo e dentro do leiaute; resposta degradada ou
truncada é falha de coleta. Completo é o objeto com a identificação do emissor (`code` igual ao
emissor do `GetDetail`, `codeCVM` igual ao código consultado, `tradingName`) e as três listas
(`cashDividends`, `stockDividends`, `subscriptions`), como o complemento real da VAMO consultado
ao vivo em 18/12/2026 (17 chaves).
"""

import base64
import json

import pytest

from sentinela.data.providers import b3_proventos
from sentinela.services.proventos_semanais import Fila
from tests import test_fechamento
from tests.regressao.test_pre_piloto_proventos import B3
from tests.test_fechamento import D, _as_of

conn = test_fechamento.conn

REGISTRO = {
    "typeStock": "ON",
    "lastDatePriorEx": "21/09/2026",
    "valueCash": "0,0713",
    "corporateAction": "DIVIDENDO",
    "quotedPerShares": "1",
    "dateApproval": "29/07/2026",
}
COMPLETO = {
    "code": "TES1",
    "codeCVM": "1",
    "tradingName": "TESTE 1",
    "cashDividends": [],
    "stockDividends": [],
    "subscriptions": [],
}
MOTIVO = "complemento sem proventos para conferir"


class B3ComRelacao(B3):
    """A relação traz um provento; o complemento vem vazio, completo ou não."""

    def __init__(self, complemento):
        super().__init__()
        self.complemento = complemento

    def __call__(self, url):
        _, metodo, codificado = url.rsplit("/", 2)
        if metodo == "GetListedCashDividends":
            corpo = {
                "results": [REGISTRO],
                "page": {"totalRecords": 1, "totalPages": 1},
            }
            return corpo, {"url": url, "sha256": "hash-simulado"}
        if metodo == "GetListedSupplementCompany":
            assert json.loads(base64.b64decode(codificado))["issuingCompany"] == "TES1"
            return [self.complemento], {"url": url, "sha256": "hash-simulado"}
        return super().__call__(url)


def _coletar(conn, complemento):
    fila = Fila(conn, [1], _as_of(), B3ComRelacao(complemento), relogio=_as_of)
    resumo = fila.coletar()
    linha = conn.execute(
        "SELECT rejeicao, coleta FROM proventos_fila WHERE cd_cvm = 1"
    ).fetchone()
    return resumo, linha, fila.cobertura(D)[0] + fila.rejeitados(D)[0]


@pytest.mark.parametrize(
    "complemento",
    [
        {"cashDividends": [], "stockDividends": []},  # sem identificação
        COMPLETO | {"code": None},
        COMPLETO | {"code": "OUTR"},
        COMPLETO | {"codeCVM": "2"},
        COMPLETO | {"tradingName": ""},
        {k: v for k, v in COMPLETO.items() if k != "subscriptions"},
        COMPLETO | {"subscriptions": None},
    ],
)
def test_complemento_degradado_e_falha_sem_rejeicao(conn, complemento):
    resumo, linha, contados = _coletar(conn, complemento)
    assert resumo["rejeitados"] == {}
    assert list(resumo["falhas"]) == ["1"]
    assert resumo["falhas"]["1"] == (
        "ValueError: complemento da B3 incompleto: vazio sem a identificação do emissor"
    )
    assert linha == (None, None)
    assert contados == 0


@pytest.mark.parametrize(
    "complemento",
    [COMPLETO, COMPLETO | {"codeCVM": "00001"}, COMPLETO | {"codeCVM": 1}],
)
def test_complemento_completo_vazio_e_resposta_definitiva(conn, complemento):
    """Com o código e o ISIN conferidos, passou de rejeição a confirmação (BUG-4B-15)."""
    resumo, linha, contados = _coletar(conn, complemento)
    assert resumo["falhas"] == {}
    assert resumo["rejeitados"] == {}
    assert linha[0] is None and linha[1] is not None
    identidade = conn.execute("SELECT identidade FROM proventos_coletas").fetchone()[0]
    assert MOTIVO in identidade
    assert contados == 1


@pytest.mark.parametrize(
    ("codigo", "esperado"), [("10", True), ("010", True), ("1", False), (None, False)]
)
def test_codigo_cvm_do_complemento_com_zero_final(codigo, esperado):
    complemento = COMPLETO | {"code": "TES10", "codeCVM": codigo}
    assert b3_proventos._complemento_completo(complemento, "TES10", 10) is esperado
