"""D27, BUG-4-99: a cobertura de proventos só avançava no fechamento das 08h, quando a B3 não responde."""

import fcntl
import json
import os
import sqlite3
import subprocess
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from requests.exceptions import ReadTimeout

from scripts.backfill_fase3 import Backfill
from sentinela import cli
from sentinela.data.providers import b3_proventos
from sentinela.data.store import migracoes, unico
from sentinela.services import fechamento
from tests.regressao.test_pre_piloto_proventos import B3
from tests.test_fechamento import D, _as_of, _executar, _graham, _resultado

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "proventos-wsl.sh"


@pytest.fixture
def ambiente(tmp_path):
    banco = tmp_path / "sentinela_store.db"
    with closing(sqlite3.connect(banco)) as conn:
        migracoes.aplicar(conn)
    indice = tmp_path / "referencia" / "indice.json"
    indice.parent.mkdir()
    indice.write_text(
        json.dumps(
            {
                "registros": {
                    f"TES{i}3": {"classe": "STOCK", "cd_cvm": i} for i in range(1, 6)
                }
            }
        )
    )
    return banco, indice, tmp_path


def _proventos(ambiente, *extras):
    banco, indice, tmp = ambiente
    return cli.main(
        [
            "proventos", "--banco", str(banco), "--indice", str(indice),
            "--saida", str(tmp / "saida"), "--brutos", str(tmp / "brutos"), *extras,
        ]
    )  # fmt: skip


def _ligar(monkeypatch, b3):
    monkeypatch.setattr(Backfill, "_obter_pausado", lambda self, url: b3(url))


def _sem_resposta(_url):
    raise ReadTimeout("simulado")


def _contar(banco, sql):
    with closing(sqlite3.connect(banco)) as conn:
        return conn.execute(sql).fetchone()[0]


def test_coleta_separada_confirma_sem_fechamento_nem_analise(
    ambiente, monkeypatch, capsys
):
    _ligar(monkeypatch, B3())
    assert _proventos(ambiente) == 0
    saida = json.loads(capsys.readouterr().out)
    inicio, fim = (datetime.fromisoformat(saida.pop(c)) for c in ("inicio", "fim"))
    assert inicio <= fim
    assert saida == {
        "dia": inicio.date().isoformat(),
        "estado": "concluida",
        "confirmados_na_fila": 5,
        "requisicoes": 15,
        "rejeitados": {},
        "falhas": {},
        "confirmados_recentes": 5,
        "rejeitados_recentes": 0,
        "emissores": 5,
        "cobertura_pct": 100.0,
        "ultima_confirmacao": saida["ultima_confirmacao"],
        "ultima_rejeicao": None,
    }
    assert saida["ultima_confirmacao"] is not None
    banco = ambiente[0]
    assert _contar(banco, "SELECT count(coleta) FROM proventos_fila") == 5
    for tabela in ("fechamentos", "fechamento_tentativas", "resultados_analise"):
        assert _contar(banco, f"SELECT count(*) FROM {tabela}") == 0
    assert not (ambiente[2] / "saida" / "digest").exists()


def test_coleta_separada_mantem_o_corte_de_tres_timeouts(ambiente, monkeypatch, capsys):
    _ligar(monkeypatch, _sem_resposta)
    assert _proventos(ambiente) == 2
    saida = json.loads(capsys.readouterr().out)
    assert (saida["estado"], saida["requisicoes"]) == ("sem_confirmacao", 3)
    assert set(saida["falhas"]) == {"1", "2", "3"}
    # As tentativas persistem: a coleta seguinte começa pelos que faltam.
    b3 = B3()
    _ligar(monkeypatch, b3)
    assert _proventos(ambiente) == 0
    assert b3.codigos == [4, 5, 1, 2, 3]


def test_falha_isolada_nao_reprova_a_coleta(ambiente, monkeypatch, capsys):
    _ligar(monkeypatch, B3(fora=(2,)))
    assert _proventos(ambiente) == 0
    texto = capsys.readouterr().out
    assert "B3 indisponível" in texto  # acentos sem escape
    saida = json.loads(texto)
    assert (saida["estado"], saida["cobertura_pct"]) == ("concluida", 80.0)
    assert saida["falhas"] == {"2": "OSError: B3 indisponível"}


def test_watchlist_tem_prioridade_e_divide_o_orcamento(ambiente, monkeypatch, capsys):
    b3 = B3()
    _ligar(monkeypatch, b3)
    lista = ambiente[2] / "lista.txt"
    lista.write_text("TES53\n")
    argumentos = ("--watchlist", str(lista), "--proventos-limite-requisicoes", "6")
    assert _proventos(ambiente, *argumentos) == 0
    assert b3.codigos == [5, 1]
    saida = json.loads(capsys.readouterr().out)
    assert (saida["requisicoes"], saida["confirmados_recentes"]) == (6, 2)


