"""Backup diário verificado depois do fechamento (F4-5; decisões do Marcos de 09/12/2026).

Só com o fechamento de D `concluido`; snapshot local, cópia com checksum conferido, manifesto
por último; restauração completa aos domingos; retenção dos três verificados mais recentes;
falha gravada no estado e Bloqueio no fechamento seguinte. Banco e destinos em `tmp_path`.
"""

import fcntl
import json
import os
import sqlite3
import subprocess
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from sentinela import cli
from sentinela.data.store import backup, migracoes
from sentinela.services import backup_diario, fechamento

FUSO = ZoneInfo("America/Sao_Paulo")
TERCA = datetime(2026, 12, 8, 10, 0, tzinfo=FUSO)
DOMINGO = datetime(2026, 12, 13, 10, 0, tzinfo=FUSO)
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "backup-wsl.sh"


def _banco(tmp_path, *dias, estado="concluido"):
    caminho = tmp_path / "sentinela_store.db"
    with closing(sqlite3.connect(caminho)) as conn:
        migracoes.aplicar(conn)
        for dia in dias:
            conn.execute(
                "INSERT OR REPLACE INTO fechamentos (dia, estado) VALUES (?, ?)",
                (dia.isoformat(), estado),
            )
        conn.commit()
    return caminho


@pytest.fixture(autouse=True)
def _pasta_proibida_isolada(tmp_path, monkeypatch):
    """No CI o `tmp_path` fica no /tmp: a guarda real recusaria todo backup dos testes."""
    monkeypatch.setattr(backup_diario, "PASTA_PROIBIDA", tmp_path / "proibida")


def _rodar(tmp_path, banco, agora=TERCA, **kwargs):
    return backup_diario.executar(
        banco, raiz=tmp_path / "destino", estados=tmp_path / "saida" / "backup",
        local=kwargs.pop("local", tmp_path / "local"), agora=agora, **kwargs,
    )  # fmt: skip


def _pastas(tmp_path):
    diaria = tmp_path / "destino" / backup_diario.PASTA_DIARIA
    return sorted(p for p in diaria.iterdir() if p.is_dir()) if diaria.is_dir() else []


def test_fechamento_iniciado_so_avisa_sem_backup(tmp_path):
    """No encadeado; a repescagem com o fechamento `iniciado` não grava (BUG-4-102)."""
    banco = _banco(tmp_path, TERCA.date(), estado="iniciado")
    codigo, registro = _rodar(tmp_path, banco, espera_trava=1)
    assert codigo == backup_diario.SAIDA_OK
    assert registro["estado"] == backup_diario.NAO_EXECUTADO
    assert registro["nivel"] == "aviso"
    assert (
        registro["motivo"]
        == "fechamento de 2026-12-08 iniciado: sem backup"
    )
    assert (registro["dia"], registro["inicio"], registro["fim"]) == (
        "2026-12-08", TERCA.isoformat(), TERCA.isoformat(),
    )  # fmt: skip
    assert _pastas(tmp_path) == []
    gravado = backup_diario.estado_do_dia(tmp_path / "saida" / "backup", TERCA.date())
    assert gravado == registro


def test_sem_linha_do_fechamento_avisa_sem_registro(tmp_path):
    banco = _banco(tmp_path)
    _, registro = _rodar(tmp_path, banco)
    assert registro["motivo"] == "fechamento de 2026-12-08 sem registro: sem backup"


def test_banco_ausente_avisa_sem_registro(tmp_path):
    _, registro = _rodar(tmp_path, tmp_path / "nao_existe.db")
    assert registro["estado"] == backup_diario.NAO_EXECUTADO
    assert not (tmp_path / "nao_existe.db").exists()


