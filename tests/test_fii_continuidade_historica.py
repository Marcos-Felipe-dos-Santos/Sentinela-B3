"""Continuidade histórica do FII sem a B3 (ficha FII 1.4, §3d, D1 e D2; F4-D02b).

Pelo produtor real: o Informe Mensal oficial de 2023 (`inf_mensal_fii_2023.zip`, cotas
constantes) e o de dezembro de 2022 entram no banco por `carga_cvm`; o COTAHIST anual no
leiaute oficial entra por `b3_cotahist.carregar`. O `MotorHistorico` lê o Informe remontado em
D, mede o preço e a cobertura D2, e `rendimento_fii.avaliar` aplica a D1. Emissão, desdobramento,
salto de VP e redução de cotas são variações do mesmo Informe oficial.
"""

import io
import math
import sqlite3
import zipfile
from contextlib import closing
from datetime import UTC, date, datetime

import pandas as pd
import pytest
from test_calendario_proventos import _cabecalho, _dias_uteis
from test_carga_cvm import FII
from test_cotahist import _linha
from test_dy_fii_historico import CNPJ, _informe_de_2022

from sentinela.data import fii_elegibilidade as fe
from sentinela.data import rendimento_fii
from sentinela.data.pit import carga_cvm
from sentinela.data.providers import b3_cotahist
from sentinela.data.store import migracoes
from sentinela.services import historico

AS_OF = datetime(
    2024, 1, 20, 15, tzinfo=UTC
)  # sábado; Informe de dez/2023 entregue em 15/01
D = date(2024, 1, 20)
ISIN = "BRFVPQCTF015"
TICKER = "TSTF11"
COLETA = "2026-12-05T12:00:00+00:00"


def _informe(pasta, muda=None, versao_em_d=False, sem_isin=False):
    """O Informe oficial de 2023, com `muda(tabela_do_complemento)` aplicado.

    `versao_em_d`: dezembro ganha a versão 2, entregue no próprio D, com 10% mais cotas.
    """
    destino = pasta / "inf_mensal_fii_2023.zip"
    with zipfile.ZipFile(FII) as origem, zipfile.ZipFile(destino, "w") as zf:
        for nome in origem.namelist():
            tabela = pd.read_csv(
                origem.open(nome), sep=";", encoding="latin-1", dtype=str
            )
            if muda is not None and "complemento" in nome:
                tabela = muda(tabela)
            if sem_isin and "Codigo_ISIN" in tabela:
                tabela["Codigo_ISIN"] = ""
            if versao_em_d:
                nova = tabela[tabela["Data_Referencia"] == "2023-12-01"].copy()
                nova["Versao"] = "2"
                if "Data_Entrega" in nova:
                    nova["Data_Entrega"] = D.isoformat()
                if "Cotas_Emitidas" in nova:
                    nova["Cotas_Emitidas"] = [
                        repr(float(v) * 1.1) for v in nova["Cotas_Emitidas"]
                    ]
                tabela = pd.concat([tabela, nova])
            texto = io.StringIO()
            tabela.to_csv(texto, sep=";", index=False)
            zf.writestr(nome, texto.getvalue().encode("latin-1"))
    return destino


def _a_partir_de_julho(coluna, fator):
    def muda(tabela):
        julho = tabela["Data_Referencia"] >= "2023-07-01"
        tabela.loc[julho, coluna] = [
            repr(float(v) * fator) for v in tabela.loc[julho, coluna]
        ]
        return tabela

    return muda


def _cotahist(pasta, ano, geracao, fundo, extra=None):
    """ZIP anual: um papel de mercado em todo dia útil e o fundo nos dias de `fundo`."""
    linhas = [_cabecalho(ano, geracao)]
    for dia in _dias_uteis(date(ano, 1, 1), min(geracao, date(ano, 12, 31))):
        data = dia.strftime("%Y%m%d")
        linhas.append(_linha(DATA=data, CODNEG="TSTA3", CODISI="BRTSTAACNOR1"))
        if dia in fundo:
            linhas.append(
                _linha(DATA=data, CODNEG=TICKER, CODBDI="12", ESPECI="CI",
                       CODISI=ISIN, PREULT=f"{fundo[dia]:013d}",
                       **(extra or {}).get(dia, {}))
            )  # fmt: skip
    caminho = pasta / f"COTAHIST_A{ano}.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            f"COTAHIST_A{ano}.TXT", ("\n".join(linhas) + "\n").encode("latin-1")
        )
    return caminho


