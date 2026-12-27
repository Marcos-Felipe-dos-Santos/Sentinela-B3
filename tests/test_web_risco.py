"""Risco da carteira na tela, o botão que o calcula e a conferência com um banco real (Fase 7)."""

import hashlib
import json
import re
import sqlite3
import sys
import threading
from contextlib import closing
from html import unescape

import pytest
from fastapi.testclient import TestClient

from scripts import exemplo_interface
from sentinela.services import risco as servico
from sentinela.web import __main__ as linha_de_comando
from sentinela.web import conferir, risco
from sentinela.web.app import criar_app

BOTAO = {"sec-fetch-site": "same-origin"}
ULTIMO = exemplo_interface.ULTIMO


@pytest.fixture
def com_fii(tmp_path):
    return exemplo_interface.gerar(tmp_path / "com-fii")


@pytest.fixture
def sem_fii(tmp_path):
    return exemplo_interface.gerar(
        tmp_path / "sem-fii", exemplo_interface.CARTEIRA_SEM_FII
    )


def _cliente(exemplo, **opcoes):
    app = criar_app(*exemplo, hoje=lambda: ULTIMO, **opcoes)
    return TestClient(app, base_url="http://127.0.0.1", follow_redirects=False)


def _texto(html):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def _risco(exemplo, **opcoes):
    html = _cliente(exemplo, **opcoes).get("/carteira").text
    return html[html.index('<section id="risco">') :]


def _arquivo(exemplo):
    return exemplo[1] / "risco" / f"relatorio-{ULTIMO}.json"


def _mudar(exemplo, mudanca):
    relatorio = json.loads(_arquivo(exemplo).read_text("utf-8"))
    mudanca(relatorio)
    _arquivo(exemplo).write_text(json.dumps(relatorio), encoding="utf-8")


def _estado(pasta):
    return {
        str(a.relative_to(pasta)): hashlib.sha256(a.read_bytes()).hexdigest()
        for a in pasta.rglob("*")
        if a.is_file()
    }


# --- Consulta --------------------------------------------------------------------------------


def test_mostra_os_numeros_do_relatorio(sem_fii):
    relatorio = json.loads(_arquivo(sem_fii).read_text("utf-8"))
    carteira = relatorio["carteira"]

    def br(valor, casas):
        return f"{valor:.{casas}f}".replace(".", ",").replace("-", "−")

    texto = _texto(_risco(sem_fii))
    volatilidade = br(100 * carteira["volatilidade"]["valor"], 1)
    queda = br(100 * carteira["drawdown"]["valor"], 1)
    juros = carteira["sensibilidade_juros"]
    assert queda.startswith("−")
    assert f"Volatilidade anual {volatilidade}% 755 pregões" in texto
    assert f"Maior queda {queda}% 755 pregões" in texto
    assert (
        f"{br(juros['coeficiente_pp'], 1)} p.p. R² {br(juros['r2'], 2)}, 156 semanas"
        in texto
    )
    par = br(relatorio["correlacoes"]["AAAA3|BBBB4"]["valor"], 2)
    assert f"AAAA3 o próprio ativo {par}" in texto
    assert f"BBBB4 {par} o próprio ativo" in texto
    assert "Calculado em 11/12/2026" in texto
    assert "Não é o retorno que você teve" in texto
    assert "sem valor" not in texto.lower()


def test_fii_sem_medida_mostra_o_motivo_e_nunca_zero(com_fii):
    texto = _texto(_risco(com_fii))
    assert "FFFF11 sem valor sem valor sem valor sem valor" in texto
    assert servico.MOTIVO_COTA_FII in texto
    assert servico.MOTIVO_SEM_IFIX in texto
    assert "Sem valor retornos válidos insuficientes: 0 < 504" in texto
    assert "Sem pares com histórico suficiente: AAAA3, FFFF11" in texto
    assert '<table class="matriz">' not in _risco(com_fii)


def test_correlacao_negativa_forte_tem_tom_forte_e_sinal(sem_fii):
    def mudar(relatorio):
        relatorio["correlacoes"]["AAAA3|BBBB4"]["valor"] = -0.87
        relatorio["correlacoes"]["AAAA3|CCCC3"] = {"motivo": "x", "n": 3}

    _mudar(sem_fii, mudar)
    html = _risco(sem_fii)
    assert html.count('<td class="tom-4">−0,87</td>') == 2
    assert html.count('<td class="vazio">sem valor</td>') == 2


def test_carteira_que_mudou_depois_do_calculo_avisa(sem_fii):
    with closing(sqlite3.connect(sem_fii[0])) as conn, conn:
        conn.execute("DELETE FROM carteira_real WHERE ticker = 'BBBB4'")
        conn.execute("INSERT INTO carteira_real VALUES ('ZZZZ3', 1, 1, '2026-01-02')")
    assert (
        "A carteira mudou desde esse cálculo. Falta: ZZZZ3. Já saiu: BBBB4."
        in _texto(_risco(sem_fii))
    )


