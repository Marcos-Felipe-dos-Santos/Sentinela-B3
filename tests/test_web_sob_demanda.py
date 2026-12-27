"""Análise na hora: só no clique, uma por vez, sem gravar no banco dos fechamentos (Fase 7)."""

import hashlib
import json
import re
import sqlite3
import threading
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from scripts import exemplo_interface
from sentinela.web import sob_demanda
from sentinela.web.app import criar_app

INSTANTE = datetime(2026, 12, 11, 15, 30, tzinfo=sob_demanda.FUSO)
ROTA = "/ativos/AAAA3/analise"
BOTAO = {"sec-fetch-site": "same-origin"}
BRUTA = {
    "ticker": "AAAA3",
    "instante": INSTANTE.isoformat(),
    "motivo": None,
    "preco": 21.5,
    "fonte_preco": "yfinance",
    "data_preco": "2026-12-10",
    "motivo_data_preco": None,
    "avisos": ["liquidez não medida <b>"],
    "lentes": {
        "Graham": {
            "valor": 30.0, "tipo": "valor", "regime": "NOMINAL", "versao": "2.1.0",
            "distancia_ao_preco_pct": 39.53, "janela": [2021, 2025], "premissas": ["cinco exercícios"],
        },
        "Bazin": {"valor": None, "abstencao": "DY abaixo de 5%", "versao": "2.0.0"},
    },
}  # fmt: skip


def _texto(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


class Motor:
    """Analisador falso que conta as chamadas."""

    def __init__(self, resposta=BRUTA):
        self.resposta, self.pedidos = resposta, []

    def __call__(self, ticker):
        self.pedidos.append(ticker)
        if isinstance(self.resposta, Exception):
            raise self.resposta
        return self.resposta | {"ticker": ticker}


@pytest.fixture
def exemplo(tmp_path):
    return exemplo_interface.gerar(tmp_path / "exemplo")


def _cliente(exemplo, analisar):
    return TestClient(
        criar_app(*exemplo, hoje=lambda: exemplo_interface.ULTIMO, analisar=analisar),
        base_url="http://127.0.0.1",
    )


# --- Tela ------------------------------------------------------------------------------------


def test_abrir_as_telas_nao_analisa_e_o_botao_analisa_uma_vez(exemplo):
    motor = Motor()
    cliente = _cliente(exemplo, motor)
    for rota in ("/", "/ativos", "/ativos/AAAA3", "/ativos/ZZZZ3"):
        assert cliente.get(rota).status_code == 200
    assert cliente.get(ROTA).status_code == 405
    assert motor.pedidos == []
    assert f'action="{ROTA}"' in cliente.get("/ativos/AAAA3").text
    assert cliente.post(ROTA, headers=BOTAO).status_code == 200
    assert motor.pedidos == ["AAAA3"]


def test_resultado_diz_que_nao_foi_gravado_e_mostra_avisos_e_motivos(exemplo):
    cliente = _cliente(exemplo, Motor())
    pagina = cliente.post(ROTA, headers=BOTAO).text
    texto = _texto(pagina)
    assert "análise de 11/12/2026 às 15:30, não gravada" in texto
    assert "R$ 21,50" in texto
    assert "yfinance, pregão de 10/12/2026" in texto
    assert "R$ 30,00" in texto
    assert "39,5" in texto
    assert "Sem valor. DY abaixo de 5%" in texto
    assert "liquidez não medida &lt;b&gt;" in pagina
    assert "None" not in texto
    parcial = cliente.post(ROTA, headers=BOTAO | {"hx-request": "true"}).text
    assert "<html" in pagina
    assert "<html" not in parcial
    assert "não gravada" in parcial


def test_sem_dados_mostra_o_motivo_sem_dizer_que_nao_ha_avisos(exemplo):
    vazia = BRUTA | {
        "motivo": sob_demanda.MOTIVO_SEM_DADOS, "preco": None, "fonte_preco": None,
        "data_preco": None, "avisos": [], "lentes": {},
    }  # fmt: skip
    texto = _texto(_cliente(exemplo, Motor(vazia)).post(ROTA, headers=BOTAO).text)
    assert "Sem lentes: as fontes não devolveram dados suficientes" in texto
    assert "Preço indisponível: nenhuma fonte devolveu cotação" in texto
    assert "não emitiram avisos" not in texto


def test_falha_da_analise_vira_erro_explicado(exemplo):
    motor = Motor(sob_demanda.AnaliseFalhou("a análise passou de 600 segundos"))
    cliente = _cliente(exemplo, motor)
    resposta = cliente.post(ROTA, headers=BOTAO)
    assert resposta.status_code == 502
    assert "a análise passou de 600 segundos" in resposta.text
    motor.resposta = BRUTA
    assert cliente.post(ROTA, headers=BOTAO).status_code == 200


def test_sem_analisador_nao_ha_botao(exemplo):
    cliente = _cliente(exemplo, None)
    assert "Analisar agora" not in cliente.get("/ativos/AAAA3").text
    assert cliente.post(ROTA, headers=BOTAO).status_code == 404


def test_lista_oferece_a_pagina_de_ativo_fora_do_fechamento(exemplo):
    cliente = _cliente(exemplo, Motor())
    assert 'href="/ativos/ZZZZ3?dia=' in cliente.get("/ativos?busca=zzzz3").text
    for busca in ("", "AAAA3", "zz", "<b>"):
        assert (
            "não está neste fechamento"
            not in cliente.get("/ativos", params={"busca": busca}).text
        )


# --- Quem pode pedir, e quando -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("cabecalhos", "codigo"),
    [
        ({"sec-fetch-site": "same-origin"}, 200),
        ({"origin": "http://127.0.0.1"}, 200),
        ({"sec-fetch-site": "cross-site", "origin": "http://127.0.0.1"}, 403),
        ({"sec-fetch-site": "same-site"}, 403),
        ({"origin": "http://127.0.0.1:9999"}, 403),
        ({"origin": "null"}, 403),
        ({}, 403),
    ],
)
def test_so_a_propria_pagina_pede_analise(exemplo, cabecalhos, codigo):
    motor = Motor()
    assert _cliente(exemplo, motor).post(ROTA, headers=cabecalhos).status_code == codigo
    assert len(motor.pedidos) == (codigo == 200)