def _fundo_todo_dia(centavos=8000, ate=date(2024, 1, 19)):
    return {d: centavos for d in _dias_uteis(date(2023, 12, 1), ate)}


def _avaliar(
    tmp_path,
    muda=None,
    fundo=None,
    geracao_2024=date(2024, 1, 19),
    versao_em_d=False,
    sem_isin=False,
    extra=None,
):
    fundo = _fundo_todo_dia() if fundo is None else fundo
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        for arquivo in (
            _informe(tmp_path, muda, versao_em_d, sem_isin),
            _informe_de_2022(tmp_path),
        ):
            carga_cvm.carregar(
                conn, arquivo, tipo="FII_INFORME", fonte="cvm", coleta=COLETA
            )
        for ano, geracao in ((2023, date(2024, 1, 2)), (2024, geracao_2024)):
            pasta = tmp_path / f"c{ano}"
            pasta.mkdir()
            arquivo = _cotahist(pasta, ano, geracao, fundo, extra)
            b3_cotahist.carregar(
                conn, arquivo, fonte=f"b3:{arquivo.name}", coleta=COLETA
            )
        motor = historico.MotorHistorico(conn, AS_OF, tmp_path / "pit", pd.DataFrame())
        dados = {"ticker": TICKER, "classe_ativo": "FII", "cnpj": CNPJ}
        motor._buscar_yfinance(TICKER, dados)
        motor._buscar_rendimento_fii(TICKER, dados, as_of=AS_OF)
    informe = dados["informe_fii"]
    medida = rendimento_fii.avaliar(
        informe["registros"],
        informe["composicoes"],
        b3=None,
        codigo=TICKER[:4],
        isin=informe.get("isin"),
        preco=dados["preco_atual"],
        dia_as_of=D,
        continuidade=dados.get("continuidade_fii"),
    )
    return medida, dados


def test_fundo_com_cotas_constantes_passa(tmp_path):
    medida, dados = _avaliar(tmp_path)
    assert not isinstance(medida, rendimento_fii.Abstencao), medida
    historica = medida["continuidade_historica"]
    assert len(historica["pares"]) == 12
    assert all(par["q"] == 0 for par in historica["pares"])
    assert historica["pares"][-1]["mes"] == "2023-12"
    cobertura = historica["cobertura"]
    assert (cobertura["ancora"], cobertura["fim"]) == ("2023-12-29", "2024-01-19")
    assert cobertura["pregoes"] == len(_dias_uteis(date(2024, 1, 1), date(2024, 1, 19)))
    assert dados["data_preco"] == "2024-01-19" and dados["preco_atual"] == 80.0
    assert medida["avisos"] == [fe.AVISO_SEM_CONFERENCIA]


@pytest.mark.parametrize(
    ("muda", "motivo"),
    [
        (_a_partir_de_julho("Cotas_Emitidas", 1.1), fe.MOTIVO_EMISSAO.format(mes="2023-07")),
        (
            lambda t: _a_partir_de_julho("Valor_Patrimonial_Cotas", 0.8)(
                _a_partir_de_julho("Cotas_Emitidas", 1.25)(t)
            ),
            fe.MOTIVO_SUSPEITA.format(mes="2023-07"),
        ),
        (_a_partir_de_julho("Valor_Patrimonial_Cotas", 1.3), fe.MOTIVO_SALTO_VP.format(mes="2023-07")),
        (_a_partir_de_julho("Cotas_Emitidas", (2800149 - 32) / 2800149),
         fe.MOTIVO_REDUCAO.format(mes="2023-07")),
    ],
    ids=["emissao-sem-k_PL", "desdobramento-5-para-4", "salto-de-vp", "reducao-de-32-cotas"],
)  # fmt: skip
def test_evento_de_cotas_abstem_com_o_motivo_da_ficha(tmp_path, muda, motivo):
    medida, _ = _avaliar(tmp_path, muda)
    assert medida == rendimento_fii.Abstencao(motivo)


