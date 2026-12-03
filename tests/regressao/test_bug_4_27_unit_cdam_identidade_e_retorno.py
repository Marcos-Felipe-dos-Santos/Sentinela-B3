"""BUG-4-27 (F4-D04; decisão 53, causa C3; ficha F4-D01b, seção D3): units sem `CDAM`.

`proventos_b3.ESPECIE_DO_ISIN` não mapeava o ISIN da unit (`CDAM`, certificado de depósito)
para a espécie UNT. A relação da B3 de um emissor com unit traz linhas UNT, e a decisão 33 (a)
exigia ISIN da companhia no GetDetail para cada espécie: a identidade falhava com «espécie UNT
da relação sem ISIN da companhia no GetDetail» para a unit e também para a ON e a PN do mesmo
emissor (TAEE11, TAEE3 e TAEE4 na sonda C3-SONDA). E o `BacktestPIT._retornos` não decompunha a
unit nas ações componentes (`acoes_por_unit`), como já faz `serie_12_meses`.

Regra aprovada pelo Marcos em 03/12/2026 (F4-D01b, D3): `CDAM` → UNT; a linha CDAM do
complemento confere com a linha UNT da relação ou, sem ela, com a soma das componentes da
composição documentada (FCA no corte), em decimal, igualdade exata a quatro casas (DD-06);
componente ausente, divergência ou distribuição ambígua abstêm. No retorno, a unit soma os
proventos das componentes × `acoes_por_unit`, uma vez só (a linha UNT é outra representação da
mesma distribuição). Código CVM da coleta divergente do ativo impede a ligação.

Taesa de 14/08/2026 (a da ficha): dividendo de R$ 0,08025458488 e JCP de R$ 0,11982485996 por
ação; unit 1 ON + 2 PN, R$ 0,24076375464 e R$ 0,35947457988. Retorno de referência, calculado
à parte (ficha D3): preços sintéticos de R$ 40 na entrada, R$ 39 na data ex e R$ 42 em T, sem
evento em ações: `(1 + (0,24076375464 + 0,35947457988) / 39) × 42 / 40 − 1` = 6,61602628525%.
Tudo pelos produtores reais: `b3_proventos.coletar` sobre respostas no leiaute da B3,
`gravar_proventos`, `b3_cotahist.carregar`, a carga do FCA e o próprio `_retornos`.
"""

import sqlite3
import zipfile
from contextlib import closing
from datetime import UTC, date, datetime

import pandas as pd
import pytest
from test_b3_identidade_emissor import IDENTIDADE
from test_cotahist import _linha
from test_universo_pit import _fca_sintetico

from backtesting.backtest_pit import (
    MOTIVO_EVENTO_DE_COMPONENTE,
    MOTIVO_UNIT_SEM_COMPONENTES,
    BacktestPIT,
)
from sentinela.data import proventos_b3
from sentinela.data.providers import b3_cotahist, b3_proventos
from sentinela.data.store import migracoes

CNPJ = "07.859.971/0001-30"
CD_CVM = 20257
ON, PN, UNIT = "BRTAEEACNOR9", "BRTAEEACNPR6", "BRTAEECDAM10"
DATA_COM = "14/08/2026"
APROVACAO = "30/07/2026"
DIVIDENDO = {"acao": "0,08025458488", "unit": "0,24076375464"}
JCP = {"acao": "0,11982485996", "unit": "0,35947457988"}
COLETA = datetime(2026, 11, 20, 18, tzinfo=UTC)
D = date(2026, 6, 30)
EX = date(2026, 8, 17)
T = date(2026, 10, 30)
REFERENCIA = (1 + (0.24076375464 + 0.35947457988) / 39) * 42 / 40 - 1


def _registro(especie, natureza, valor):
    return {
        "typeStock": especie,
        "corporateAction": natureza,
        "lastDatePriorEx": DATA_COM,
        "dateApproval": APROVACAO,
        "valueCash": valor,
        "quotedPerShares": "1",
    }