def test_backup_verificado_com_manifesto_e_checksum(tmp_path, monkeypatch):
    usadas = []
    original = backup.instantaneo
    monkeypatch.setattr(
        backup, "instantaneo",
        lambda origem, destino: usadas.append(Path(destino)) or original(origem, destino),
    )  # fmt: skip
    banco = _banco(tmp_path, TERCA.date())
    fim = TERCA + timedelta(minutes=5)
    codigo, registro = _rodar(tmp_path, banco, relogio_fim=lambda: fim)
    assert codigo == backup_diario.SAIDA_OK
    (pasta,) = _pastas(tmp_path)
    copia = pasta / "sentinela_store.db"
    manifesto = json.loads(
        (pasta / backup_diario.MANIFESTO).read_text(encoding="utf-8")
    )
    assert manifesto["tipo"] == "backup_diario"
    assert manifesto["dia"] == "2026-12-08"
    assert manifesto["sha256"] == backup.sha256(copia)
    assert manifesto["bytes"] == copia.stat().st_size
    assert manifesto["integridade"] == "ok"
    assert (manifesto["origem"], manifesto["arquivo"]) == (
        str(banco), "sentinela_store.db",
    )  # fmt: skip
    assert manifesto["contagens"] == backup.contagens(banco)
    assert manifesto["restauracao_completa"] is None  # terça: só o diário leve
    assert (manifesto["inicio"], manifesto["fim"]) == (
        TERCA.isoformat(),
        fim.isoformat(),
    )
    assert not (pasta / backup_diario.EM_ANDAMENTO).exists()
    assert usadas[0].parent.parent == tmp_path / "local"  # o snapshot na pasta local
    assert list((tmp_path / "local").iterdir()) == []  # e saiu ao fim
    assert registro["estado"] == backup_diario.CONCLUIDO
    assert (registro["sha256"], registro["bytes"]) == (
        manifesto["sha256"], manifesto["bytes"],
    )  # fmt: skip
    assert registro["pasta"] == str(pasta)
    assert (registro["dia"], registro["inicio"], registro["fim"]) == (
        "2026-12-08", TERCA.isoformat(), fim.isoformat(),
    )  # fmt: skip
    assert backup_diario.estado_do_dia(tmp_path / "saida" / "backup", TERCA.date()) == (
        registro
    )
    with closing(sqlite3.connect(copia)) as conn:
        assert conn.execute("SELECT dia, estado FROM fechamentos").fetchall() == [
            ("2026-12-08", "concluido")
        ]


def test_domingo_faz_a_restauracao_completa(tmp_path):
    banco = _banco(tmp_path, DOMINGO.date())
    _, registro = _rodar(tmp_path, banco, agora=DOMINGO)
    assert registro["restauracao_completa"] == {
        "integridade": "ok", "esquema_igual": True, "contagens_iguais": True,
        "iguais": True,
    }  # fmt: skip
    (pasta,) = _pastas(tmp_path)
    manifesto = json.loads(
        (pasta / backup_diario.MANIFESTO).read_text(encoding="utf-8")
    )
    assert manifesto["restauracao_completa"]["iguais"] is True


def test_restauracao_completa_pedida_fora_do_domingo(tmp_path):
    banco = _banco(tmp_path, TERCA.date())
    _, registro = _rodar(tmp_path, banco, restauracao_completa=True)
    assert registro["restauracao_completa"]["iguais"] is True


def test_domingo_sem_restauracao_quando_desligada(tmp_path):
    banco = _banco(tmp_path, DOMINGO.date())
    _, registro = _rodar(tmp_path, banco, agora=DOMINGO, restauracao_completa=False)
    assert registro["restauracao_completa"] is None


def test_restauracao_divergente_falha(tmp_path, monkeypatch):
    banco = _banco(tmp_path, DOMINGO.date())
    contagens = backup.contagens
    chamadas = []

    def contar(caminho):
        chamadas.append(caminho)
        resultado = contagens(caminho)
        if len(chamadas) == 2:  # a do banco restaurado
            resultado["fechamentos"] += 1
        return resultado

    monkeypatch.setattr(backup, "contagens", contar)
    codigo, registro = _rodar(tmp_path, banco, agora=DOMINGO)
    assert codigo == backup_diario.SAIDA_FALHA
    assert registro["estado"] == backup_diario.FALHOU
    assert registro["motivo"].startswith(
        "RuntimeError: restauração de teste divergente"
    )
    (pasta,) = _pastas(tmp_path)
    assert not (pasta / backup_diario.MANIFESTO).exists()
    assert (pasta / backup_diario.EM_ANDAMENTO).exists()