def test_falha_da_watchlist_aparece_sem_impedir_o_universo(
    ambiente, monkeypatch, capsys
):
    _ligar(monkeypatch, B3(fora=(5,)))
    lista = ambiente[2] / "lista.txt"
    lista.write_text("TES53\n")
    assert _proventos(ambiente, "--watchlist", str(lista)) == 0
    saida = json.loads(capsys.readouterr().out)
    assert "B3 indisponível" in saida["falha_watchlist"]
    assert saida["confirmados_na_fila"] == 4


def test_watchlist_que_esgota_os_timeouts_nao_parece_sucesso(
    ambiente, monkeypatch, capsys
):
    """A watchlist gasta o corte de três timeouts, e o universo nem chega a ser tentado."""
    _ligar(monkeypatch, _sem_resposta)
    lista = ambiente[2] / "lista.txt"
    lista.write_text("TES13\nTES23\nTES33\nTES43\n")
    assert _proventos(ambiente, "--watchlist", str(lista)) == 2
    saida = json.loads(capsys.readouterr().out)
    assert (saida["estado"], saida["requisicoes"]) == ("sem_confirmacao", 3)
    assert "ReadTimeout" in saida["falha_watchlist"]


def test_confirmacao_so_da_watchlist_conta(ambiente, monkeypatch, capsys):
    _ligar(monkeypatch, B3())
    lista = ambiente[2] / "lista.txt"
    lista.write_text("TES53\n")
    argumentos = ("--watchlist", str(lista), "--proventos-limite-requisicoes", "3")
    assert _proventos(ambiente, *argumentos) == 0
    saida = json.loads(capsys.readouterr().out)
    assert (saida["estado"], saida["confirmados_na_fila"]) == ("concluida", 0)
    assert saida["confirmados_recentes"] == 1


@pytest.mark.parametrize(
    ("estrago", "motivo"),
    [
        (lambda banco, indice: indice.write_text("{"), "JSONDecodeError: "),
        (lambda banco, indice: banco.write_bytes(b"x" * 4096), "DatabaseError: "),
    ],
)
def test_indice_ou_banco_ilegivel_sai_com_motivo(
    ambiente, monkeypatch, capsys, estrago, motivo
):
    _ligar(monkeypatch, B3())
    estrago(*ambiente[:2])
    assert _proventos(ambiente) == 2
    saida = json.loads(capsys.readouterr().out)
    inicio, fim = (datetime.fromisoformat(saida.pop(c)) for c in ("inicio", "fim"))
    assert inicio <= fim
    assert saida.pop("motivo").startswith(motivo)
    assert saida == {"dia": inicio.date().isoformat(), "estado": "falhou"}


def test_universo_vazio_e_falha(ambiente, monkeypatch, capsys):
    ambiente[1].write_text('{"registros": {}}')
    _ligar(monkeypatch, B3())
    assert _proventos(ambiente) == 2
    saida = json.loads(capsys.readouterr().out)
    inicio, fim = (datetime.fromisoformat(saida.pop(c)) for c in ("inicio", "fim"))
    assert inicio <= fim
    assert saida == {
        "dia": inicio.date().isoformat(),
        "estado": "falhou",
        "motivo": "universo de emissores vazio",
    }


def test_sem_banco_informado_usa_o_banco_unico(ambiente, monkeypatch):
    banco, indice, tmp = ambiente
    _ligar(monkeypatch, B3())
    monkeypatch.chdir(tmp)  # nunca o banco da raiz do projeto
    # o caminho sem abrir o banco, que só é aberto depois da trava (BUG-4-105)
    monkeypatch.setattr(unico, "caminho_sem_abrir", lambda: str(banco))
    argumentos = ["proventos", "--indice", str(indice), "--saida", str(tmp / "saida"),
                  "--brutos", str(tmp / "brutos")]  # fmt: skip
    assert cli.main(argumentos) == 0
    assert _contar(banco, "SELECT count(coleta) FROM proventos_fila") == 5


def test_coleta_de_d_so_vale_para_a_analise_de_d_mais_um(ambiente, monkeypatch, capsys):
    _ligar(monkeypatch, B3())
    assert _proventos(ambiente) == 0
    dia = datetime.fromisoformat(json.loads(capsys.readouterr().out)["dia"]).date()
    sem_coleta = b3_proventos.MOTIVO_PROVENTO_SEM_COLETA
    with closing(sqlite3.connect(ambiente[0])) as conn:
        assert b3_proventos.proventos_ate(conn, "TES1", dia)["abstencao"] == sem_coleta
        seguinte = b3_proventos.proventos_ate(conn, "TES1", dia + timedelta(days=1))
    assert seguinte.get("abstencao") != sem_coleta


