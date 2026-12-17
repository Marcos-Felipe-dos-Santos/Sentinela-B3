"""D27, BUG-4-102: a repescagem concorrente descartava o único backup elegível do dia.

Auditoria Codex 14 (17/12/2026), na ordem que ela reproduziu com `flock` real: a repescagem
lê o fechamento `iniciado` sob a trava; o fechamento conclui; o backup encadeado encontra a
trava ocupada e sai com 3; a repescagem grava `nao_executado`. O dia ficava sem cópia.
"""

import hashlib
import json
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pytest

from sentinela.data.store import migracoes
from sentinela.services import backup_diario
from sentinela.services.fechamento import FUSO
from tests.regressao.test_bug_4_100_backup_apos_fechamento import BACKUP_REAL, _ambiente

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "fechamento-wsl.sh"
LIMITE = 60


def _banco(tmp_path, estado):
    hoje = datetime.now(FUSO).date()
    banco = tmp_path / "sentinela_store.db"
    with closing(sqlite3.connect(banco)) as conn, conn:
        migracoes.aplicar(conn)
        conn.execute(
            "INSERT INTO fechamentos (dia, estado) VALUES (?, ?)",
            (hoje.isoformat(), estado),
        )
    return banco, hoje


def _lancador(tmp_path, banco):
    """Lançador real; o fechamento falso conclui D com falhas e sai com 2."""
    programa = tmp_path / "backup_real.py"
    programa.write_text(BACKUP_REAL)
    conclui = (
        f'"{sys.executable}" -c "import sqlite3; c = sqlite3.connect(\'{banco}\'); '
        "c.execute(\\\"UPDATE fechamentos SET estado = 'concluido_com_falhas'\\\"); "
        'c.commit()"'
    )
    corpo = (
        f'if [ "$3" = fechamento ]; then {conclui}; exit 2; fi\n'
        f'PYTHONPATH="{RAIZ}" exec "{sys.executable}" "{programa}" "{tmp_path}" "$@"'
    )
    return _ambiente(tmp_path, corpo)


def _esperar(condicao, limite=LIMITE):
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        if condicao():
            return True
        time.sleep(0.05)
    return False


def _aguardando(tmp_path):
    return any(
        "aguardando" in log.read_text()
        for log in (tmp_path / "logs-backup").glob("backup-*.log")
    )


def test_ordem_da_auditoria_termina_com_uma_copia_verificada(tmp_path, monkeypatch):
    banco, hoje = _banco(tmp_path, "iniciado")
    monkeypatch.setattr(backup_diario, "PASTA_PROIBIDA", tmp_path / "proibida")
    leu, continua = threading.Event(), threading.Event()
    original = backup_diario._estado_do_fechamento

    def lento(*args):
        estado = original(*args)
        leu.set()
        continua.wait(LIMITE)
        return estado

    monkeypatch.setattr(backup_diario, "_estado_do_fechamento", lento)
    resultado = {}

    def repescagem():
        agora = datetime.now(FUSO)
        resultado["saida"] = backup_diario.executar(
            banco, raiz=tmp_path / "destino", estados=tmp_path / "saida" / "backup",
            local=tmp_path / "local", agora=agora,
        )  # fmt: skip

    fio = threading.Thread(target=repescagem)
    fio.start()
    try:
        assert leu.wait(LIMITE)  # a repescagem leu `iniciado` e segura a trava
        lancador = subprocess.Popen(
            ["/bin/sh", str(SCRIPT)], cwd=tmp_path, env=_lancador(tmp_path, banco)
        )
        # o fechamento concluiu e o encadeado encontrou a trava da repescagem; no código
        # anterior, o encadeado saía com 3 sem esperar e o lançador terminava antes
        assert _esperar(lambda: _aguardando(tmp_path) or lancador.poll() is not None)
    finally:
        continua.set()
        fio.join(LIMITE)
    assert lancador.wait(LIMITE) == 2  # a saída do fechamento, preservada
    assert _aguardando(tmp_path)  # o encadeado esperou a trava da repescagem
    codigo, registro = resultado["saida"]
    assert (codigo, registro["estado"]) == (0, "adiado")
    estado = json.loads((tmp_path / "saida" / "backup" / f"{hoje}.json").read_text())
    assert estado["estado"] == backup_diario.CONCLUIDO
    (manifesto,) = (tmp_path / "destino" / "diario").glob("*/manifesto.json")
    dados = json.loads(manifesto.read_text())
    copia = manifesto.parent / dados["arquivo"]
    conferido = hashlib.sha256(copia.read_bytes()).hexdigest()
    assert conferido == dados["sha256"] == estado["sha256"]
    assert dados["dia"] == hoje.isoformat()
    (log,) = (tmp_path / "logs").glob("fechamento-*.log")
    assert "backup_codigo_saida" not in log.read_text()