def test_pregao_sem_negocio_do_fundo_abstem_pela_tolerancia_zero(tmp_path):
    fundo = _fundo_todo_dia()
    del fundo[date(2024, 1, 10)]
    medida, _ = _avaliar(tmp_path, fundo=fundo)
    assert medida == rendimento_fii.Abstencao(
        fe.MOTIVO_LACUNA.format(faltantes=1, inicio="2023-12-29", fim="2024-01-19",
                                causa=fe.CAUSA_SEM_NEGOCIO)
    )  # fmt: skip


def test_salto_de_preco_fora_da_banda_abstem(tmp_path):
    fundo = _fundo_todo_dia()
    fundo[date(2024, 1, 10)] = 5000  # −37,5% num pregão
    medida, _ = _avaliar(tmp_path, fundo=fundo)
    assert medida == rendimento_fii.Abstencao(
        fe.MOTIVO_SALTO_PRECO.format(antes="2024-01-09", depois="2024-01-10")
    )


def test_cotahist_gerado_em_d_nao_prova_a_cobertura(tmp_path):
    medida, _ = _avaliar(tmp_path, geracao_2024=D)
    assert isinstance(medida, rendimento_fii.Abstencao)
    assert medida.motivo.endswith("cobertura indeterminada")


def test_sem_fechamento_no_mes_final_abstem_sem_ancora(tmp_path):
    fundo = {d: c for d, c in _fundo_todo_dia().items() if d.year == 2024}
    medida, _ = _avaliar(tmp_path, fundo=fundo)
    assert medida == rendimento_fii.Abstencao(
        fe.MOTIVO_SEM_ANCORA.format(mes="2023-12")
    )


# ── D1 pura: os limites da banda e o limiar ainda não aprovado ──────────────────────────


@pytest.mark.parametrize(
    ("vp1", "passa"), [(5.0, True), (3.0, True), (5.0001, False), (2.9999, False)]
)
def test_limites_inclusivos_da_banda_de_vp(vp1, passa):
    r = fe.continuidade_de_cotas([("2023-01", 10.0, 4.0), ("2023-02", 10.0, vp1)])
    assert isinstance(r, list) is passa
    if passa:
        assert r[0]["v"] == pytest.approx(vp1 / 4 - 1)


def test_emissao_com_limiar_mede_p_sobre_q():
    serie = [("2023-01", 100.0, 10.0), ("2023-02", 110.0, 10.0)]  # q = 10%, p = 10%
    assert fe.continuidade_de_cotas(serie) == fe.Abstencao(
        fe.MOTIVO_EMISSAO.format(mes="2023-02")
    )
    assert fe.K_PL_APROVADO is None
    (par,) = fe.continuidade_de_cotas(serie, k_pl=1.0)  # igualdade no limiar passa
    assert par["p"] / par["q"] == pytest.approx(1.0)
    assert par["pl"] == (1000.0, 1100.0)
    assert fe.continuidade_de_cotas(serie, k_pl=1.01) == fe.Abstencao(
        fe.MOTIVO_SUSPEITA.format(mes="2023-02")
    )


# ── O caminho de hoje não muda ──────────────────────────────────────────────────────────


def test_com_a_b3_a_continuidade_historica_nao_e_lida(tmp_path):
    medida, dados = _avaliar(tmp_path)
    informe = dados["informe_fii"]
    b3 = {
        "code": TICKER[:4],
        "cashDividends": [],
        "stockDividends": [],
        "subscriptions": [],
    }
    assert fe.resposta_b3_valida(b3, TICKER[:4])
    com_b3 = rendimento_fii.avaliar(
        informe["registros"], informe["composicoes"], b3=b3, codigo=TICKER[:4],
        isin=informe.get("isin"), preco=dados["preco_atual"], dia_as_of=D,
        continuidade={"mes_final": "2023-12", "abstencao": "não deve ser lida"},
    )  # fmt: skip
    assert "continuidade_historica" not in com_b3
    assert com_b3["rendimento_12m"] == medida["rendimento_12m"]


