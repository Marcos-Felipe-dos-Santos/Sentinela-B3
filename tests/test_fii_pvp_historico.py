"""P/VP do FII no caminho histórico (ficha FII 1.4, §3d, aceite 2; F4-A07c).

Decisão do Marcos de 06/12/2026, opção (b): a regra vale só no `MotorHistorico`, com o golden
igual. A saída mostra a competência e a idade do VP; o P/VP abstém, com motivo próprio, com VP
inválido ou ausente, com mais de três meses civis no corte ou com base entre VP e preço
indeterminada. A lente de rendimento abstida não tira o P/VP de base comprovada.

Pelo produtor real: o Informe oficial de 2023 por `carga_cvm` e o COTAHIST no leiaute oficial
por `b3_cotahist.carregar`, como em `test_fii_continuidade_historica.py`; no fim, o serviço
histórico pelos recortes públicos do PVBI11 (F4-D03).
"""

import csv
import io
import sqlite3
import zipfile
from contextlib import closing
from datetime import UTC, date, datetime, timedelta

import pandas as pd
import pytest
from test_calendario_proventos import _dias_uteis
from test_carga_cvm import FII
from test_dy_fii_historico import CNPJ, _informe_de_2022
from test_fii_continuidade_historica import (
    COLETA,
    TICKER,
    _a_partir_de_julho,
    _cotahist,
    _informe,
)
from test_servico_historico import FII_PUBLICO, _analisar_fii

from sentinela.data import rendimento_fii
from sentinela.data.pit import carga_cvm
from sentinela.data.providers import b3_cotahist
from sentinela.data.store import migracoes
from sentinela.services import historico


def _vp_de_dezembro():
    """`Valor_Patrimonial_Cotas` de dez/2023 do fundo, lido do complemento oficial."""
    with zipfile.ZipFile(FII) as z:
        nome = next(n for n in z.namelist() if "complemento" in n)
        texto = z.read(nome).decode("latin-1")
    (linha,) = [
        linha
        for linha in csv.DictReader(io.StringIO(texto), delimiter=";")
        if linha["CNPJ_Fundo_Classe" if "CNPJ_Fundo_Classe" in linha else "CNPJ_Fundo"]
        == CNPJ
        and linha["Data_Referencia"] == "2023-12-01"
    ]
    return float(linha["Valor_Patrimonial_Cotas"].replace(",", "."))


def _dados(
    tmp_path, dia=date(2024, 1, 20), muda=None, fundo=None, sem_isin=False, cnpj=CNPJ
):
    """`dados` do FII depois do Informe (CVM) e do rendimento pelo motor histórico em `dia`."""
    ultimo = dia - timedelta(days=1)
    if fundo is None:
        fundo = {d: 8000 for d in _dias_uteis(date(2023, 12, 1), ultimo)}
    as_of = datetime(dia.year, dia.month, dia.day, 15, tzinfo=UTC)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        for arquivo in (
            _informe(tmp_path, muda, sem_isin=sem_isin),
            _informe_de_2022(tmp_path),
        ):
            carga_cvm.carregar(
                conn, arquivo, tipo="FII_INFORME", fonte="cvm", coleta=COLETA
            )
        for ano, geracao in ((2023, date(2024, 1, 2)), (2024, ultimo)):
            pasta = tmp_path / f"c{ano}"
            pasta.mkdir()
            arquivo = _cotahist(pasta, ano, geracao, fundo)
            b3_cotahist.carregar(
                conn, arquivo, fonte=f"b3:{arquivo.name}", coleta=COLETA
            )
        motor = historico.MotorHistorico(conn, as_of, tmp_path / "pit", pd.DataFrame())
        dados = {"ticker": TICKER, "classe_ativo": "FII", "cnpj": cnpj}
        motor._buscar_yfinance(TICKER, dados)
        motor._buscar_cvm_fii(TICKER, dados, as_of=as_of)
        motor._buscar_rendimento_fii(TICKER, dados, as_of=as_of)
        motor._pvp_fii(dados, motor.dia)  # a cascata aplica a regra depois do rendimento
    return dados