def test_sem_relatorio_ou_relatorio_ruim_diz_o_motivo(com_fii):
    arquivo = _arquivo(com_fii)
    for conteudo, motivo in (
        ("{", "relatório ilegível"),
        ('{"carteira": NaN}', "relatório ilegível"),
        ("{}", "relatório fora do formato esperado"),
        ('{"carteira": {"motivo": "<b>sem posição"}}', "<b>sem posição"),
    ):
        arquivo.write_text(conteudo, encoding="utf-8")
        assert motivo in _texto(_risco(com_fii))
    assert "<b>sem" not in _risco(com_fii)
    arquivo.unlink()
    assert "Indisponível: o risco da carteira ainda não foi calculado" in _texto(
        _risco(com_fii)
    )


def test_vale_o_relatorio_mais_novo_e_o_resto_da_pasta_fica_fora(com_fii):
    pasta = _arquivo(com_fii).parent
    motivo = {"carteira": {"motivo": "o mais novo"}}
    (pasta / "relatorio-2026-12-12.json").write_text(json.dumps(motivo), "utf-8")
    for nome in (
        "relatorio-rascunho.json",
        "relatorio-20261213.json",
        "2026-12-14.json",
    ):
        (pasta / nome).write_text("{}", "utf-8")
    assert "Indisponível em 12/12/2026: o mais novo" in _texto(_risco(com_fii))


# --- Botão -----------------------------------------------------------------------------------


class Calculo:
    def __init__(self, erro=None):
        self.erro, self.pedidos = erro, []

    def __call__(self, banco, saida):
        self.pedidos.append((banco, saida))
        if self.erro:
            raise self.erro


def test_so_o_botao_calcula(com_fii):
    calculo = Calculo()
    cliente = _cliente(com_fii, calcular_risco=calculo)
    assert "Calcular com a carteira atual" in cliente.get("/carteira").text
    assert cliente.post("/carteira/risco").status_code == 403
    outro = {"sec-fetch-site": "cross-site"}
    assert cliente.post("/carteira/risco", headers=outro).status_code == 403
    assert calculo.pedidos == []
    resposta = cliente.post("/carteira/risco", headers=BOTAO)
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/carteira#risco"
    parcial = cliente.post("/carteira/risco", headers=BOTAO | {"hx-request": "true"})
    assert parcial.status_code == 200
    assert "Calculado em" in parcial.text
    assert "<html" not in parcial.text
    assert calculo.pedidos == [com_fii, com_fii]


def test_desligado_nao_mostra_o_botao(com_fii):
    cliente = _cliente(com_fii)
    assert "Calcular com a carteira" not in cliente.get("/carteira").text
    assert cliente.post("/carteira/risco", headers=BOTAO).status_code == 404


def test_falha_do_calculo_e_fechamento_em_andamento(com_fii):
    calculo = Calculo(risco.CalculoFalhou("parou"))
    cliente = _cliente(com_fii, calcular_risco=calculo)
    for _ in range(2):  # a trava foi solta depois da falha
        resposta = cliente.post("/carteira/risco", headers=BOTAO)
        assert (resposta.status_code, "parou" in resposta.text) == (502, True)
    with closing(sqlite3.connect(com_fii[0])) as conn, conn:
        conn.execute(
            "UPDATE fechamentos SET estado = 'iniciado' WHERE dia = ?", (str(ULTIMO),)
        )
    assert cliente.post("/carteira/risco", headers=BOTAO).status_code == 409
    assert len(calculo.pedidos) == 2


def test_um_calculo_de_cada_vez(com_fii):
    entrou, soltar = threading.Event(), threading.Event()

    def lento(_banco, _saida):
        entrou.set()
        assert soltar.wait(10)

    cliente = _cliente(com_fii, calcular_risco=lento)
    codigos = []
    primeiro = threading.Thread(
        target=lambda: codigos.append(
            cliente.post("/carteira/risco", headers=BOTAO).status_code
        )
    )
    primeiro.start()
    try:
        assert entrou.wait(10)
        assert cliente.post("/carteira/risco", headers=BOTAO).status_code == 409
    finally:
        soltar.set()
        primeiro.join(10)
    assert codigos == [303]


def test_comando_de_producao_so_le_o_banco_e_grava_o_relatorio(com_fii, tmp_path):
    banco = com_fii[0]
    antes = hashlib.sha256(banco.read_bytes()).hexdigest()
    saida = tmp_path / "nova"
    risco.calcular_em_processo(banco, saida)
    assert hashlib.sha256(banco.read_bytes()).hexdigest() == antes
    (arquivo,) = [a for a in saida.rglob("*") if a.is_file()]
    assert re.fullmatch(r"relatorio-\d{4}-\d{2}-\d{2}\.json", arquivo.name)
    # A tela lê o que o comando grava, sem adaptação.
    assert "Indisponível em" in _texto(_risco((banco, saida))) or (
        "Calculado em" in _texto(_risco((banco, saida)))
    )