def test_versao_entregue_em_d_fica_fora_e_o_trio_e_o_da_elegivel(tmp_path):
    medida, dados = _avaliar(tmp_path, versao_em_d=True)
    assert not isinstance(medida, rendimento_fii.Abstencao), medida
    registros = dados["informe_fii"]["registros"]
    # O produtor (Informe remontado em D) já deixa de fora a versão entregue em D.
    dezembro = [r for r in registros if r["Data_Referencia"] == "2023-12-01"]
    assert [(r["Versao"], r["Data_Entrega"]) for r in dezembro] == [("1", "2024-01-15")]
    assert medida["continuidade_historica"]["pares"][-1]["cotas"] == (
        2800149.0,
        2800149.0,
    )
    # E o consumidor também, se ela chegar: a versão 2 de D, com 10% mais cotas, não é lida.
    v2 = {**dezembro[0], "Versao": "2", "Data_Entrega": D.isoformat(),
          "Cotas_Emitidas": str(2800149 * 1.1)}  # fmt: skip
    informe = dados["informe_fii"]
    com_v2 = rendimento_fii.avaliar(
        [*registros, v2], informe["composicoes"], b3=None, codigo=TICKER[:4],
        isin=ISIN, preco=dados["preco_atual"], dia_as_of=D,
        continuidade=dados["continuidade_fii"],
    )  # fmt: skip
    assert com_v2["continuidade_historica"] == medida["continuidade_historica"]


def test_sem_isin_ou_com_outro_mes_final_abstem(tmp_path):
    medida, dados = _avaliar(tmp_path)
    informe = dados["informe_fii"]

    def com(continuidade):
        return rendimento_fii.avaliar(
            informe["registros"], informe["composicoes"], b3=None, codigo=TICKER[:4],
            isin=ISIN, preco=dados["preco_atual"], dia_as_of=D, continuidade=continuidade,
        )  # fmt: skip

    assert com({"mes_final": "2023-12", "abstencao": fe.MOTIVO_SEM_ISIN}) == (
        rendimento_fii.Abstencao(fe.MOTIVO_SEM_ISIN)
    )
    outro = {**dados["continuidade_fii"], "mes_final": "2023-11"}
    assert com(outro) == rendimento_fii.Abstencao(
        rendimento_fii.MOTIVO_COBERTURA_OUTRO_MES
    )
    assert com(dados["continuidade_fii"])["rendimento_12m"] == medida["rendimento_12m"]


# ── Produtor: identidade, negócios e fator de cotação ───────────────────────────────────


def test_informe_sem_isin_abstem_pela_identidade(tmp_path):
    medida, dados = _avaliar(tmp_path, sem_isin=True)
    assert dados["continuidade_fii"] == {
        "mes_final": "2023-12",
        "abstencao": fe.MOTIVO_SEM_ISIN,
    }
    assert medida == rendimento_fii.Abstencao(fe.MOTIVO_SEM_ISIN)


def test_pregao_com_zero_negocios_e_preco_invalido(tmp_path):
    extra = {date(2024, 1, 10): {"TOTNEG": "00000"}}
    _, dados = _avaliar(tmp_path, extra=extra)
    assert dados["continuidade_fii"] == {
        "mes_final": "2023-12",
        "abstencao": fe.MOTIVO_LACUNA.format(faltantes=1, inicio="2023-12-29",
                                             fim="2024-01-19", causa=fe.CAUSA_PRECO_INVALIDO),
    }  # fmt: skip


def test_fator_de_cotacao_divide_o_fechamento(tmp_path):
    fundo = _fundo_todo_dia(centavos=80000)
    extra = {d: {"FATCOT": "0000010"} for d in fundo}
    medida, dados = _avaliar(tmp_path, fundo=fundo, extra=extra)
    assert dados["preco_atual"] == 80.0
    assert dados["continuidade_fii"]["cobertura"]["fim"] == "2024-01-19"
    assert not isinstance(medida, rendimento_fii.Abstencao), medida


# ── D2 pura ─────────────────────────────────────────────────────────────────────────────

CAL = {"pregoes": ["2024-01-02", "2024-01-03", "2024-01-04"], "fim": "2024-01-04",
       "fonte": "B3", "cargas": {"h": "2024-01-04"}}  # fmt: skip