def test_snapshot_sem_integridade_falha(tmp_path, monkeypatch):
    banco = _banco(tmp_path, TERCA.date())
    monkeypatch.setattr(backup, "integridade", lambda caminho: "página 3 corrompida")
    codigo, registro = _rodar(tmp_path, banco)
    assert codigo == backup_diario.SAIDA_FALHA
    assert registro["motivo"] == (
        "RuntimeError: snapshot sem integridade: página 3 corrompida"
    )


def test_checksum_divergente_falha_e_a_reexecucao_retoma(tmp_path, monkeypatch):
    banco = _banco(tmp_path, TERCA.date())
    with monkeypatch.context() as m:
        m.setattr(backup, "sha256", lambda caminho: "0" * 64)
        codigo, registro = _rodar(tmp_path, banco)
    assert codigo == backup_diario.SAIDA_FALHA
    assert registro["nivel"] == "bloqueio"
    assert "checksum divergente na cópia" in registro["motivo"]
    (incompleta,) = _pastas(tmp_path)
    assert (incompleta / backup_diario.EM_ANDAMENTO).exists()
    assert (registro["dia"], registro["inicio"], registro["fim"], registro["pasta"]) == (
        "2026-12-08", TERCA.isoformat(), TERCA.isoformat(), str(incompleta),
    )  # fmt: skip
    gravado = backup_diario.estado_do_dia(tmp_path / "saida" / "backup", TERCA.date())
    assert gravado == registro  # o fechamento seguinte lê este estado
    # a reexecução do mesmo dia apaga a pasta incompleta e conclui
    codigo, registro = _rodar(tmp_path, banco, agora=TERCA + timedelta(minutes=30))
    assert codigo == backup_diario.SAIDA_OK
    assert registro["estado"] == backup_diario.CONCLUIDO
    assert registro["apagadas_incompletas"] == [incompleta.name]
    (pasta,) = _pastas(tmp_path)
    assert pasta != incompleta


def test_dia_ja_concluido_nao_repete(tmp_path):
    banco = _banco(tmp_path, TERCA.date())
    _, primeiro = _rodar(tmp_path, banco)
    codigo, segundo = _rodar(tmp_path, banco, agora=TERCA + timedelta(hours=1))
    assert codigo == backup_diario.SAIDA_OK
    assert segundo == primeiro
    assert len(_pastas(tmp_path)) == 1


def test_estado_iniciado_gravado_antes_da_copia(tmp_path, monkeypatch):
    banco = _banco(tmp_path, TERCA.date())
    vistos = []

    def instantaneo(origem, destino):
        vistos.append(
            backup_diario.estado_do_dia(tmp_path / "saida" / "backup", TERCA.date())
        )
        raise OSError("disco cheio")

    monkeypatch.setattr(backup, "instantaneo", instantaneo)
    codigo, registro = _rodar(tmp_path, banco)
    assert vistos[0]["estado"] == backup_diario.INICIADO
    assert codigo == backup_diario.SAIDA_FALHA
    assert registro["motivo"] == "OSError: disco cheio"


def test_retencao_mantem_os_tres_mais_recentes(tmp_path):
    dias = [date(2026, 12, d) for d in (7, 8, 9, 10)]
    banco = _banco(tmp_path, *dias)
    manual = tmp_path / "destino" / "2026-12-08-manual"
    manual.mkdir(parents=True)
    (manual / "backup.json").write_text("[]")
    alheia = tmp_path / "destino" / backup_diario.PASTA_DIARIA / "alheia"
    alheia.mkdir(parents=True)
    nomes = []
    for dia in dias:
        agora = datetime(dia.year, dia.month, dia.day, 10, 0, tzinfo=FUSO)
        _, registro = _rodar(tmp_path, banco, agora=agora)
        nomes.append(Path(registro["pasta"]).name)
    assert registro["apagadas_pela_retencao"] == [nomes[0]]
    restantes = [p.name for p in _pastas(tmp_path)]
    assert restantes == sorted([*nomes[1:], "alheia"])
    assert manual.is_dir()  # backup manual fora do diário: intocado


