"""API local só de leitura (Fase 7), sobre um banco gravado pelo próprio fechamento.

O exemplo vem de `scripts/exemplo_interface.py`, que chama `fechamento.executar`: se o formato
gravado mudar, estes testes acusam.
"""

import hashlib
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from scripts import exemplo_interface
from sentinela.api import __main__ as linha_de_comando
from sentinela.api import leitura
from sentinela.api.app import criar_app
from sentinela.data.store import resultados
from sentinela.services import fechamento

ULTIMO = exemplo_interface.ULTIMO.isoformat()
HOJE = date(2026, 12, 13)


@pytest.fixture
def exemplo(tmp_path):
    return exemplo_interface.gerar(tmp_path / "exemplo")


def _cliente(banco, saida, **opcoes):
    return TestClient(
        criar_app(banco, saida, hoje=lambda: HOJE),
        base_url="http://127.0.0.1",
        **opcoes,
    )


@pytest.fixture
def cliente(exemplo):
    return _cliente(*exemplo)


def _alterar(banco: Path, sql: str, parametros=()):
    with closing(sqlite3.connect(banco)) as conn, conn:
        conn.execute(sql, parametros)


def _ok(cliente, rota, **parametros):
    resposta = cliente.get(rota, params=parametros)
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


# --- Resumo do dia ---------------------------------------------------------------------------


def test_estados_terminados_iguais_aos_do_fechamento():
    assert set(leitura.ESTADOS_TERMINADOS) == fechamento.ESTADOS_DO_GATE


def test_ultimo_traz_o_digest_gravado_sem_alterar_nada(cliente, exemplo):
    corpo = _ok(cliente, "/api/v1/fechamentos/ultimo")
    gravado = json.loads((exemplo[1] / "digest" / f"{ULTIMO}.json").read_text("utf-8"))
    assert corpo["dia"] == ULTIMO
    assert corpo["estado"] == "concluido_com_falhas"
    assert corpo["digest"] == gravado
    assert corpo["motivo_digest"] is None
    assert corpo["aviso_digest"] is None
    assert corpo["contagens"]["ativos"]["analisados"] == 6
    assert corpo["situacao"] == {
        "hoje": "2026-12-13",
        "ultimo_terminado": ULTIMO,
        "idade_dias": 2,
        "mais_recente": {"dia": ULTIMO, "estado": "concluido_com_falhas"},
    }


@pytest.mark.parametrize("estado", ["iniciado", "falhou", "interrompido"])
def test_dia_que_nao_terminou_nao_substitui_o_ultimo_mas_aparece(
    exemplo, cliente, estado
):
    _alterar(
        exemplo[0], "INSERT INTO fechamentos (dia, estado) VALUES ('2026-12-13', ?)",
        (estado,),
    )  # fmt: skip
    corpo = _ok(cliente, "/api/v1/fechamentos/ultimo")
    assert corpo["dia"] == ULTIMO
    assert corpo["situacao"]["mais_recente"] == {"dia": "2026-12-13", "estado": estado}
    pedido = _ok(cliente, "/api/v1/fechamentos/2026-12-13")
    assert pedido["terminado"] is False
    assert pedido["contagens"] is None
    assert pedido["motivo_contagens"] == leitura.MOTIVO_SEM_CONTAGENS


@pytest.mark.parametrize(
    ("texto", "motivo"),
    [
        (None, "não encontrado"),
        ("{", "ilegível"),
        ('{"dia": NaN}', "não finito"),
        ('{"dia": "2026-01-01"}', "é do dia '2026-01-01'"),
        ("[]", "não é um objeto"),
    ],
)
def test_digest_ausente_ou_ilegivel_sai_com_motivo(cliente, exemplo, texto, motivo):
    arquivo = exemplo[1] / "digest" / f"{ULTIMO}.json"
    arquivo.unlink() if texto is None else arquivo.write_text(texto, encoding="utf-8")
    corpo = _ok(cliente, f"/api/v1/fechamentos/{ULTIMO}")
    assert corpo["digest"] is None
    assert motivo in corpo["motivo_digest"]
    assert corpo["contagens"]["ativos"]["analisados"] == 6


