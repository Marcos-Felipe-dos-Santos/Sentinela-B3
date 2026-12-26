"""Disco cheio, ZIP estragado, banco com erro ou universo vazio não terminam `concluido` (F4B-09).

Os leitores da CVM tratam `OSError` como fonte ausente: a lente se abstinha, com motivo de dado,
e o dia saía `concluido`. A ausência legítima de documento continua abstenção.
"""

import errno
import json
import sqlite3
import zipfile
from contextlib import closing
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
import test_servico_historico
from test_servico_historico import CADASTRO

import cvm_fii_provider
import cvm_provider
from sentinela import cli
from sentinela.data.pit import remontagem
from sentinela.data.providers import macro
from sentinela.services import analyze_asset, fechamento, historico

banco = test_servico_historico.banco  # fixture

D = datetime(2020, 3, 2, 15, tzinfo=UTC)


def _motor(conn, tmp_path):
    return historico.MotorHistorico(conn, D, tmp_path / "pit", CADASTRO)


def _falhar(erro):
    def falha(*a, **k):
        raise erro

    return falha


DISCO_CHEIO = OSError(errno.ENOSPC, "No space left on device")


@pytest.mark.parametrize(
    ("alvo", "nome", "erro"),
    [
        (remontagem, "zip_cia_em", DISCO_CHEIO),
        (cvm_provider, "ler_csv_zip", OSError(errno.EIO, "Input/output error")),
        (cvm_provider, "ler_csv_zip", zipfile.BadZipFile("Bad CRC-32")),
        (cvm_provider.proveniencia, "registrar_arquivo", DISCO_CHEIO),
    ],
)
def test_falha_do_disco_nao_vira_abstencao(
    banco,
    tmp_path,
    monkeypatch,
    alvo,
    nome,
    erro,
):
    monkeypatch.setattr(alvo, nome, _falhar(erro))
    motor = _motor(banco, tmp_path)
    with pytest.raises(
        historico.FalhaDeLeitura, match="falha de leitura na análise de AMER3"
    ):
        motor.buscar_dados_ticker_em("AMER3", D)


@pytest.mark.parametrize(
    ("alvo", "nome"),
    [
        (remontagem, "zip_informe_em"),
        (cvm_fii_provider, "ler_csv_zip"),
        (cvm_fii_provider.proveniencia, "registrar_arquivo"),
    ],
)
def test_falha_do_disco_no_informe_do_fii(banco, tmp_path, monkeypatch, alvo, nome):
    motor = _motor(banco, tmp_path)
    caminho = tmp_path / "inf_mensal_fii_2020.zip"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr("inf_mensal_fii_geral_2020.csv", "CNPJ_Fundo_Classe\n1\n")
        zf.writestr("inf_mensal_fii_complemento_2020.csv", "CNPJ_Fundo_Classe\n1\n")
    monkeypatch.setattr(alvo, nome, _falhar(DISCO_CHEIO))
    leituras = {
        "zip_informe_em": lambda p: p.baixar_informe(2020),
        "ler_csv_zip": lambda p: p._tabela(caminho, "geral"),
        "registrar_arquivo": lambda p: p._registrar_arquivo(caminho, "u", "d", "2020"),
    }
    monkeypatch.setattr(
        historico.MarketEngine, "buscar_dados_ticker", lambda self, t, as_of=None: {}
    )
    with pytest.raises(OSError, match="No space left"):
        leituras[nome](motor.cvm_fii)
    with pytest.raises(
        historico.FalhaDeLeitura
    ):  # a cascata engoliu o erro; o motor cobra
        motor.buscar_dados_ticker_em("TSTE11", D)


def test_secao_do_informe_que_falha_na_leitura_do_complemento(
    banco, tmp_path, monkeypatch
):
    provedor = _motor(banco, tmp_path).cvm_fii
    monkeypatch.setattr(cvm_fii_provider.zipfile, "ZipFile", _falhar(DISCO_CHEIO))
    with pytest.raises(OSError):
        provedor._parsear_complemento(tmp_path / "x.zip", 2020)
    assert provedor.falhas == [DISCO_CHEIO]