def test_ticker_invalido_nao_chega_ao_analisador(exemplo):
    motor = Motor()
    resposta = _cliente(exemplo, motor).post("/ativos/--help/analise", headers=BOTAO)
    assert resposta.status_code == 422
    assert motor.pedidos == []


def test_uma_analise_por_vez(exemplo):
    entrou, liberar = threading.Event(), threading.Event()

    def lento(ticker):
        entrou.set()
        assert liberar.wait(10)
        return BRUTA

    cliente = _cliente(exemplo, lento)
    codigos = []
    primeira = threading.Thread(
        target=lambda: codigos.append(cliente.post(ROTA, headers=BOTAO).status_code)
    )
    primeira.start()
    try:
        assert entrou.wait(10)
        segunda = cliente.post(ROTA, headers=BOTAO)
    finally:
        liberar.set()
        primeira.join()
    assert segunda.status_code == 409
    assert "já há uma análise em andamento" in segunda.text
    assert codigos == [200]


@pytest.mark.parametrize(
    ("dia", "estado", "codigo"),
    [
        (exemplo_interface.ULTIMO.isoformat(), "iniciado", 409),
        (exemplo_interface.ULTIMO.isoformat(), "concluido", 200),
        ("2026-12-10", "iniciado", 200),
    ],
)
def test_espera_o_fechamento_de_hoje_terminar(exemplo, dia, estado, codigo):
    with closing(sqlite3.connect(exemplo[0])) as conn, conn:
        if dia == "2026-12-10":
            conn.execute("DELETE FROM fechamentos WHERE dia > ?", (dia,))
        conn.execute("UPDATE fechamentos SET estado = ? WHERE dia = ?", (estado, dia))
    motor = Motor()
    assert _cliente(exemplo, motor).post(ROTA, headers=BOTAO).status_code == codigo
    assert len(motor.pedidos) == (codigo == 200)


# --- Processo separado -------------------------------------------------------------------------

SCRIPT = """
import json, os, pathlib, sys
from sentinela.data.store import unico
existia = pathlib.Path(unico.BANCO_UNICO).exists()
banco = pathlib.Path(unico.caminho_padrao())
banco.write_text("x")
print(json.dumps({"ticker": sys.argv[1], "pasta": os.getcwd(), "banco": str(banco.resolve()),
                  "dados": os.environ["SENTINELA_DADOS"], "existia": existia}))
"""


