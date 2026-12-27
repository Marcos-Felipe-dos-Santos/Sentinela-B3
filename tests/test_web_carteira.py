"""Tela da carteira: consulta, entrada e remoção, só pela própria página (Fase 7)."""

import re
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from scripts import exemplo_interface
from sentinela.web import carteira, visao
from sentinela.web.app import criar_app

BOTAO = {"sec-fetch-site": "same-origin"}
CONFIRMO = {"confirmo": "sim"}


@pytest.fixture
def exemplo(tmp_path):
    return exemplo_interface.gerar(tmp_path / "exemplo")


@pytest.fixture
def cliente(exemplo):
    app = criar_app(*exemplo, hoje=lambda: exemplo_interface.ULTIMO)
    return TestClient(app, base_url="http://127.0.0.1")


def _sql(banco, sql, parametros=()):
    with closing(sqlite3.connect(banco)) as conn, conn:
        return conn.execute(sql, parametros).fetchall()


def _posicoes(banco):
    return {
        t: (q, pm)
        for t, q, pm in _sql(
            banco, "SELECT ticker, quantidade, preco_medio FROM carteira_real"
        )
    }


def _texto(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def _chave(cliente):
    return re.search(r'name="chave" value="([^"]+)"', cliente.get("/carteira").text)[1]


def _registrar(cliente, ticker, quantidade, preco, chave=None, **opcoes):
    dados = {
        "ticker": ticker, "quantidade": quantidade, "preco": preco,
        "chave": chave or _chave(cliente),
    }  # fmt: skip
    return cliente.post("/carteira", data=dados, headers=BOTAO, **opcoes)


# --- Consulta --------------------------------------------------------------------------------


def test_consulta_mostra_posicoes_total_e_concentracao(cliente):
    texto = _texto(cliente.get("/carteira").text)
    assert "pregão de qui. 10/12/2026" in texto
    # 100 × 23,00 + 12 × 98,50 = 3.482,00; custo 100 × 18,50 + 12 × 101,30 = 3.065,60
    assert "Valor atual R$ 3.482,00" in texto
    assert "R$ 3.065,60" in texto
    assert "+13,6%" in texto
    assert (
        "AAAA3 desde 02/03/2026 100 R$ 18,50 R$ 23,00 R$ 2.300,00 +24,3% 66,1%" in texto
    )
    assert "−2,8% 33,9%" in texto
    assert "Calculada no fechamento de 11/12/2026" in texto
    assert "Setor Indústria 66,1% 35,0%" in texto


def test_ativo_sem_preco_tira_o_total_em_vez_de_contar_zero(cliente, exemplo):
    _sql(
        exemplo[0], "INSERT INTO carteira_real VALUES ('ZZZZ3', 5, 10.0, '2026-01-02')"
    )
    texto = _texto(cliente.get("/carteira").text)
    assert "Sem preço nesse pregão: ZZZZ3" in texto
    assert "Valor atual sem valor" in texto
    assert (
        "ZZZZ3 desde 02/01/2026 5 R$ 10,00 sem preço sem valor sem valor sem valor"
        in (texto)
    )
    assert "R$ 0,00" not in texto


def test_carteira_vazia_e_banco_sem_fechamento(cliente, exemplo):
    _sql(exemplo[0], "DELETE FROM carteira_real")
    assert "Nenhuma posição cadastrada" in cliente.get("/carteira").text
    _sql(exemplo[0], "DELETE FROM fechamentos")
    resposta = cliente.get("/carteira")
    assert resposta.status_code == 200
    assert "Indisponível:" in resposta.text


@pytest.mark.parametrize("ruim", [None, 0, -3, float("nan"), "3"])
def test_posicao_com_numero_ruim_nao_vira_zero(ruim):
    base = {
        "ticker": "AAAA3",
        "desde": None,
        "quantidade": 10,
        "preco_medio": 5.0,
        "preco": 6.0,
    }
    for campo in ("quantidade", "preco_medio", "preco"):
        quadro = visao.carteira(
            {"pregao": "2026-12-10", "posicoes": [base | {campo: ruim}]}
        )
        assert quadro["variacao"] is None
    vazia = visao.carteira({"pregao": None, "posicoes": []})
    assert (vazia["valor"], vazia["custo"], vazia["sem_preco"]) == (None, None, [])


# --- Entrada ---------------------------------------------------------------------------------


def test_entrada_nova_e_soma_pelo_custo_medio(cliente, exemplo):
    resposta = _registrar(cliente, " bbbb4 ", "1.000", "1.234,56")
    assert resposta.status_code == 200
    assert resposta.url.path == "/carteira"
    assert "Entrada de BBBB4 registrada." in resposta.text
    assert _posicoes(exemplo[0])["BBBB4"] == (1000, 1234.56)
    _registrar(cliente, "AAAA3", "100", "R$ 21,50")
    assert _posicoes(exemplo[0])["AAAA3"] == (200, pytest.approx(20.0))


def test_o_mesmo_formulario_nao_soma_duas_vezes(cliente, exemplo):
    chave = _chave(cliente)
    assert _registrar(cliente, "AAAA3", "10", "20", chave).status_code == 200
    repetida = _registrar(cliente, "AAAA3", "10", "20", chave)
    assert repetida.status_code == 422
    assert "já tinha sido registrado" in repetida.text
    assert _posicoes(exemplo[0])["AAAA3"][0] == 110


@pytest.mark.parametrize(
    ("ticker", "quantidade", "preco", "trecho"),
    [
        ("PETR", "10", "20", "formato da B3"),
        ("AAAA3", "0", "20", "quantidade deve"),
        ("AAAA3", "0.500", "20", "quantidade deve"),
        ("AAAA3", "10", "0.500,00", "preço deve"),
        ("AAAA3", "-5", "20", "quantidade deve"),
        ("AAAA3", "1,5", "20", "quantidade deve"),
        ("AAAA3", "10", "1.234", "preço deve"),
        ("AAAA3", "10", "nan", "preço deve"),
        ("AAAA3", "10", "0,00", "maior que zero"),
        ("AAAA3", "10", "", "preço deve"),
    ],
)
def test_entrada_invalida_explica_e_guarda_o_digitado(
    cliente, exemplo, ticker, quantidade, preco, trecho
):
    antes = _posicoes(exemplo[0])
    resposta = _registrar(cliente, ticker, quantidade, preco)
    assert resposta.status_code == 422
    assert trecho in resposta.text
    assert f'value="{ticker}"' in resposta.text
    assert _posicoes(exemplo[0]) == antes


def test_digitado_e_escapado_e_mensagem_so_aceita_ticker(cliente):
    ataque = '"><script>alert(1)</script>'
    assert ataque not in _registrar(cliente, ataque, "1", "1").text
    assert "registrada" not in cliente.get("/carteira", params={"entrada": ataque}).text


@pytest.mark.parametrize(
    ("texto", "valor"),
    [
        ("32,50", 32.5),
        ("1.234,56", 1234.56),
        ("32.50", 32.5),
        ("7", 7.0),
        ("0,0123", 0.0123),
    ],
)
def test_preco_em_portugues(texto, valor):
    assert carteira.preco(texto) == pytest.approx(valor)


# --- Saída ---------------------------------------------------------------------------------


def _sair(cliente, ticker, quantidade, chave=None):
    dados = {"quantidade": quantidade, "chave": chave or _chave(cliente)}
    return cliente.post(f"/carteira/{ticker}/saida", data=dados, headers=BOTAO)


def test_saida_parcial_mantem_o_preco_medio(cliente, exemplo):
    chave = _chave(cliente)
    resposta = _sair(cliente, "AAAA3", "40", chave)
    assert "Saída de AAAA3 registrada." in resposta.text
    assert _posicoes(exemplo[0]) == {"AAAA3": (60, 18.5), "FFFF11": (12, 101.3)}
    assert _sair(cliente, "AAAA3", "40", chave).status_code == 422
    assert _posicoes(exemplo[0])["AAAA3"] == (60, 18.5)


def test_saida_de_tudo_tira_da_carteira(cliente, exemplo):
    assert "FFFF11 removido da carteira." in _sair(cliente, "FFFF11", "12").text
    assert set(_posicoes(exemplo[0])) == {"AAAA3"}


@pytest.mark.parametrize(
    ("ticker", "quantidade", "trecho"),
    [
        ("AAAA3", "101", "a posição tem 100; não dá para tirar 101"),
        ("AAAA3", "0", "quantidade deve"),
        ("AAAA3", "-1", "quantidade deve"),
        ("AAAA3", "", "quantidade deve"),
        ("BBBB4", "1", "BBBB4 não está na carteira"),
    ],
)
def test_saida_invalida_nao_muda_nada(cliente, exemplo, ticker, quantidade, trecho):
    antes = _posicoes(exemplo[0])
    resposta = _sair(cliente, ticker, quantidade)
    assert resposta.status_code == 422
    assert trecho in resposta.text
    assert _posicoes(exemplo[0]) == antes


# --- Remoção ---------------------------------------------------------------------------------


def test_remover_so_o_ativo_pedido(cliente, exemplo):
    resposta = cliente.post("/carteira/AAAA3/remover", data=CONFIRMO, headers=BOTAO)
    assert "AAAA3 removido da carteira." in resposta.text
    assert set(_posicoes(exemplo[0])) == {"FFFF11"}
    assert cliente.get("/carteira/FFFF11/remover").status_code in (404, 405)
    assert set(_posicoes(exemplo[0])) == {"FFFF11"}


def test_remover_sem_confirmar_ou_fora_da_carteira_nao_apaga(cliente, exemplo):
    antes = _posicoes(exemplo[0])
    assert 'name="confirmo" value="sim" required' in cliente.get("/carteira").text
    resposta = cliente.post("/carteira/AAAA3/remover", headers=BOTAO)
    assert resposta.status_code == 422
    assert "AAAA3 não foi removido: marque a confirmação" in resposta.text
    resposta = cliente.post("/carteira/ZZZZ3/remover", data=CONFIRMO, headers=BOTAO)
    assert resposta.status_code == 422
    assert "ZZZZ3 não está na carteira" in resposta.text
    assert "removido da carteira" not in resposta.text
    assert _posicoes(exemplo[0]) == antes


# --- Proteções -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rota", ["/carteira", "/carteira/AAAA3/saida", "/carteira/AAAA3/remover"]
)
@pytest.mark.parametrize(
    "cabecalhos",
    [
        {},
        {"sec-fetch-site": "cross-site"},
        {"origin": "http://evil.test"},
        {"origin": "null"},
    ],
)
def test_outro_site_nao_muda_a_carteira(cliente, exemplo, rota, cabecalhos):
    antes = _posicoes(exemplo[0])
    dados = {
        "ticker": "BBBB4",
        "quantidade": "1",
        "preco": "1",
        "chave": _chave(cliente),
        "confirmo": "sim",
    }
    assert cliente.post(rota, data=dados, headers=cabecalhos).status_code == 403
    assert _posicoes(exemplo[0]) == antes