def test_erro_do_banco_na_serie_macro_e_falha_e_tabela_ausente_nao(
    banco,
    tmp_path,
    monkeypatch,
):
    motor = _motor(banco, tmp_path)
    ausente = sqlite3.OperationalError("no such table: series_macro")
    ausente.sqlite_errorcode = sqlite3.SQLITE_ERROR
    monkeypatch.setattr(macro, "registro_do_banco", _falhar(ausente))
    assert motor.buscar_dados_ticker_em("AMER3", D)["taxa_real"]["abstencao"]
    disco = sqlite3.OperationalError("disk I/O error")
    disco.sqlite_errorcode = sqlite3.SQLITE_IOERR_READ
    monkeypatch.setattr(macro, "registro_do_banco", _falhar(disco))
    with pytest.raises(historico.FalhaDeLeitura, match="disk I/O error"):
        motor.buscar_dados_ticker_em("AMER3", D)


def test_ausencia_legitima_continua_abstencao(banco, tmp_path):
    # O banco não tem ITR nem DFP de anos anteriores: documento ausente, não falha do disco.
    motor = _motor(banco, tmp_path)
    dados = motor.buscar_dados_ticker_em("AMER3", D)
    assert dados["cvm_disponivel"] is True
    assert dados["ttm_cvm"]["abstencao"]
    assert motor.cvm.falhas == motor.cvm_fii.falhas == motor.falhas == []


def _fechar(conn, tmp_path, monkeypatch):
    """Fechamento de um ativo pelo serviço offline real, com o banco do teste em arquivo."""
    tmp_path.mkdir()
    arquivo = tmp_path / "banco.db"
    with closing(sqlite3.connect(arquivo)) as copia:
        conn.commit()
        conn.backup(copia)
    monkeypatch.setattr(historico, "DIRETORIO", tmp_path / "h")
    cadastro = tmp_path / "cad.csv"
    CADASTRO.to_csv(cadastro, sep=";", index=False, encoding="latin-1")
    monkeypatch.setattr(historico, "CADASTRO", cadastro)
    from fii_engine import FIIEngine
    from technical_engine import TechnicalEngine
    from valuation_engine import ValuationEngine

    servico = analyze_asset.AnalysisService(
        None, ValuationEngine(), FIIEngine(), TechnicalEngine(), hoje=date(2020, 3, 2)
    )
    with closing(sqlite3.connect(arquivo)) as aberta:
        return fechamento.executar(
            aberta, as_of=D, agora=D, tickers=["AMER3"], saida=tmp_path / "saida",
            analisar=lambda t: servico.analisar(
                t, D, use_ai=False, offline=True, banco_offline=arquivo
            ),
        )  # fmt: skip


def test_disco_cheio_no_fechamento_sai_com_falhas(banco, tmp_path, monkeypatch):
    assert _fechar(banco, tmp_path / "a", monkeypatch).estado == fechamento.CONCLUIDO
    monkeypatch.setattr(remontagem, "zip_cia_em", _falhar(DISCO_CHEIO))
    execucao = _fechar(banco, tmp_path / "b", monkeypatch)
    assert execucao.estado == fechamento.CONCLUIDO_COM_FALHAS
    assert execucao.contagens["ativos"]["falhas"] == 1
    assert "No space left on device" in execucao.contagens["falhas"]["AMER3"]


@pytest.mark.parametrize("vigiados", ["", "TSTE3\n"])
def test_universo_vazio_nao_termina_concluido(tmp_path: Path, capsys, vigiados):
    lista = tmp_path / "w.txt"
    lista.write_text(vigiados, encoding="utf-8")
    cli.main(
        ["fechamento", "--sem-coleta", "--banco", str(tmp_path / "banco.db"),
         "--saida", str(tmp_path / "saida"), "--watchlist", str(lista),
         "--as-of", "2026-12-01T07:00:00-03:00"]
    )  # fmt: skip
    assert (
        json.loads(capsys.readouterr().out)["estado"] == fechamento.CONCLUIDO_COM_FALHAS
    )
    incidentes = (tmp_path / "saida" / "fechamento" / "incidentes.jsonl").read_text(
        "utf-8"
    )
    assert "universo_vazio" in incidentes
