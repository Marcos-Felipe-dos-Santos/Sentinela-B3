"""BUG-4-31 (F4-C16; auditoria Codex 5; ficha F4-D01b, D3): CDAM pareado por linha genérica.

Na conferência da decisão 33 (b), o provento da unit (ISIN `CDAM`) do complemento passava por
qualquer linha da relação com a mesma data com e o mesmo valor antes de a soma da D3 rodar.
Três aceitações indevidas: a linha ON de R$ 1,00 servia de par a um CDAM de R$ 1,00 quando a
composição documentada (1 ON + 2 PN) soma R$ 2,20; a linha UNT de JCP servia de par a um CDAM de
dividendo; e a linha ON de R$ 1,00 servia de par quando a PN da composição faltava na relação.

Regra (ficha D3 e decisão do Marcos de 03/12/2026): o CDAM só se prova pela linha UNT da mesma
data com, natureza e valor, ou pela soma das componentes documentadas, com igualdade na precisão
da DD-06. Os três contraexemplos abstêm; a composição íntegra passa, com e sem a linha UNT.
Pela conferência e pelos produtores reais (`coletar`, `gravar_proventos`, COTAHIST e
`proventos_ate` com a composição).
"""

import zipfile
from datetime import date

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    APROVACAO,
    CD_CVM,
    COLETA,
    DATA_COM,
    ON,
    PN,
    UNIT,
    _obter,
    conn,  # noqa: F401
)
from test_b3_identidade_emissor import IDENTIDADE
from test_cotahist import _linha

from sentinela.data import proventos_b3
from sentinela.data.providers import b3_cotahist, b3_proventos

COMPOSICAO = {"ON": 1, "PN": 2}
CDAM_AUSENTE = (
    f"{IDENTIDADE}: provento do complemento DIVIDENDO {DATA_COM} ausente da relação"
)


def _linha_relacao(especie, valor, natureza="DIVIDENDO"):
    return {
        "typeStock": especie,
        "corporateAction": natureza,
        "lastDatePriorEx": DATA_COM,
        "dateApproval": APROVACAO,
        "valueCash": valor,
        "quotedPerShares": "1",
    }


def _evento(isin, valor, natureza="DIVIDENDO"):
    return {
        "label": natureza,
        "lastDatePrior": DATA_COM,
        "approvedOn": APROVACAO,
        "rate": valor,
        "isinCode": isin,
    }


CASOS_SEM_PROVA = {
    # linha ON de R$ 1,00 contra CDAM de R$ 1,00; a composição soma R$ 2,20
    "on-como-par": (
        [_linha_relacao("ON", "1,00"), _linha_relacao("PN", "0,60")],
        [_evento(ON, "1,00"), _evento(PN, "0,60"), _evento(UNIT, "1,00")],
    ),
    # linha UNT de JCP contra CDAM de dividendo
    "unt-de-outra-natureza": (
        [
            _linha_relacao("ON", "1,00"),
            _linha_relacao("PN", "0,60"),
            _linha_relacao("UNT", "2,30", "JRS CAP PROPRIO"),
        ],
        [_evento(ON, "1,00"), _evento(PN, "0,60"), _evento(UNIT, "2,30")],
    ),
    # linha ON de R$ 1,00 com a PN da composição ausente da relação
    "pn-ausente": (
        [_linha_relacao("ON", "1,00")],
        [_evento(ON, "1,00"), _evento(UNIT, "1,00")],
    ),
}

CASOS_COM_PROVA = {
    "soma-das-componentes": (
        [_linha_relacao("ON", "1,00"), _linha_relacao("PN", "0,60")],
        [_evento(ON, "1,00"), _evento(PN, "0,60"), _evento(UNIT, "2,20")],
    ),
    "linha-unt-e-componentes": (
        [
            _linha_relacao("ON", "1,00"),
            _linha_relacao("PN", "0,60"),
            _linha_relacao("UNT", "2,20"),
        ],
        [_evento(ON, "1,00"), _evento(PN, "0,60"), _evento(UNIT, "2,20")],
    ),
}


@pytest.mark.parametrize(
    ("registros", "complemento"), CASOS_SEM_PROVA.values(), ids=CASOS_SEM_PROVA.keys()
)
def test_cdam_sem_prova_pela_d3_abstem(registros, complemento):
    assert (
        proventos_b3.conferir_emissor(
            registros, complemento, (ON, PN, UNIT), acoes_por_unit=COMPOSICAO
        )
        == CDAM_AUSENTE
    )


@pytest.mark.parametrize(
    ("registros", "complemento"), CASOS_COM_PROVA.values(), ids=CASOS_COM_PROVA.keys()
)
def test_cdam_com_a_composicao_integra_passa(registros, complemento):
    assert (
        proventos_b3.conferir_emissor(
            registros, complemento, (ON, PN, UNIT), acoes_por_unit=COMPOSICAO
        )
        is None
    )


def test_linha_unt_da_mesma_natureza_prova_sem_composicao():
    """Controle: a linha UNT de mesma data, natureza e valor continua sendo par do CDAM."""
    registros, complemento = CASOS_COM_PROVA["linha-unt-e-componentes"]
    assert proventos_b3.conferir_emissor(registros, complemento, (ON, PN, UNIT)) is None


def _ler(conn, tmp_path, registros, complemento):  # noqa: F811
    relacao = b3_proventos.coletar(
        CD_CVM, COLETA, _obter(registros, complemento), relogio=lambda: COLETA
    )
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    caminho = tmp_path / "COTAHIST_TAEE11.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            "\n".join(
                _linha(DATA=d, CODNEG="TAEE11", CODISI=UNIT)
                for d in ("20260813", "20260814", "20260817", "20261030")
            ).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    return relacao, b3_proventos.proventos_ate(
        conn,
        "TAEE",
        date(2026, 11, 2),
        por_publicacao=True,
        ticker="TAEE11",
        cd_cvm=CD_CVM,
        acoes_por_unit=COMPOSICAO,
    )


@pytest.mark.parametrize(
    ("registros", "complemento"), CASOS_SEM_PROVA.values(), ids=CASOS_SEM_PROVA.keys()
)
def test_cdam_sem_prova_abstem_pelo_produtor(conn, tmp_path, registros, complemento):  # noqa: F811
    _, lidos = _ler(conn, tmp_path, registros, complemento)
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: {CDAM_AUSENTE}"
    }


@pytest.mark.parametrize(
    ("registros", "complemento"), CASOS_COM_PROVA.values(), ids=CASOS_COM_PROVA.keys()
)
def test_cdam_com_prova_passa_pelo_produtor(conn, tmp_path, registros, complemento):  # noqa: F811
    _, lidos = _ler(conn, tmp_path, registros, complemento)
    assert "abstencao" not in lidos, lidos
    assert {p["especie"] for p in lidos["proventos"]} >= {"ON", "PN"}
