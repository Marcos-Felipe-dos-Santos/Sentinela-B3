"""Ensaio D1–D4 com cópia SQLite, relógios injetados e transporte B3 sintético."""

import json
import multiprocessing
import os
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from shutil import copyfile

from requests.exceptions import ReadTimeout

from sentinela.data.store import backup, migracoes
from sentinela.services import backup_diario, fechamento, proventos_semanais
from tests.regressao.test_pre_piloto_proventos import B3, _legado
from tests.test_fechamento import _as_of, _executar

UNIVERSO = range(1, 340)
INICIO = date(2026, 12, 16)
PERDIDO = date(2026, 12, 21)
QUEDA = date(2026, 12, 28)
TIMEOUTS = {date(2026, 12, 22), date(2026, 12, 23)}
ACEITE = "a" * 40
VERSAO = "b" * 40


class B3ComRelogio(B3):
    def __init__(self, *, indisponivel: bool = False):
        super().__init__()
        self.segundos = 0
        self.indisponivel = indisponivel

    def __call__(self, url):
        self.segundos += 2
        if self.indisponivel:
            self.segundos += 30
            raise ReadTimeout("B3 sintética indisponível")
        return super().__call__(url)


def _fila(conn, dia, b3):
    inicio = _as_of(dia)
    return proventos_semanais.Fila(
        conn,
        UNIVERSO,
        inicio,
        b3,
        relogio=lambda: inicio + timedelta(seconds=b3.segundos),
    )


def _fontes(conn, dia, fila):
    fontes = fechamento.fontes_padrao(
        conn,
        backfill=None,
        provedor_macro=None,
        obter_indice=lambda: None,
        dia=dia,
        coleta=fila.inicio,
        universo_cvm=UNIVERSO,
        watchlist_cvm=[339],
        fila_proventos=fila,
    )
    return [fonte for fonte in fontes if fonte.nome.startswith("proventos_")]


def _abortar_durante_analise(_ticker):
    os._exit(77)


def _processo_interrompido(banco: Path, saida: Path) -> None:
    import tests.conftest  # noqa: F401 - as guardas de rede e do banco real no processo filho

    with closing(sqlite3.connect(banco)) as conn:
        b3 = B3ComRelogio()
        proventos_semanais.monotonic = lambda: b3.segundos
        fila = _fila(conn, QUEDA, b3)
        fechamento.executar(
            conn,
            as_of=_as_of(QUEDA),
            agora=_as_of(QUEDA),
            tickers=["AAAA3"],
            analisar=_abortar_durante_analise,
            fontes=_fontes(conn, QUEDA, fila),
            saida=saida,
            versao_codigo=VERSAO,
            automatico=True,
        )


def _copiar_base_pre_piloto(pasta):
    antigas = pasta / "migracoes_antigas"
    antigas.mkdir()
    for numero, arquivo in migracoes.listar():
        if numero <= 17:
            copyfile(arquivo, antigas / arquivo.name)
    caminho = pasta / "isolado.sqlite"
    with closing(sqlite3.connect(pasta / "base_sintetica.sqlite")) as origem:
        migracoes.aplicar(origem, antigas)
        # Mesma dimensão e mesmo número de confirmações do ciclo anterior.
        _legado(origem, date(2026, 12, 12), B3(), universo=range(1, 80))
        origem.execute(
            "INSERT INTO proventos_ciclos (segunda, origem, iniciado) VALUES (?, ?, ?)",
            ("2026-12-14", "sintético", _as_of(date(2026, 12, 14)).isoformat()),
        )
        origem.executemany(
            "INSERT INTO proventos_ciclo_emissores (segunda, cd_cvm, tentativas) VALUES (?, ?, ?)",
            [("2026-12-14", codigo, int(codigo <= 74)) for codigo in UNIVERSO],
        )
        origem.commit()
        with closing(sqlite3.connect(caminho)) as copia:
            origem.backup(copia)
            assert copia.execute("PRAGMA quick_check").fetchone() == ("ok",)
            assert migracoes.aplicar(copia) == [18, 19, 20]
            assert copia.execute("PRAGMA foreign_key_check").fetchall() == []
    return caminho