def test_retencao_ignora_pasta_sem_manifesto_proprio(tmp_path):
    diaria = tmp_path / "diario"
    for nome, tipo in (("a", "backup_diario"), ("b", "outro"), ("c", "backup_diario")):
        (diaria / nome).mkdir(parents=True)
        (diaria / nome / backup_diario.MANIFESTO).write_text(json.dumps({"tipo": tipo}))
    (diaria / "d").mkdir()
    (diaria / "d" / backup_diario.MANIFESTO).write_text("{ilegível")
    (diaria / "e").mkdir()
    (diaria / "e" / backup_diario.MANIFESTO).write_text('["backup_diario"]')
    assert backup_diario.aplicar_retencao(diaria, manter=1) == []
    assert sorted(p.name for p in diaria.iterdir()) == ["a", "b", "c", "d", "e"]


def test_retencao_e_limpeza_sem_pasta(tmp_path):
    assert backup_diario.aplicar_retencao(tmp_path / "nada") == []
    assert backup_diario.limpar_incompletos(tmp_path / "nada") == []


def test_limpeza_poupa_a_pasta_em_curso(tmp_path):
    diaria = tmp_path / "diario"
    for nome in ("velha", "atual"):
        (diaria / nome).mkdir(parents=True)
        (diaria / nome / backup_diario.EM_ANDAMENTO).touch()
    (diaria / "pronta").mkdir()
    apagadas = backup_diario.limpar_incompletos(diaria, exceto=diaria / "atual")
    assert apagadas == ["velha"]
    assert sorted(p.name for p in diaria.iterdir()) == ["atual", "pronta"]


@pytest.mark.parametrize(
    ("conteudo", "motivo"),
    [("{ruim", "estado ilegível: "), ("[1]", "estado ilegível: não é objeto JSON")],
)
def test_estado_ilegivel_conta_como_falha(tmp_path, conteudo, motivo):
    (tmp_path / "2026-12-08.json").write_text(conteudo)
    estado = backup_diario.estado_do_dia(tmp_path, TERCA.date())
    assert estado["estado"] == backup_diario.FALHOU
    assert estado["motivo"].startswith(motivo)


# --- No fechamento seguinte --------------------------------------------------------------


def _conn_com(*linhas):
    conn = sqlite3.connect(":memory:")
    migracoes.aplicar(conn)
    for dia, estado in linhas:
        conn.execute(
            "INSERT INTO fechamentos (dia, estado) VALUES (?, ?)", (dia, estado)
        )
    return conn


def _estado(tmp_path, dia, **registro):
    pasta = tmp_path / "backup"
    pasta.mkdir(exist_ok=True)
    (pasta / f"{dia}.json").write_text(json.dumps(registro))


def test_fechamento_com_falhas_anterior_cobra_backup(tmp_path):
    conn = _conn_com(
        ("2026-12-07", "concluido_com_falhas"), ("2026-12-09", "concluido")
    )
    assert fechamento.backup_anterior(conn, tmp_path, date(2026, 12, 9)) == [
        {"nivel": "aviso", "tipo": "backup", "origem": "2026-12-07",
         "motivo": "backup de 2026-12-07 não executado"}
    ]  # fmt: skip


def test_fechamento_avisa_backup_ausente_do_ultimo_concluido(tmp_path):
    conn = _conn_com(
        ("2026-12-06", "concluido"), ("2026-12-07", "concluido"),
        ("2026-12-08", "falhou"),
    )  # fmt: skip
    assert fechamento.backup_anterior(conn, tmp_path, date(2026, 12, 9)) == [
        {"nivel": "aviso", "tipo": "backup", "origem": "2026-12-07",
         "motivo": "backup de 2026-12-07 não executado"}
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("registro", "motivo"),
    [({"estado": "falhou", "motivo": "OSError: disco cheio"}, "OSError: disco cheio"),
     ({"estado": "iniciado"}, "sem estado final")],
)  # fmt: skip
def test_fechamento_bloqueia_backup_que_falhou(tmp_path, registro, motivo):
    conn = _conn_com(("2026-12-08", "concluido"))
    _estado(tmp_path, "2026-12-08", **registro)
    assert fechamento.backup_anterior(conn, tmp_path, date(2026, 12, 9)) == [
        {"nivel": "bloqueio", "tipo": "backup", "origem": "2026-12-08",
         "motivo": f"backup de 2026-12-08 falhou: {motivo}"}
    ]  # fmt: skip


def test_fechamento_aceita_backup_concluido(tmp_path):
    conn = _conn_com(("2026-12-08", "concluido"))
    _estado(tmp_path, "2026-12-08", estado="concluido")
    assert fechamento.backup_anterior(conn, tmp_path, date(2026, 12, 9)) == []