def test_estado_diferente_entre_banco_e_digest_e_avisado(cliente, exemplo):
    _alterar(
        exemplo[0], "UPDATE fechamentos SET estado = 'falhou' WHERE dia = ?", (ULTIMO,)
    )
    corpo = _ok(cliente, f"/api/v1/fechamentos/{ULTIMO}")
    assert corpo["estado"] == "falhou"
    assert "vale o do banco" in corpo["aviso_digest"]


def test_lista_dos_dias_do_mais_novo_para_o_mais_antigo(cliente, exemplo):
    _alterar(
        exemplo[0],
        "UPDATE fechamentos SET contagens_json = '{' WHERE dia = '2026-12-09'",
    )
    dias = _ok(cliente, "/api/v1/fechamentos", limite=3)["fechamentos"]
    assert [d["dia"] for d in dias] == ["2026-12-11", "2026-12-10", "2026-12-09"]
    assert dias[0]["ativos"]["com_lente_calculada"] == 3
    assert dias[0]["motivo_ativos"] is None
    assert dias[2]["ativos"] is None
    assert "ilegíveis" in dias[2]["motivo_ativos"]


# --- Ativos ----------------------------------------------------------------------------------


def test_lista_de_ativos_nao_esconde_falha_nem_ativo_sem_lentes(cliente):
    corpo = _ok(cliente, "/api/v1/ativos")
    assert corpo["dia"] == ULTIMO
    assert {a["ticker"]: a["situacao"] for a in corpo["ativos"]} == {
        "AAAA3": "com_valor", "BBBB4": "com_valor", "CCCC3": "so_abstencoes",
        "DDDD3": "sem_lentes", "EEEE3": "falha", "FFFF11": "com_valor",
    }  # fmt: skip
    motivos = {a["ticker"]: a["motivo"] for a in corpo["ativos"]}
    assert motivos["DDDD3"] == "sem preço publicado antes de D"
    assert motivos["EEEE3"] == "RuntimeError: série fictícia ilegível"
    tickers = [a["ticker"] for a in corpo["ativos"]]
    assert tickers == sorted(tickers)


def test_busca_e_filtro_de_situacao(cliente):
    assert [
        a["ticker"] for a in _ok(cliente, "/api/v1/ativos", busca=" ff")["ativos"]
    ] == ["FFFF11"]
    falhas = _ok(cliente, "/api/v1/ativos", situacao="falha")
    assert [a["ticker"] for a in falhas["ativos"]] == ["EEEE3"]
    assert falhas["total"] == 1
    assert cliente.get("/api/v1/ativos", params={"situacao": "x"}).status_code == 422


def test_ativo_traz_lentes_com_valor_ou_motivo_e_proveniencia(cliente):
    corpo = _ok(cliente, "/api/v1/ativos/aaaa3.sa")
    assert corpo["ticker"] == "AAAA3"
    assert corpo["estado"] == "concluido_com_falhas"
    lentes = {x["lente"]: x for x in corpo["lentes"]}
    assert set(lentes) == {"Graham", "Bazin", "Lynch", "Gordon"}
    assert lentes["Graham"]["resultado"]["valor"] == 26.5
    assert lentes["Graham"]["abstencao"] is None
    assert lentes["Gordon"]["resultado"] is None
    assert lentes["Gordon"]["abstencao"] == "base acionária incompatível com o preço"
    assert lentes["Gordon"]["proveniencia"]["data_preco"] == "2026-12-10"


def test_avisos_dos_motores_saem_como_nao_gravados(cliente):
    corpo = _ok(cliente, "/api/v1/ativos/AAAA3")
    assert corpo["avisos"] is None
    assert corpo["motivo_avisos"] == leitura.MOTIVO_AVISOS