def test_base_comprovada_mostra_competencia_e_idade_e_mantem_o_pvp(tmp_path):
    dados = _dados(tmp_path)
    vp = _vp_de_dezembro()
    assert dados["vp_fii"] == {
        "competencia": "2023-12",
        "idade_meses": 1,
        "valor_cota": vp,
        "abstencao_pvp": None,
    }
    assert dados["pvp"] == pytest.approx(80.0 / vp, rel=1e-12)


@pytest.mark.parametrize(
    ("dia", "idade", "abstem"),
    [(date(2024, 3, 20), 3, False), (date(2024, 4, 20), 4, True)],
)
def test_vp_com_mais_de_tres_meses_civis_abstem_o_pvp(tmp_path, dia, idade, abstem):
    dados = _dados(tmp_path, dia=dia)
    vp_fii = dados["vp_fii"]
    assert (vp_fii["competencia"], vp_fii["idade_meses"]) == ("2023-12", idade)
    if abstem:
        assert vp_fii["abstencao_pvp"] == historico.MOTIVO_PVP_IDADE.format(
            competencia="2023-12", idade=4
        )
        assert "pvp" not in dados
    else:
        assert vp_fii["abstencao_pvp"] is None
        assert dados["pvp"] == pytest.approx(80.0 / _vp_de_dezembro(), rel=1e-12)


def test_lacuna_de_pregao_deixa_a_base_indeterminada(tmp_path):
    fundo = {d: 8000 for d in _dias_uteis(date(2023, 12, 1), date(2024, 1, 19))}
    del fundo[date(2024, 1, 10)]
    dados = _dados(tmp_path, fundo=fundo)
    assert "abstencao" in dados["continuidade_fii"]
    assert dados["vp_fii"]["competencia"] == "2023-12"
    assert dados["vp_fii"]["abstencao_pvp"] == historico.MOTIVO_PVP_BASE
    assert dados["vp_fii"]["abstencao_pvp"] == "base entre VP e preço indeterminada"
    assert "pvp" not in dados
    assert "pvp" not in dados["_field_sources"]


def test_informe_sem_isin_deixa_a_base_indeterminada(tmp_path):
    dados = _dados(tmp_path, sem_isin=True)
    assert dados["vp_fii"]["abstencao_pvp"] == historico.MOTIVO_PVP_BASE
    assert "pvp" not in dados


def test_vp_invalido_abstem_o_pvp(tmp_path):
    def zera_dezembro(tabela):
        dezembro = tabela["Data_Referencia"] == "2023-12-01"
        tabela.loc[dezembro, "Valor_Patrimonial_Cotas"] = "0"
        return tabela

    dados = _dados(tmp_path, muda=zera_dezembro)
    assert dados["vp_fii"]["abstencao_pvp"] == historico.MOTIVO_PVP_VP_INVALIDO
    assert "pvp" not in dados


def test_sem_cnpj_o_vp_fica_ausente(tmp_path):
    dados = _dados(tmp_path, cnpj=None)
    assert dados["vp_fii"] == {
        "competencia": None,
        "idade_meses": None,
        "valor_cota": None,
        "abstencao_pvp": historico.MOTIVO_PVP_VP_INVALIDO,
    }
    assert "pvp" not in dados


def test_lente_abstida_com_base_comprovada_mantem_o_pvp(tmp_path):
    """Salto de VP (D1) abstém a lente de rendimento; a base D2 do P/VP continua provada."""
    dados = _dados(tmp_path, muda=_a_partir_de_julho("Valor_Patrimonial_Cotas", 1.5))
    informe = dados["informe_fii"]
    medida = rendimento_fii.avaliar(
        informe["registros"], informe["composicoes"], b3=None, codigo=TICKER[:4],
        isin=informe.get("isin"), preco=dados["preco_atual"], dia_as_of=date(2024, 1, 20),
        continuidade=dados.get("continuidade_fii"),
    )  # fmt: skip
    assert isinstance(medida, rendimento_fii.Abstencao)
    assert dados["vp_fii"]["abstencao_pvp"] is None
    assert dados["pvp"] == pytest.approx(80.0 / (_vp_de_dezembro() * 1.5), rel=1e-12)