def _registros(com_unt=True):
    linhas = []
    for natureza, valores in (("DIVIDENDO", DIVIDENDO), ("JRS CAP PROPRIO", JCP)):
        linhas += [
            _registro("ON", natureza, valores["acao"]),
            _registro("PN", natureza, valores["acao"]),
        ]
        if com_unt:
            linhas.append(_registro("UNT", natureza, valores["unit"]))
    return linhas


def _complemento(unit_dividendo=DIVIDENDO["unit"]):
    eventos = []
    for natureza, valores in (("DIVIDENDO", DIVIDENDO), ("JRS CAP PROPRIO", JCP)):
        unit = unit_dividendo if natureza == "DIVIDENDO" else valores["unit"]
        eventos += [
            {"label": natureza, "lastDatePrior": DATA_COM, "approvedOn": APROVACAO,
             "rate": valores["acao"], "isinCode": ON},
            {"label": natureza, "lastDatePrior": DATA_COM, "approvedOn": APROVACAO,
             "rate": valores["acao"], "isinCode": PN},
            {"label": natureza, "lastDatePrior": DATA_COM, "approvedOn": APROVACAO,
             "rate": unit, "isinCode": UNIT},
        ]  # fmt: skip
    return eventos


def _obter(registros, complemento, isins=(ON, PN, UNIT), eventos_acoes=()):
    """Respostas no leiaute da B3 (GetDetail, relação de uma página e complemento)."""

    def obter(endereco):
        if "/GetDetail/" in endereco:
            corpo = {
                "tradingName": "TAESA",
                "issuingCompany": "TAEE",
                "otherCodes": [{"code": "x", "isin": i} for i in isins],
            }
        elif "/GetListedCashDividends/" in endereco:
            corpo = {
                "results": list(registros),
                "page": {"totalRecords": len(registros), "totalPages": 1},
            }
        else:
            corpo = [
                {
                    "stockDividends": list(eventos_acoes),
                    "cashDividends": list(complemento),
                }
            ]
        return corpo, {"url": endereco, "sha256": "0" * 64}

    return obter


@pytest.fixture
def conn():
    with closing(sqlite3.connect(":memory:")) as conexao:
        migracoes.aplicar(conexao)
        yield conexao


def _gravar_coleta(conn, registros, complemento, cd_cvm=CD_CVM):
    relacao = b3_proventos.coletar(
        cd_cvm, COLETA, _obter(registros, complemento), relogio=lambda: COLETA
    )
    b3_proventos.gravar_proventos(conn, relacao, cd_cvm)
    return relacao


def _cotahist(conn, tmp_path):
    """TAEE11 antes de D, em D (R$ 40), na data com, na data ex (R$ 39) e em T (R$ 42)."""
    precos = {
        date(2026, 6, 29): 40,
        D: 40,
        date(2026, 8, 14): 40,
        EX: 39,
        T: 42,
    }
    caminho = tmp_path / "COTAHIST_TAEE11.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        linhas = [
            _linha(
                DATA=dia.strftime("%Y%m%d"),
                CODNEG="TAEE11",
                ESPECI="UNT N2",
                CODISI=UNIT,
                PREULT=f"{preco * 100:013d}",
            )
            for dia, preco in precos.items()
        ]
        zf.writestr("COTAHIST.TXT", "\n".join(linhas).encode("latin-1"))
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())


def _fca(conn, tmp_path, composicao="1 ON / 2 PN", cd_cvm=CD_CVM):
    _fca_sintetico(
        conn,
        tmp_path,
        [(CNPJ, "2026-01-01", "1", "2026-02-01", str(cd_cvm))],
        [
            {
                "CNPJ_Companhia": CNPJ,
                "Data_Referencia": "2026-01-01",
                "Versao": "1",
                "Codigo_Negociacao": "TAEE11",
                "Valor_Mobiliario": "Units",
                "Composicao_BDR_Unit": composicao,
                "Data_Inicio_Negociacao": "2006-10-27",
            }
        ],
    )


def _cadastro(cd_cvm=CD_CVM):
    return pd.DataFrame(
        [{"CNPJ_CIA": CNPJ, "DENOM_SOCIAL": "TAESA S.A.", "SIT": "ATIVO",
          "CD_CVM": str(cd_cvm), "SETOR_ATIV": None, "CONTROLE_ACIONARIO": None}]
    )  # fmt: skip