@pytest.mark.parametrize(
    ("ticker", "situacao", "motivo"),
    [
        ("EEEE3", "falha", "RuntimeError: série fictícia ilegível"),
        ("DDDD3", "sem_lentes", "sem preço publicado antes de D"),
        ("ZZZZ3", "nao_analisado", leitura.MOTIVO_NAO_ANALISADO),
    ],
)
def test_ativo_sem_lentes_tem_motivo(cliente, ticker, situacao, motivo):
    corpo = _ok(cliente, f"/api/v1/ativos/{ticker}")
    assert (corpo["situacao"], corpo["motivo"]) == (situacao, motivo)
    assert corpo["lentes"] == []


def test_recalculo_acompanha_o_original_sem_substituir(cliente, exemplo):
    with closing(sqlite3.connect(exemplo[0])) as conn:
        situacao, _ = resultados.gravar_do_fechamento(
            conn, ticker="BBBB4", dia=exemplo_interface.ULTIMO, metodo="Bancos",
            versao=exemplo_interface.METODOS["Bancos"].version,
            execucao_id="fechamento:outra", proveniencia={}, resultado={"valor": 40.0},
        )  # fmt: skip
    assert situacao == resultados.DIVERGENTE
    corpo = _ok(cliente, "/api/v1/ativos/BBBB4")
    (lente,) = corpo["lentes"]
    assert corpo["divergente"] is True
    assert lente["resultado"]["valor"] == 31.4
    assert [r["resultado"]["valor"] for r in lente["recalculos"]] == [40.0]
    historico = _ok(cliente, "/api/v1/ativos/BBBB4/historico", limite=2)
    assert historico["total"] == 5
    assert [r["tipo"] for r in historico["registros"]] == ["recalculo", "original"]
    (listado,) = _ok(cliente, "/api/v1/ativos", busca="BBBB4")["ativos"]
    assert len(listado["lentes"]) == 1


def test_registro_de_fora_do_fechamento_nao_aparece(cliente, exemplo):
    with closing(sqlite3.connect(exemplo[0])) as conn:
        resultados.gravar(
            conn, ticker="AAAA3", as_of=exemplo_interface.ULTIMO, metodo="Avulsa",
            versao="1", execucao_id="manual", proveniencia={}, resultado={"valor": 1.0},
        )  # fmt: skip
    lentes = _ok(cliente, "/api/v1/ativos/AAAA3")["lentes"]
    assert "Avulsa" not in {x["lente"] for x in lentes}
    assert _ok(cliente, "/api/v1/ativos/AAAA3/historico", lente="Avulsa")["total"] == 0
    listado = _ok(cliente, "/api/v1/ativos", busca="AAAA3")["ativos"][0]["lentes"]
    assert "Avulsa" not in {x["lente"] for x in listado}


def test_historico_por_lente_mostra_a_mudanca(cliente):
    corpo = _ok(cliente, "/api/v1/ativos/AAAA3/historico", lente="Gordon")
    assert [(r["dia"], r["abstencao"] is None) for r in corpo["registros"]] == [
        ("2026-12-11", False), ("2026-12-10", False),
        ("2026-12-09", True), ("2026-12-08", True),
    ]  # fmt: skip


# --- Erros, somente leitura e segurança ------------------------------------------------------


def test_dia_sem_fechamento_e_entradas_invalidas(cliente):
    assert cliente.get("/api/v1/fechamentos/2026-12-01").status_code == 404
    assert (
        cliente.get("/api/v1/ativos", params={"dia": "2026-12-01"}).status_code == 404
    )
    assert cliente.get("/api/v1/fechamentos/ontem").status_code == 422
    assert cliente.get("/api/v1/ativos/PETR4'--").status_code == 422
    assert cliente.get("/api/v1/fechamentos", params={"limite": 0}).status_code == 422