def test_processo_roda_na_area_propria_e_descarta_o_banco(tmp_path):
    area = tmp_path / "area"
    for _ in range(2):
        saida = sob_demanda.analisar_em_processo(
            "AAAA3", area=area, comando=("-c", SCRIPT)
        )
        assert saida["ticker"] == "AAAA3"
        assert Path(saida["pasta"]) == area
        assert Path(saida["banco"]).parent == area
        assert Path(saida["dados"]) == area / "data"
        assert saida["existia"] is False
        assert not Path(saida["banco"]).exists()


@pytest.mark.parametrize("dentro", [".", "outputs/x"])
def test_area_dentro_do_repositorio_e_recusada(dentro):
    with pytest.raises(ValueError, match="fora do repositório"):
        sob_demanda.analisar_em_processo("AAAA3", area=sob_demanda.RAIZ / dentro)


@pytest.mark.parametrize(
    ("codigo", "limite", "motivo"),
    [
        ("raise SystemExit('token=abc')", 30, "parou com erro"),
        ("print('isto não é json')", 30, "parou com erro"),
        ("import time; time.sleep(30)", 0.5, "foi interrompida"),
    ],
)
def test_processo_que_falha_nao_expoe_o_detalhe(tmp_path, codigo, limite, motivo):
    with pytest.raises(sob_demanda.AnaliseFalhou, match=motivo) as erro:
        sob_demanda.analisar_em_processo(
            "AAAA3", area=tmp_path / "a", limite=limite, comando=("-c", codigo)
        )
    assert "abc" not in str(erro.value)


# --- Motores reais, mercado falso ----------------------------------------------------------------


class Mercado:
    def __init__(self, dados):
        self.dados = dados

    def buscar_dados_ticker(self, ticker, *args, **kwargs):
        return self.dados


def test_motores_reais_entregam_lentes_e_avisos_sem_gravar(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    dados = {
        "ticker": "AAAA3", "classe_ativo": "STOCK", "modelo_bpp": "empresa",
        "preco_atual": 20.0, "fonte_preco": "yfinance", "lpa": 2.0, "vpa": 10.0,
        "liquidez": {}, "campos_faltantes": ["roe"], "riscos_dados": ["dado de teste"],
    }  # fmt: skip
    saida = sob_demanda.executar("AAAA3", INSTANTE, Mercado(dados))
    assert saida["motivo"] is None
    assert {"Graham", "Bazin", "Lynch", "Gordon"} <= set(saida["lentes"])
    assert saida["preco"] == 20.0
    assert "dado de teste" in saida["avisos"]
    assert "campos sem dado: roe" in saida["avisos"]
    assert any("iquidez" in aviso for aviso in saida["avisos"])
    assert len(saida["avisos"]) == len(set(saida["avisos"]))
    assert list(tmp_path.iterdir()) == []


def test_mercado_sem_dados_vira_motivo():
    saida = sob_demanda.executar("AAAA3", INSTANTE, Mercado(None))
    assert saida["motivo"] == sob_demanda.MOTIVO_SEM_DADOS
    assert saida["lentes"] == {}


def test_linha_de_comando_so_imprime_json(monkeypatch, capsys):
    def falso(ticker, instante):
        print("ruído de biblioteca")
        return {"ticker": ticker, "preco": float("nan")}

    monkeypatch.setattr(sob_demanda, "executar", falso)
    assert sob_demanda.main(["AAAA3"]) == 0
    saida = json.loads(capsys.readouterr().out)
    assert saida["ticker"] == "AAAA3"
    assert saida["preco"] != saida["preco"] or saida["preco"] is None


def test_analise_nao_altera_o_banco_dos_fechamentos(exemplo):
    antes = hashlib.sha256(exemplo[0].read_bytes()).hexdigest()
    cliente = _cliente(exemplo, Motor())
    assert cliente.post(ROTA, headers=BOTAO).status_code == 200
    assert hashlib.sha256(exemplo[0].read_bytes()).hexdigest() == antes


def test_avisos_do_perfil_e_do_pvp_do_fii_aparecem():
    dados = {
        "ticker": "FFFF11",
        "perfil_fonte": {"aviso": "DY de reserva", "avisos": ["DY divergente"]},
        "vp_fii": {"abstencao_pvp": "VP fora da faixa"},
    }
    avisos = sob_demanda._avisos(dados)
    assert {"DY de reserva", "DY divergente"} <= set(avisos)
    assert "P/VP fora do resultado: VP fora da faixa" in avisos
