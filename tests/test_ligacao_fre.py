"""F4-D12c: ações do FRE ligadas à série anual pelo produtor real (ficha F4-D01c, decisão 45).

DFP aberta de 2019 de 00.776.574/0001-56 (`tests/fixtures/pit_cvm`, sem Composição do Capital)
e um FRE sintético no leiaute oficial, os dois gravados por `carga_cvm` e lidos pelo
`CVMProviderEm`. A quantidade do FRE é sintética, escolhida para `r = 1` com o lucro e o LPA
declarados na DFP; não é dado do mercado.
"""

import math
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime

import pytest
from test_carga_cvm import DFP
from test_carga_fre import INDICE, SECAO, _csv

from cvm_provider import CVMProvider
from sentinela.data import acoes_cvm, acoes_fre, series_cvm
from sentinela.data.acoes_cvm import MOTIVO_DOCUMENTO_DIFERENTE, MOTIVO_SEM_COMPOSICAO
from sentinela.data.pit import carga_cvm, leitura
from sentinela.data.store import migracoes
from sentinela.services import historico

CD_CVM, CNPJ = 20990, "00.776.574/0001-56"
D = datetime(2020, 6, 1, 15, tzinfo=UTC)
LUCRO, LPA_ON, PL = -318_238_000.0, -0.6794, 5_734_432_000.0
F = "468410362"  # ≈ 318.238.000 / 0,6794: r = 1 na Unidade declarada
FONTE_FRE = (
    "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/fre_cia_aberta_2020.zip"
)
COLETA = "2026-11-16T17:51:58+00:00"


def _fre(
    caminho, *, receb="2020-05-29", valor=F, inicio="2019-01-01", escala="Unidade"
):
    entrega = [CNPJ, "2020-01-01", "2", "AMERICANAS S.A.", "020990", "FRE", "90001", receb,
               "http://rad/90001"]  # fmt: skip
    conta = [CNPJ, "2020-01-01", "2", "90001", "AMERICANAS S.A.", inicio, "2019-12-31", "f",
             "Número de Ações, Ex-Tesouraria", valor, "Consolidado", "Real", escala]  # fmt: skip
    import zipfile

    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr("fre_cia_aberta_2020.csv", _csv(INDICE, [entrega]))
        zf.writestr(
            "fre_cia_aberta_informacao_financeira_2020.csv", _csv(SECAO, [conta])
        )
    return caminho


def _exercicio(tmp_path, fre=None, **ticker):
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        carga_cvm.carregar(conn, DFP, tipo="DFP", fonte="cvm", coleta=COLETA)
        if fre is not None:
            resumo = carga_cvm.carregar(
                conn, fre, tipo="FRE", fonte=FONTE_FRE, coleta=COLETA
            )
        provedor = historico.CVMProviderEm(conn, D, tmp_path / "pit", leitura.ESTRITO)
        indicadores = provedor.indicadores_da_serie(CD_CVM, 2019)
    serie = series_cvm.serie_anual(indicadores, 2019, **({"especie": "ON"} | ticker))
    (registro,) = [e for e in serie if e["exercicio"] == 2019]
    return registro, (resumo.hash_sha256 if fre is not None else None)


def test_e2e_dfp_sem_composicao_recebe_as_acoes_do_fre_conferidas(tmp_path):
    """[e2e] ZIPs oficiais → `carga_cvm` → banco → `CVMProviderEm` → `series_cvm`."""
    registro, hash_fre = _exercicio(tmp_path, _fre(tmp_path / "fre.zip"))

    assert registro["acoes"] == float(F)
    assert registro["acoes_origem"] == acoes_fre.ORIGEM
    assert registro["vpa"] == pytest.approx(PL / float(F))
    assert registro["lpa"] == LPA_ON  # o LPA continua o divulgado (item 5)
    assert "acoes" not in registro["motivos"] and "vpa" not in registro["motivos"]
    ligacao = registro["acoes_fre"]
    assert ligacao["conferencia"]["escala"] == "UNIDADE"
    assert ligacao["conferencia"]["classes"]["ON"]["razao"] == pytest.approx(
        1.0, rel=1e-6
    )
    assert ligacao["fre"] | {"link": None} == {
        "valor": F, "escala": "Unidade", "cnpj": CNPJ, "inicio": "2019-01-01",
        "fim": "2019-12-31", "referencia": "2020-01-01", "versao": "2", "documento": "90001",
        "entrega": "2020-05-29", "link": None, "perimetro": "Consolidado",
        "arquivo": "fre.zip", "fonte": FONTE_FRE, "coleta": COLETA, "hash_sha256": hash_fre,
        # o índice de entregas que prova o DT_RECEB, com a carga de onde veio
        "entrega_arquivo": "fre.zip", "entrega_fonte": FONTE_FRE, "entrega_coleta": COLETA,
        "entrega_sha256": hash_fre,
    }  # fmt: skip
    assert ligacao["dfp"]["documento"] == registro["proveniencia"]
    assert ligacao["dfp"]["lpa_basico_linhas"] == [
        {"conta": "3.99.01.01", "descricao": "ON", "valor": "-0.6794000000"}
    ]