def test_processo_que_falha_ou_demora(com_fii, tmp_path):
    with pytest.raises(risco.CalculoFalhou, match="parou com erro"):
        risco.calcular_em_processo(tmp_path / "nao-existe.db", tmp_path)
    with pytest.raises(risco.CalculoFalhou, match="interrompido"):
        risco.calcular_em_processo(
            *com_fii, limite=0.2, comando=("-c", "import time; time.sleep(5)")
        )


# --- Conferência com o banco real ------------------------------------------------------------


def test_conferir_abre_todas_as_telas_sem_gravar(sem_fii, capsys, monkeypatch):
    pasta = sem_fii[0].parent
    antes = _estado(pasta)
    argumentos = ["--conferir", "--banco", str(sem_fii[0]), "--saida", str(sem_fii[1])]
    monkeypatch.setattr(linha_de_comando.uvicorn, "run", lambda *a, **k: sys.exit(9))
    assert linha_de_comando.main(argumentos) == 0
    assert _estado(pasta) == antes
    saida = capsys.readouterr().out
    # 3 telas, 4 dias em duas telas e 6 ativos
    assert "Telas abertas: 17 de 17." in saida
    assert "FALHA" not in saida
    assert "FALTA" not in saida


def test_conferir_diz_o_que_falta_sem_expor_a_carteira(com_fii):
    banco, saida = com_fii
    with closing(sqlite3.connect(banco)) as conn, conn:
        conn.execute("INSERT INTO carteira_real VALUES ('ZZZZ3', 7, 9.5, '2026-01-02')")
        conn.execute(
            "UPDATE fechamentos SET estado = 'falhou' WHERE dia = ?", (str(ULTIMO),)
        )
    (saida / "digest" / "2026-12-10.json").unlink()
    linhas, abriu = conferir.conferir(banco, saida, ULTIMO)
    texto = "\n".join(linhas)
    assert abriu
    assert "FALTA  o fechamento de 11/12/2026 está como falhou" in linhas
    assert "FALTA  resumo de 10/12/2026: digest do dia não encontrado" in texto
    assert "FALTA  carteira: 1 posições sem preço no último pregão" in linhas
    assert "FALTA  risco: a carteira mudou desde o último cálculo" in linhas
    assert "ZZZZ3" not in texto


@pytest.mark.parametrize("caso", ["sem_cotacao", "corte_divergente"])
def test_conferir_tira_os_tickers_do_motivo_real_do_risco(com_fii, caso):
    tickers = ("AAAA3", "SAIU11", "FORA-DO-PADRAO")
    with closing(sqlite3.connect(com_fii[0])) as conn, conn:
        conn.execute(
            "INSERT INTO carteira_real VALUES (?, 1, 1, '2026-01-02')", tickers[2:]
        )
    dias = (ULTIMO, ULTIMO.replace(day=10))
    precos = [None] if caso == "sem_cotacao" else [10.0, 11.0]
    quadro = servico.concentracao(
        [
            servico.Posicao(t, 1, preco, dia, "STOCK", "Setor", "cnpj")
            for t in tickers
            for preco, dia in zip(precos, dias, strict=False)
        ]
    )
    motivo = quadro["motivo"]
    assert "AAAA3" in motivo
    _mudar(com_fii, lambda r: r.update(carteira={"motivo": motivo}))
    linhas, _ = conferir.conferir(*com_fii, ULTIMO)
    (linha,) = [x for x in linhas if x.startswith("FALTA  risco: ")]
    assert motivo.split(":")[0] in linha
    assert "[ativo]" in linha
    assert not [t for t in tickers if t in "\n".join(linhas)]


def test_conferir_acusa_a_tela_que_quebra(com_fii):
    banco, saida = com_fii
    with closing(sqlite3.connect(banco)) as conn, conn:
        conn.execute("DROP TABLE precos")
    linhas, abriu = conferir.conferir(banco, saida, ULTIMO)
    assert not abriu
    assert linhas[1] == "Telas abertas: 16 de 17."
    assert linhas[2].startswith("FALHA  /carteira: 503 ")
    assert "no such table: precos" in linhas[2]


def test_conferir_banco_ausente_ou_sem_fechamento(com_fii, tmp_path):
    linhas, abriu = conferir.conferir(tmp_path / "nada.db", tmp_path)
    assert not abriu
    assert "banco não encontrado" in linhas[0]
    with closing(sqlite3.connect(com_fii[0])) as conn, conn:
        conn.execute("DELETE FROM fechamentos")
    linhas, abriu = conferir.conferir(*com_fii)
    assert (linhas, abriu) == (["FALHA  nenhum fechamento terminado no banco"], False)