def _retorno(conn, tmp_path, cd_cvm_do_ativo=CD_CVM):
    executor = BacktestPIT(
        conn,
        _cadastro(cd_cvm_do_ativo),
        hoje=date(2026, 12, 3),
        cache_dir=tmp_path / "c",
    )
    retorno, *_ = executor._retornos(
        "TAEE11", CNPJ, D, T, [], {"IBOV": [], "CDI": []}, b3_proventos
    )
    return retorno


# --- Identidade do emissor (decisão 33 com a regra da causa C3) -------------------------------


def test_relacao_com_linhas_unt_comprova_a_identidade_pelo_isin_cdam():
    """A coleta real da Taesa: ON, PN e UNT na relação, o ISIN CDAM no GetDetail."""
    relacao = b3_proventos.coletar(
        CD_CVM, COLETA, _obter(_registros(), _complemento()), relogio=lambda: COLETA
    )
    assert relacao.identidade is None


@pytest.mark.parametrize("natureza", ["DIVIDENDO", "JRS CAP PROPRIO"])
def test_cdam_sem_linha_unt_confere_pela_soma_das_componentes(natureza):
    """D3: 1 ON + 2 PN, em decimal, igual ao valor CDAM a quatro casas."""
    complemento = [e for e in _complemento() if e["label"] == natureza]
    registros = [
        r for r in _registros(com_unt=False) if r["corporateAction"] == natureza
    ]
    assert (
        proventos_b3.conferir_emissor(
            registros, complemento, (ON, PN, UNIT), acoes_por_unit={"ON": 1, "PN": 2}
        )
        is None
    )


def _motivo_cdam_ausente():
    return (
        f"{IDENTIDADE}: provento do complemento DIVIDENDO {DATA_COM} ausente da relação"
    )


def test_cdam_sem_composicao_documentada_abstem():
    """Sem composição documentada, a soma das componentes não é feita (regra vigente)."""
    complemento = [e for e in _complemento() if e["label"] == "DIVIDENDO"]
    registros = [
        r for r in _registros(com_unt=False) if r["corporateAction"] == "DIVIDENDO"
    ]
    assert (
        proventos_b3.conferir_emissor(registros, complemento, (ON, PN, UNIT))
        == _motivo_cdam_ausente()
    )


@pytest.mark.parametrize(
    ("unit_dividendo", "composicao", "registros"),
    [
        # divergência de 0,0001 depois do arredondamento a quatro casas
        ("0,24086375464", {"ON": 1, "PN": 2}, _registros(com_unt=False)),
        # composição que não reproduz a unit
        (DIVIDENDO["unit"], {"ON": 1, "PN": 1}, _registros(com_unt=False)),
        # componente PN ausente da relação na data e natureza
        (
            DIVIDENDO["unit"],
            {"ON": 1, "PN": 2},
            [r for r in _registros(com_unt=False) if r["typeStock"] != "PN"],
        ),
        # duas distribuições ON na mesma data e natureza: pareamento ambíguo
        (
            DIVIDENDO["unit"],
            {"ON": 1, "PN": 2},
            [*_registros(com_unt=False), _registro("ON", "DIVIDENDO", "0,05")],
        ),
    ],
)
def test_cdam_sem_prova_pelas_componentes_abstem(unit_dividendo, composicao, registros):
    complemento = [e for e in _complemento(unit_dividendo) if e["label"] == "DIVIDENDO"]
    registros = [r for r in registros if r["corporateAction"] == "DIVIDENDO"]
    assert (
        proventos_b3.conferir_emissor(
            registros, complemento, (ON, PN, UNIT), acoes_por_unit=composicao
        )
        == _motivo_cdam_ausente()
    )