def test_14_dias_do_piloto_em_copia_isolada(tmp_path, monkeypatch):
    caminho = _copiar_base_pre_piloto(tmp_path)
    saida = tmp_path / "saida"
    registro = tmp_path / "piloto-simulado.json"
    monkeypatch.setattr(backup_diario, "PASTA_PROIBIDA", tmp_path / "proibida")

    def git_simulado(*argumentos):
        if argumentos == ("show", "-s", "--format=%ct", ACEITE):
            return str(int(_as_of(INICIO - timedelta(days=1)).timestamp()))
        assert argumentos == ("merge-base", "--is-ancestor", ACEITE, VERSAO)
        return ""

    monkeypatch.setattr(fechamento, "_git_piloto", git_simulado)
    dias = [INICIO + timedelta(days=i) for i in range(14)]
    pregoes = [d for d in dias if fechamento.eh_pregao(d)]
    linhas = []
    with closing(sqlite3.connect(caminho)) as conn:
        for dia in dias:
            inicio = _as_of(dia)
            b3 = B3ComRelogio(indisponivel=dia in TIMEOUTS)
            monkeypatch.setattr(
                proventos_semanais, "monotonic", lambda b3=b3: b3.segundos
            )
            fila = _fila(conn, dia, b3)
            estado = "nao_executado"
            avisos = []
            incidentes = []
            if dia == QUEDA:
                processo = multiprocessing.get_context("spawn").Process(
                    target=_processo_interrompido,
                    args=(caminho, saida),
                )
                processo.start()
                processo.join(20)
                if processo.is_alive():
                    processo.kill()
                    processo.join()
                assert processo.exitcode == 77
                assert conn.execute(
                    "SELECT estado FROM fechamentos WHERE dia = ?", (dia.isoformat(),)
                ).fetchone() == ("iniciado",)
                estado = "interrompido"
                incidentes = ["interrompido (reconhecido no dia seguinte)"]
            elif dia != PERDIDO:
                resultado = _executar(
                    conn,
                    saida,
                    dia=dia,
                    fontes=_fontes(conn, dia, fila),
                    automatico=True,
                    versao_codigo=VERSAO,
                    relogio_fim=lambda inicio=inicio: inicio + timedelta(hours=1),
                )
                estado = resultado.estado
                incidentes = [
                    f"{i['tipo']} ({i['origem']})"
                    for i in resultado.incidentes
                    if i["ultimo_dia"] == dia.isoformat()
                ]
                avisos = [a["origem"] for a in resultado.avisos]
                if estado == "concluido" and not registro.exists():
                    registro.write_text(
                        json.dumps(
                            {
                                "data": dia.isoformat(),
                                "versao": VERSAO,
                                "aceite": ACEITE,
                            }
                        )
                    )
                if dia in TIMEOUTS:
                    assert (
                        resultado.saude["proventos_universo"]["resumo"]["requisicoes"]
                        == 3
                    )
                    assert not any(i.startswith("fonte (proventos") for i in incidentes)
            else:
                incidentes = ["dia_perdido (reconhecido no dia seguinte)"]

            recentes, total, _ = fila.cobertura(dia)
            percentual = 100 * recentes / total
            if dia not in (PERDIDO, QUEDA) and percentual >= 90:
                assert estado == "concluido"
            backup_saida, estado_backup = backup_diario.executar(
                caminho,
                raiz=tmp_path / "destino",
                estados=saida / "backup",
                local=tmp_path / "local",
                agora=inicio + timedelta(hours=5),
            )
            assert backup_saida == 0
            gravado = estado_backup["estado"] == "concluido"
            assert gravado == (estado in {"concluido", "concluido_com_falhas"})
            if gravado:
                copia = Path(estado_backup["pasta"]) / caminho.name
                assert backup.sha256(copia) == estado_backup["sha256"]
            gate = fechamento.sequencia_do_gate(
                conn,
                [p for p in pregoes if p <= dia],
                registro_piloto=registro,
            )
            if dia in (PERDIDO, QUEDA):
                assert gate == 0
            linhas.append(
                (
                    dia.isoformat(),
                    estado,
                    f"{percentual:.2f}",
                    ", ".join(incidentes) or "—",
                    ", ".join(avisos) or "—",
                    "sim" if gravado else "não",
                    gate,
                )
            )

        assert conn.execute(
            "SELECT estado FROM fechamentos WHERE dia = ?", (PERDIDO.isoformat(),)
        ).fetchone() == ("nao_executado",)
        assert conn.execute(
            "SELECT estado FROM fechamentos WHERE dia = ?", (QUEDA.isoformat(),)
        ).fetchone() == ("interrompido",)
        assert linhas[-1][1] == "concluido" and linhas[-1][-1] == 1
        eventos = fechamento.ler_incidentes(saida / "fechamento" / "incidentes.jsonl")
        assert [
            (e["origem"], e["contagem"]) for e in eventos if e["tipo"] == "interrompido"
        ] == [
            (QUEDA.isoformat(), 1),
        ]
        assert (
            len(list((tmp_path / "destino" / "diario").glob("*/manifesto.json"))) == 3
        )
    print(
        "\n| Dia | Estado final | Cobertura % | Incidentes | Avisos | Backup | Gate |"
    )
    print("|---|---|---:|---|---|---|---:|")
    for linha in linhas:
        print("| " + " | ".join(map(str, linha)) + " |")
