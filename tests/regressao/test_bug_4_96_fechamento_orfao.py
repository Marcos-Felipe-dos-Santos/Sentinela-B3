"""D27, D3 de 16/12: o dia interrompido não impede o próximo fechamento."""

from datetime import date

from tests import test_fechamento
from tests.test_fechamento import _as_of, _executar

conn = test_fechamento.conn


def test_queda_de_um_dia_nao_bloqueia_os_seguintes(conn, tmp_path):
    anterior = date(2026, 12, 7)
    conn.execute(
        "INSERT INTO fechamentos (dia, estado, inicio) VALUES (?, ?, ?)",
        (anterior.isoformat(), "iniciado", _as_of(anterior).isoformat()),
    )
    conn.commit()
    atual = _executar(conn, tmp_path)
    assert (atual.estado, atual.saida, atual.bloqueios) == ("concluido", 0, [])
    assert conn.execute(
        "SELECT estado FROM fechamentos WHERE dia = ?", (anterior.isoformat(),)
    ).fetchone() == ("interrompido",)
    seguinte = _executar(conn, tmp_path, dia=date(2026, 12, 9))
    assert seguinte.estado == "concluido"
    assert [
        (i["tipo"], i["origem"], i["contagem"])
        for i in seguinte.incidentes
        if i["origem"] == anterior.isoformat()
    ] == [("interrompido", "2026-12-07", 1)]


def test_processo_vivo_protege_fechamento_mesmo_apos_seis_horas(tmp_path):
    import sqlite3
    import subprocess
    import sys
    from contextlib import closing

    from sentinela.data.store import migracoes
    from sentinela.services import fechamento

    caminho = tmp_path / "execucao.sqlite"
    ontem = date(2026, 12, 7)
    with closing(sqlite3.connect(caminho)) as banco:
        migracoes.aplicar(banco)
        banco.execute(
            "INSERT INTO fechamentos (dia, estado, inicio, no_prazo) VALUES (?, ?, ?, ?)",
            (ontem.isoformat(), "iniciado", _as_of(ontem).isoformat(), 1),
        )
        banco.commit()
        codigo = (
            "import fcntl, sys\n"
            "with open(sys.argv[1], 'ab') as arquivo:\n"
            " fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
            " print('pronto', flush=True)\n"
            " sys.stdin.read(1)\n"
        )
        with subprocess.Popen(
            [sys.executable, "-c", codigo, f"{caminho}.fechamento.lock"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        ) as processo:
            assert processo.stdout.readline().strip() == "pronto"
            try:
                ocupado = _executar(banco, tmp_path / "saida")
                assert (ocupado.estado, ocupado.saida) == (
                    "iniciado",
                    fechamento.SAIDA_SOBREPOSICAO,
                )
                assert banco.execute(
                    "SELECT estado, no_prazo FROM fechamentos WHERE dia = ?",
                    (ontem.isoformat(),),
                ).fetchone() == ("iniciado", 1)
                assert banco.execute(
                    "SELECT instante, motivo FROM fechamento_tentativas"
                ).fetchone() == (_as_of().isoformat(), fechamento.MOTIVO_SOBREPOSICAO)
            finally:
                processo.communicate("x", timeout=10)
        livre = _executar(banco, tmp_path / "saida")
        assert (livre.estado, livre.saida) == ("concluido", 0)
        assert banco.execute(
            "SELECT estado, fim, no_prazo FROM fechamentos WHERE dia = ?",
            (ontem.isoformat(),),
        ).fetchone() == ("interrompido", _as_of().isoformat(), 0)


def test_preserva_incidente_se_digest_nao_foi_gravado(conn, tmp_path, monkeypatch):
    from sentinela.services import fechamento

    anterior = date(2026, 12, 7)
    conn.execute(
        "INSERT INTO fechamentos (dia, estado, inicio) VALUES (?, ?, ?)",
        (anterior.isoformat(), "iniciado", _as_of(anterior).isoformat()),
    )
    conn.commit()

    def sem_espaco(*args):
        raise OSError("sem espaço")

    with monkeypatch.context() as m:
        m.setattr(fechamento, "registrar_incidentes", sem_espaco)
        assert _executar(conn, tmp_path).estado == "falhou"
    dia = date(2026, 12, 9)
    assert _executar(conn, tmp_path, dia=dia).estado == "concluido"
    arquivo = tmp_path / "fechamento" / "incidentes.jsonl"
    (evento,) = [
        e for e in fechamento.ler_incidentes(arquivo) if e["tipo"] == "interrompido"
    ]
    assert (evento["primeiro_dia"], evento["ultimo_dia"], evento["contagem"]) == (
        "2026-12-08",
        "2026-12-08",
        1,
    )
    fechamento._gravar_atomico(
        arquivo, arquivo.read_text().replace('"aberto"', '"resolvido"')
    )
    _executar(conn, tmp_path, dia=date(2026, 12, 10))
    (evento,) = [
        e for e in fechamento.ler_incidentes(arquivo) if e["tipo"] == "interrompido"
    ]
    assert (evento["estado"], evento["contagem"]) == ("resolvido", 1)


def test_migracao_preserva_historico_do_fechamento(tmp_path):
    import sqlite3
    from contextlib import closing
    from shutil import copyfile

    from sentinela.data.store import migracoes

    antigas = tmp_path / "antigas"
    antigas.mkdir()
    for versao, arquivo in migracoes.listar():
        if versao <= 18:
            copyfile(arquivo, antigas / arquivo.name)
    with closing(sqlite3.connect(tmp_path / "historico.sqlite")) as banco:
        migracoes.aplicar(banco, antigas)
        banco.execute(
            "INSERT INTO fechamentos (dia, estado, inicio, no_prazo, contagens_json, saude_json) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                "2026-12-08",
                "concluido",
                _as_of().isoformat(),
                1,
                '{"conclusoes_automaticas":{"fake":"2026-12-08T08:00:00-03:00"}}',
                '{"fonte":{}}',
            ),
        )
        banco.commit()
        antes = banco.execute("SELECT * FROM fechamentos").fetchall()
        assert migracoes.aplicar(banco) == [19, 20]
        assert banco.execute("SELECT * FROM fechamentos").fetchall() == antes
        assert banco.execute("PRAGMA quick_check").fetchone() == ("ok",)