def test_isin_cdam_nao_entra_no_cruzamento_nem_nos_eventos_em_acoes():
    """Controle: o mapeamento não muda a conferência da janela nem os eventos em ações."""
    assert proventos_b3._cruzamento(
        [], [{"label": "DIVIDENDO", "lastDatePrior": DATA_COM, "rate": "1",
              "isinCode": UNIT}], date(2026, 9, 30)
    ) is None  # fmt: skip
    evento = {"label": "BONIFICACAO", "lastDatePrior": DATA_COM, "isinCode": UNIT}
    assert proventos_b3._evento_de_acoes_na_janela(
        [evento], {"ON": 1, "PN": 2}, date(2025, 9, 30), date(2026, 9, 30),
        date(2026, 10, 1), (ON, PN, UNIT),
    ) == f"BONIFICACAO {DATA_COM}"  # fmt: skip


# --- Retorno total da unit no backtest (causa C3, F4-D04) -----------------------------------


@pytest.mark.parametrize(
    "com_unt", [True, False], ids=["com-linha-unt", "sem-linha-unt"]
)
def test_retorno_da_unit_soma_as_componentes_uma_vez(conn, tmp_path, com_unt):
    _gravar_coleta(conn, _registros(com_unt=com_unt), _complemento())
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    retorno = _retorno(conn, tmp_path)
    assert retorno["abstencao"] is None, retorno
    assert retorno["retorno"] == pytest.approx(REFERENCIA, rel=1e-12)
    assert round(100 * retorno["retorno"], 11) == pytest.approx(
        6.61602628525, abs=1e-11
    )


def test_retorno_da_unit_com_codigo_cvm_divergente_abstem(conn, tmp_path):
    _gravar_coleta(conn, _registros(), _complemento())
    _cotahist(conn, tmp_path)
    # BUG-4-33: o código do ativo é o da entrega do FCA até T, não o do cadastro atual
    _fca(conn, tmp_path, cd_cvm=99999)
    retorno = _retorno(conn, tmp_path)
    assert retorno["abstencao"] == (
        f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: código CVM da coleta 20257 "
        "diverge do ativo 99999"
    )


def test_raiz_reciclada_por_outro_emissor_nao_muda_o_retorno(conn, tmp_path):
    """C8: a coleta antiga da mesma raiz por outro código CVM, sem efeito na unit."""
    alheia = b3_proventos.coletar(
        99999,
        datetime(2026, 11, 1, 18, tzinfo=UTC),
        _obter([_registro("ON", "DIVIDENDO", "5,00")], []),
        relogio=lambda: COLETA,
    )
    b3_proventos.gravar_proventos(conn, alheia, 99999)
    _gravar_coleta(conn, _registros(), _complemento())
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    assert _retorno(conn, tmp_path)["retorno"] == pytest.approx(REFERENCIA, rel=1e-12)


@pytest.mark.parametrize("composicao", ["", "1 ON / duas PN"])
def test_retorno_da_unit_sem_composicao_no_fca_abstem(conn, tmp_path, composicao):
    """Composição ausente ou ilegível no FCA do corte: a soma não é feita."""
    _gravar_coleta(conn, _registros(), _complemento())
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path, composicao=composicao)
    assert _retorno(conn, tmp_path)["abstencao"] == proventos_b3.MOTIVO_UNIT


@pytest.mark.parametrize(
    ("valor_on", "valor_pn", "valor_unit", "confere"),
    [
        # componentes com valores distintos: cada uma pela própria espécie
        ("0,10", "0,20", "0,50", True),
        ("0,10", "0,20", "0,40", False),
        # empate na soma: 0,00005 + 2 × 0,05 = 0,10005 arredonda para cima, 0,1001 (DD-06)
        ("0,00005", "0,05", "0,1001", True),
        # empate no valor CDAM: 0,10005 arredonda para cima, igual à soma 0,1001
        ("0,0001", "0,05", "0,10005", True),
    ],
)
def test_soma_das_componentes_por_especie_e_arredondamento(
    valor_on, valor_pn, valor_unit, confere
):
    registros = [
        _registro("ON", "DIVIDENDO", valor_on),
        _registro("PN", "DIVIDENDO", valor_pn),
    ]
    complemento = [
        {"label": "DIVIDENDO", "lastDatePrior": DATA_COM, "approvedOn": APROVACAO,
         "rate": r, "isinCode": i}
        for r, i in ((valor_on, ON), (valor_pn, PN), (valor_unit, UNIT))
    ]  # fmt: skip
    motivo = proventos_b3.conferir_emissor(
        registros, complemento, (ON, PN, UNIT), acoes_por_unit={"ON": 1, "PN": 2}
    )
    assert (motivo is None) is confere, motivo