def test_repescagem_com_fechamento_rodando_nao_grava_estado(tmp_path):
    banco, hoje = _banco(tmp_path, "iniciado")
    estados = tmp_path / "saida" / "backup"
    codigo, registro = backup_diario.executar(
        banco, raiz=tmp_path / "destino", estados=estados, local=tmp_path / "local",
        agora=datetime.now(FUSO),
    )  # fmt: skip
    assert codigo == backup_diario.SAIDA_OK
    assert registro["estado"] == "adiado"
    assert registro["motivo"] == (
        f"fechamento de {hoje} iniciado: a cópia fica para o backup encadeado"
    )
    assert not backup_diario.caminho_do_estado(estados, hoje).exists()
    assert not (tmp_path / "destino").exists()


def test_encadeado_com_fechamento_iniciado_ainda_avisa(tmp_path):
    """O encadeado roda depois do fechamento: `iniciado` ali é outro processo, e avisa."""
    banco, hoje = _banco(tmp_path, "iniciado")
    estados = tmp_path / "saida" / "backup"
    codigo, registro = backup_diario.executar(
        banco, raiz=tmp_path / "destino", estados=estados, local=tmp_path / "local",
        agora=datetime.now(FUSO), espera_trava=1,
    )  # fmt: skip
    assert (codigo, registro["estado"]) == (0, backup_diario.NAO_EXECUTADO)
    assert backup_diario.estado_do_dia(estados, hoje)["estado"] == "nao_executado"


class _Relogio:
    def __init__(self):
        self.agora = 0.0
        self.sonos = []

    def __call__(self):
        return self.agora

    def dormir(self, segundos):
        self.sonos.append(segundos)
        self.agora += segundos


def _travado(caminho):
    import fcntl

    caminho.parent.mkdir(parents=True, exist_ok=True)
    arquivo = caminho.open("a")
    fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return arquivo


@pytest.mark.parametrize(
    ("espera", "sonos", "motivo"),
    [(12, [5, 5, 2], "12 s"), (5.5, [5, 0.5], "5.5 s")],
)
def test_encadeado_espera_a_trava_e_desiste_no_limite(tmp_path, espera, sonos, motivo):
    banco, hoje = _banco(tmp_path, "concluido")
    estados = tmp_path / "saida" / "backup"
    relogio, avisos = _Relogio(), []
    with _travado(estados / backup_diario.TRAVA):
        codigo, registro = backup_diario.executar(
            banco, raiz=tmp_path / "destino", estados=estados,
            local=tmp_path / "local", agora=datetime.now(FUSO), espera_trava=espera,
            relogio_espera=relogio, dormir=relogio.dormir,
            ao_esperar=lambda: avisos.append(relogio.agora),
        )  # fmt: skip
    assert (codigo, registro["estado"]) == (
        backup_diario.SAIDA_SOBREPOSICAO,
        "em_curso",
    )
    assert (
        registro["motivo"]
        == f"outro backup diário em curso depois de {motivo} de espera"
    )
    assert relogio.sonos == sonos
    assert avisos == [0.0]
    assert not backup_diario.caminho_do_estado(estados, hoje).exists()


def test_encadeado_copia_quando_a_trava_e_liberada(tmp_path, monkeypatch):
    banco, _ = _banco(tmp_path, "concluido")
    monkeypatch.setattr(backup_diario, "PASTA_PROIBIDA", tmp_path / "proibida")
    estados = tmp_path / "saida" / "backup"
    trava = _travado(estados / backup_diario.TRAVA)
    relogio = _Relogio()

    def dormir(segundos):
        relogio.dormir(segundos)
        if len(relogio.sonos) == 2:
            trava.close()  # a outra execução termina durante a espera

    try:
        codigo, registro = backup_diario.executar(
            banco, raiz=tmp_path / "destino", estados=estados,
            local=tmp_path / "local", agora=datetime.now(FUSO),
            espera_trava=backup_diario.ESPERA_ENCADEADO, relogio_espera=relogio,
            dormir=dormir,
        )  # fmt: skip
    finally:
        trava.close()
    assert (codigo, registro["estado"]) == (0, backup_diario.CONCLUIDO)
    assert relogio.sonos == [5, 5]
    assert backup_diario.ESPERA_ENCADEADO == 20 * 60


