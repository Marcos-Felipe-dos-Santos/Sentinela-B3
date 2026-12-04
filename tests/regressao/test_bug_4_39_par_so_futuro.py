"""BUG-4-39 (F4-C24; decisão (c) do Marcos de 03/12/2026; ficha F4-D01b, C7): par só futuro.

Com o corte da decisão 51, o F4-D10 tirou da comparação o provento do complemento sem par e com
data com no corte ou depois, mas o pareamento vinha antes dessa guarda: um par com data com
futura ainda contava como a evidência da DD-90. Uma coleta cujo único par era futuro (JCP mensal
declarado com data com depois de T) provava a identidade sem nenhum fluxo conhecido até T.

Regra (decisão (c) do Marcos de 03/12/2026): com corte, a DD-90 exige ao menos um par com data
com antes do corte (até T no retorno); par só futuro não prova identidade e a coleta abstém por
"nenhum provento do complemento na relação"; com um par anterior, passa. Sem corte (a conferência
da coleta), vale a regra vigente. Pela conferência e pelos produtores reais (`coletar`,
`gravar_proventos`, COTAHIST e `proventos_ate`).

Aberto: o F4-C24 está em `[!]` (a regra derruba 903 dos 1110 retornos com valor da sonda C3) à
espera da decisão do Marcos; até lá, os casos do bug ficam xfail estritos (F4-C32).
"""

import zipfile
from datetime import date

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    CD_CVM,
    COLETA,
    ON,
    _obter,
    conn,  # noqa: F401
)
from test_b3_identidade_emissor import IDENTIDADE
from test_cotahist import _linha

from sentinela.data import proventos_b3
from sentinela.data.providers import b3_cotahist, b3_proventos

NENHUM = f"{IDENTIDADE}: nenhum provento do complemento na relação"
CORTE = date(2026, 7, 1)


def _par(data_com, aprovacao="30/06/2026", valor="0,50"):
    registro = {
        "typeStock": "ON",
        "corporateAction": "JRS CAP PROPRIO",
        "lastDatePriorEx": data_com,
        "dateApproval": aprovacao,
        "valueCash": valor,
        "quotedPerShares": "1",
    }
    evento = {
        "label": "JRS CAP PROPRIO",
        "lastDatePrior": data_com,
        "approvedOn": aprovacao,
        "rate": valor,
        "isinCode": ON,
    }
    return registro, evento


FUTURO = _par("03/11/2026")
NO_CORTE = _par("01/07/2026")
ANTERIOR = _par("15/06/2026", "01/06/2026", "0,40")


@pytest.mark.xfail(
    strict=True, reason="BUG-4-39 · par só futuro prova a DD-90 · corrige: F4-C24"
)
@pytest.mark.parametrize("pares", [[FUTURO], [NO_CORTE], [FUTURO, NO_CORTE]],
                         ids=["depois-do-corte", "no-corte", "os-dois"])  # fmt: skip
def test_par_so_com_data_com_no_corte_ou_depois_nao_prova(pares):
    registros, complemento = zip(*pares, strict=True)
    assert (
        proventos_b3.conferir_emissor(registros, complemento, (ON,), corte=CORTE)
        == NENHUM
    )


@pytest.mark.parametrize(
    ("pares", "corte"),
    [
        ([FUTURO, ANTERIOR], CORTE),  # um par antes do corte basta
        ([ANTERIOR], CORTE),
        ([FUTURO], None),  # sem corte, a conferência da coleta vale como antes
    ],
    ids=["futuro-e-anterior", "so-anterior", "sem-corte"],
)
def test_par_antes_do_corte_ou_sem_corte_prova(pares, corte):
    registros, complemento = zip(*pares, strict=True)
    assert (
        proventos_b3.conferir_emissor(registros, complemento, (ON,), corte=corte)
        is None
    )


@pytest.mark.xfail(
    strict=True, reason="BUG-4-39 · par só futuro prova a DD-90 · corrige: F4-C24"
)
def test_par_so_futuro_abstem_pelo_produtor(conn, tmp_path):  # noqa: F811
    registro, evento = FUTURO
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter([registro], [evento], isins=(ON,)),
        relogio=lambda: COLETA,
    )
    assert relacao.identidade is None  # na coleta, sem corte, o par prova
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    caminho = tmp_path / "COTAHIST_TAEE3.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            _linha(DATA="20260615", CODNEG="TAEE3", CODISI=ON).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    lidos = b3_proventos.proventos_ate(
        conn, "TAEE", CORTE, por_publicacao=True, ticker="TAEE3", cd_cvm=CD_CVM
    )
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: {NENHUM}"
    }