def test_fechamento_com_backup_falho_sai_com_bloqueio(tmp_path):
    conn = _conn_com(("2026-12-08", "concluido"))
    _estado(tmp_path, "2026-12-08", estado="falhou", motivo="x")
    execucao = fechamento.executar(
        conn, as_of=datetime(2026, 12, 9, 6, 5, tzinfo=FUSO),
        agora=datetime(2026, 12, 9, 6, 5, tzinfo=FUSO), tickers=[],
        analisar=lambda ticker: None, saida=tmp_path,
    )  # fmt: skip
    assert execucao.bloqueios == ["backup de 2026-12-08 falhou: x"]
    assert execucao.saida == fechamento.SAIDA_BLOQUEIO


# --- CLI e script do agendador ------------------------------------------------------------


def test_comando_backup_pela_cli(tmp_path, capsys):
    banco = _banco(tmp_path)
    codigo = cli.main(
        ["backup", "--banco", str(banco), "--destino", str(tmp_path / "destino"),
         "--saida", str(tmp_path / "saida")]
    )  # fmt: skip
    assert codigo == backup_diario.SAIDA_OK
    saida = json.loads(capsys.readouterr().out)
    assert saida["estado"] == backup_diario.NAO_EXECUTADO  # sem fechamento de hoje
    hoje = date.fromisoformat(saida["dia"])
    assert backup_diario.estado_do_dia(tmp_path / "saida" / "backup", hoje) == saida


def test_comando_backup_com_restauracao_completa(tmp_path, capsys):
    banco = tmp_path / "sentinela_store.db"
    hoje = datetime.now(FUSO).date()
    _banco(tmp_path, hoje, hoje + timedelta(days=1))  # a CLI lê o relógio depois
    codigo = cli.main(
        ["backup", "--banco", str(banco), "--destino", str(tmp_path / "destino"),
         "--saida", str(tmp_path / "saida"), "--local", str(tmp_path / "local"),
         "--restauracao-completa"]
    )  # fmt: skip
    assert codigo == backup_diario.SAIDA_OK
    saida = json.loads(capsys.readouterr().out)
    assert saida["restauracao_completa"]["iguais"] is True


def _script(tmp_path, codigo):
    python = tmp_path / "python-falso"
    python.write_text(
        f'#!/bin/sh\nprintf "%s\\n" "$PWD" "$@" > "{tmp_path}/registro"\nexit {codigo}\n'
    )
    python.chmod(0o755)
    env = {
        "PATH": os.environ["PATH"], "HOME": str(tmp_path),
        "SENTINELA_PYTHON": str(python), "SENTINELA_LOGS": str(tmp_path / "logs"),
        "SENTINELA_DESTINO": str(tmp_path / "destino"),
        "TMPDIR": str(tmp_path / "tmp"),
    }  # fmt: skip
    return subprocess.run(
        ["/bin/sh", str(SCRIPT)], cwd=tmp_path, env=env, capture_output=True,
        text=True, timeout=30, check=False,
    )  # fmt: skip


@pytest.mark.parametrize("codigo", [0, 2, 3])
def test_script_backup_roda_da_raiz_e_devolve_o_codigo(tmp_path, codigo):
    feito = _script(tmp_path, codigo)
    assert feito.returncode == codigo
    raiz, *argumentos = (tmp_path / "registro").read_text().splitlines()
    assert Path(raiz) == SCRIPT.parents[1]
    assert argumentos == [
        "-m", "sentinela.cli", "backup", "--destino", str(tmp_path / "destino")
    ]  # fmt: skip
    (log,) = (tmp_path / "logs").glob("backup-*.log")
    assert log.read_text().splitlines()[-1] == f"codigo_saida={codigo}"


def test_script_backup_falha_de_infraestrutura_sai_com_4(tmp_path):
    (tmp_path / "logs").write_text("não é pasta")
    feito = _script(tmp_path, 0)
    assert feito.returncode == 4


