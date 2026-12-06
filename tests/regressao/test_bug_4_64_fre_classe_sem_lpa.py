"""BUG-4-64 (F4-C48): uma DRE sem LPA de toda classe documentada impede a ligação FRE."""

import sqlite3
import zipfile
from contextlib import closing

import pandas as pd
import pytest
from test_bug_4_54_fre_perimetro_da_dre import CD_CVM, CNPJ, COLETA, NOME, D, _dfp, _fre
from test_universo_pit import _fca_sintetico

from sentinela.data import acoes_fre, series_cvm
from sentinela.data.pit import carga_cvm, leitura
from sentinela.data.store import migracoes
from sentinela.services.historico import CVMProviderEm, MotorHistorico

MEMBRO_DRE = "dfp_cia_aberta_DRE_con_2019.csv"


def _dfp_com_pn(tmp_path, lpa_pn, classe):
    original = _dfp(tmp_path / "dfp.zip", "con")
    if lpa_pn is None:
        return original
    alterado = tmp_path / "dfp_com_pn.zip"
    with zipfile.ZipFile(original) as fonte, zipfile.ZipFile(alterado, "w") as saida:
        for nome in fonte.namelist():
            bytes_csv = fonte.read(nome)
            if nome == MEMBRO_DRE:
                linha_on = next(
                    linha
                    for linha in bytes_csv.splitlines()
                    if b";3.99.01.01;" in linha
                )
                linha_pn = linha_on.replace(
                    b";3.99.01.01;ON;2.00000;",
                    f";3.99.01.02;{classe};{lpa_pn};".encode(),
                )
                assert linha_pn != linha_on
                bytes_csv = bytes_csv.rstrip() + b"\n" + linha_pn + b"\n"
            saida.writestr(nome, bytes_csv)
    return alterado


def _registro(tmp_path, lpa_pn, *, pelo_motor=False, classe_fca=None):
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        carga_cvm.carregar(
            conn,
            _dfp_com_pn(tmp_path, lpa_pn, classe_fca or "PN"),
            tipo="DFP",
            fonte="cvm",
            coleta=COLETA,
        )
        carga_cvm.carregar(
            conn, _fre(tmp_path / "fre.zip", ["Consolidado"]), tipo="FRE",
            fonte="cvm", coleta=COLETA,
        )  # fmt: skip
        if pelo_motor:
            referencia = "2020-01-01"
            base = {
                "CNPJ_Companhia": CNPJ,
                "Data_Referencia": referencia,
                "Versao": "1",
                "Data_Inicio_Negociacao": "2019-01-01",
            }
            _fca_sintetico(
                conn, tmp_path, [(CNPJ, referencia, "1", "2020-05-29", CD_CVM)],
                [
                    base | {"Valor_Mobiliario": "Ações Ordinárias", "Codigo_Negociacao": "TSTA3"},
                    base | {"Valor_Mobiliario": "Ações Preferenciais", "Codigo_Negociacao": "TSTA5",
                            "Sigla_Classe_Acao_Preferencial": classe_fca or ""},
                ],
                ano=2020,
            )  # fmt: skip
            cadastro = pd.DataFrame(
                [
                    {
                        "CNPJ_CIA": CNPJ,
                        "DENOM_SOCIAL": NOME,
                        "CD_CVM": CD_CVM,
                        "SIT": "ATIVO",
                    }
                ]
            )
            motor = MotorHistorico(conn, D, tmp_path / "pit", cadastro)
            dados = {"riscos_dados": []}
            motor._aplicar_referencia("TSTA3", dados)
            assert dados["especies_da_companhia"] == ["ON", "PN"]
            if classe_fca is not None:
                assert dados["classes_preferenciais"] == [classe_fca]
            motor._serie_cvm("TSTA3", dados, motor.cvm, int(CD_CVM), "empresa", as_of=D)
            return next(
                r for r in dados["serie_cvm"]["exercicios"] if r["exercicio"] == 2019
            )
        provedor = CVMProviderEm(conn, D, tmp_path / "pit", leitura.ESTRITO)
        indicadores = provedor.indicadores_da_serie(int(CD_CVM), 2019)
    # O índice oficial do FCA entrega essa lista ao produtor da série.
    serie = series_cvm.serie_anual(
        indicadores, 2019, especie="ON", classes_preferenciais=["PN"]
    )
    return next(r for r in serie if r["exercicio"] == 2019)


@pytest.mark.parametrize("lpa_pn", ["0.00000", None], ids=["zero", "ausente"])
def test_classe_pn_documentada_sem_lpa_impede_ligacao(tmp_path, lpa_pn):
    registro = _registro(tmp_path, lpa_pn)
    assert registro["lpa"] == 2.0
    assert registro["acoes"] is None and registro["vpa"] is None
    assert registro["acoes_fre"]["motivo"] == acoes_fre.MOTIVO_CLASSE.format(
        classe="PN"
    )


def test_lpa_valido_das_duas_classes_permite_ligacao(tmp_path):
    registro = _registro(tmp_path, "2.00000")
    assert registro["acoes"] == 2_000_000
    assert registro["vpa"] == 5.0
    assert set(registro["acoes_fre"]["conferencia"]["classes"]) == {"ON", "PN"}


def test_motor_encaminha_pn_documentada_sem_sigla_de_classe(tmp_path):
    registro = _registro(tmp_path, None, pelo_motor=True)
    assert registro["lpa"] == 2.0
    assert registro["acoes"] is None and registro["vpa"] is None
    assert registro["acoes_fre"]["motivo"] == acoes_fre.MOTIVO_CLASSE.format(
        classe="PN"
    )


def test_motor_requer_lpa_da_classe_pna_documentada(tmp_path):
    registro = _registro(tmp_path, None, pelo_motor=True, classe_fca="PNA")
    assert registro["acoes"] is None and registro["vpa"] is None
    assert registro["acoes_fre"]["motivo"] == acoes_fre.MOTIVO_CLASSE.format(
        classe="PNA"
    )


def test_motor_confere_pna_sem_exigir_lpa_adicional_de_pn(tmp_path):
    registro = _registro(tmp_path, "2.00000", pelo_motor=True, classe_fca="PNA")
    assert registro["acoes"] == 2_000_000
    assert registro["vpa"] == 5.0
    assert set(registro["acoes_fre"]["conferencia"]["classes"]) == {"ON", "PNA"}