def test_fechamento_ativo_impede_a_coleta(ambiente, monkeypatch, capsys):
    b3 = B3()
    _ligar(monkeypatch, b3)
    codigos = []

    def analise(_ticker):
        codigos.append(_proventos(ambiente))
        return _resultado({"Graham": _graham()})

    agora = datetime.now(fechamento.FUSO)
    with closing(sqlite3.connect(ambiente[0])) as conn:
        resultado = fechamento.executar(
            conn, as_of=agora, agora=agora, tickers=["AAAA3"], analisar=analise,
            saida=ambiente[2] / "saida",
        )  # fmt: skip
    assert (resultado.saida, codigos, b3.codigos) == (0, [3], [])
    saida = json.loads(capsys.readouterr().out)
    inicio = datetime.fromisoformat(saida.pop("inicio"))
    assert inicio >= agora
    assert saida == {
        "dia": inicio.date().isoformat(),
        "estado": "em_curso",
        "motivo": "fechamento ou outra coleta de proventos em andamento",
    }
    assert _proventos(ambiente) == 0  # a trava sai com o fechamento


def test_fechamento_espera_a_coleta_terminar(ambiente, monkeypatch):
    banco, _, tmp = ambiente
    esperas = []
    with open(f"{banco}.proventos.lock", "ab") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)

        def dormir(segundos):
            esperas.append(segundos)
            fcntl.flock(trava, fcntl.LOCK_UN)

        monkeypatch.setattr(fechamento, "sleep", dormir, raising=False)
        with closing(sqlite3.connect(banco)) as conn:
            resultado = _executar(conn, tmp / "saida")
    assert (resultado.estado, resultado.saida, esperas) == ("concluido", 0, [1])


def test_coleta_presa_alem_do_prazo_vira_tentativa_registrada(ambiente, monkeypatch):
    banco, _, tmp = ambiente
    prazo = fechamento.ESPERA_DA_COLETA
    relogio = iter((0, prazo - 1, prazo))
    esperas = []
    monkeypatch.setattr(fechamento, "monotonic", lambda: next(relogio), raising=False)
    monkeypatch.setattr(fechamento, "sleep", esperas.append, raising=False)
    with open(f"{banco}.proventos.lock", "ab") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        with closing(sqlite3.connect(banco)) as conn:
            resultado = _executar(conn, tmp / "saida")
            assert resultado == fechamento.Execucao(
                dia=D, estado="iniciado", saida=fechamento.SAIDA_SOBREPOSICAO
            )
            assert conn.execute(
                "SELECT dia, instante, motivo FROM fechamento_tentativas"
            ).fetchall() == [
                (
                    D.isoformat(),
                    _as_of().isoformat(),
                    "coleta de proventos em andamento além do prazo de espera",
                )
            ]
            assert conn.execute("SELECT count(*) FROM fechamentos").fetchone() == (0,)
    assert esperas == [1]


def test_outro_fechamento_sai_sem_esperar_a_coleta(ambiente, monkeypatch):
    """A sobreposição de fechamentos continua imediata, com o motivo próprio."""
    banco, _, tmp = ambiente
    monkeypatch.setattr(fechamento, "sleep", lambda _: pytest.fail("não deve esperar"))
    with open(f"{banco}.fechamento.lock", "ab") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        with closing(sqlite3.connect(banco)) as conn:
            resultado = _executar(conn, tmp / "saida")
            tentativas = conn.execute(
                "SELECT dia, instante, motivo FROM fechamento_tentativas"
            ).fetchall()
    assert resultado == fechamento.Execucao(
        dia=D, estado="iniciado", saida=fechamento.SAIDA_SOBREPOSICAO
    )
    assert tentativas == [
        (D.isoformat(), _as_of().isoformat(), fechamento.MOTIVO_SOBREPOSICAO)
    ]
    assert not (tmp / "sentinela_store.db.proventos.lock").exists()


@pytest.mark.parametrize(("codigo", "com_lista"), [(0, False), (2, True), (3, False)])
def test_script_da_tarefa_chama_so_a_coleta(tmp_path, codigo, com_lista):
    python = tmp_path / "python-falso"
    python.write_text(f'#!/bin/sh\necho "$PWD|$*"\nexit {codigo}\n')
    python.chmod(0o755)
    lista = tmp_path / "lista.txt"
    if com_lista:
        lista.write_text("TES53\n")
    feito = subprocess.run(
        ["/bin/sh", str(SCRIPT)], cwd=tmp_path, timeout=30, check=False,
        env={"PATH": os.environ["PATH"], "HOME": str(tmp_path),
             "SENTINELA_PYTHON": str(python), "SENTINELA_LOGS": str(tmp_path / "logs"),
             "SENTINELA_WATCHLIST": str(lista)},
    )  # fmt: skip
    assert feito.returncode == codigo
    (log,) = (tmp_path / "logs").glob("proventos-*.log")
    linhas = log.read_text().splitlines()
    extra = f" --watchlist {lista}" if com_lista else ""
    assert linhas[3] == f"{SCRIPT.parents[1]}|-m sentinela.cli proventos{extra}"
    assert linhas[-1] == f"codigo_saida={codigo}"


def test_arquivo_de_trava_nao_suja_a_versao_executada():
    """Arquivo não rastreado na raiz faria o fechamento gravar `versao_codigo` nula."""
    feito = subprocess.run(
        ["git", "check-ignore", "--quiet", "sentinela_store.db.proventos.lock"],
        cwd=SCRIPT.parents[1], check=False,
    )  # fmt: skip
    assert feito.returncode == 0