def test_backup_falho_bloqueia_sem_tirar_o_fechamento_de_concluido(tmp_path):
    """Revisão 1 do F4-5: senão o backup de D não roda e o Bloqueio se repete para sempre."""
    conn = _conn_com(("2026-12-08", "concluido"))
    _estado(tmp_path, "2026-12-08", estado="falhou", motivo="x")
    execucao = fechamento.executar(
        conn, as_of=datetime(2026, 12, 9, 6, 5, tzinfo=FUSO),
        agora=datetime(2026, 12, 9, 6, 5, tzinfo=FUSO), tickers=[],
        analisar=lambda ticker: None, saida=tmp_path,
    )  # fmt: skip
    assert execucao.estado == fechamento.CONCLUIDO
    assert execucao.saida == fechamento.SAIDA_BLOQUEIO
    # o backup de D roda e, concluído, o fechamento seguinte não bloqueia mais
    _estado(tmp_path, "2026-12-09", estado="concluido")
    assert fechamento.backup_anterior(conn, tmp_path, date(2026, 12, 10)) == []


def test_dispensado_as_10h00_mas_dia_concluido_depois_avisa(tmp_path):
    """Revisão 1 do F4-5: fechamento que terminou depois das 10h00 fica sem backup."""
    conn = _conn_com(("2026-12-08", "concluido"))
    _estado(tmp_path, "2026-12-08", estado="nao_executado", motivo="iniciado")
    assert fechamento.backup_anterior(conn, tmp_path, date(2026, 12, 9)) == [
        {"nivel": "aviso", "tipo": "backup", "origem": "2026-12-08",
         "motivo": "backup de 2026-12-08 não executado: o fechamento não estava "
                   "concluído na hora do backup"}
    ]  # fmt: skip


def test_backup_simultaneo_sai_sem_tocar_em_nada(tmp_path):
    banco = _banco(tmp_path, TERCA.date())
    estados = tmp_path / "saida" / "backup"
    estados.mkdir(parents=True)
    with (estados / backup_diario.TRAVA).open("a") as outra:
        fcntl.flock(outra, fcntl.LOCK_EX)
        codigo, registro = _rodar(tmp_path, banco)
    assert codigo == backup_diario.SAIDA_SOBREPOSICAO
    assert registro["estado"] == "em_curso"
    assert registro["motivo"] == "outro backup diário em curso"
    assert backup_diario.estado_do_dia(estados, TERCA.date()) is None
    assert _pastas(tmp_path) == []
    codigo, registro = _rodar(tmp_path, banco)  # liberada a trava, o backup roda
    assert (codigo, registro["estado"]) == (backup_diario.SAIDA_OK, "concluido")


def test_pasta_proibida_padrao_e_o_tmp():
    assert backup_diario.PASTA_PROIBIDA_PADRAO == Path("/tmp")


def test_pasta_local_na_pasta_proibida_e_recusada(tmp_path, monkeypatch):
    """4ª rodada (a): a pasta proibida é constante; o CI roda os testes dentro do /tmp."""
    proibida = tmp_path / "proibida"
    monkeypatch.setattr(backup_diario, "PASTA_PROIBIDA", proibida)
    local = proibida / "local"
    monkeypatch.setattr(
        backup, "instantaneo",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("copiou na proibida")),
    )  # fmt: skip
    banco = _banco(tmp_path, TERCA.date())
    codigo, registro = _rodar(tmp_path, banco, local=local)
    assert codigo == backup_diario.SAIDA_FALHA
    assert registro["motivo"] == f"pasta local no /tmp (tmpfs), recusada: {local}"
    assert not local.exists()
    assert _pastas(tmp_path) == []


def test_banco_ilegivel_falha_com_estado(tmp_path):
    banco = tmp_path / "sentinela_store.db"
    banco.write_bytes(b"isto nao e um banco sqlite" * 100)
    codigo, registro = _rodar(tmp_path, banco)
    assert codigo == backup_diario.SAIDA_FALHA
    assert registro["motivo"].startswith("banco ilegível: DatabaseError")
    gravado = backup_diario.estado_do_dia(tmp_path / "saida" / "backup", TERCA.date())
    assert gravado["estado"] == backup_diario.FALHOU