def test_servico_historico_mostra_a_competencia_e_o_pvp(tmp_path, monkeypatch):
    """[e2e] PVBI11 em 02/01/2026 pelos recortes públicos e pelo serviço histórico."""
    raw = _analisar_fii(tmp_path, monkeypatch, date(2026, 1, 2))
    with zipfile.ZipFile(FII_PUBLICO / "inf_mensal_fii_2025.zip") as z:
        texto = z.read("inf_mensal_fii_complemento_2025.csv").decode("latin-1")
    (novembro,) = [
        linha
        for linha in csv.DictReader(io.StringIO(texto), delimiter=";")
        if linha["Data_Referencia"] == "2025-11-01"
    ]
    vp = float(novembro["Valor_Patrimonial_Cotas"].replace(",", "."))
    assert raw["vp_fii"] == {
        "competencia": "2025-11",
        "idade_meses": 2,
        "valor_cota": vp,
        "abstencao_pvp": None,
    }
    assert raw["pvp"] == pytest.approx(82.0 / vp, rel=1e-12)


def _motor(dia=date(2024, 1, 20)):
    """Só o dia do motor: `_pvp_fii` lê `dados` e o dia dado, sem banco."""
    motor = historico.MotorHistorico.__new__(historico.MotorHistorico)
    motor.dia = dia
    return motor


BASE = {"mes_final": "2023-12", "cobertura": {"ancora": "2023-12-29"}}


@pytest.mark.parametrize(
    ("referencia", "vp", "competencia"),
    [("2023-12-01", 0.0, "2023-12"), ("ilegível", 100.0, None), (None, None, None)],
)
def test_vp_ou_competencia_invalidos_abstem_sem_valor(referencia, vp, competencia):
    dados = {"cvm_fii_dt_referencia": referencia, "vpa": vp, "pvp": 0.8,
             "continuidade_fii": BASE, "_field_sources": {"pvp": "CVM"}}  # fmt: skip
    _motor()._pvp_fii(dados, date(2024, 1, 20))
    assert dados["vp_fii"] == {
        "competencia": competencia,
        "idade_meses": None,
        "valor_cota": None,
        "abstencao_pvp": historico.MOTIVO_PVP_VP_INVALIDO,
    }
    assert "pvp" not in dados and dados["_field_sources"] == {}


@pytest.mark.parametrize(
    ("continuidade", "pvp", "motivo"),
    [
        (BASE, 0.8, None),
        ({**BASE, "mes_final": "2023-11"}, 0.8, historico.MOTIVO_PVP_BASE),
        ({"mes_final": "2023-12", "abstencao": "x"}, 0.8, historico.MOTIVO_PVP_BASE),
        (None, 0.8, historico.MOTIVO_PVP_BASE),
        (BASE, None, historico.MOTIVO_PVP_BASE),
        (BASE, -0.8, historico.MOTIVO_PVP_BASE),
    ],
)
def test_base_do_proprio_vp_ate_o_preco(continuidade, pvp, motivo):
    """A cobertura D2 tem de partir do mês do próprio VP, com P/VP positivo."""
    dados = {"cvm_fii_dt_referencia": "2023-12-01", "vpa": 100.0, "pvp": pvp,
             "continuidade_fii": continuidade, "_field_sources": {"pvp": "CVM"}}  # fmt: skip
    _motor()._pvp_fii(dados, date(2024, 1, 20))
    assert dados["vp_fii"] == {
        "competencia": "2023-12",
        "idade_meses": 1,
        "valor_cota": 100.0,
        "abstencao_pvp": motivo,
    }
    assert ("pvp" in dados) is (motivo is None)
    assert ("pvp" in dados["_field_sources"]) is (motivo is None)