def test_linha_unt_sem_todas_as_componentes_no_horizonte_abstem(conn, tmp_path):
    """D3: a linha UNT do JCP sem a linha PN correspondente não some do retorno; abstém."""
    registros = [
        r
        for r in _registros()
        if not (r["typeStock"] == "PN" and r["corporateAction"] == "JRS CAP PROPRIO")
    ]
    _gravar_coleta(conn, registros, _complemento())
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    assert _retorno(conn, tmp_path)["abstencao"] == MOTIVO_UNIT_SEM_COMPONENTES


@pytest.mark.parametrize(
    ("isin_do_evento", "motivo"),
    [
        (ON, MOTIVO_EVENTO_DE_COMPONENTE),
        (PN, MOTIVO_EVENTO_DE_COMPONENTE),
        # C8: PN de outro emissor (outra raiz) não é componente da unit; sem efeito
        ("BRLRE2ACNPR6", None),
    ],
)
def test_evento_em_acoes_de_componente_da_unit_abstem(
    conn, tmp_path, isin_do_evento, motivo
):
    """O evento declarado só no ISIN de uma componente não é descartado em silêncio."""
    evento = {
        "label": "BONIFICACAO",
        "factor": "10,00000000000",
        "isinCode": isin_do_evento,
        "assetIssued": isin_do_evento,
        "approvedOn": APROVACAO,
        "lastDatePrior": DATA_COM,
    }
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter(_registros(), _complemento(), eventos_acoes=[evento]),
        relogio=lambda: COLETA,
    )
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    b3_proventos.gravar_eventos(conn, relacao, CD_CVM)
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    retorno = _retorno(conn, tmp_path)
    assert retorno["abstencao"] == motivo
    if motivo is None:
        assert retorno["retorno"] == pytest.approx(REFERENCIA, rel=1e-12)


def test_bazin_historico_com_codigo_cvm_divergente_abstem(conn, tmp_path):
    """O mesmo leitor no bloco do Bazin histórico (`relacao_ate`)."""
    _gravar_coleta(conn, _registros(), _complemento())
    _cotahist(conn, tmp_path)
    bloco = b3_proventos.relacao_ate(
        conn, "TAEE", date(2026, 11, 2), ticker="TAEE11", cd_cvm=99999
    )
    assert bloco == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: código CVM da coleta "
        "20257 diverge do ativo 99999"
    }
    assert "abstencao" not in b3_proventos.relacao_ate(
        conn, "TAEE", date(2026, 11, 2), ticker="TAEE11", cd_cvm=CD_CVM
    )


@pytest.mark.parametrize(
    ("data_com", "motivo"),
    [
        # sem pregões guardados em volta da data com: data ex não demonstrada
        ("15/09/2026", b3_proventos.MOTIVO_SEM_CALENDARIO),
        # data com ilegível: evento sem prova
        ("15/13/2026", "evento em ações sem prova no horizonte"),
    ],
)
def test_evento_de_componente_sem_data_ex_ou_sem_prova_abstem(
    conn, tmp_path, data_com, motivo
):
    """O evento da componente sem data ex ou sem prova também não some do retorno."""
    evento = {
        "label": "BONIFICACAO",
        "factor": "10,00000000000",
        "isinCode": PN,
        "assetIssued": PN,
        "approvedOn": APROVACAO,
        "lastDatePrior": data_com,
    }
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter(_registros(), _complemento(), eventos_acoes=[evento]),
        relogio=lambda: COLETA,
    )
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    b3_proventos.gravar_eventos(conn, relacao, CD_CVM)
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    assert _retorno(conn, tmp_path)["abstencao"] == motivo