def _cobertura(fechamentos, preco=None, data_preco="2024-01-04", calendario=CAL):
    ultimo = fechamentos.get("2024-01-04") or [None]
    return fe.cobertura_de_precos(
        calendario, fechamentos, ancora="2024-01-02",
        preco=ultimo[0] if preco is None else preco, data_preco=data_preco,
    )  # fmt: skip


def test_cobertura_valida_traz_a_proveniencia():
    assert _cobertura({"2024-01-02": [100.0], "2024-01-03": [101.0],
                       "2024-01-04": [102.0]}) == {
        "ancora": "2024-01-02", "fim": "2024-01-04", "pregoes": 2,
        "fonte": "B3", "cargas": {"h": "2024-01-04"},
    }  # fmt: skip


def test_abstencao_do_calendario_passa_com_o_motivo():
    class Outra:
        motivo = "calendário sem a carga"

    assert _cobertura({}, calendario=Outra()) == fe.Abstencao("calendário sem a carga")


@pytest.mark.parametrize(
    "ancora", [[], [100.0, 101.0], [0.0], [math.nan], ["100"], [math.inf]]
)
def test_ancora_invalida_abstem(ancora):
    fechamentos = {"2024-01-03": [100.0], "2024-01-04": [100.0]}
    if ancora:
        fechamentos["2024-01-02"] = ancora
    assert _cobertura(fechamentos) == fe.Abstencao(
        fe.MOTIVO_SEM_ANCORA.format(mes="2024-01")
    )


@pytest.mark.parametrize("ruim", [[100.0, 99.0], [0.0], [-1.0], [math.nan], ["100"]])
def test_preco_invalido_no_pregao_e_contado_com_as_faltas(ruim):
    r = _cobertura({"2024-01-02": [100.0], "2024-01-03": ruim}, preco=100.0)
    assert r == fe.Abstencao(fe.MOTIVO_LACUNA.format(
        faltantes=2, inicio="2024-01-02", fim="2024-01-04", causa=fe.CAUSA_SEM_NEGOCIO))  # fmt: skip
    r = _cobertura({"2024-01-02": [100.0], "2024-01-03": ruim, "2024-01-04": [100.0]})
    assert r == fe.Abstencao(fe.MOTIVO_LACUNA.format(
        faltantes=1, inicio="2024-01-02", fim="2024-01-04", causa=fe.CAUSA_PRECO_INVALIDO))  # fmt: skip


@pytest.mark.parametrize(
    ("depois", "passa"),
    [(125.0, True), (75.0, True), (125.0001, False), (74.9999, False), (0.5, False)],
)
def test_limites_inclusivos_da_banda_de_preco(depois, passa):
    r = _cobertura(
        {"2024-01-02": [100.0], "2024-01-03": [depois], "2024-01-04": [depois]}
    )
    assert isinstance(r, dict) is passa
    if not passa:
        assert r == fe.Abstencao(
            fe.MOTIVO_SALTO_PRECO.format(antes="2024-01-02", depois="2024-01-03")
        )


@pytest.mark.parametrize(
    ("preco", "data"), [(102.5, "2024-01-04"), (102.0, "2024-01-03")]
)
def test_preco_de_analise_fora_do_ultimo_pregao_abstem(preco, data):
    fechamentos = {"2024-01-02": [100.0], "2024-01-03": [101.0], "2024-01-04": [102.0]}
    assert _cobertura(fechamentos, preco=preco, data_preco=data) == fe.Abstencao(
        fe.MOTIVO_PRECO_FORA
    )


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(0.5, True), (1, True), (0, False), (0.0, False), (-0.5, False),
     (math.nan, False), (math.inf, False), ("1", False), (None, False)],
)  # fmt: skip
def test_positivo(valor, esperado):
    assert fe.positivo(valor) is esperado


def test_ultimo_dia_do_mes_sem_negocio_vira_lacuna_e_nao_ancora(tmp_path):
    extra = {date(2023, 12, 29): {"TOTNEG": "00000"}}
    _, dados = _avaliar(tmp_path, extra=extra)
    assert dados["continuidade_fii"] == {
        "mes_final": "2023-12",
        "abstencao": fe.MOTIVO_LACUNA.format(faltantes=1, inicio="2023-12-28",
                                             fim="2024-01-19", causa=fe.CAUSA_PRECO_INVALIDO),
    }  # fmt: skip