def test_encadeado_espera_tambem_a_trava_do_destino(tmp_path, monkeypatch):
    banco, _ = _banco(tmp_path, "concluido")
    monkeypatch.setattr(backup_diario, "PASTA_PROIBIDA", tmp_path / "proibida")
    estados = tmp_path / "saida" / "backup"
    destino = tmp_path / "destino"
    relogio = _Relogio()
    with _travado(destino / backup_diario.PASTA_DIARIA / backup_diario.TRAVA):
        codigo, registro = backup_diario.executar(
            banco, raiz=destino, estados=estados, local=tmp_path / "local",
            agora=datetime.now(FUSO), espera_trava=7, relogio_espera=relogio,
            dormir=relogio.dormir,
        )  # fmt: skip
    assert (codigo, registro["estado"]) == (
        backup_diario.SAIDA_SOBREPOSICAO,
        "em_curso",
    )
    assert relogio.sonos == [5, 2]
    assert registro["motivo"] == "outro backup diário em curso depois de 7 s de espera"


def test_repescagem_continua_saindo_com_3_sem_esperar(tmp_path):
    banco, _ = _banco(tmp_path, "concluido")
    estados = tmp_path / "saida" / "backup"
    relogio = _Relogio()
    with _travado(estados / backup_diario.TRAVA):
        codigo, registro = backup_diario.executar(
            banco, raiz=tmp_path / "destino", estados=estados,
            local=tmp_path / "local", agora=datetime.now(FUSO),
            relogio_espera=relogio, dormir=relogio.dormir,
        )  # fmt: skip
    assert codigo == backup_diario.SAIDA_SOBREPOSICAO
    assert registro["motivo"] == "outro backup diário em curso"
    assert relogio.sonos == []


@pytest.mark.parametrize(
    ("argumentos", "espera"),
    [([], 0), (["--apos-fechamento"], 20 * 60)],
)
def test_cli_liga_a_espera_so_no_encadeado(
    tmp_path, monkeypatch, capsys, argumentos, espera
):
    from sentinela import cli
    from sentinela.data.store import unico

    chamadas = []

    def falso(banco, **kwargs):
        chamadas.append((banco, kwargs))
        return 2, {"estado": "concluído", "pasta": tmp_path / "d"}

    monkeypatch.setattr(backup_diario, "executar", falso)
    monkeypatch.setattr(unico, "caminho_padrao", lambda: tmp_path / "padrao.db")
    codigo = cli.main(
        ["backup", "--saida", str(tmp_path / "s"), "--destino", str(tmp_path / "d"),
         *argumentos]
    )  # fmt: skip
    assert codigo == 2
    ((banco, kwargs),) = chamadas
    assert banco == (tmp_path / "padrao.db").resolve()
    assert kwargs["espera_trava"] == espera
    assert kwargs["restauracao_completa"] is None
    assert kwargs["relogio_fim"]().tzinfo == FUSO
    saida = capsys.readouterr().out
    assert saida == f'{{"estado": "concluído", "pasta": "{tmp_path / "d"}"}}\n'


def test_cli_avisa_a_espera_no_stderr(tmp_path, monkeypatch, capsys):
    from sentinela import cli

    def falso(banco, **kwargs):
        kwargs["ao_esperar"]()
        return 0, {"estado": "concluido"}

    monkeypatch.setattr(backup_diario, "executar", falso)
    cli.main(
        ["backup", "--banco", str(tmp_path / "b.db"), "--saida", str(tmp_path / "s"),
         "--apos-fechamento"]
    )  # fmt: skip
    assert capsys.readouterr().err == "backup: trava ocupada, aguardando até 20 min\n"


@pytest.mark.parametrize(
    ("argumentos", "esperado"),
    [
        ([], "backup --destino D"),
        (["--apos-fechamento"], "backup --destino D --apos-fechamento"),
    ],
)
def test_script_do_backup_repassa_so_o_encadeado(tmp_path, argumentos, esperado):
    env = _ambiente(tmp_path, 'echo "$*" >> "$REGISTRO"')
    env["SENTINELA_DESTINO"] = "D"
    env["SENTINELA_LOGS"] = env["SENTINELA_LOGS_BACKUP"]
    subprocess.run(
        ["/bin/sh", str(RAIZ / "scripts" / "backup-wsl.sh"), *argumentos],
        cwd=tmp_path, env=env, timeout=60, check=True,
    )  # fmt: skip
    assert (tmp_path / "registro.txt").read_text().split("\n")[
        0
    ] == f"-m sentinela.cli {esperado}"


def test_lancador_chama_o_backup_encadeado(tmp_path):
    env = _ambiente(tmp_path, 'echo "$*" >> "$REGISTRO"; exit 0')
    assert (
        subprocess.run(
            ["/bin/sh", str(SCRIPT)], cwd=tmp_path, env=env, timeout=60, check=False
        ).returncode
        == 0
    )
    linhas = (tmp_path / "registro.txt").read_text().splitlines()
    assert linhas[-1].endswith("--apos-fechamento")
