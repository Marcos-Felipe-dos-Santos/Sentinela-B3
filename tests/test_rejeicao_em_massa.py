"""D6 de 17/12/2026 (noite): aviso de saúde quando mais de 80% das respostas definitivas de
uma rodada são rejeições, sem mudar o cálculo da D5."""

import json
import sqlite3
from datetime import timedelta

import pytest
from requests.exceptions import ReadTimeout

from sentinela.data.store import migracoes
from sentinela.services import proventos_semanais
from sentinela.services.proventos_semanais import (
    aviso_da_rodada,
    rejeicao_em_massa,
)
from tests.regressao.test_bug_4_101_rejeicao_definitiva_na_saude import (
    DIA,
    B3Mista,
    _fila,
    _fontes,
)
from tests.test_fechamento import _as_of, _executar

INICIO = _as_of(DIA)


@pytest.fixture
def conn(tmp_path):
    """Banco em arquivo: as rodadas ficam ao lado dele."""
    conexao = sqlite3.connect(tmp_path / "sentinela_store.db")
    migracoes.aplicar(conexao)
    yield conexao
    conexao.close()


def _rodadas(tmp_path):
    """As rodadas como a D6 as lê; o registro por requisição (D12) tem teste próprio."""
    arquivo = tmp_path / "sentinela_store.db.proventos.rodadas"
    linhas = [json.loads(linha) for linha in arquivo.read_text().splitlines()]
    assert all(isinstance(linha.pop("requisicoes"), list) for linha in linhas)
    return linhas


@pytest.mark.parametrize(
    ("confirmados", "rejeitados", "esperado"),
    [
        (1, 4, False),
        (0, 5, True),
        (0, 1, True),
        (1, 5, True),
        (0, 0, False),
        (5, 0, False),
        (19, 81, True),
    ],
)
def test_limite_de_80_por_cento(confirmados, rejeitados, esperado):
    assert rejeicao_em_massa(confirmados, rejeitados) is esperado


def test_aviso_da_rodada():
    rodada = {"inicio": "2026-12-17T20:00:00-03:00", "confirmados": 1, "rejeitados": 5}
    assert aviso_da_rodada(rodada) == (
        "rodada de 2026-12-17T20:00:00-03:00 com 5 de 6 respostas definitivas rejeitadas "
        "(mais de 80%)"
    )


def test_rodada_com_rejeicao_em_massa_avisa_e_fica_gravada(conn, tmp_path):
    b3 = B3Mista(sem_cadastro=[2, 3, 4, 5, 6], erros={7: ReadTimeout("simulado")})
    resumo = _fila(conn, range(1, 8), b3).coletar()
    rodada = {"inicio": INICIO.isoformat(), "confirmados": 1, "rejeitados": 5}
    assert resumo["aviso"] == aviso_da_rodada(rodada)
    assert _rodadas(tmp_path) == [rodada]  # o timeout não é resposta definitiva


def test_rodada_sem_rejeicao_em_massa_nao_avisa(conn, tmp_path):
    resumo = _fila(conn, range(1, 6), B3Mista(sem_cadastro=[2, 3, 4, 5])).coletar()
    assert "aviso" not in resumo
    assert _rodadas(tmp_path) == [
        {"inicio": INICIO.isoformat(), "confirmados": 1, "rejeitados": 4}
    ]
    assert _fila(conn, [1], B3Mista()).rodadas_rejeitadas() == []


def test_banco_em_memoria_nao_grava_rodada():
    memoria = sqlite3.connect(":memory:")
    migracoes.aplicar(memoria)
    fila = _fila(memoria, [1, 2], B3Mista(sem_cadastro=[1, 2]))
    assert "aviso" in fila.coletar()
    assert fila.rodadas_rejeitadas() == []


def test_falha_ao_gravar_a_rodada_nao_derruba_a_coleta(conn, tmp_path):
    (tmp_path / "sentinela_store.db.proventos.rodadas").mkdir()
    resumo = _fila(conn, [1, 2], B3Mista(sem_cadastro=[2])).coletar()
    assert resumo["confirmados_na_fila"] == 1
    assert resumo["falha_registro_rodada"].startswith("IsADirectoryError: ")


def test_janela_de_24_horas_e_linhas_ilegiveis(conn, tmp_path):
    def rodada(horas, confirmados=0, rejeitados=5):
        inicio = (INICIO + timedelta(hours=horas)).isoformat()
        return {"inicio": inicio, "confirmados": confirmados, "rejeitados": rejeitados}

    linhas = [
        json.dumps(rodada(-24)),
        json.dumps(rodada(-23.9)),
        json.dumps(rodada(-12, confirmados=5, rejeitados=5)),
        "{",
        json.dumps({"inicio": "ontem", "confirmados": 0, "rejeitados": 5}),
        json.dumps({"inicio": INICIO.isoformat(), "confirmados": "0", "rejeitados": 5}),
        json.dumps({"inicio": INICIO.isoformat()}),
        json.dumps(
            {"inicio": "2026-12-17T07:00:00", "confirmados": 0, "rejeitados": 5}
        ),
        json.dumps({"inicio": INICIO.isoformat(), "confirmados": -1, "rejeitados": 5}),
        json.dumps(
            {"inicio": INICIO.isoformat(), "confirmados": False, "rejeitados": 5}
        ),
        json.dumps({"inicio": INICIO.isoformat(), "confirmados": 0, "rejeitados": 5.0}),
        '{"inicio": "\xff", "confirmados": 0, "rejeitados": 5}',
        json.dumps(["lista"]),
        "[" * 100_000 + "]" * 100_000,
        json.dumps(rodada(0)),
        json.dumps(rodada(0.1)),
    ]
    arquivo = tmp_path / "sentinela_store.db.proventos.rodadas"
    arquivo.write_bytes(("\n".join(linhas) + "\n").encode("utf-8") + b"\xff\xfe\n")
    fila = _fila(conn, [1], B3Mista())
    assert fila.rodadas_rejeitadas() == [rodada(-23.9), rodada(0)]