def test_backup_concluido_nao_e_sobrescrito_por_aviso(tmp_path):
    banco = _banco(tmp_path, TERCA.date())
    _, primeiro = _rodar(tmp_path, banco)
    _banco(tmp_path, TERCA.date(), estado="concluido_com_falhas")  # D reexecutado
    codigo, segundo = _rodar(tmp_path, banco, agora=TERCA + timedelta(hours=2))
    assert (codigo, segundo) == (backup_diario.SAIDA_OK, primeiro)
    assert backup_diario.estado_do_dia(tmp_path / "saida" / "backup", TERCA.date()) == (
        primeiro
    )


def test_limpeza_apaga_pasta_vazia(tmp_path):
    diaria = tmp_path / "diario"
    (diaria / "20261208T130000000000Z").mkdir(parents=True)  # queda antes do marcador
    (diaria / "20261208T130000000000Z-2").mkdir()
    (diaria / "vazia-alheia").mkdir()
    (diaria / "20261208T130000000000Z-3").mkdir()
    (diaria / "20261208T130000000000Z-3" / "x").write_text("não vazia")
    assert backup_diario.limpar_incompletos(diaria) == [
        "20261208T130000000000Z", "20261208T130000000000Z-2",
    ]  # fmt: skip
    assert sorted(p.name for p in diaria.iterdir()) == [
        "20261208T130000000000Z-3", "vazia-alheia",
    ]  # fmt: skip


def test_bloqueio_se_repete_ate_haver_dia_concluido(tmp_path):
    """Sem backup verificado desde D-1, o Bloqueio volta enquanto não há dia `concluido`."""
    conn = _conn_com(
        ("2026-12-08", "concluido"), ("2026-12-09", "concluido_com_falhas")
    )
    _estado(tmp_path, "2026-12-08", estado="falhou", motivo="x")
    (ocorrencia,) = fechamento.backup_anterior(conn, tmp_path, date(2026, 12, 10))
    assert (ocorrencia["nivel"], ocorrencia["origem"]) == ("bloqueio", "2026-12-08")


def test_cli_usa_pasta_local_no_cache_por_padrao(tmp_path, monkeypatch, capsys):
    chamadas = []
    monkeypatch.setattr(
        backup_diario, "executar",
        lambda banco, **kwargs: chamadas.append(kwargs) or (0, {"estado": "x"}),
    )  # fmt: skip
    cli.main(["backup", "--banco", str(tmp_path / "b.db")])
    assert chamadas[0]["local"] == Path.home() / ".cache" / "sentinela-backup"
    assert chamadas[0]["estados"] == Path("outputs") / "backup"
    assert chamadas[0]["raiz"] == Path("/mnt/e/sentinela-backups")


def test_banco_sem_tabela_do_fechamento_avisa_sem_registro(tmp_path):
    """4ª rodada (b)."""
    banco = tmp_path / "sentinela_store.db"
    with closing(sqlite3.connect(banco)) as conn:
        conn.execute("CREATE TABLE outra (x)")
    codigo, registro = _rodar(tmp_path, banco)
    assert (codigo, registro["estado"]) == (backup_diario.SAIDA_OK, "nao_executado")
    assert registro["motivo"] == "fechamento de 2026-12-08 sem registro: sem backup"


@pytest.mark.parametrize("gravado", [{}, {"estado": "xyz"}, {"estado": None}])
def test_estado_de_backup_desconhecido_bloqueia(tmp_path, gravado):
    """4ª rodada (c)."""
    conn = _conn_com(("2026-12-08", "concluido"))
    (tmp_path / "backup").mkdir()
    (tmp_path / "backup" / "2026-12-08.json").write_text(json.dumps(gravado))
    assert fechamento.backup_anterior(conn, tmp_path, date(2026, 12, 9)) == [
        {"nivel": "bloqueio", "tipo": "backup", "origem": "2026-12-08",
         "motivo": f"backup de 2026-12-08 em estado desconhecido: {gravado.get('estado')}"}
    ]  # fmt: skip