def test_banco_ausente_ou_sem_tabelas_responde_503(tmp_path):
    ausente = tmp_path / "nao_existe.db"
    resposta = _cliente(ausente, tmp_path).get("/api/v1/fechamentos")
    assert resposta.status_code == 503
    assert "não encontrado" in resposta.json()["detail"]
    assert not ausente.exists()
    vazio = tmp_path / "vazio.db"
    vazio.touch()
    resposta = _cliente(vazio, tmp_path).get("/api/v1/fechamentos/ultimo")
    assert resposta.status_code == 503
    assert "banco ilegível" in resposta.json()["detail"]


def test_banco_sem_fechamento_responde_404(cliente, exemplo):
    _alterar(exemplo[0], "DELETE FROM fechamentos")
    assert cliente.get("/api/v1/fechamentos/ultimo").status_code == 404
    corpo = _ok(cliente, "/api/v1/fechamentos")
    assert corpo["fechamentos"] == []
    assert corpo["situacao"]["idade_dias"] is None


def _arquivos(pasta: Path) -> dict[str, str]:
    return {
        str(p.relative_to(pasta)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(pasta.rglob("*"))
        if p.is_file()
    }


def test_nenhuma_rota_escreve(cliente, exemplo):
    antes = _arquivos(exemplo[0].parent)
    rotas = [r for r in cliente.app.routes if r.path.startswith("/api/")]
    assert len(rotas) == 6
    for rota in rotas:
        assert rota.methods <= {"GET", "HEAD"}
        caminho = rota.path.replace("{dia}", ULTIMO).replace("{ticker}", "AAAA3")
        _ok(cliente, caminho)
        assert cliente.post(caminho).status_code == 405
    assert _arquivos(exemplo[0].parent) == antes


def test_conexao_recusa_escrita(exemplo):
    with pytest.raises(leitura.BancoIndisponivel, match="readonly"):
        with leitura.abrir(exemplo[0]) as conn:
            conn.execute("DELETE FROM fechamentos")


def test_le_o_banco_wal_com_escrita_em_andamento(cliente, exemplo):
    with closing(sqlite3.connect(exemplo[0], isolation_level=None)) as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE fechamentos SET estado = 'iniciado'")
        assert _ok(cliente, "/api/v1/fechamentos/ultimo")["dia"] == ULTIMO
        conn.execute("ROLLBACK")
    assert _ok(cliente, "/api/v1/fechamentos/ultimo")["dia"] == ULTIMO


def test_recusa_pedido_a_outro_nome_de_site(cliente):
    resposta = cliente.get("/api/v1/fechamentos", headers={"host": "site.exemplo"})
    assert resposta.status_code == 400


def test_sem_paginas_que_buscam_arquivos_na_internet(cliente):
    assert cliente.get("/docs").status_code == 404
    assert cliente.get("/redoc").status_code == 404


def test_linha_de_comando_so_abre_no_endereco_local(monkeypatch, exemplo):
    chamadas = []
    monkeypatch.setattr(
        linha_de_comando.uvicorn, "run", lambda app, **k: chamadas.append(k)
    )
    banco, saida = exemplo
    argumentos = ["--banco", str(banco), "--saida", str(saida), "--porta", "8123"]
    assert linha_de_comando.main(argumentos) == 0
    assert chamadas == [{"host": "127.0.0.1", "port": 8123}]
    with pytest.raises(SystemExit):
        linha_de_comando.main(["--host", "0.0.0.0"])


def test_api_nao_carrega_motores_nem_a_v1():
    codigo = (
        "import sys, sentinela.api.app\n"
        "proibidos = {'app', 'config', 'market_engine', 'valuation_engine', 'fii_engine',"
        " 'database', 'streamlit', 'yfinance', 'requests', 'sentinela.services'}\n"
        "print(sorted(proibidos & set(sys.modules)))"
    )
    saida = subprocess.run(
        [sys.executable, "-c", codigo], capture_output=True, text=True, check=True,
        cwd=Path(__file__).resolve().parents[1],
    )  # fmt: skip
    assert saida.stdout.strip() == "[]"