def test_formulario_enorme_e_recusado(cliente):
    resposta = cliente.post("/carteira", content=b"a" * 5000, headers=BOTAO)
    assert resposta.status_code == 413


def test_so_a_tabela_da_carteira_muda(cliente, exemplo):
    def resto():
        with closing(sqlite3.connect(exemplo[0])) as conn:
            return [
                linha for linha in conn.iterdump()
                if "carteira_real" not in linha
            ]  # fmt: skip

    antes = resto()
    _registrar(cliente, "BBBB4", "3", "10")
    cliente.post("/carteira/AAAA3/remover", data=CONFIRMO, headers=BOTAO)
    assert resto() == antes


def test_banco_ausente_nao_e_criado(tmp_path):
    banco = tmp_path / "nao.db"
    cliente = TestClient(criar_app(banco, tmp_path), base_url="http://127.0.0.1")
    assert cliente.get("/carteira").status_code == 503
    dados = {"ticker": "BBBB4", "quantidade": "1", "preco": "1", "chave": "x"}
    assert cliente.post("/carteira", data=dados, headers=BOTAO).status_code == 503
    assert not banco.exists()


def test_gravacao_recusada_avisa_e_o_formulario_pode_ser_reenviado(
    cliente, exemplo, monkeypatch
):
    from database import DatabaseManager

    chave = _chave(cliente)
    with monkeypatch.context() as troca:
        troca.setattr(DatabaseManager, "adicionar_posicao", lambda *a: False)
        troca.setattr(DatabaseManager, "remover_posicao", lambda *a: False)
        resposta = _registrar(cliente, "AAAA3", "10", "20", chave)
        assert resposta.status_code == 503
        assert "não foi gravada" in resposta.text
        assert (
            cliente.post(
                "/carteira/AAAA3/remover", data=CONFIRMO, headers=BOTAO
            ).status_code
            == 503
        )
        assert _sair(cliente, "AAAA3", "1").status_code == 503
    assert _registrar(cliente, "AAAA3", "10", "20", chave).status_code == 200
    assert _posicoes(exemplo[0])["AAAA3"][0] == 110