def test_restauracao_abre_a_copia_so_para_leitura(tmp_path, monkeypatch):
    """4ª rodada (e): a cópia verificada no destino nunca é aberta para escrita."""
    chamadas = []
    original = backup.instantaneo
    monkeypatch.setattr(
        backup, "instantaneo",
        lambda origem, destino, **k: chamadas.append((Path(origem), k))
        or original(origem, destino, **k),
    )  # fmt: skip
    banco = _banco(tmp_path, TERCA.date())
    codigo, registro = _rodar(tmp_path, banco, restauracao_completa=True)
    assert (codigo, registro["estado"]) == (backup_diario.SAIDA_OK, "concluido")
    (pasta,) = _pastas(tmp_path)
    assert chamadas[0] == (banco, {})
    assert chamadas[1] == (pasta / banco.name, {"somente_leitura": True})
    assert sorted(p.name for p in pasta.iterdir()) == [
        backup_diario.MANIFESTO, banco.name,
    ]  # fmt: skip


def test_trava_cobre_o_destino(tmp_path):
    """4ª rodada (f): duas execuções com `estados` diferentes e o mesmo destino."""
    banco = _banco(tmp_path, TERCA.date())
    diaria = tmp_path / "destino" / backup_diario.PASTA_DIARIA
    diaria.mkdir(parents=True)
    with (diaria / backup_diario.TRAVA).open("a") as outra:
        fcntl.flock(outra, fcntl.LOCK_EX)
        codigo, registro = _rodar(tmp_path, banco)
    assert (codigo, registro["estado"]) == (
        backup_diario.SAIDA_SOBREPOSICAO,
        "em_curso",
    )
    assert (
        backup_diario.estado_do_dia(tmp_path / "saida" / "backup", TERCA.date()) is None
    )
    assert _pastas(tmp_path) == []


def test_pasta_local_aninhada_e_criada(tmp_path):
    banco = _banco(tmp_path, TERCA.date())
    local = tmp_path / "cache" / "aninhada" / "sentinela-backup"
    codigo, registro = _rodar(tmp_path, banco, local=local)
    assert (codigo, registro["estado"]) == (backup_diario.SAIDA_OK, "concluido")
    assert local.is_dir() and list(local.iterdir()) == []


@pytest.mark.parametrize("onde", ["mkdir", "flock"])
def test_destino_indisponivel_falha_com_estado(tmp_path, monkeypatch, onde):
    """4ª rodada, revisão: disco E ausente ou trava sem suporte no drvfs vira `falhou`."""
    import errno

    banco = _banco(tmp_path, TERCA.date())
    if onde == "mkdir":
        (tmp_path / "destino").write_text("não é pasta")  # o mkdir do destino falha
    else:
        original = fcntl.flock

        def flock(arquivo, modo):
            if Path(arquivo.name).parent.name == backup_diario.PASTA_DIARIA:
                raise OSError(errno.ENOLCK, "sem trava")
            return original(arquivo, modo)

        monkeypatch.setattr(backup_diario.fcntl, "flock", flock)
    codigo, registro = _rodar(tmp_path, banco)
    assert codigo == backup_diario.SAIDA_FALHA
    esperado = (
        "NotADirectoryError: " if onde == "mkdir" else "OSError: [Errno 37] sem trava"
    )
    assert registro["motivo"].startswith(f"destino indisponível: {esperado}")
    gravado = backup_diario.estado_do_dia(tmp_path / "saida" / "backup", TERCA.date())
    assert (gravado["estado"], gravado["nivel"]) == ("falhou", "bloqueio")


def test_destino_indisponivel_nao_sobrescreve_backup_concluido(tmp_path):
    """Revisão da 4ª rodada: o dia verificado fica, mesmo com o disco E ausente depois."""
    banco = _banco(tmp_path, TERCA.date())
    _, primeiro = _rodar(tmp_path, banco)
    destino = tmp_path / "destino"
    destino.rename(tmp_path / "destino-desmontado")
    destino.write_text("disco ausente")
    codigo, segundo = _rodar(tmp_path, banco, agora=TERCA + timedelta(hours=1))
    assert (codigo, segundo) == (backup_diario.SAIDA_OK, primeiro)
    assert backup_diario.estado_do_dia(tmp_path / "saida" / "backup", TERCA.date()) == (
        primeiro
    )


def test_destino_indisponivel_sem_fechamento_concluido_so_avisa(tmp_path):
    banco = _banco(tmp_path, TERCA.date(), estado="iniciado")
    (tmp_path / "destino").write_text("disco ausente")
    codigo, registro = _rodar(tmp_path, banco, espera_trava=1)
    assert (codigo, registro["estado"]) == (backup_diario.SAIDA_OK, "nao_executado")
