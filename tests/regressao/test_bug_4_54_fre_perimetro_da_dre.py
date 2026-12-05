"""BUG-4-54 (auditoria Codex 11, bloqueador do F4-D14; F4-C45).

O F4-D14 tornou elegível à ligação do FRE (F4-D12c) o exercício lido pela DRE individual, mas o
seletor do FRE continuava fixo na conta `f` do perímetro `Consolidado`: a quantidade do FRE
consolidado conferia o LPA da DRE individual e virava ações e VPA. A ficha F4-D01c exige
perímetro compatível; com a DRE individual, só a conta `f` individual serve.

DFP de 2019 sem Composição do Capital e FRE de 2020, no leiaute oficial, gravados por
`carga_cvm` e lidos pelo `CVMProviderEm`. Valores sintéticos da auditoria: lucro de R$ 4 milhões,
LPA de R$ 2, PL de R$ 10 milhões e conta `f` de 2 milhões de ações (r = 1; VPA de R$ 5).
"""

import sqlite3
import zipfile
from contextlib import closing
from datetime import UTC, datetime

import pytest
from test_carga_fre import INDICE, SECAO, _csv

from sentinela.data import acoes_fre, series_cvm
from sentinela.data.acoes_cvm import MOTIVO_SEM_COMPOSICAO
from sentinela.data.pit import carga_cvm, leitura
from sentinela.data.pit.remontagem import _cabecalho, _grupo
from sentinela.data.pit.remontagem import _csv as _csv_dfp
from sentinela.data.store import migracoes
from sentinela.services import historico

CNPJ, CD_CVM, NOME = "11.222.333/0001-81", "90054", "COMPANHIA SINTETICA"
D = datetime(2020, 6, 1, 15, tzinfo=UTC)
COLETA = "2026-12-05T12:00:00+00:00"
FONTE_FRE = (
    "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/fre_cia_aberta_2020.zip"
)
ACOES = 2_000_000.0


def _dfp(caminho, escopo):
    rotulo = " Consolidado" if escopo == "con" else ""
    linhas = [
        ("BPA", "", "1.02.02.01.02", "Participações em Controladas", "0"),
        ("BPA", "", "1", "Ativo Total", "12000"),
        ("BPP", "", "2.03", f"Patrimônio Líquido{rotulo}", "10000"),
        ("DRE", "2019-01-01", "3.11", f"Lucro/Prejuízo{rotulo} do Período", "4000"),
        ("DRE", "2019-01-01", "3.99.01.01", "ON", "2.00000"),
    ]
    comum = {"CNPJ_CIA": CNPJ, "DT_REFER": "2019-12-31", "VERSAO": "1",
             "DENOM_CIA": NOME, "CD_CVM": CD_CVM}  # fmt: skip
    indice = ["CNPJ_CIA", "DT_REFER", "VERSAO", "DENOM_CIA", "CD_CVM", "CATEG_DOC",
              "ID_DOC", "DT_RECEB", "LINK_DOC"]  # fmt: skip
    entrega = comum | {"CATEG_DOC": "DFP", "ID_DOC": "9005", "DT_RECEB": "2020-03-25",
                       "LINK_DOC": ""}  # fmt: skip
    membros: dict[str, list[dict]] = {}
    for tipo, inicio, conta, descricao, valor in linhas:
        dem = f"{tipo}_{escopo}"
        membros.setdefault(dem, []).append(
            comum | {
                "GRUPO_DFP": _grupo(dem), "MOEDA": "REAL", "ESCALA_MOEDA": "MIL",
                "ORDEM_EXERC": "ÚLTIMO", "DT_INI_EXERC": inicio,
                "DT_FIM_EXERC": "2019-12-31", "CD_CONTA": conta, "DS_CONTA": descricao,
                "VL_CONTA": valor, "ST_CONTA_FIXA": "S",
            }
        )  # fmt: skip
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr("dfp_cia_aberta_2019.csv", _csv_dfp(indice, [entrega]))
        for dem, grupo in membros.items():
            zf.writestr(
                f"dfp_cia_aberta_{dem}_2019.csv", _csv_dfp(_cabecalho(dem), grupo)
            )
    return caminho


