"""BUG-4-39 (F4-C24; decisão do Marcos de 04/12/2026, opção (ii); ficha F4-D01b, C7): par só futuro.

Com o corte da decisão 51, o F4-D10 tirou da comparação o provento do complemento sem par e com
data com no corte ou depois, mas o pareamento vinha antes dessa guarda: um par com data com
futura podia contar como a evidência da DD-90 (auditoria Codex 5).

Regra (opção (ii) do Marcos de 04/12/2026, que substitui a decisão (c) de 03/12 e a opção (b)):
o "conhecido até T" vale para o provento do complemento, não para o par. Com corte, todo
provento do complemento conhecido até T (data com e aprovação antes do corte) precisa de par na
relação, senão abstém, como na regra vigente ("ausente da relação"); o anunciado no corte ou
depois fica fora da prova. Sem nenhum conhecido até T, um par futuro prova, mesmo anunciado
depois de T. A leitura coincide com a regra vigente, sem código novo; o
BUG-3-61 e o seu teste protegido ficam intactos. Pela conferência e pelos produtores reais
(`coletar`, `gravar_proventos`, COTAHIST e `proventos_ate`).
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


PARES_FUTUROS = pytest.mark.parametrize(
    "pares", [[FUTURO], [NO_CORTE], [FUTURO, NO_CORTE]],
    ids=["depois-do-corte", "no-corte", "os-dois"],
)  # fmt: skip
# o único par anunciado depois do corte: o caso dos retornos da sonda C3
ANUNCIADO_DEPOIS = _par("03/11/2026", "15/07/2026")
# conhecido até T: data com e aprovação antes do corte, sem par na relação
CONHECIDO_SEM_PAR = _par("20/06/2026", "10/06/2026", "0,30")[1]
# data com antes do corte, mas anunciado no corte: não conhecido até T
ANUNCIADO_NO_CORTE = _par("20/06/2026", "01/07/2026", "0,30")[1]


@PARES_FUTUROS
def test_par_so_futuro_prova_quando_nada_e_conhecido_ate_t(pares):
    """Opção (ii): sem provento do complemento conhecido até T, o par futuro prova."""
    registros, complemento = zip(*pares, strict=True)
    assert (
        proventos_b3.conferir_emissor(registros, complemento, (ON,), corte=CORTE)
        is None
    )


@PARES_FUTUROS
def test_par_so_futuro_com_anuncio_no_corte_ainda_prova(pares):
    """O anúncio no dia do corte não era conhecido até T (BUG-3-61): fica fora da prova."""
    registros, complemento = zip(*pares, strict=True)
    assert (
        proventos_b3.conferir_emissor(
            registros, (*complemento, ANUNCIADO_NO_CORTE), (ON,), corte=CORTE
        )
        is None
    )


@PARES_FUTUROS
def test_conhecido_ate_t_sem_par_abstem_mesmo_com_par_futuro(pares):
    """O provento conhecido até T sem par na relação abstém, como na regra vigente."""
    registros, complemento = zip(*pares, strict=True)
    motivo = proventos_b3.conferir_emissor(
        registros, (*complemento, CONHECIDO_SEM_PAR), (ON,), corte=CORTE
    )
    assert (
        motivo
        == f"{IDENTIDADE}: provento do complemento JRS CAP PROPRIO 20/06/2026 ausente da relação"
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


def test_par_so_futuro_prova_pelo_produtor(conn, tmp_path):  # noqa: F811
    """Opção (ii), pelos produtores reais: o par só futuro, sem nada conhecido até T, prova."""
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
    assert "abstencao" not in lidos, lidos
    assert lidos.get("proventos") is not None, lidos


def test_par_unico_anunciado_depois_do_corte_prova():
    """Opção (ii): o par não precisa ser conhecido até T; sem nada conhecido até T, ele prova."""
    registros, complemento = zip(ANUNCIADO_DEPOIS, strict=True)
    assert (
        proventos_b3.conferir_emissor(registros, complemento, (ON,), corte=CORTE)
        is None
    )