@pytest.mark.parametrize(
    ("fre", "motivo"),
    [
        ({"receb": "2020-06-01"}, acoes_fre.MOTIVO_ENTREGA),  # entregue em D
        ({"valor": "468410"}, acoes_fre.MOTIVO_CONTRADITA.format(classe="ON")),
        ({"inicio": "2019-02-01"}, acoes_fre.MOTIVO_INTERVALO),
        ({"escala": ""}, acoes_fre.MOTIVO_UNIDADE),
    ],
    ids=["entrega-em-d", "unidade-contradita", "intervalo", "sem-unidade"],
)
def test_e2e_sem_conferencia_abstem_com_os_dois_motivos(tmp_path, fre, motivo):
    registro, _ = _exercicio(tmp_path, _fre(tmp_path / "fre.zip", **fre))

    assert registro["acoes"] is None and registro["vpa"] is None
    assert registro["motivos"]["acoes"] == f"{MOTIVO_SEM_COMPOSICAO}; {motivo}"
    assert registro["motivos"]["vpa"] == registro["motivos"]["acoes"]
    assert registro["acoes_fre"]["motivo"] == motivo
    assert "acoes_origem" not in registro


def test_e2e_sem_fre_no_banco_abstem_pela_conta_ausente(tmp_path):
    registro, _ = _exercicio(tmp_path)

    assert registro["acoes"] is None
    assert registro["motivos"]["acoes"] == (
        f"{MOTIVO_SEM_COMPOSICAO}; {acoes_fre.MOTIVO_AUSENTE}"
    )


def test_e2e_unit_abstem_porque_o_total_nao_decompoe(tmp_path):
    registro, _ = _exercicio(
        tmp_path, _fre(tmp_path / "fre.zip"),
        eh_unit=True, acoes_por_unit={"ON": 1, "PN": 2},
    )  # fmt: skip

    assert registro["acoes"] is None
    assert registro["acoes_fre"]["motivo"] == acoes_fre.MOTIVO_UNIT


# --- a ligação na série, direto -----------------------------------------------------------------

DIA = date(2020, 6, 1)


def _ind(**muda):
    ind = {
        "cnpj": CNPJ, "inicio": "2019-01-01", "fim": "2019-12-31",
        "lucro_controladores": 4_000_000.0, "pl_controladores": 10_000_000.0,
        "lpa_basico_por_classe": {"ON": [2.0]}, "composicao_capital": None,
        "composicao_motivo": MOTIVO_SEM_COMPOSICAO, "proveniencia": {"arquivo": "dfp.zip"},
        "fre": {"linhas": [_linha()], "entregas": [_entrega()], "dia": DIA},
    }  # fmt: skip
    return ind | muda


def _linha(**muda):
    return {
        "CNPJ_Companhia": CNPJ, "Data_Referencia": "2020-01-01", "Versao": "1",
        "ID_Documento": "9", "Data_Inicio_Exercicio_Social": "2019-01-01",
        "Data_Fim_Exercicio_Social": "2019-12-31", "Codigo_Conta": "f",
        "Valor": "2000000", "Informacao_Financeira": "Consolidado", "Escala_Moeda": "Unidade",
    } | muda  # fmt: skip


def _entrega():
    return {"CNPJ_CIA": CNPJ, "DT_REFER": "2020-01-01", "VERSAO": "1", "ID_DOC": "9",
            "DT_RECEB": "2020-05-01", "LINK_DOC": "l"}  # fmt: skip


def _serie(ano=2019, **muda):
    return series_cvm.exercicio(ano, _ind(**muda), especie="ON")


def test_exemplo_da_ficha_pela_serie():
    registro = _serie()

    assert registro["acoes"] == 2_000_000.0
    assert registro["vpa"] == 5.0
    assert registro["lpa"] == 2.0


@pytest.mark.parametrize(
    "composicao",
    [
        {"composicao_capital": object(), "composicao_motivo": None},
        {"composicao_motivo": MOTIVO_DOCUMENTO_DIFERENTE},
        {
            "composicao_motivo": "quantidade de ações ausente ou inválida: QT_ACAO_ORDINARIA_CAP_INTEGR"
        },
    ],
    ids=["presente", "outro-documento", "invalida"],
)
def test_composicao_presente_ou_com_guarda_propria_tem_precedencia(composicao):
    assert series_cvm._ligacao_fre(2019, _ind(**composicao), eh_unit=False) is None