def test_arquivo_ilegivel_nao_derruba_a_saude(conn, tmp_path):
    (tmp_path / "sentinela_store.db.proventos.rodadas").mkdir()
    assert _fila(conn, [1], B3Mista()).rodadas_rejeitadas() == []


def test_saude_avisa_sem_mudar_a_cobertura_nem_o_estado(conn, tmp_path):
    universo = range(1, 21)
    b3 = B3Mista(sem_cadastro=list(range(2, 21)))  # 1 confirmado e 19 rejeitados
    fila = _fila(conn, universo, b3)
    resultado = _executar(conn, tmp_path / "saida", dia=DIA, fontes=_fontes(conn, fila))
    saude = resultado.saude["proventos_universo"]
    resumo = saude["resumo"]
    assert (resumo["cobertura_pct"], saude["estado"]) == (100, "ok")  # D5 igual
    rodada = {"inicio": INICIO.isoformat(), "confirmados": 1, "rejeitados": 19}
    assert resumo["rodadas_com_rejeicao_em_massa"] == [rodada]
    assert saude["motivo"] == (
        "1/20 emissores confirmados e 19/20 rejeitados nos últimos 14 dias. "
        f"Rejeição em massa: {aviso_da_rodada(rodada)}"
    )
    (aviso,) = [a for a in resultado.avisos if a["origem"] == "proventos_universo"]
    assert aviso["motivo"] == saude["motivo"]


def test_saude_sem_rejeicao_em_massa_segue_sem_aviso(conn, tmp_path):
    b3 = B3Mista(sem_cadastro=list(range(2, 5)))  # 1 confirmado e 3 rejeitados: 75%
    fila = _fila(conn, range(1, 5), b3)
    resultado = _executar(conn, tmp_path / "saida", dia=DIA, fontes=_fontes(conn, fila))
    saude = resultado.saude["proventos_universo"]
    assert "rodadas_com_rejeicao_em_massa" not in saude["resumo"]
    assert not [a for a in resultado.avisos if a["origem"] == "proventos_universo"]


def test_rodada_anterior_da_coleta_separada_entra_na_saude(conn, tmp_path):
    vespera = DIA - timedelta(days=1)
    tarde = _as_of(vespera, 20)
    separada = proventos_semanais.Fila(
        conn, range(1, 6), tarde, B3Mista(sem_cadastro=[1, 2, 3, 4, 5]),
        relogio=lambda: tarde,
    )  # fmt: skip
    separada.coletar()
    fila = _fila(
        conn, range(1, 6), B3Mista(erros={c: ReadTimeout("x") for c in range(1, 6)})
    )
    resultado = _executar(conn, tmp_path / "saida", dia=DIA, fontes=_fontes(conn, fila))
    resumo = resultado.saude["proventos_universo"]["resumo"]
    assert resumo["rodadas_com_rejeicao_em_massa"] == [
        {"inicio": tarde.isoformat(), "confirmados": 0, "rejeitados": 5}
    ]


def test_coleta_separada_traz_o_aviso_no_resumo(tmp_path, monkeypatch, capsys):
    from tests.regressao.test_bug_4_99_coleta_proventos_separada import (
        _ligar,
        _proventos,
    )

    banco = tmp_path / "sentinela_store.db"
    with sqlite3.connect(banco) as nova:
        migracoes.aplicar(nova)
    nova.close()
    indice = tmp_path / "referencia" / "indice.json"
    indice.parent.mkdir()
    registros = {f"TES{i}3": {"classe": "STOCK", "cd_cvm": i} for i in range(1, 6)}
    indice.write_text(json.dumps({"registros": registros}))
    _ligar(monkeypatch, B3Mista(sem_cadastro=[1, 2, 3, 4, 5]))
    assert _proventos((banco, indice, tmp_path)) == 0
    saida = json.loads(capsys.readouterr().out)
    rodada = {"inicio": saida["inicio"], "confirmados": 0, "rejeitados": 5}
    assert saida["aviso"] == aviso_da_rodada(rodada)
    assert _rodadas(tmp_path) == [rodada]


def test_arquivo_de_rodadas_fica_fora_do_git():
    import subprocess
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[1]
    nome = "sentinela_store.db" + proventos_semanais.SUFIXO_RODADAS
    ignorado = subprocess.run(
        ["git", "check-ignore", "--quiet", nome], cwd=raiz, check=False
    )
    assert ignorado.returncode == 0


def test_saude_junta_os_avisos_de_varias_rodadas(conn, tmp_path):
    vespera = _as_of(DIA - timedelta(days=1), 14)
    tarde = _as_of(DIA - timedelta(days=1), 20)
    for inicio in (vespera, tarde):
        proventos_semanais.Fila(
            conn,
            [1, 2],
            inicio,
            B3Mista(sem_cadastro=[1, 2]),
            relogio=lambda i=inicio: i,
        ).coletar()
    fila = _fila(
        conn, [1, 2], B3Mista(erros={1: ReadTimeout("x"), 2: ReadTimeout("x")})
    )
    resultado = _executar(conn, tmp_path / "saida", dia=DIA, fontes=_fontes(conn, fila))
    rodadas = [
        {"inicio": inicio.isoformat(), "confirmados": 0, "rejeitados": 2}
        for inicio in (vespera, tarde)
    ]
    avisos = "; ".join(aviso_da_rodada(rodada) for rodada in rodadas)
    assert resultado.saude["proventos_universo"]["motivo"].endswith(
        f". Rejeição em massa: {avisos}"
    )