def _fre(caminho, perimetros):
    entrega = [CNPJ, "2020-01-01", "1", NOME, CD_CVM, "FRE", "90055", "2020-05-29", ""]
    contas = [
        [CNPJ, "2020-01-01", "1", "90055", NOME, "2019-01-01", "2019-12-31", "f",
         "Número de Ações, Ex-Tesouraria", "2000000", perimetro, "Real", "Unidade"]
        for perimetro in perimetros
    ]  # fmt: skip
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr("fre_cia_aberta_2020.csv", _csv(INDICE, [entrega]))
        zf.writestr(
            "fre_cia_aberta_informacao_financeira_2020.csv", _csv(SECAO, contas)
        )
    return caminho


def _registro(tmp_path, escopo, perimetros):
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        carga_cvm.carregar(
            conn, _dfp(tmp_path / "dfp.zip", escopo), tipo="DFP", fonte="cvm",
            coleta=COLETA,
        )  # fmt: skip
        carga_cvm.carregar(
            conn, _fre(tmp_path / "fre.zip", perimetros), tipo="FRE", fonte=FONTE_FRE,
            coleta=COLETA,
        )  # fmt: skip
        provedor = historico.CVMProviderEm(conn, D, tmp_path / "pit", leitura.ESTRITO)
        indicadores = provedor.indicadores_da_serie(int(CD_CVM), 2019)
    serie = series_cvm.serie_anual(indicadores, 2019, especie="ON")
    (registro,) = [e for e in serie if e["exercicio"] == 2019]
    return registro, indicadores[2019]


@pytest.mark.parametrize(
    "perimetros",
    [["Consolidado"], ["Consolidado", "Consolidado"]],
    ids=["so", "repetido"],
)
def test_dre_individual_com_fre_so_consolidado_abstem_acoes_e_vpa(tmp_path, perimetros):
    registro, ind = _registro(tmp_path, "ind", perimetros)

    assert ind["individual"]["perimetro"] == "individual, sem controladas"
    assert registro["lpa"] == 2.0  # o LPA divulgado continua
    assert registro["acoes"] is None and registro["vpa"] is None
    assert registro["acoes_fre"]["motivo"] == acoes_fre.MOTIVO_PERIMETRO_INDIVIDUAL
    assert registro["motivos"]["acoes"] == (
        f"{MOTIVO_SEM_COMPOSICAO}; {acoes_fre.MOTIVO_PERIMETRO_INDIVIDUAL}"
    )
    assert "acoes_origem" not in registro


def test_dre_individual_com_fre_individual_passa_pelas_demais_guardas(tmp_path):
    registro, _ = _registro(tmp_path, "ind", ["Individual", "Consolidado"])

    assert registro["acoes"] == ACOES
    assert registro["vpa"] == 5.0
    assert registro["acoes_origem"] == acoes_fre.ORIGEM
    assert registro["acoes_fre"]["fre"]["perimetro"] == "Individual"


@pytest.mark.parametrize(
    "perimetros",
    [["Consolidado"], ["Consolidado", "Individual"]],
    ids=["so", "com-individual"],
)
def test_dre_consolidada_com_fre_consolidado_continua_passando(tmp_path, perimetros):
    registro, ind = _registro(tmp_path, "con", perimetros)

    assert "individual" not in ind
    assert registro["acoes"] == ACOES
    assert registro["vpa"] == 5.0
    assert registro["acoes_fre"]["fre"]["perimetro"] == "Consolidado"


def test_dre_consolidada_com_fre_so_individual_abstem(tmp_path):
    registro, _ = _registro(tmp_path, "con", ["Individual"])

    assert registro["acoes"] is None
    assert registro["acoes_fre"]["motivo"] == acoes_fre.MOTIVO_PERIMETRO