@pytest.mark.parametrize("ano", [2009, 2020])
def test_fora_de_2010_a_2019_nao_liga(ano):
    registro = _serie(ano)

    assert registro["acoes"] is None and "acoes_fre" not in registro
    assert registro["motivos"]["acoes"] == MOTIVO_SEM_COMPOSICAO


def test_sem_evidencia_do_fre_nada_muda():
    registro = _serie(fre=None)

    assert "acoes_fre" not in registro
    assert registro["motivos"]["acoes"] == MOTIVO_SEM_COMPOSICAO


def test_leitura_do_fre_falha_abstem_com_o_motivo_da_leitura():
    falha = {
        "motivo": "FRE indisponível no banco: no such table: fre_linhas",
        "dia": DIA,
    }
    registro = _serie(fre=falha)

    assert registro["acoes"] is None
    assert registro["acoes_fre"] | {"origem": None} == {
        "acoes": None, "origem": None, "motivo": falha["motivo"], "etapa": "leitura",
    }  # fmt: skip
    assert registro["motivos"]["acoes"] == f"{MOTIVO_SEM_COMPOSICAO}; {falha['motivo']}"
    assert series_cvm._ligacao_fre(2020, _ind(fre=falha), eh_unit=False) is None


@pytest.mark.parametrize(
    ("pl", "motivo"),
    [
        (None, acoes_cvm.MOTIVO_ROE_SEM_PL),
        (math.nan, "PL dos controladores inválido"),
        (True, "PL dos controladores inválido"),
    ],
)
def test_vpa_do_fre_exige_pl_finito(pl, motivo):
    registro = _serie(pl_controladores=pl)

    assert registro["acoes"] == 2_000_000.0
    assert registro["vpa"] is None
    assert registro["motivos"]["vpa"] == motivo


def test_vpa_do_fre_com_pl_negativo_segue_a_conta():
    assert _serie(pl_controladores=-10_000_000.0)["vpa"] == -5.0


def test_provedor_corrente_nao_tem_fre():
    assert CVMProvider().fre_do_cnpj(CNPJ) is None


def test_banco_sem_as_tabelas_do_fre_devolve_o_motivo(tmp_path):
    with closing(sqlite3.connect(":memory:")) as conn:
        provedor = historico.CVMProviderEm(conn, D, tmp_path, leitura.ESTRITO)
        fre = provedor.fre_do_cnpj(CNPJ)

    assert fre["dia"] == DIA
    assert fre["motivo"].startswith("FRE indisponível no banco: no such table")


def test_composicao_presente_vence_mesmo_com_o_motivo_da_falta():
    ind = _ind(composicao_capital=object())  # o motivo da falta não reabre a ligação

    assert series_cvm._ligacao_fre(2019, ind, eh_unit=False) is None


def test_composicao_de_outro_documento_mantem_o_motivo_proprio_na_serie():
    registro = _serie(composicao_motivo=MOTIVO_DOCUMENTO_DIFERENTE)

    assert registro["motivos"]["acoes"] == MOTIVO_DOCUMENTO_DIFERENTE
    assert "acoes_fre" not in registro


@pytest.mark.parametrize("ano", [2010, 2019])
def test_leitura_falha_nos_limites_da_janela_do_fre(ano):
    falha = {"motivo": "FRE indisponível no banco: x", "dia": DIA}

    ligacao = series_cvm._ligacao_fre(ano, _ind(fre=falha), eh_unit=False)

    assert ligacao["etapa"] == "leitura" and ligacao["acoes"] is None


@pytest.mark.parametrize(
    ("primeiro", "ultimo"), [(2010, 2018), (2020, 2029)], ids=["depois", "antes"]
)
def test_e2e_exercicio_fora_da_janela_nao_le_o_fre(
    tmp_path, monkeypatch, primeiro, ultimo
):
    """Pelo `CVMProviderEm`: fora de 2010 a 2019, o provedor nem consulta o FRE."""
    monkeypatch.setattr(acoes_fre, "PRIMEIRO_EXERCICIO", primeiro)
    monkeypatch.setattr(acoes_fre, "ULTIMO_EXERCICIO", ultimo)
    chamadas = []
    monkeypatch.setattr(
        historico.CVMProviderEm, "fre_do_cnpj", lambda self, cnpj: chamadas.append(cnpj)
    )

    registro, _ = _exercicio(tmp_path, _fre(tmp_path / "fre.zip"))

    assert chamadas == []
    assert "acoes_fre" not in registro
    assert registro["motivos"]["acoes"] == MOTIVO_SEM_COMPOSICAO
