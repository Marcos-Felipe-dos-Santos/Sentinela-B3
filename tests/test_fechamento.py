"""Fechamento diário e digest (F4-2; ficha `docs/metodologia/fechamento.md`, §7).

Pelo serviço, com banco em memória, fontes e análise falsas: reexecução idempotente, fonte em
falha com incidente só depois do tolerado, dia sem pregão, execução fora da janela, trava,
dias perdidos, divergência de reexecução, os exemplos da §6.3 (exceto o 3, E4 na Fase 5) e a
ausência de leitura de relógio no serviço (F4-H13).
"""

import json
import sqlite3
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from sentinela.data.store import migracoes, resultados
from sentinela.reports import digest
from sentinela.services import fechamento

FUSO = fechamento.FUSO
D = date(2026, 12, 8)  # terça-feira


def _as_of(dia=D, hora=7):
    return datetime(dia.year, dia.month, dia.day, hora, tzinfo=FUSO)


@pytest.fixture
def conn():
    conexao = sqlite3.connect(":memory:")
    migracoes.aplicar(conexao)
    yield conexao
    conexao.close()


def _resultado(lentes=None, *, erro=None, abstencao=None):
    raw = {
        "lentes": lentes or {},
        "fonte_preco": "COTAHIST",
        "data_preco": "2026-12-07",
    }
    if abstencao:
        raw["abstencao"] = abstencao
    return SimpleNamespace(raw=raw, error=erro)


def _graham(valor=10.0, abstencao=None):
    return {
        "versao": "2.1.0",
        "valor": None if abstencao else valor,
        "abstencao": abstencao,
    }


def _analise(por_ticker):
    def analisar(ticker):
        item = por_ticker[ticker]
        if isinstance(item, Exception):
            raise item
        return item

    return analisar


def _fonte(nome="cotahist", *, cobertura=None, falha=None, tolerancia=1, vence=True):
    def coletar():
        if falha:
            raise OSError(falha)
        return {"linhas": 1}

    return fechamento.Fonte(
        nome=nome,
        coletar=coletar,
        vence=lambda dia: vence,
        cobertura=lambda c: cobertura,
        esperada=fechamento.dia_util_anterior,
        tolerancia=tolerancia,
        atraso=fechamento.dias_uteis_de_atraso,
    )


def _executar(
    conn, tmp_path, *, dia=D, hora=7, analise=None, fontes=(), agora=None, **kw
):
    analise = analise or {"AAAA3": _resultado({"Graham": _graham()})}
    as_of = _as_of(dia, hora)
    return fechamento.executar(
        conn,
        as_of=as_of,
        agora=agora or as_of,
        tickers=list(analise),
        analisar=_analise(analise),
        fontes=fontes,
        saida=tmp_path,
        **kw,
    )


def _linhas(conn):
    return conn.execute("SELECT COUNT(*) FROM resultados_analise").fetchone()[0]


# --- Reexecução, contagens e divergência -----------------------------------------------------


def test_reexecucao_do_mesmo_dia_nao_duplica_linha_nem_evento(conn, tmp_path):
    analise = {
        "AAAA3": _resultado({"Graham": _graham(), "Bazin": {"versao": "2.0.0",
                             "abstencao": "DY abaixo de 5%"}}),
        "BBBB3": _resultado(abstencao="sem pregão do código antes da data"),
    }  # fmt: skip
    primeira = _executar(conn, tmp_path, analise=analise)
    md = (tmp_path / "digest" / f"{D}.md").read_text("utf-8")
    js = (tmp_path / "digest" / f"{D}.json").read_text("utf-8")
    assert _linhas(conn) == 2  # o ativo sem lentes não grava linha
    segunda = _executar(conn, tmp_path, analise=analise)
    assert _linhas(conn) == 2
    assert segunda.divergencias == []
    assert (tmp_path / "digest" / f"{D}.md").read_text("utf-8") == md
    assert (tmp_path / "digest" / f"{D}.json").read_text("utf-8") == js
    assert primeira.estado == segunda.estado == fechamento.CONCLUIDO
    assert primeira.saida == fechamento.SAIDA_OK
    assert segunda.contagens["ativos"] == {
        "analisados": 2, "com_lente_calculada": 1, "so_abstencoes": 1, "falhas": 0,
    }  # fmt: skip
    assert segunda.contagens["por_lente"] == {
        "Graham": {"calculadas": 1, "abstidas": {}, "falhas": 0},
        "Bazin": {"calculadas": 0, "abstidas": {"DY abaixo de 5%": 1}, "falhas": 0},
    }  # fmt: skip
    assert segunda.contagens["sem_lentes"] == {
        "BBBB3": "sem pregão do código antes da data"
    }
    (linha,) = conn.execute("SELECT dia, estado, janela FROM fechamentos").fetchall()
    assert linha == (D.isoformat(), fechamento.CONCLUIDO, "dentro")


def test_reexecucao_com_resultado_diferente_guarda_os_dois_e_abre_incidente(
    conn, tmp_path
):
    _executar(conn, tmp_path)
    execucao = _executar(
        conn, tmp_path, analise={"AAAA3": _resultado({"Graham": _graham(11.0)})}
    )
    assert execucao.divergencias == [
        {"ticker": "AAAA3", "lente": "Graham", "versao": "2.1.0"}
    ]
    registros = resultados.buscar(conn, "AAAA3", as_of=D, metodo="Graham")
    assert [r.tipo for r in registros] == [resultados.ORIGINAL, resultados.RECALCULO]
    assert [r.resultado["valor"] for r in registros] == [10.0, 11.0]
    assert execucao.estado == fechamento.CONCLUIDO_COM_FALHAS
    (incidente,) = execucao.incidentes
    assert (incidente["tipo"], incidente["origem"]) == (
        "divergencia",
        "AAAA3/Graham/2.1.0",
    )


def test_falha_de_execucao_de_um_ativo_conta_e_nao_para_os_outros(conn, tmp_path):
    analise = {
        "AAAA3": RuntimeError("quebrou"),
        "BBBB3": _resultado({"Graham": _graham()}),
    }
    execucao = _executar(conn, tmp_path, analise=analise)
    assert execucao.contagens["ativos"]["falhas"] == 1
    assert execucao.contagens["falhas"] == {"AAAA3": "RuntimeError: quebrou"}
    assert execucao.contagens["ativos"]["com_lente_calculada"] == 1
    assert execucao.estado == fechamento.CONCLUIDO_COM_FALHAS
    assert [i["tipo"] for i in execucao.incidentes] == ["falha_de_execucao"]


def test_gravacao_do_fechamento_exige_o_prefixo_e_o_dia(conn):
    with pytest.raises(ValueError, match="fechamento:"):
        resultados.gravar_do_fechamento(
            conn, ticker="A", dia=D, metodo="m", versao="1", execucao_id="x",
            proveniencia={}, motivo_abstencao="m",
        )  # fmt: skip
    with pytest.raises(TypeError, match="dia D"):
        resultados.gravar_do_fechamento(
            conn, ticker="A", dia=_as_of(), metodo="m", versao="1",
            execucao_id="fechamento:x", proveniencia={}, motivo_abstencao="m",
        )  # fmt: skip


# --- Fontes e saúde --------------------------------------------------------------------------


def test_fonte_em_falha_dentro_do_tolerado_e_aviso_e_a_analise_roda(conn, tmp_path):
    fonte = _fonte(
        cobertura=date(2026, 12, 4), falha="sem rede"
    )  # sexta; D−1 útil = segunda
    execucao = _executar(conn, tmp_path, fontes=[fonte])
    saude = execucao.saude["cotahist"]
    assert saude["estado"] == fechamento.FALHA
    assert saude["motivo"] == "OSError: sem rede"
    assert (saude["atraso"], saude["tolerancia"]) == (1, 1)
    assert saude["ultima_data_coberta"] == "2026-12-04"
    assert execucao.incidentes == []
    assert [a["origem"] for a in execucao.avisos] == ["cotahist"]
    assert execucao.contagens["ativos"]["analisados"] == 1
    assert execucao.estado == fechamento.CONCLUIDO
    assert (
        json.loads((tmp_path / "fechamento" / str(D) / "saude.json").read_text())[
            "cotahist"
        ]["estado"]
        == fechamento.FALHA
    )


def test_fonte_alem_do_tolerado_abre_incidente(conn, tmp_path):
    fonte = _fonte(cobertura=date(2026, 12, 3), falha="sem rede")
    execucao = _executar(conn, tmp_path, fontes=[fonte])
    (incidente,) = execucao.incidentes
    assert (incidente["tipo"], incidente["origem"], incidente["nivel"]) == (
        "fonte", "cotahist", fechamento.INCIDENTE,
    )  # fmt: skip
    assert incidente["motivo"] == (
        "atraso de 2 além do tolerado (1); coleta falhou: OSError: sem rede"
    )
    assert execucao.estado == fechamento.CONCLUIDO_COM_FALHAS


def test_fonte_em_dia_e_ok_e_a_coleta_entra_na_proxima_saude(conn, tmp_path):
    fonte = _fonte(cobertura=date(2026, 12, 7))
    execucao = _executar(conn, tmp_path, fontes=[fonte])
    assert execucao.saude["cotahist"]["estado"] == fechamento.OK
    assert execucao.saude["cotahist"]["resumo"] == {"linhas": 1}
    assert execucao.saude["cotahist"]["ultima_coleta_ok"] == _as_of().isoformat()
    seguinte = _executar(
        conn, tmp_path, dia=D + timedelta(days=1),
        fontes=[_fonte(cobertura=date(2026, 12, 8), falha="x")],
    )  # fmt: skip
    assert seguinte.saude["cotahist"]["ultima_coleta_ok"] == _as_of().isoformat()


def test_fonte_sem_cobertura_nao_usa_a_ultima_coleta_ok(conn, tmp_path):
    fonte = fechamento.Fonte(
        nome="dfp", coletar=dict, vence=lambda dia: True, cobertura=lambda c: None,
        esperada=lambda dia: dia, tolerancia=3,
    )  # fmt: skip
    _executar(conn, tmp_path, fontes=[fonte])
    falhou = fechamento.Fonte(
        nome="dfp", coletar=lambda: 1 / 0, vence=lambda dia: True, cobertura=lambda c: None,
        esperada=lambda dia: dia, tolerancia=3,
    )  # fmt: skip
    execucao = _executar(conn, tmp_path, dia=D + timedelta(days=4), fontes=[falhou])
    saude = execucao.saude["dfp"]
    assert (saude["ultima_data_coberta"], saude["atraso"]) == (None, None)
    assert [i["origem"] for i in execucao.incidentes if i["tipo"] == "fonte"] == ["dfp"]


def test_fonte_que_nao_vence_nao_coleta(conn, tmp_path):
    chamadas = []
    fonte = fechamento.Fonte(
        nome="anbima", coletar=lambda: chamadas.append(1) or {}, vence=lambda dia: False,
        cobertura=lambda c: D, esperada=lambda dia: dia, tolerancia=31,
    )  # fmt: skip
    execucao = _executar(conn, tmp_path, fontes=[fonte])
    assert chamadas == []
    assert execucao.saude["anbima"]["estado"] == fechamento.NAO_VENCEU
    assert execucao.contagens["fontes"] == {"anbima": fechamento.NAO_VENCEU}


def test_fonte_sem_nenhuma_cobertura_abre_incidente(conn, tmp_path):
    execucao = _executar(conn, tmp_path, fontes=[_fonte(falha="x")])
    assert execucao.incidentes[0]["motivo"] == (
        "sem cobertura no banco; coleta falhou: OSError: x"
    )


@pytest.mark.parametrize(
    ("esperada", "cobertura", "atraso"),
    [
        (date(2026, 12, 7), date(2026, 12, 7), 0),
        (date(2026, 12, 7), date(2026, 12, 8), 0),
        (date(2026, 12, 7), date(2026, 12, 4), 1),  # sexta até segunda
        (date(2026, 12, 7), date(2026, 12, 3), 2),
        (date(2026, 12, 7), None, None),
    ],
)
def test_dias_uteis_de_atraso(esperada, cobertura, atraso):
    assert fechamento.dias_uteis_de_atraso(esperada, cobertura) == atraso


def test_atraso_padrao_em_dias_civis():
    fonte = fechamento.Fonte(
        nome="f", coletar=dict, vence=bool, cobertura=lambda c: None,
        esperada=lambda d: d, tolerancia=1,
    )  # fmt: skip
    assert fonte.atraso(date(2026, 12, 8), date(2026, 12, 1)) == 7
    assert fonte.atraso(date(2026, 12, 8), date(2026, 12, 9)) == 0
    assert fonte.atraso(date(2026, 12, 8), None) is None


def test_dia_util_anterior():
    assert fechamento.dia_util_anterior(date(2026, 12, 8)) == date(2026, 12, 7)
    assert fechamento.dia_util_anterior(date(2026, 12, 7)) == date(2026, 12, 4)
    assert fechamento.dia_util_anterior(date(2026, 12, 6)) == date(2026, 12, 4)


# --- Janela, dia sem pregão e trava ----------------------------------------------------------


@pytest.mark.parametrize(
    ("hora", "minuto", "dentro"),
    [(5, 59, False), (6, 0, True), (9, 30, True), (9, 59, True), (10, 0, False),
     (14, 0, False)],
)  # fmt: skip
def test_janela_de_06h00_a_10h00(hora, minuto, dentro):
    instante = datetime(2026, 12, 8, hora, minuto, tzinfo=FUSO)
    assert fechamento.dentro_da_janela(instante) is dentro
    assert fechamento.dentro_da_janela(instante.astimezone(UTC)) is dentro


def test_execucao_fora_da_janela_registra_o_as_of_real(conn, tmp_path):
    execucao = _executar(conn, tmp_path, hora=13)
    (as_of, janela) = conn.execute("SELECT as_of, janela FROM fechamentos").fetchone()
    assert (as_of, janela) == (_as_of(hora=13).isoformat(), "fora")
    assert [(a["tipo"], a["motivo"]) for a in execucao.avisos] == [
        ("janela", "execução fora da janela de 06h00 a 10h00")
    ]
    assert execucao.estado == fechamento.CONCLUIDO  # o aviso não é falha


def test_dia_sem_pregao_tem_estado_e_digest_e_fica_fora_do_gate(conn, tmp_path):
    conn.execute(
        "INSERT INTO precos (data, codigo_negociacao, tipo_mercado, codbdi, abertura_centavos, "
        "maxima_centavos, minima_centavos, media_centavos, fechamento_centavos, "
        "negocios, quantidade, volume_centavos, fator_cotacao, fonte, coleta, hash_sha256) "
        "VALUES ('2026-12-04', 'AAAA3', '010', '02', 1, 1, 1, 1, 1, 1, 1, 1, 1, 'f', 'c', 'h')"
    )
    _executar(
        conn, tmp_path, dia=date(2026, 12, 5)
    )  # sábado, depois do pregão de sexta
    domingo = date(2026, 12, 6)
    execucao = _executar(conn, tmp_path, dia=domingo)
    assert execucao.estado == fechamento.CONCLUIDO
    assert fechamento.houve_pregao(conn, domingo) is False
    assert fechamento.houve_pregao(conn, date(2026, 12, 5)) is True
    md = (tmp_path / "digest" / f"{domingo}.md").read_text("utf-8")
    assert "Sem pregão desde o último fechamento." in md
    # sexta e segunda são pregões; sábado e domingo não contam nem interrompem
    _executar(conn, tmp_path, dia=date(2026, 12, 7))
    pregoes = [date(2026, 12, 4), date(2026, 12, 7)]
    assert fechamento._sequencia_dos_pregoes(conn, pregoes) == 1  # sexta sem fechamento


def test_houve_pregao_sem_fechamento_anterior(conn):
    assert fechamento.houve_pregao(conn, D) is True


def test_linha_anterior_recente_sem_processo_vira_interrompida(conn, tmp_path):
    agora = _as_of()
    anterior = "2026-12-07"
    conn.execute(
        "INSERT INTO fechamentos (dia, estado, inicio) VALUES (?, ?, ?)",
        (anterior, fechamento.INICIADO, (agora - timedelta(hours=1)).isoformat()),
    )
    conn.commit()
    execucao = _executar(conn, tmp_path, agora=agora)
    assert (execucao.estado, execucao.saida) == (fechamento.CONCLUIDO, fechamento.SAIDA_OK)
    assert conn.execute(
        "SELECT estado, fim FROM fechamentos WHERE dia = ?", (anterior,),
    ).fetchone() == (fechamento.INTERROMPIDO, agora.isoformat())
    assert conn.execute("SELECT COUNT(*) FROM fechamento_tentativas").fetchone() == (0,)


def test_iniciado_velho_nao_trava_e_vira_interrompido(conn, tmp_path):
    agora = _as_of()
    conn.execute(
        "INSERT INTO fechamentos (dia, estado, inicio) VALUES (?, ?, ?)",
        ("2026-12-07", fechamento.INICIADO, (agora - timedelta(hours=6)).isoformat()),
    )
    conn.commit()
    execucao = _executar(conn, tmp_path, agora=agora)
    assert execucao.estado == fechamento.CONCLUIDO
    assert execucao.bloqueios == []
    assert execucao.saida == fechamento.SAIDA_OK
    md = (tmp_path / "digest" / f"{D}.md").read_text("utf-8")
    assert "fechamento interrompido sem processo ativo" in md


def test_trava_sem_inicio_e_ignorada():
    conexao = sqlite3.connect(":memory:")
    migracoes.aplicar(conexao)
    conexao.execute(
        "INSERT INTO fechamentos (dia, estado) VALUES ('2026-12-07', 'iniciado')"
    )
    conexao.commit()
    fechamento._travar(conexao, D, _as_of())
    assert fechamento._sem_estado_final(conexao, D) == ["2026-12-07"]


# --- Dias perdidos e gate --------------------------------------------------------------------


def test_dia_perdido_vira_nao_executado_e_incidente(conn, tmp_path):
    _executar(conn, tmp_path, dia=date(2026, 12, 6))
    execucao = _executar(conn, tmp_path)
    estados = dict(conn.execute("SELECT dia, estado FROM fechamentos"))
    assert estados["2026-12-07"] == fechamento.NAO_EXECUTADO
    assert [(i["tipo"], i["origem"]) for i in execucao.incidentes] == [
        ("dia_perdido", "2026-12-07")
    ]
    assert execucao.bloqueios == []
    assert fechamento._sequencia_dos_pregoes(conn, [date(2026, 12, 7), D]) == 1


def test_dois_dias_seguidos_sem_fechamento_bloqueiam(conn, tmp_path):
    _executar(conn, tmp_path, dia=date(2026, 12, 5))
    execucao = _executar(conn, tmp_path)
    assert execucao.bloqueios == ["2 dias seguidos sem fechamento antes de 2026-12-08"]
    assert execucao.saida == fechamento.SAIDA_BLOQUEIO
    assert [i["tipo"] for i in execucao.incidentes] == [
        "dia_perdido", "dia_perdido", "dias_sem_fechamento",
    ]  # fmt: skip


def test_primeiro_fechamento_nao_cria_passado(conn, tmp_path):
    _executar(conn, tmp_path)
    assert conn.execute("SELECT COUNT(*) FROM fechamentos").fetchone() == (1,)


@pytest.mark.parametrize(
    ("estados", "esperado"),
    [
        ({"2026-12-04": "concluido", "2026-12-07": "concluido_com_falhas"}, 2),
        ({"2026-12-04": "concluido", "2026-12-07": "nao_executado"}, 0),
        ({"2026-12-04": "concluido", "2026-12-07": "interrompido"}, 0),
        ({"2026-12-04": "concluido", "2026-12-07": "falhou"}, 0),
        ({"2026-12-04": "falhou", "2026-12-07": "concluido"}, 1),
        ({"2026-12-07": "concluido"}, 1),
        ({}, 0),
    ],
)
def test_sequencia_do_gate(conn, estados, esperado):
    conn.executemany(
        "INSERT INTO fechamentos (dia, estado, no_prazo) VALUES (?, ?, ?)",
        [(d, e, int(e in fechamento.ESTADOS_DO_GATE)) for d, e in estados.items()],
    )
    assert fechamento._sequencia_dos_pregoes(
        conn, [date(2026, 12, 7), date(2026, 12, 4)]
    ) == (esperado)


# --- Incidentes ------------------------------------------------------------------------------


def test_incidente_aberto_acumula_e_resolvido_abre_outro(tmp_path):
    caminho = tmp_path / "incidentes.jsonl"
    ocorrencia = {
        "nivel": "incidente",
        "tipo": "fonte",
        "origem": "cotahist",
        "motivo": "a",
    }
    fechamento.registrar_incidentes(caminho, D, [ocorrencia])
    fechamento.registrar_incidentes(
        caminho, D, [ocorrencia]
    )  # reexecução: não conta de novo
    (aberto,) = fechamento.registrar_incidentes(
        caminho, D + timedelta(days=1), [{**ocorrencia, "motivo": "b"}]
    )
    assert aberto == {
        "tipo": "fonte", "origem": "cotahist", "nivel": "incidente", "primeiro_dia": str(D),
        "ultimo_dia": str(D + timedelta(days=1)), "contagem": 2, "motivo": "b",
        "estado": "aberto",
    }  # fmt: skip
    resolvido = {**aberto, "estado": "resolvido"}
    caminho.write_text(json.dumps(resolvido) + "\n", encoding="utf-8")
    abertos = fechamento.registrar_incidentes(
        caminho, D + timedelta(days=2), [ocorrencia, {**ocorrencia, "nivel": "aviso"}]
    )
    assert [i["primeiro_dia"] for i in abertos] == [str(D + timedelta(days=2))]
    assert len(fechamento.ler_incidentes(caminho)) == 2


def test_ler_incidentes_sem_arquivo(tmp_path):
    assert fechamento.ler_incidentes(tmp_path / "nada.jsonl") == []


# --- Histerese (ficha §6.3) ------------------------------------------------------------------


def _obs(dia, motivo=None, versao="2.1.0", dy=None):
    return digest.Observacao(
        dia=f"2026-12-{dia:02d}", versao=versao, motivo=motivo, dy=dy
    )


def test_exemplo_1_falha_de_um_dia_nao_e_transicao():
    eventos, final = digest.eventos_de_lente(
        [_obs(1), _obs(2, "série CVM indisponível"), _obs(3)]
    )
    assert eventos == []
    assert final == {"versao": "2.1.0", "motivo": None}


def test_exemplo_2_e1_confirmado_no_segundo_dia():
    motivo = "base acionária incompatível"
    eventos, final = digest.eventos_de_lente(
        [_obs(1), _obs(2, motivo), _obs(3, motivo)]
    )
    assert eventos == [
        {"tipo": digest.E1, "dia": "2026-12-03", "versao": "2.1.0", "motivo": motivo,
         "primeiro_dia": "2026-12-02"}
    ]  # fmt: skip
    assert final["motivo"] == motivo


def test_e2_e_e3_com_persistencia():
    eventos, _ = digest.eventos_de_lente(
        [_obs(1, "a"), _obs(2, "b"), _obs(3, "a"), _obs(4, "b"), _obs(5, "b"),
         _obs(6), _obs(7, "b"), _obs(8), _obs(9)]
    )  # fmt: skip
    assert eventos == [
        {"tipo": digest.E3, "dia": "2026-12-05", "versao": "2.1.0", "motivo_anterior": "a",
         "motivo": "b", "primeiro_dia": "2026-12-04"},
        {"tipo": digest.E2, "dia": "2026-12-09", "versao": "2.1.0", "motivo_anterior": "b",
         "primeiro_dia": "2026-12-08"},
    ]  # fmt: skip


def test_e3_exige_o_mesmo_motivo_novo_duas_vezes():
    eventos, final = digest.eventos_de_lente([_obs(1, "a"), _obs(2, "b"), _obs(3, "c")])
    assert eventos == []
    assert final["motivo"] == "a"


def test_exemplo_4_e5_do_bazin_com_banda():
    dys = [0.059, 0.061, 0.063, 0.058, 0.057]
    eventos, final = digest.eventos_de_lente(
        [_obs(i + 1, dy=dy) for i, dy in enumerate(dys)], bazin=True
    )
    assert [(e["tipo"], e["dia"], e["dy_bruto_12m"]) for e in eventos] == [
        (digest.E5_ENTRA, "2026-12-03", 0.063),
        (digest.E5_SAI, "2026-12-05", 0.057),
    ]
    assert final["alerta_bazin"] is False


def test_e5_limites_exatos_e_suspensao_pela_abstencao():
    eventos, final = digest.eventos_de_lente(
        [_obs(1, dy=0.0625), _obs(2, dy=0.0575), _obs(3, dy=0.0574), _obs(4, dy=0.0625),
         _obs(5, "DY abaixo de 5%"), _obs(6, dy=0.07)],
        bazin=True,
    )  # fmt: skip
    # a primeira observação só fixa o estado; 5,75% mantém; abaixo sai; 6,25% entra;
    # a abstenção suspende e a volta reavalia pela regra
    assert [(e["tipo"], e["dia"]) for e in eventos] == [
        (digest.E5_SAI, "2026-12-03"),
        (digest.E5_ENTRA, "2026-12-04"),
        (digest.E5_ENTRA, "2026-12-06"),
    ]
    assert final["alerta_bazin"] is True


def test_e5_so_no_bazin():
    _, final = digest.eventos_de_lente([_obs(1, dy=0.07)])
    assert "alerta_bazin" not in final


def test_exemplo_5_e6_concentracao():
    eventos, alerta = digest.eventos_de_concentracao(
        [("d0", 0.10), ("d1", 0.150), ("d2", 0.154), ("d3", 0.145), ("d4", 0.139)], 0.15
    )
    assert [(e["tipo"], e["dia"]) for e in eventos] == [
        (digest.E6_ENTRA, "d2"), (digest.E6_SAI, "d4"),
    ]  # fmt: skip
    assert alerta is False


def test_e6_primeiro_peso_fixa_o_estado_e_ausencia_suspende():
    eventos, alerta = digest.eventos_de_concentracao(
        [("d0", None), ("d1", 0.2), ("d2", None), ("d3", 0.2), ("d4", 0.14)], 0.15
    )
    assert [(e["tipo"], e["dia"]) for e in eventos] == [
        (digest.E6_ENTRA, "d3"), (digest.E6_SAI, "d4"),
    ]  # fmt: skip
    assert alerta is False
    assert eventos[0] == {
        "tipo": digest.E6_ENTRA,
        "dia": "d3",
        "peso": 0.2,
        "limite": 0.15,
    }


def test_exemplo_6_versao_nova_sem_transicao_derivada():
    eventos, final = digest.eventos_de_lente(
        [_obs(7, versao="2.1.0"), _obs(8, "novo motivo", versao="2.2.0"),
         _obs(9, "novo motivo", versao="2.2.0")]
    )  # fmt: skip
    assert eventos == [
        {"tipo": digest.VERSAO_NOVA, "dia": "2026-12-08", "versao": "2.2.0",
         "versao_anterior": "2.1.0"}
    ]  # fmt: skip
    assert final == {"versao": "2.2.0", "motivo": "novo motivo"}


def test_transicoes_pelo_fechamento_separam_watchlist_e_universo(conn, tmp_path):
    motivo = "base acionária incompatível"
    for dia, graham in (
        (6, _graham()),
        (7, _graham(abstencao=motivo)),
        (8, _graham(abstencao=motivo)),
    ):
        analise = {t: _resultado({"Graham": graham}) for t in ("AAAA3", "BBBB3")}
        execucao = _executar(conn, tmp_path, dia=date(2026, 12, dia), analise=analise,
                             watchlist=["bbbb3"])  # fmt: skip
    assert execucao.estado == fechamento.CONCLUIDO
    conteudo = json.loads((tmp_path / "digest" / f"{D}.json").read_text("utf-8"))
    assert [e["ticker"] for e in conteudo["transicoes"]["watchlist"]] == ["BBBB3"]
    assert [e["ticker"] for e in conteudo["transicoes"]["universo"]] == ["AAAA3"]
    assert conteudo["transicoes"]["universo"][0]["tipo"] == digest.E1
    assert conteudo["estados_atuais"]["AAAA3"]["Graham"] == {
        "versao": "2.1.0",
        "motivo": motivo,
    }
    assert conteudo["risco"] == {"motivo": digest.RISCO_NAO_AVALIADO}
    md = (tmp_path / "digest" / f"{D}.md").read_text("utf-8")
    assert "- AAAA3 · Graham · E1_passou_a_abster" in md
    for palavra in ("recomenda", "compra", "venda", "score"):
        assert palavra not in md.lower()


def test_estado_atual_so_dos_ativos_do_dia(conn, tmp_path):
    _executar(conn, tmp_path, dia=date(2026, 12, 7))
    _executar(conn, tmp_path, analise={"BBBB3": _resultado({"Graham": _graham()})})
    eventos, estados = digest.transicoes(resultados.do_fechamento(conn, D), D)
    assert eventos == []
    assert list(estados) == ["BBBB3"]


# --- Banco ilegível e relógio ----------------------------------------------------------------


def test_banco_ilegivel_na_analise_falha_com_bloqueio(conn, tmp_path, monkeypatch):
    def quebra(*args, **kwargs):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(fechamento.resultados, "gravar_do_fechamento", quebra)
    monkeypatch.setattr(fechamento, "analisar_e_gravar", quebra)
    execucao = _executar(conn, tmp_path)
    assert (execucao.estado, execucao.saida) == (
        fechamento.FALHOU,
        fechamento.SAIDA_BLOQUEIO,
    )
    assert execucao.bloqueios == ["banco ilegível: disk I/O error"]
    assert conn.execute("SELECT estado FROM fechamentos").fetchone() == (
        fechamento.FALHOU,
    )


def test_servico_e_digest_nao_leem_o_relogio(conn, tmp_path, monkeypatch):
    """F4-H13: o corte vem só do `as_of` e do `agora` da borda, também na reexecução de D."""

    class SemRelogio(datetime):
        @classmethod
        def now(cls, tz=None):
            raise AssertionError("o fechamento leu o relógio")

        @classmethod
        def today(cls):
            raise AssertionError("o fechamento leu o relógio")

    class SemCalendario(date):
        @classmethod
        def today(cls):
            raise AssertionError("o fechamento leu o calendário")

    monkeypatch.setattr(fechamento, "datetime", SemRelogio)
    monkeypatch.setattr(fechamento, "date", SemCalendario)
    monkeypatch.setattr(digest, "date", SemCalendario)
    fontes = [_fonte(cobertura=date(2026, 12, 7))]
    _executar(conn, tmp_path, fontes=fontes)
    assert _executar(conn, tmp_path, fontes=fontes).estado == fechamento.CONCLUIDO


def test_dia_local_exige_fuso():
    with pytest.raises(ValueError, match="fuso"):
        fechamento.dia_local(datetime(2026, 12, 8, 7))  # noqa: DTZ001 - o caso testado
    assert fechamento.dia_local(datetime(2026, 12, 8, 2, tzinfo=UTC)) == date(
        2026, 12, 7
    )


# --- Comando da CLI ---------------------------------------------------------------------------


def _cli(tmp_path, *extra):
    from sentinela import cli

    return cli.main(
        ["fechamento", "--sem-coleta", "--banco", str(tmp_path / "banco.db"),
         "--saida", str(tmp_path / "saida"), *extra]
    )  # fmt: skip


def test_comando_de_fechamento_no_banco_vazio(tmp_path, capsys):
    """Sem coleta e com banco vazio: o job grava estado e digest e mostra o motivo.

    Universo vazio não é fechamento bem-sucedido (F4B-09): sai `concluido_com_falhas`.
    """
    vigiados = tmp_path / "watchlist.txt"
    vigiados.write_text("tste3\n\n", encoding="utf-8")
    codigo = _cli(
        tmp_path, "--as-of", "2026-12-01T07:00:00-03:00", "--watchlist", str(vigiados)
    )
    saida = json.loads(capsys.readouterr().out)
    assert codigo == fechamento.SAIDA_OK
    assert (saida["dia"], saida["estado"]) == (
        "2026-12-01", fechamento.CONCLUIDO_COM_FALHAS
    )  # fmt: skip
    assert saida["contagens"]["ativos"] == {
        "analisados": 1, "com_lente_calculada": 0, "so_abstencoes": 1, "falhas": 0,
    }  # fmt: skip
    conteudo = json.loads(
        (tmp_path / "saida" / "digest" / "2026-12-01.json").read_text()
    )
    assert conteudo["estado"]["retroativo"] == 1
    # a janela é a da execução real (agora), não a do as_of das 07h00
    agora = datetime.now(FUSO)
    esperada = "dentro" if fechamento.dentro_da_janela(agora) else "fora"
    assert conteudo["estado"]["janela"] == esperada  # a regra vigente (F4-3d)
    assert saida["contagens"]["sem_lentes"]["TSTE3"]  # o motivo do caminho offline
    assert "sem coleta" not in capsys.readouterr().err  # --sem-coleta já pedido
    with sqlite3.connect(tmp_path / "banco.db") as banco:
        assert banco.execute("SELECT COUNT(*) FROM resultados_analise").fetchone() == (
            0,
        )
        ((inicio, fim),) = banco.execute(
            "SELECT inicio, fim FROM fechamentos"
        ).fetchall()
    assert (
        datetime.fromisoformat(fim)
        >= datetime.fromisoformat(inicio)
        > datetime(2026, 12, 1, tzinfo=UTC)
    )


def test_comando_de_fechamento_recusa_data_futura(tmp_path, capsys):
    assert (
        _cli(tmp_path, "--as-of", "2999-01-01T07:00:00-03:00")
        == fechamento.SAIDA_BLOQUEIO
    )
    assert "data futura" in capsys.readouterr().err


# --- Fontes reais (registro e adaptadores, com cargas falsas) ---------------------------------


class _Backfill:
    """O `Backfill` do ano de D, falso: etapas com relatório e estado, como o real."""

    def __init__(self, falhas=(), brutos=Path("brutos")):
        self.estado, self.relatorio, self.falhas, self.chamadas = (
            {},
            [],
            set(falhas),
            [],
        )
        self.brutos = brutos
        self.fontes = SimpleNamespace(arquivo=self._arquivo)

    def _arquivo(self, url, destino):
        self.chamadas.append(("arquivo", url, destino))
        if any(isinstance(f, str) and f in url for f in self.falhas):
            raise OSError("B3 fora do ar")
        return destino

    def etapa(self, chave, executar):
        try:
            registro = {"etapa": chave, "inicio": "x", **executar()}
        except Exception as erro:  # noqa: BLE001 - como o real, a falha vai ao relatório
            self.relatorio.append({"etapa": chave, "inicio": "x", "falha": str(erro)})
            return
        self.relatorio.append(registro)
        self.estado[chave] = "ok"

    def _zip(self, familia, ano):
        self.chamadas.append((familia, ano))
        if familia in self.falhas:
            raise OSError(f"{familia} fora do ar")
        return {"arquivos": [f"{familia}_{ano}"]}

    def _ibovespa(self, ano):
        self.chamadas.append(("IBOV", ano))
        return {"arquivos": ["ibov"]}

    def _proventos(self, cd_cvm):
        self.chamadas.append(("proventos", cd_cvm))
        if cd_cvm in self.falhas:
            raise OSError("B3 fora do ar")
        return {}


COLETA = datetime(2026, 12, 8, 6, 5, tzinfo=FUSO)  # relógio de aquisição da borda


def _fontes_padrao(
    conn, monkeypatch, *, resumo=None, backfill=None, indice=None, dia=D, universo_cvm=(1, 2)
):
    from sentinela.data.providers import b3_cotahist, macro
    from sentinela.data.referencia import universo

    chamadas = []

    def gravar_series(conexao, provedor, *, coleta, datas, janela):
        assert (conexao, provedor) == (conn, "p")
        assert janela == (date(datas[0].year - 5, 1, 1), datas[0])
        chamadas.append(("macro", coleta, tuple(datas)))
        if isinstance(resumo, Exception):
            raise resumo
        return dict(
            resumo or {"tesouro": 3, "anbima": 2, "focus": 1, "ipca": 4, "selic": 5}
        )

    def carregar(conexao, caminho, *, fonte, coleta):
        chamadas.append(("cotahist", caminho, fonte, coleta))
        return {"hash_sha256": "h", "ja_carregado": False, "inseridas": 2}

    monkeypatch.setattr(macro, "gravar_series", gravar_series)
    monkeypatch.setattr(
        macro, "gravar_cdi",
        lambda c, p, fim, coleta: chamadas.append(("cdi", fim, coleta)) or {"n": 1},
    )  # fmt: skip
    monkeypatch.setattr(b3_cotahist, "carregar", carregar)
    monkeypatch.setattr(b3_cotahist, "verificar_estrutura", lambda caminho: None)
    monkeypatch.setattr(
        universo, "gerar", lambda c, gerado_em: chamadas.append(gerado_em) or 7
    )
    fontes = fechamento.fontes_padrao(
        conn, backfill=backfill or _Backfill(), provedor_macro="p",
        obter_indice=lambda: indice or SimpleNamespace(gerado_em="2026-12-08T06:30:00+00:00"),
        dia=dia, coleta=COLETA, universo_cvm=universo_cvm, watchlist_cvm=[2],
    )  # fmt: skip
    return {f.nome: f for f in fontes}, chamadas


def test_fontes_padrao_na_ordem_da_ficha_sem_eventos_de_fii_nem_ifdata(
    conn, monkeypatch
):
    fontes, _ = _fontes_padrao(conn, monkeypatch)
    assert list(fontes) == [
        "cotahist", "ibovespa", "proventos_watchlist", "proventos_universo", "dfp", "itr",
        "fca", "fre", "fii_informe", "referencia", "tesouro", "anbima", "focus", "ipca",
        "selic", "cdi", "universo",
    ]  # fmt: skip
    assert {nome: f.tolerancia for nome, f in fontes.items()} == {
        "referencia": 8, "cotahist": 1, "ibovespa": 1, "dfp": 3, "itr": 3, "fca": 3, "fre": 3,
        "fii_informe": 3, "tesouro": 1, "anbima": 31, "focus": 7, "ipca": 7, "selic": 1,
        "cdi": 2, "proventos_watchlist": 1, "proventos_universo": 7, "universo": 1,
    }  # fmt: skip


@pytest.mark.parametrize(
    ("dia", "arquivo"),
    [(date(2026, 12, 1), "COTAHIST_M112026.ZIP"),  # 30/11: mês fechado, arquivo mensal
     (date(2027, 1, 5), "COTAHIST_D04012027.ZIP")],  # 01/01 é feriado: só o pregão de 04/01
)  # fmt: skip
def test_cotahist_mes_fechado_pelo_mensal_e_mes_corrente_pelo_diario(
    conn, monkeypatch, tmp_path, dia, arquivo
):
    backfill = _Backfill(brutos=tmp_path)
    fontes, chamadas = _fontes_padrao(conn, monkeypatch, backfill=backfill, dia=dia)
    assert fontes["cotahist"].coletar() == {"hash_sha256": "h", "ja_carregado": False,
                                            "inseridas": 2}  # fmt: skip
    url = f"https://bvmf.bmfbovespa.com.br/InstDados/SerHist/{arquivo}"
    destino = tmp_path / "cotahist" / arquivo
    assert backfill.chamadas == [("arquivo", url, destino)]
    assert chamadas == [("cotahist", destino, url, COLETA.isoformat())]


def test_cotahist_no_mes_corrente_baixa_cada_pregao_que_falta(
    conn, monkeypatch, tmp_path
):
    """BUG-4-69: o mensal de dezembro não existe em 08/12; os diários até 07/12 existem."""
    _preco(conn, date(2026, 11, 30))
    _preco(conn, date(2026, 12, 2))  # já no banco: não baixa de novo
    backfill = _Backfill(brutos=tmp_path)
    fontes, _ = _fontes_padrao(conn, monkeypatch, backfill=backfill, dia=D)
    resumo = fontes["cotahist"].coletar()
    assert sorted(resumo) == ["2026-12-01", "2026-12-03", "2026-12-04", "2026-12-07"]
    base = "https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_D"
    assert [c[1] for c in backfill.chamadas] == [
        f"{base}01122026.ZIP", f"{base}03122026.ZIP", f"{base}04122026.ZIP",
        f"{base}07122026.ZIP",
    ]  # fmt: skip


def test_cotahist_com_todos_os_pregoes_no_banco_nao_baixa(conn, monkeypatch, tmp_path):
    for dia in (1, 2, 3, 4, 7):
        _preco(conn, date(2026, 12, dia))
    _preco(conn, date(2026, 11, 30))
    backfill = _Backfill(brutos=tmp_path)
    fontes, _ = _fontes_padrao(conn, monkeypatch, backfill=backfill, dia=D)
    resumo = fontes["cotahist"].coletar()
    assert backfill.chamadas == []
    assert resumo == {"etapa_ja_feita_em_d": "cotahist", "ja_carregado": True}


def test_cotahist_diario_que_falha_nao_impede_os_outros(conn, monkeypatch, tmp_path):
    _preco(conn, date(2026, 11, 30))
    backfill = _Backfill(falhas={"D03122026"}, brutos=tmp_path)
    fontes, chamadas = _fontes_padrao(conn, monkeypatch, backfill=backfill, dia=D)
    with pytest.raises(RuntimeError, match="2026-12-03") as erro:
        fontes["cotahist"].coletar()
    assert "2026-12-01" not in str(erro.value)
    assert len(backfill.chamadas) == 5
    assert (
        len([c for c in chamadas if c[0] == "cotahist"]) == 4
    )  # os quatro que baixaram


def test_macro_uma_chamada_por_dia_e_falha_por_familia(conn, monkeypatch):
    resumo = {"tesouro": 3, "anbima": 2, "anbima_2025": {"abstencao": "ANBIMA fora"},
              "focus": {"abstencao": "Focus fora"}, "ipca": 4, "selic": 5}  # fmt: skip
    fontes, chamadas = _fontes_padrao(conn, monkeypatch, resumo=resumo)
    assert fontes["tesouro"].coletar() == {"linhas": 3}
    with pytest.raises(ValueError, match="^anbima_2025: ANBIMA fora$"):
        fontes["anbima"].coletar()
    with pytest.raises(ValueError, match="^focus: Focus fora$"):
        fontes["focus"].coletar()
    assert fontes["selic"].coletar() == {"linhas": 5}
    assert chamadas == [("macro", COLETA, (D,))]
    assert fontes["cdi"].coletar() == {"n": 1}
    assert chamadas[-1] == ("cdi", date(2026, 12, 4), COLETA)


def test_macro_que_levanta_e_chamado_uma_vez(conn, monkeypatch):
    fontes, chamadas = _fontes_padrao(conn, monkeypatch, resumo=OSError("BCB fora"))
    for nome in ("tesouro", "anbima", "focus", "ipca", "selic"):
        with pytest.raises(OSError, match="^BCB fora$"):
            fontes[nome].coletar()
    assert chamadas == [("macro", COLETA, (D,))]


def test_etapas_do_backfill_reaproveitam_e_falham_com_o_motivo(conn, monkeypatch):
    backfill = _Backfill(falhas={"DFP"})
    fontes, _ = _fontes_padrao(conn, monkeypatch, backfill=backfill)
    assert fontes["ibovespa"].coletar() == {"arquivos": ["ibov"]}
    assert fontes["ibovespa"].coletar() == {"etapa_ja_feita_em_d": "IBOV:2026"}
    with pytest.raises(RuntimeError, match="DFP fora do ar"):
        fontes["dfp"].coletar()
    assert fontes["fii_informe"].coletar() == {
        "2025": {"arquivos": ["FII_INFORME_2025"]}, "2026": {"arquivos": ["FII_INFORME_2026"]},
    }  # fmt: skip
    assert backfill.chamadas == [
        ("IBOV", 2026), ("DFP", 2025), ("DFP", 2026), ("FII_INFORME", 2025),
        ("FII_INFORME", 2026),
    ]  # fmt: skip


def test_proventos_contam_a_falha_de_cada_emissor(conn, monkeypatch):
    backfill = _Backfill(falhas={1})
    fontes, _ = _fontes_padrao(conn, monkeypatch, backfill=backfill)
    assert fontes["proventos_watchlist"].coletar() == {"emissores": 1}
    with pytest.raises(
        RuntimeError, match=r"^1 de 2 emissores: \{'1': 'OSError: B3 fora do ar'\}$"
    ):
        fontes["proventos_universo"].coletar()
    assert backfill.chamadas == [("proventos", 2), ("proventos", 1), ("proventos", 2)]


def test_referencia_e_universo(conn, monkeypatch):
    fontes, chamadas = _fontes_padrao(conn, monkeypatch)
    assert fontes["referencia"].cobertura(conn) is None
    assert fontes["referencia"].coletar() == {"gerado_em": "2026-12-08T06:30:00+00:00"}
    assert fontes["referencia"].cobertura(conn) == D
    assert fontes["universo"].coletar() == {"listagens": 7}
    assert chamadas == [COLETA.isoformat()]


@pytest.mark.parametrize(
    ("ultima", "nivel_cdi", "nivel_selic"),
    [("2026-12-04", "aviso", "aviso"),  # 1 dia útil: normal nas duas
     ("2026-12-03", "aviso", "incidente"),  # 2 dias úteis: só o CDI tolera
     ("2026-12-02", "incidente", "incidente")],  # 3 dias úteis: incidente nas duas
)  # fmt: skip
def test_cdi_tolera_dois_dias_uteis_e_a_selic_um(
    conn, monkeypatch, ultima, nivel_cdi, nivel_selic
):
    """Decisão do Marcos de 08/12/2026 (tarde): 2 dias úteis de tolerância só para o CDI."""
    fontes, _ = _fontes_padrao(conn, monkeypatch)
    conn.execute(
        "INSERT INTO benchmarks VALUES ('CDI', ?, 1, '1', 'f', 'c', 'h')", (ultima,)
    )
    conn.execute(
        "INSERT INTO series_macro VALUES ('sgs_432', ?, 15, NULL, '{}', 'f', 'c', 'h')",
        (ultima,),
    )
    saude, ocorrencias = fechamento.coletar_e_medir(
        conn, [fontes["selic"], fontes["cdi"]], D, COLETA
    )
    assert {o["origem"]: o["nivel"] for o in ocorrencias} == {
        "cdi": nivel_cdi, "selic": nivel_selic,
    }  # fmt: skip
    assert saude["cdi"]["tolerancia"] == 2
    assert saude["selic"]["tolerancia"] == 1


def test_coberturas_pelo_banco(conn, monkeypatch):
    fontes, _ = _fontes_padrao(conn, monkeypatch)
    assert fontes["cotahist"].cobertura(conn) is None
    conn.execute(
        "INSERT INTO benchmarks VALUES ('IBOV', '2026-12-07', 1, '1', 'f', 'c', 'h')"
    )
    conn.execute(
        "INSERT INTO benchmarks VALUES ('CDI', '2026-12-04', 1, '1', 'f', 'c', 'h')"
    )
    conn.execute(
        "INSERT INTO series_macro VALUES ('sgs_432', '2026-12-05', 15, NULL, '{}', 'f', 'c', 'h')"
    )
    assert fontes["ibovespa"].cobertura(conn) == date(2026, 12, 7)
    assert fontes["cdi"].cobertura(conn) == date(2026, 12, 4)
    assert fontes["selic"].cobertura(conn) == date(2026, 12, 5)
    assert fontes["dfp"].cobertura(conn) is None
    assert fontes["cotahist"].esperada(D) == date(2026, 12, 7)
    assert fontes["dfp"].esperada(D) == D
    assert fontes["selic"].atraso(date(2026, 12, 7), date(2026, 12, 4)) == 1


@pytest.mark.parametrize(
    ("dia", "vencem"),
    [
        (date(2026, 12, 7), {"proventos_universo", "tesouro", "selic", "cdi"}),  # segunda
        (date(2026, 12, 8), {"cotahist", "ibovespa", "tesouro", "selic", "cdi"}),  # terça
        (date(2026, 12, 12), {"cotahist", "ibovespa"}),  # sábado, depois da sexta
        (date(2026, 12, 13), set()),  # domingo
        (date(2027, 1, 1), set()),  # feriado, depois de 31/12 sem pregão (DD-109)
        (date(2027, 1, 4), {"tesouro", "selic", "cdi", "proventos_universo"}),
    ],
)  # fmt: skip
def test_cadencia_das_fontes(conn, monkeypatch, dia, vencem):
    fontes, _ = _fontes_padrao(conn, monkeypatch)
    # a ANBIMA nunca coletada tenta todo dia até conseguir no mês (decisão de 08/12/2026)
    diarias = {"referencia", "dfp", "itr", "fca", "fre", "fii_informe", "focus", "ipca",
               "proventos_watchlist", "universo", "anbima"}  # fmt: skip
    assert {nome for nome, f in fontes.items() if f.vence(dia)} == diarias | vencem


def test_watchlist_do_arquivo_local(tmp_path):
    from sentinela import cli

    arquivo = tmp_path / "w.txt"
    arquivo.write_text(" tste3 \nabcd11\n\nTSTE3\n", encoding="utf-8")
    assert cli._watchlist(arquivo) == ["ABCD11", "TSTE3"]
    assert cli._watchlist(None) == []


def test_versao_do_codigo_pelo_git(monkeypatch):
    import subprocess

    from sentinela import cli

    versao = cli._versao_codigo()
    assert versao is None or (len(versao) == 40 and int(versao, 16) >= 0)

    def falha(*args, **kwargs):
        raise subprocess.CalledProcessError(128, "git")

    monkeypatch.setattr(subprocess, "run", falha)
    assert cli._versao_codigo() is None
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(stdout="\n"))
    assert cli._versao_codigo() is None


def test_fontes_reais_pelo_indice_e_pela_watchlist(tmp_path, monkeypatch, conn):
    import argparse

    from sentinela import cli
    from sentinela.data.referencia import fontes as referencia

    indice = tmp_path / "data" / "referencia" / "indice.json"
    indice.parent.mkdir(parents=True)
    indice.write_text(json.dumps({"registros": {
        "TSTE3": {"cd_cvm": 9, "classe": "STOCK"},
        "TSTE4": {"cd_cvm": 9, "classe": "STOCK"},
        "TSTU11": {"cd_cvm": 8, "classe": "UNIT", "acoes_por_unit": {"ON": 1, "PN": 2}},
        "XPTO11": {"cd_cvm": None, "classe": "FII"},
    }}), encoding="utf-8")  # fmt: skip
    capturado = {}
    monkeypatch.setattr(
        fechamento, "fontes_padrao", lambda c, **kw: capturado.update(kw) or []
    )
    monkeypatch.setattr(
        referencia, "obter_indice", lambda agora, pasta, *, atualizar: (agora, pasta, atualizar)
    )
    args = argparse.Namespace(
        saida=tmp_path / "saida", brutos=tmp_path / "brutos", indice=indice
    )
    assert (
        cli._fontes_reais(conn, args, D, _as_of(), ["TSTE3", "XPTO11", "ZZZZ3"]) == []
    )
    assert capturado["universo_cvm"] == [8, 9]
    assert capturado["watchlist_cvm"] == [9]
    assert capturado["fila_proventos"].acoes_por_unit == {8: {"ON": 1, "PN": 2}}
    assert (capturado["dia"], capturado["coleta"]) == (D, _as_of())
    assert capturado["obter_indice"]() == (_as_of(), tmp_path / "data", True)
    backfill = capturado["backfill"]
    assert (backfill.de, backfill.ate) == (2026, 2026)
    assert backfill.saida == tmp_path / "saida" / "fechamento" / str(D) / "coleta"
    assert backfill.fontes.agora() == _as_of()
    from cvm_download import baixar_arquivo

    assert backfill.fontes.baixar.func is baixar_arquivo
    assert backfill.fontes.baixar.keywords == {"reaproveitar": False}  # download diário
    assert capturado["provedor_macro"] is backfill.fontes.macro
    sem_indice = argparse.Namespace(
        saida=tmp_path / "s2", brutos=tmp_path / "brutos", indice=tmp_path / "nada.json"
    )
    cli._fontes_reais(conn, sem_indice, D, _as_of(), ["TSTE3"])
    assert (capturado["universo_cvm"], capturado["watchlist_cvm"]) == ([], [])


# --- Formatos do digest, trava e ligações (sobreviventes da mutação) ---------------------------


def _conteudo_completo():
    return digest.montar(
        dia=D,
        estado={"estado": "concluido_com_falhas", "janela": "fora", "retroativo": 1},
        bloqueios=["banco ilegível: x"],
        incidentes=[{"nivel": "incidente", "tipo": "fonte", "origem": "cotahist",
                     "motivo": "atraso", "primeiro_dia": "2026-12-06", "contagem": 2}],
        avisos=[{"tipo": "janela", "origem": "fechamento", "motivo": "às 13h"}],
        saude={"cotahist": {"estado": "falha", "ultima_data_coberta": "2026-12-03",
                            "esperada": "2026-12-07", "atraso": 2, "tolerancia": 1}},
        eventos=[{"ticker": "AAAA3", "lente": "Bazin", "tipo": digest.E5_ENTRA,
                  "dia": "2026-12-08", "versao": "2.0.0", "dy_bruto_12m": 0.063}],
        estados={},
        watchlist=["aaaa3"],
        contagens={"ativos": {"analisados": 1}, "ação": "é"},
        pregao=False,
    )  # fmt: skip


def test_markdown_do_digest_completo():
    assert digest.markdown(_conteudo_completo()) == "\n".join([
        "# Fechamento de 2026-12-08",
        "",
        "Estado: concluido_com_falhas · janela: fora · retroativo: sim",
        "Sem pregão desde o último fechamento.",
        "",
        "## Bloqueios e incidentes",
        "",
        "- BLOQUEIO: banco ilegível: x",
        "- incidente: fonte · cotahist · atraso (desde 2026-12-06, 2 dias, 2 ocorrências)",
        "",
        "## Saúde das fontes",
        "",
        (
            "- cotahist: falha · coberta até 2026-12-03 · esperada 2026-12-07 · atraso 2 "
            "(tolerância 1)"
        ),
        "- aviso: janela · fechamento · às 13h",
        "",
        "## Transições de lente · watchlist",
        "",
        f"- AAAA3 · Bazin · {digest.E5_ENTRA} (dy_bruto_12m: 0.063, versao: 2.0.0)",
        "",
        "## Transições de lente · universo",
        "",
        "- nenhuma",
        "",
        "## Risco da carteira",
        "",
        f"- indisponível: {digest.RISCO_NAO_AVALIADO}",
        "",
        "## Contagens",
        "",
        "```json",
        '{\n "ativos": {\n  "analisados": 1\n },\n "ação": "é"\n}',
        "```",
        "",
    ])  # fmt: skip


@pytest.mark.parametrize(
    ("bloqueios", "incidentes", "nenhum"),
    [([], [], True), (["b"], [], False), ([], ["i"], False)],
)
def test_markdown_nenhum_so_sem_bloqueio_nem_incidente(bloqueios, incidentes, nenhum):
    conteudo = {**_conteudo_completo(), "bloqueios": bloqueios, "incidentes": []}
    if incidentes:
        conteudo["incidentes"] = _conteudo_completo()["incidentes"]
    conteudo["estado"] = {"estado": "concluido", "janela": "dentro", "retroativo": 0}
    texto = digest.markdown(conteudo)
    assert ("## Bloqueios e incidentes\n\n- nenhum\n" in texto) is nenhum
    assert "retroativo: não" in texto


def test_gravar_cria_a_pasta_e_o_json_e_estavel(tmp_path):
    pasta = tmp_path / "a" / "b"
    md, js = digest.gravar(_conteudo_completo(), pasta)
    assert (md, js) == (pasta / f"{D}.md", pasta / f"{D}.json")
    bruto = js.read_bytes().decode("utf-8")
    assert bruto.startswith('{\n "avisos": [\n  {\n   "motivo": "às 13h",')
    assert bruto.endswith("}\n")
    assert '"ação": "é"' in bruto
    assert md.read_bytes().decode("utf-8") == digest.markdown(_conteudo_completo())


def test_trava_devolve_o_nivel_de_isolamento_e_desfaz_no_erro():
    conexao = sqlite3.connect(":memory:")
    nivel = conexao.isolation_level
    with pytest.raises(sqlite3.OperationalError, match="no such table"):
        fechamento._travar(conexao, D, _as_of())
    assert conexao.isolation_level == nivel
    assert conexao.in_transaction is False
    migracoes.aplicar(conexao)
    fechamento._travar(conexao, D, _as_of())
    assert conexao.isolation_level == nivel
    assert conexao.in_transaction is False
    assert conexao.execute(
        "SELECT estado, inicio, fim FROM fechamentos"
    ).fetchall() == [(fechamento.INICIADO, _as_of().isoformat(), None)]


def test_houve_pregao_depois_do_ultimo_fechamento(conn):
    conn.executemany(
        "INSERT INTO fechamentos (dia, estado) VALUES (?, ?)",
        [("2026-12-05", "concluido"), ("2026-12-06", "nao_executado")],
    )
    assert fechamento.houve_pregao(conn, date(2026, 12, 7)) is False
    conn.execute(
        "INSERT INTO precos (data, codigo_negociacao, tipo_mercado, codbdi, abertura_centavos, "
        "maxima_centavos, minima_centavos, media_centavos, fechamento_centavos, "
        "negocios, quantidade, volume_centavos, fator_cotacao, fonte, coleta, hash_sha256) "
        "VALUES ('2026-12-06', 'AAAA3', '010', '02', 1, 1, 1, 1, 1, 1, 1, 1, 1, 'f', 'c', 'h')"
    )
    assert fechamento.houve_pregao(conn, date(2026, 12, 7)) is True
    assert (
        fechamento.houve_pregao(conn, date(2026, 12, 6)) is False
    )  # o pregão de D não conta


def test_e5_pelo_dy_gravado_da_lente_bazin(conn, tmp_path):
    for dia, dy in ((6, 0.059), (7, 0.063), (8, 0.064)):
        bazin = {"versao": "2.0.0", "valor": 1.0, "abstencao": None, "dy_bruto_12m": dy}
        _executar(conn, tmp_path, dia=date(2026, 12, dia),
                  analise={"AAAA3": _resultado({"Bazin": bazin})})  # fmt: skip
    eventos, estados = digest.transicoes(resultados.do_fechamento(conn, date(2026, 12, 7)),
                                         date(2026, 12, 7))  # fmt: skip
    assert [(e["tipo"], e["dy_bruto_12m"]) for e in eventos] == [
        (digest.E5_ENTRA, 0.063)
    ]
    assert estados["AAAA3"]["Bazin"]["alerta_bazin"] is True
    texto = {"versao": "2.0.0", "valor": 1.0, "abstencao": None, "dy_bruto_12m": "6%"}
    _executar(
        conn,
        tmp_path,
        dia=date(2026, 12, 9),
        analise={"AAAA3": _resultado({"Bazin": texto})},
    )
    _, estados = digest.transicoes(resultados.do_fechamento(conn, date(2026, 12, 9)),
                                   date(2026, 12, 9))  # fmt: skip
    assert estados["AAAA3"]["Bazin"]["alerta_bazin"] is None  # DY não numérico suspende


def test_do_fechamento_so_originais_do_fechamento_ate_d(conn):
    proveniencia = {"fonte": "f"}
    for ticker, execucao, dia in (("A", "fechamento:1", D), ("B", "manual", D),
                                  ("C", "fechamento:2", D + timedelta(days=1))):  # fmt: skip
        resultados.gravar(
            conn, ticker=ticker, as_of=dia, metodo="m", versao="1",
            execucao_id=execucao, proveniencia=proveniencia, motivo_abstencao="x",
        )  # fmt: skip
    resultados.gravar_do_fechamento(
        conn, ticker="A", dia=D, metodo="m", versao="1", execucao_id="fechamento:3",
        proveniencia=proveniencia, motivo_abstencao="y",
    )  # fmt: skip
    registros = resultados.do_fechamento(conn, D)
    assert [(r.ticker, r.motivo_abstencao, r.tipo) for r in registros] == [
        ("A", "x", resultados.ORIGINAL)
    ]


def test_versao_do_codigo_chama_o_git_na_raiz(monkeypatch):
    import subprocess
    from pathlib import Path

    from sentinela import cli

    chamadas = []

    def run(argumentos, **kw):
        chamadas.append((argumentos, kw))
        return SimpleNamespace(stdout="abc123\n" if argumentos[1] == "rev-parse" else "")

    monkeypatch.setattr(subprocess, "run", run)
    assert cli._versao_codigo() == "abc123"
    opcoes = {
        "capture_output": True, "text": True, "check": True,
        "cwd": Path(cli.__file__).resolve().parents[1],
    }  # fmt: skip
    assert chamadas == [
        (["git", "rev-parse", "HEAD"], opcoes),
        (["git", "status", "--porcelain", "--untracked-files=normal"], opcoes),
    ]
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(OSError())
    )
    assert cli._versao_codigo() is None


def test_comando_liga_servico_fontes_e_executar(tmp_path, monkeypatch, capsys):
    from sentinela import cli
    from sentinela.services import analyze_asset

    capturado = {}

    class Servico:
        def __init__(self, *motores, hoje):
            capturado["motores"] = [type(m).__name__ if m else None for m in motores]
            capturado["hoje"] = hoje

        def analisar(self, ticker, as_of, **kw):
            capturado["analisar"] = (ticker, as_of, kw)
            return _resultado({"Graham": _graham()})

    def fontes_reais(conn, args, dia, as_of, vigiados):
        capturado["fontes"] = (args.saida, dia, as_of, vigiados)
        return []

    def executar(conn, **kw):
        capturado["executar"] = kw
        capturado["tickers"] = kw["tickers"]()
        kw["analisar"]("TSTE3")
        return fechamento.Execucao(
            dia=D, estado="concluido", saida=fechamento.SAIDA_OK, contagens={"ação": 1},
            saude={}, incidentes=[], avisos=[], bloqueios=[], divergencias=[],
        )  # fmt: skip

    monkeypatch.setattr(analyze_asset, "AnalysisService", Servico)
    monkeypatch.setattr(cli, "_fontes_reais", fontes_reais)
    monkeypatch.setattr(cli, "_versao_codigo", lambda: "v1")
    monkeypatch.setattr(fechamento, "executar", executar)
    vigiados = tmp_path / "w.txt"
    vigiados.write_text("tste3\n", encoding="utf-8")
    banco = tmp_path / "banco.db"
    argumentos = ["fechamento", "--banco", str(banco), "--saida", str(tmp_path),
                  "--watchlist", str(vigiados)]  # fmt: skip
    antes = datetime.now(UTC)
    assert cli.main(argumentos) == 0  # hoje: coleta com o relógio real
    hoje = datetime.now(FUSO).date()
    kw = capturado["executar"]
    as_of = kw["as_of"]
    assert as_of.tzinfo is not None and antes <= as_of <= datetime.now(UTC)
    assert kw["agora"] is as_of
    assert capturado["motores"] == [
        None,
        "ValuationEngine",
        "FIIEngine",
        "TechnicalEngine",
    ]
    assert capturado["hoje"] == hoje
    assert capturado["analisar"] == ("TSTE3", as_of, {
        "use_ai": False, "offline": True, "banco_offline": banco.resolve(),
    })  # fmt: skip
    assert capturado["fontes"] == (tmp_path, hoje, as_of, ["TSTE3"])
    assert (kw["fontes"], kw["saida"], kw["versao_codigo"]) == ([], tmp_path, "v1")
    assert (kw["retroativo"], kw["watchlist"]) == (False, ["TSTE3"])
    assert kw["relogio_fim"]() >= as_of
    assert capturado["tickers"] == ["TSTE3"]  # universo vazio mais a watchlist
    capsys.readouterr()
    del capturado["fontes"]
    retro = datetime(2026, 12, 1, 10, tzinfo=UTC)  # 07h00 em São Paulo
    assert cli.main([*argumentos, "--as-of", retro.isoformat()]) == 0
    kw = capturado["executar"]
    assert (kw["as_of"], kw["retroativo"], kw["fontes"]) == (retro, True, [])
    assert kw["agora"] > retro
    assert "fontes" not in capturado  # o retroativo não coleta
    assert capturado["hoje"] == date(2026, 12, 1)
    saida = capsys.readouterr()
    assert saida.err == "fechamento retroativo: sem coleta, só o banco até D\n"
    assert saida.out == (
        '{"dia": "2026-12-08", "estado": "concluido", "bloqueios": [], '
        '"contagens": {"ação": 1}}\n'
    )


# --- Correções da revisão 1 -------------------------------------------------------------------


def test_terceira_execucao_igual_ao_recalculo_nao_grava_nem_diverge(conn, tmp_path):
    _executar(conn, tmp_path)
    novo = {"AAAA3": _resultado({"Graham": _graham(11.0)})}
    assert _executar(conn, tmp_path, analise=novo).divergencias != []
    terceira = _executar(conn, tmp_path, analise=novo)
    assert terceira.divergencias == []
    assert _linhas(conn) == 2
    assert (
        _executar(conn, tmp_path).divergencias == []
    )  # o original de volta também é igual
    assert _linhas(conn) == 2


def test_fim_pelo_relogio_da_borda_e_janela_pela_execucao(conn, tmp_path):
    inicio = _as_of(hora=13)
    fim = inicio + timedelta(minutes=7)
    execucao = _executar(conn, tmp_path, hora=7, agora=inicio, relogio_fim=lambda: fim,
                         retroativo=True)  # fmt: skip
    linha = conn.execute(
        "SELECT as_of, inicio, fim, janela, retroativo FROM fechamentos"
    )
    assert linha.fetchone() == (_as_of().isoformat(), inicio.isoformat(), fim.isoformat(),
                                "fora", 1)  # fmt: skip
    assert [a["tipo"] for a in execucao.avisos] == ["janela", "retroativo"]
    _executar(conn, tmp_path, dia=D + timedelta(days=1), hora=7)
    assert conn.execute(
        "SELECT inicio = fim, janela FROM fechamentos WHERE dia = ?",
        (str(D + timedelta(days=1)),),
    ).fetchone() == (1, "dentro")


@pytest.mark.parametrize(
    "etapa", ["_sem_estado_final", "_dias_perdidos", "houve_pregao"]
)
def test_erro_do_banco_em_qualquer_etapa_falha_com_bloqueio(
    conn, tmp_path, monkeypatch, etapa
):
    def quebra(*args):
        raise sqlite3.OperationalError("database disk image is malformed")

    monkeypatch.setattr(fechamento, etapa, quebra)
    execucao = _executar(conn, tmp_path)
    assert (execucao.estado, execucao.saida) == (
        fechamento.FALHOU,
        fechamento.SAIDA_BLOQUEIO,
    )
    assert execucao.bloqueios == ["banco ilegível: database disk image is malformed"]
    assert conn.in_transaction is False
    md = (tmp_path / "digest" / f"{D}.md").read_text("utf-8")
    assert md.startswith(f"# Fechamento de {D}\n\nEstado: falhou ·")
    assert "- BLOQUEIO: banco ilegível: database disk image is malformed" in md
    if etapa != "houve_pregao":
        assert conn.execute("SELECT estado FROM fechamentos").fetchone() == (
            fechamento.FALHOU,
        )
        assert _linhas(conn) == 0


def test_lente_malformada_e_falha_do_ativo_sem_linha(conn, tmp_path):
    analise = {
        "AAAA3": _resultado({"Graham": _graham(), "Lynch": {"valor": 1.0}}),
        "BBBB3": _resultado({"Graham": _graham()}),
    }
    execucao = _executar(conn, tmp_path, analise=analise)
    assert execucao.contagens["falhas"] == {"AAAA3": "Lynch: lente sem versão"}
    assert execucao.contagens["ativos"]["falhas"] == 1
    assert [r[0] for r in conn.execute("SELECT ticker FROM resultados_analise")] == [
        "BBBB3"
    ]
    assert execucao.contagens["por_lente"] == {
        "Graham": {"calculadas": 1, "abstidas": {}, "falhas": 0},
        "Lynch": {"calculadas": 0, "abstidas": {}, "falhas": 1},
    }


def test_contagem_por_fonte_carregada_reaproveitada_e_falha(conn, tmp_path):
    def fonte(nome, resumo=None, falha=None):
        def coletar():
            if falha:
                raise OSError(falha)
            return resumo

        return fechamento.Fonte(
            nome, coletar, lambda d: True, lambda c: D, lambda d: d, 1
        )

    fontes = [
        fonte("a", {"inseridas": 3}),
        fonte("b", {"resumo": {"ja_carregado": True}}),
        fonte("c", {"arquivos": [{"ja_carregado": True}]}),
        fonte("d", {"etapa_ja_feita_em_d": "X:2026"}),
        fonte("e", {"resumo": {"ja_carregado": False}, "x": ["ja_carregado"]}),
        fonte("f", falha="x"),
    ]
    execucao = _executar(conn, tmp_path, fontes=fontes)
    assert execucao.contagens["fontes"] == {
        "a": fechamento.CARREGADA, "b": fechamento.REAPROVEITADA, "c": fechamento.REAPROVEITADA,
        "d": fechamento.CARREGADA, "e": fechamento.CARREGADA, "f": fechamento.FALHA,
    }  # fmt: skip


def test_ativo_sem_lentes_sem_motivo(conn, tmp_path):
    execucao = _executar(conn, tmp_path, analise={"AAAA3": _resultado()})
    assert execucao.contagens["sem_lentes"] == {
        "AAAA3": "análise sem lentes e sem motivo"
    }
    erro = SimpleNamespace(raw=None, error="banco offline indisponível")
    execucao = _executar(conn, tmp_path, analise={"AAAA3": erro})
    assert execucao.contagens["sem_lentes"] == {"AAAA3": "banco offline indisponível"}
    assert execucao.contagens["ativos"]["so_abstencoes"] == 1


def test_falha_do_banco_ao_gravar_o_estado(conn, tmp_path):
    conn.execute(
        "CREATE TRIGGER sem_fim BEFORE UPDATE OF fim ON fechamentos "
        "BEGIN SELECT RAISE(ABORT, 'disco cheio'); END"
    )
    execucao = _executar(conn, tmp_path)
    assert (execucao.estado, execucao.saida) == (
        fechamento.FALHOU,
        fechamento.SAIDA_BLOQUEIO,
    )
    assert execucao.bloqueios == ["banco ilegível: disco cheio"]
    assert [(i["tipo"], i["motivo"]) for i in execucao.incidentes] == [
        ("banco", "disco cheio")
    ]
    assert execucao.divergencias == []
    assert conn.in_transaction is False


def test_falha_no_digest_usa_o_estado_conhecido(conn, tmp_path, monkeypatch):
    def quebra(*args):
        raise sqlite3.OperationalError("x")

    monkeypatch.setattr(fechamento, "houve_pregao", quebra)
    execucao = _executar(conn, tmp_path, versao_codigo="v9")
    assert execucao.divergencias == []
    conteudo = json.loads((tmp_path / "digest" / f"{D}.json").read_text("utf-8"))
    assert conteudo["estado"] == {
        "dia": str(D), "estado": fechamento.FALHOU, "as_of": _as_of().isoformat(),
        "janela": "dentro", "retroativo": 0, "versao_codigo": "v9",
    }  # fmt: skip
    assert conteudo["pregao_desde_o_ultimo_fechamento"] is True
    assert conteudo["estados_atuais"] == {}


def test_estado_contagens_e_saude_gravados(conn, tmp_path):
    fonte = _fonte("ação", cobertura=date(2026, 12, 7))
    execucao = _executar(conn, tmp_path, fontes=[fonte], versao_codigo="abc")
    linha = conn.execute(
        "SELECT retroativo, versao_codigo, contagens_json, saude_json FROM fechamentos"
    ).fetchone()
    assert linha[:2] == (0, "abc")
    assert linha[2] == json.dumps(
        execucao.contagens, ensure_ascii=False, sort_keys=True
    )
    assert '"ação"' in linha[2] and '"ação"' in linha[3]
    assert json.loads(linha[3]) == execucao.saude
    assert linha[3].index('"ação"') < linha[3].index('"esperada"')  # chaves ordenadas
    bruto = (tmp_path / "fechamento" / str(D) / "saude.json").read_text("utf-8")
    assert bruto.startswith(
        '{\n "ação": {\n  "atraso": 0,\n  "esperada": "2026-12-07",'
    )
    conteudo = json.loads((tmp_path / "digest" / f"{D}.json").read_text("utf-8"))
    assert conteudo["pregao_desde_o_ultimo_fechamento"] is True


def test_sobreposicao_devolve_o_dia(conn, tmp_path):
    conn.execute(
        "INSERT INTO fechamentos (dia, estado, inicio) VALUES ('2026-12-07', 'iniciado', ?)",
        (_as_of().isoformat(),),
    )
    conn.commit()
    assert _executar(conn, tmp_path).dia == D


def test_contagens_com_varios_ativos(conn, tmp_path):
    analise = {
        "A3": _resultado(
            {"Graham": _graham(), "Bazin": {"versao": "2.0.0", "abstencao": "m"}}
        ),
        "B3": _resultado(
            {"Graham": _graham(), "Bazin": {"versao": "2.0.0", "abstencao": "m"}}
        ),
        "C3": _resultado({"Graham": _graham(abstencao="m")}),
        "D3": _resultado({"Graham": _graham(abstencao="n")}),
        "E3": _resultado(abstencao="sem preço"),
        "F3": _resultado(),
        "G3": RuntimeError("a"),
        "H3": _resultado({"Graham": {"valor": 1}}),
        "I3": _resultado({"Graham": _graham()}),
    }
    execucao = _executar(conn, tmp_path, analise=analise)
    assert execucao.contagens["ativos"] == {
        "analisados": 9, "com_lente_calculada": 3, "so_abstencoes": 4, "falhas": 2,
    }  # fmt: skip
    assert execucao.contagens["por_lente"] == {
        "Bazin": {"calculadas": 0, "abstidas": {"m": 2}, "falhas": 0},
        "Graham": {"calculadas": 3, "abstidas": {"m": 1, "n": 1}, "falhas": 1},
    }  # fmt: skip
    ((proveniencia,),) = conn.execute(
        "SELECT proveniencia_json FROM resultados_analise WHERE ticker = 'I3'"
    ).fetchall()
    assert json.loads(proveniencia) == {
        "fechamento": str(D), "as_of": _as_of().isoformat(), "retroativo": False,
        "fonte_preco": "COTAHIST",
        "data_preco": "2026-12-07",
    }  # fmt: skip


def test_mesmo_motivo_em_outra_lente_ou_versao_grava(conn, tmp_path):
    abstida = {"versao": "2.1.0", "abstencao": "m"}
    _executar(
        conn,
        tmp_path,
        analise={"A3": _resultado({"Graham": abstida, "Lynch": abstida})},
    )
    assert _linhas(conn) == 2
    nova = {"versao": "2.2.0", "abstencao": "m"}
    execucao = _executar(conn, tmp_path, analise={"A3": _resultado({"Graham": nova})})
    assert _linhas(conn) == 3
    assert execucao.divergencias == []


def _provento_com_data(conn, dia):
    conn.execute(
        "INSERT INTO proventos (emissor, linha_sha256, cd_cvm, data_com, linha_json, "
        "fonte, coleta, hash_sha256) VALUES ('e', 'l', '2', ?, '{}', 'f', 'c', 'h')",
        (dia.isoformat(),),
    )


def test_fechamento_com_as_fontes_padrao(conn, tmp_path, monkeypatch):
    """Todas as fontes reais passam pela medição de saúde (cobertura, esperada e atraso)."""
    _provento_com_data(conn, D)
    fontes, _ = _fontes_padrao(conn, monkeypatch, backfill=_Backfill(brutos=tmp_path))
    execucao = _executar(conn, tmp_path, fontes=list(fontes.values()))
    assert set(execucao.saude) == set(fontes)
    esperadas = {nome: r["esperada"] for nome, r in execucao.saude.items()}
    assert esperadas["cotahist"] == esperadas["tesouro"] == "2026-12-07"
    assert esperadas["proventos_watchlist"] == esperadas["referencia"] == str(D)
    assert execucao.saude["proventos_universo"]["estado"] == fechamento.ATRASADA
    assert execucao.saude["proventos_watchlist"]["estado"] == fechamento.OK


# --- Correções da revisão 2 -------------------------------------------------------------------


def _lente_real(instante, valor=10.0):
    """Lente montada pelo contrato real da apresentação (`finalizar` põe o `as_of`)."""
    from sentinela.domain import apresentacao

    resultado = {
        "lentes": {"Graham": {"versao": "2.1.0", "valor": valor, "abstencao": None}}
    }
    dados = {"preco_atual": 9.0, "fonte_preco": "COTAHIST", "data_preco": "2026-12-07"}
    return apresentacao.finalizar(resultado, dados, instante)["lentes"]


def test_reexecucao_com_lente_real_e_outro_instante_e_idempotente(conn, tmp_path):
    """Revisão 2, crítico: a lente real traz o `as_of` do instante; a chave é D."""
    for minuto in (5, 47):
        agora = datetime(2026, 12, 8, 7, minuto, 12, 345678, tzinfo=FUSO)
        execucao = fechamento.executar(
            conn, as_of=agora, agora=agora, tickers=["AAAA3"],
            analisar=lambda t, a=agora: _resultado(_lente_real(a)), saida=tmp_path,
        )  # fmt: skip
        assert (execucao.estado, execucao.divergencias) == (fechamento.CONCLUIDO, [])
    assert _linhas(conn) == 1
    ((resultado_json, proveniencia),) = conn.execute(
        "SELECT resultado_json, proveniencia_json FROM resultados_analise"
    ).fetchall()
    assert "as_of" not in json.loads(resultado_json)
    assert json.loads(resultado_json)["preco"] == 9.0
    assert json.loads(proveniencia)["as_of"] == "2026-12-08T07:05:12.345678-03:00"
    outro = datetime(2026, 12, 8, 8, tzinfo=FUSO)
    execucao = fechamento.executar(
        conn, as_of=outro, agora=outro, tickers=["AAAA3"],
        analisar=lambda t: _resultado(_lente_real(outro, 11.0)), saida=tmp_path,
    )  # fmt: skip
    assert execucao.divergencias == [
        {"ticker": "AAAA3", "lente": "Graham", "versao": "2.1.0"}
    ]


def test_retroativo_sobre_dia_perdido_nao_conta_no_gate(conn, tmp_path):
    """Revisão 2: só o fechamento no próprio dia conta; o retroativo não desfaz a interrupção."""
    pregoes = [date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)]
    _executar(conn, tmp_path, dia=date(2026, 12, 7))
    _executar(conn, tmp_path, dia=date(2026, 12, 9))  # 08/12 vira nao_executado
    assert fechamento._sequencia_dos_pregoes(conn, pregoes) == 1
    _executar(conn, tmp_path, dia=D, retroativo=True)  # o Marcos fecha 08/12 depois
    assert conn.execute("SELECT estado, retroativo, no_prazo FROM fechamentos WHERE dia = ?",
                        (str(D),)).fetchone() == (fechamento.CONCLUIDO, 1, 0)  # fmt: skip
    assert fechamento._sequencia_dos_pregoes(conn, pregoes) == 1
    # reexecução retroativa de um dia já fechado no prazo não tira o dia do gate
    _executar(conn, tmp_path, dia=date(2026, 12, 9), retroativo=True)
    assert fechamento._sequencia_dos_pregoes(conn, pregoes) == 1
    # execução atrasada no mesmo dia (fora da janela, não retroativa) conta
    _executar(conn, tmp_path, dia=date(2026, 12, 10), hora=15)
    assert fechamento._sequencia_dos_pregoes(conn, [*pregoes, date(2026, 12, 10)]) == 2


def test_dia_que_so_falhou_nao_entra_no_prazo(conn, tmp_path, monkeypatch):
    def quebra(*args):
        raise sqlite3.OperationalError("x")

    monkeypatch.setattr(fechamento, "_dias_perdidos", quebra)
    _executar(conn, tmp_path)
    assert conn.execute("SELECT estado, no_prazo FROM fechamentos").fetchone() == (
        fechamento.FALHOU, 0,
    )  # fmt: skip


def test_proveniencia_com_retroativo_e_motivo_da_data_do_preco(conn, tmp_path):
    sem_data = SimpleNamespace(raw={"lentes": {"Graham": _graham()}}, error=None)
    com_motivo = SimpleNamespace(
        raw={"lentes": {"Graham": _graham()}, "motivo_data_preco": "pregão sem data"},
        error=None,
    )
    _executar(conn, tmp_path, analise={"A3": sem_data, "B3": com_motivo,
                                       "C3": _resultado({"Graham": _graham()})},
              retroativo=True)  # fmt: skip
    proveniencias = {
        t: json.loads(p)
        for t, p in conn.execute(
            "SELECT ticker, proveniencia_json FROM resultados_analise"
        )
    }
    assert proveniencias["A3"]["motivo_data_preco"] == "data do preço não informada"
    assert proveniencias["B3"]["motivo_data_preco"] == "pregão sem data"
    assert "motivo_data_preco" not in proveniencias["C3"]
    assert {p["retroativo"] for p in proveniencias.values()} == {True}


@pytest.mark.parametrize(
    ("lente", "problema"),
    [
        ("x", "lente malformada"),
        ({"versao": " "}, "lente sem versão"),
        ({"versao": "1", "abstencao": ""}, "motivo de abstenção vazio"),
        ({"versao": "1", "abstencao": 3}, "motivo de abstenção vazio"),
        (
            {"versao": "1", "valor": float("nan")},
            "resultado não gravável: Out of range float",
        ),
        (
            {"versao": "1", "valor": object()},
            "resultado não gravável: Object of type object",
        ),
    ],
)
def test_lente_que_nao_grava_e_falha_do_ativo(conn, tmp_path, lente, problema):
    analise = {"A3": _resultado({"Bazin": _graham(), "Graham": lente})}
    execucao = _executar(conn, tmp_path, analise=analise)
    assert execucao.contagens["falhas"]["A3"].startswith(f"Graham: {problema}")
    assert _linhas(conn) == 0  # nem a lente boa do mesmo ativo
    assert execucao.estado == fechamento.CONCLUIDO_COM_FALHAS


def test_lente_com_versao_e_motivo_validos_e_gravavel():
    assert (
        fechamento._problema_da_lente(
            {"versao": "1", "abstencao": "m", "x": float("nan")}
        )
        is None
    )
    assert fechamento._problema_da_lente({"versao": "1", "valor": 1.0}) is None
    assert fechamento._problema_da_lente({"versao": "1", "as_of": object()}) is None


def test_erro_que_nao_e_do_banco_deixa_estado_final(conn, tmp_path):
    def universo():
        raise RuntimeError("índice ilegível")

    execucao = fechamento.executar(
        conn, as_of=_as_of(), agora=_as_of(), tickers=universo, analisar=lambda t: None,
        saida=tmp_path,
    )  # fmt: skip
    assert (execucao.estado, execucao.saida) == (
        fechamento.FALHOU,
        fechamento.SAIDA_BLOQUEIO,
    )
    assert execucao.bloqueios == [
        "erro de execução do fechamento: RuntimeError: índice ilegível"
    ]
    assert conn.execute("SELECT estado FROM fechamentos").fetchone() == (
        fechamento.FALHOU,
    )
    assert [i["tipo"] for i in execucao.incidentes] == ["execucao"]
    assert conn.in_transaction is False


def test_saida_ilegivel_vira_bloqueio_com_estado_no_banco(conn, tmp_path):
    arquivo = tmp_path / "ocupado"
    arquivo.write_text("x")
    execucao = _executar(conn, arquivo)  # a pasta de saída é um arquivo
    assert execucao.saida == fechamento.SAIDA_BLOQUEIO
    assert execucao.bloqueios[0].startswith("saída ilegível: ")
    assert len(execucao.bloqueios) == 2  # incidentes e saúde; depois o digest
    assert conn.execute("SELECT estado FROM fechamentos").fetchone() == (
        fechamento.FALHOU,
    )


def test_saude_grava_o_relogio_da_coleta(conn, tmp_path):
    agora = _as_of(hora=8)
    execucao = _executar(
        conn, tmp_path, agora=agora, fontes=[_fonte(cobertura=date(2026, 12, 7))]
    )
    assert execucao.saude["cotahist"]["ultima_coleta_ok"] == agora.isoformat()


def test_fonte_que_ainda_nao_venceu_e_nunca_coletou_nao_abre_incidente(conn, tmp_path):
    execucao = _executar(conn, tmp_path, fontes=[_fonte(vence=False)])
    assert execucao.saude["cotahist"]["estado"] == fechamento.NAO_VENCEU
    assert (execucao.incidentes, execucao.avisos) == ([], [])
    vencida = _executar(
        conn, tmp_path, fontes=[_fonte(vence=False, cobertura=date(2026, 12, 1))]
    )
    assert [i["origem"] for i in vencida.incidentes] == [
        "cotahist"
    ]  # coberta e atrasada


def test_retroativo_sem_coleta_avisa_no_digest(conn, tmp_path):
    _executar(conn, tmp_path, retroativo=True)
    md = (tmp_path / "digest" / f"{D}.md").read_text("utf-8")
    assert "- aviso: retroativo · fechamento · fechamento retroativo sem coleta" in md
    _executar(
        conn, tmp_path, dia=D + timedelta(days=1), retroativo=True, fontes=[_fonte()]
    )
    md = (tmp_path / "digest" / f"{D + timedelta(days=1)}.md").read_text("utf-8")
    assert "retroativo sem coleta" not in md


def test_comando_recusa_instante_futuro_de_hoje(tmp_path, capsys):
    futuro = datetime.now(FUSO) + timedelta(minutes=5)
    assert _cli(tmp_path, "--as-of", futuro.isoformat()) == fechamento.SAIDA_BLOQUEIO
    assert "data futura" in capsys.readouterr().err


# --- Revisão 3 e decisões de 08/12/2026 (D27: xfail estrito antes da correção) ----------------

REV3 = "F4-2 revisão 3, decisão do Marcos de 08/12/2026"


def _preco(conn, dia):
    conn.execute(
        "INSERT INTO precos (data, codigo_negociacao, tipo_mercado, codbdi, abertura_centavos, "
        "maxima_centavos, minima_centavos, media_centavos, fechamento_centavos, "
        "negocios, quantidade, volume_centavos, fator_cotacao, fonte, coleta, hash_sha256) "
        "VALUES (?, 'AAAA3', '010', '02', 1, 1, 1, 1, 1, 1, 1, 1, 1, 'f', 'c', 'h')",
        (str(dia),),
    )


def _fonte_do_dia(conn, monkeypatch, tmp_path, dia, nome, **kw):
    fontes, chamadas = _fontes_padrao(
        conn, monkeypatch, backfill=kw.pop("backfill", None) or _Backfill(brutos=tmp_path),
        dia=dia, **kw,
    )  # fmt: skip
    return fontes[nome], chamadas


def test_proventos_do_universo_em_dois_dias_seguidos(conn, tmp_path, monkeypatch):
    _provento_com_data(conn, date(2026, 12, 7))
    for dia in (date(2026, 12, 7), date(2026, 12, 8)):  # segunda e terça
        fonte, _ = _fonte_do_dia(conn, monkeypatch, tmp_path, dia, "proventos_universo")
        execucao = _executar(conn, tmp_path, dia=dia, fontes=[fonte])
    saude = execucao.saude["proventos_universo"]
    assert (saude["estado"], saude["esperada"], saude["atraso"]) == (
        fechamento.NAO_VENCEU, "2026-12-07", 0,
    )  # fmt: skip
    fontes_avisos = [a for a in execucao.avisos if a["tipo"] != "backup"]  # F4-5
    assert (fontes_avisos, execucao.incidentes) == ([], [])
    assert execucao.contagens["fontes"] == {"proventos_universo": fechamento.NAO_VENCEU}


def test_anbima_em_dois_dias_seguidos(conn, tmp_path, monkeypatch):
    conn.execute(
        "INSERT INTO series_macro VALUES ('anbima_ano', '2026-01-01', NULL, NULL, "
        "'{}', 'f', 'c', 'h')"
    )
    for dia in (date(2026, 12, 1), date(2026, 12, 2)):
        fonte, chamadas = _fonte_do_dia(conn, monkeypatch, tmp_path, dia, "anbima")
        execucao = _executar(conn, tmp_path, dia=dia, fontes=[fonte])
    assert chamadas == []  # no dia 2, com o dia 1º bem-sucedido, não tenta de novo
    saude = execucao.saude["anbima"]
    assert (saude["estado"], saude["esperada"], saude["atraso"]) == (
        fechamento.NAO_VENCEU, "2026-01-01", 0,
    )  # fmt: skip
    fontes_avisos = [a for a in execucao.avisos if a["tipo"] != "backup"]  # F4-5
    assert (fontes_avisos, execucao.incidentes) == ([], [])


def test_anbima_que_falhou_no_dia_1_tenta_nos_dias_seguintes(
    conn, tmp_path, monkeypatch
):
    falha = {"anbima": {"abstencao": "ANBIMA fora"}}
    fonte, _ = _fonte_do_dia(conn, monkeypatch, tmp_path, date(2026, 12, 1), "anbima",
                             resumo=falha)  # fmt: skip
    _executar(conn, tmp_path, dia=date(2026, 12, 1), fontes=[fonte])
    fonte, _ = _fonte_do_dia(conn, monkeypatch, tmp_path, date(2026, 12, 2), "anbima",
                             resumo=falha)  # fmt: skip
    segunda = _executar(conn, tmp_path, dia=date(2026, 12, 2), fontes=[fonte])
    assert segunda.saude["anbima"]["estado"] == fechamento.FALHA  # tentou de novo
    fonte, chamadas = _fonte_do_dia(
        conn, monkeypatch, tmp_path, date(2026, 12, 3), "anbima"
    )
    conn.execute(
        "INSERT INTO series_macro VALUES ('anbima_ano', '2026-01-01', NULL, NULL, "
        "'{}', 'f', 'c', 'h')"
    )
    terceira = _executar(conn, tmp_path, dia=date(2026, 12, 3), fontes=[fonte])
    assert terceira.saude["anbima"]["estado"] == fechamento.OK
    assert len(chamadas) == 1
    fonte, chamadas = _fonte_do_dia(
        conn, monkeypatch, tmp_path, date(2026, 12, 4), "anbima"
    )
    _executar(conn, tmp_path, dia=date(2026, 12, 4), fontes=[fonte])
    assert chamadas == []  # conseguiu no mês: até o próximo dia 1º, não tenta


def test_calendario_com_os_feriados_da_b3(conn, tmp_path, monkeypatch):
    assert fechamento.dia_util_anterior(date(2026, 12, 26)) == date(2026, 12, 23)
    assert fechamento.dia_util_anterior(date(2027, 1, 2)) == date(2026, 12, 30)
    assert fechamento.dias_uteis_de_atraso(date(2026, 12, 28), date(2026, 12, 23)) == 1
    assert fechamento.dias_uteis_de_atraso(date(2026, 12, 30), date(2026, 12, 23)) == 3
    fontes, _ = _fontes_padrao(conn, monkeypatch, dia=date(2026, 12, 26))
    assert fontes["cotahist"].vence(date(2026, 12, 26)) is False  # 25/12 sem pregão
    assert fontes["tesouro"].vence(date(2026, 12, 25)) is False
    assert fontes["tesouro"].vence(date(2026, 12, 28)) is True
    # o dia seguinte a feriado não é atraso: em 03/11, depois do feriado de 02/11
    fonte = _fonte("cotahist", cobertura=date(2026, 10, 30))
    fonte = fechamento.Fonte(
        "cotahist", fonte.coletar, lambda d: True, lambda c: date(2026, 10, 30),
        fechamento.dia_util_anterior, 1, fechamento.dias_uteis_de_atraso,
    )  # fmt: skip
    execucao = _executar(conn, tmp_path, dia=date(2026, 11, 3), fontes=[fonte])
    assert (execucao.saude["cotahist"]["estado"], execucao.avisos) == (
        fechamento.OK,
        [],
    )


def test_cotahist_busca_o_mes_anterior_sem_o_ultimo_pregao(conn, tmp_path, monkeypatch):
    _preco(conn, date(2026, 11, 27))  # 30/11, último pregão de novembro, fora do banco
    backfill = _Backfill(brutos=tmp_path)
    fonte, chamadas = _fonte_do_dia(conn, monkeypatch, tmp_path, date(2026, 12, 2), "cotahist",
                                    backfill=backfill)  # fmt: skip
    # o banco parou antes do último pregão de novembro: é atraso, não lacuna
    assert fechamento._cotahist_lacuna(conn, date(2026, 12, 2)) is None
    fonte.coletar()
    base = "https://bvmf.bmfbovespa.com.br/InstDados/SerHist/"
    assert [c[1] for c in backfill.chamadas] == [
        f"{base}COTAHIST_M112026.ZIP", f"{base}COTAHIST_D01122026.ZIP",
    ]  # fmt: skip
    assert [c[2] for c in chamadas] == [c[1] for c in backfill.chamadas]


def test_cotahist_sem_o_ultimo_pregao_do_mes_anterior_abre_incidente(
    conn, tmp_path, monkeypatch
):
    _preco(conn, date(2026, 11, 27))
    _preco(conn, date(2026, 12, 1))  # o mês novo entrou; 30/11 não
    backfill = _Backfill(falhas={"M112026"}, brutos=tmp_path)
    fonte, _ = _fonte_do_dia(conn, monkeypatch, tmp_path, date(2026, 12, 2), "cotahist",
                             backfill=backfill)  # fmt: skip
    execucao = _executar(conn, tmp_path, dia=date(2026, 12, 2), fontes=[fonte])
    assert execucao.saude["cotahist"]["atraso"] == 0  # o MAX(data) esconde o buraco
    (incidente,) = [i for i in execucao.incidentes if i["origem"] == "cotahist"]
    assert (incidente["tipo"], incidente["nivel"]) == ("lacuna", fechamento.INCIDENTE)
    assert incidente["motivo"] == "último pregão de 2026-11 (2026-11-30) fora do banco"
    assert execucao.estado == fechamento.CONCLUIDO_COM_FALHAS
    _preco(conn, date(2026, 11, 30))
    fonte, _ = _fonte_do_dia(conn, monkeypatch, tmp_path, date(2026, 12, 3), "cotahist")
    seguinte = _executar(conn, tmp_path, dia=date(2026, 12, 3), fontes=[fonte])
    assert "lacuna" not in seguinte.saude["cotahist"]
    # o incidente aberto segue no digest até o Marcos resolver; não é contado de novo
    (aberto,) = [i for i in seguinte.incidentes if i["tipo"] == "lacuna"]
    assert (aberto["contagem"], aberto["ultimo_dia"]) == (1, "2026-12-02")


def test_erro_de_banco_na_analise_offline_e_falha_com_incidente(conn, tmp_path):
    from fii_engine import FIIEngine
    from sentinela.services.analyze_asset import AnalysisService
    from technical_engine import TechnicalEngine
    from valuation_engine import ValuationEngine

    servico = AnalysisService(
        None, ValuationEngine(), FIIEngine(), TechnicalEngine(), hoje=D
    )
    resultado = servico.analisar(
        "TSTE3", _as_of(), use_ai=False, offline=True, banco_offline=tmp_path / "nao.db"
    )
    assert resultado.raw["erro_de_execucao"].startswith("banco offline indisponível")
    execucao = _executar(conn, tmp_path, analise={"TSTE3": resultado})
    assert execucao.contagens["ativos"]["falhas"] == 1
    assert execucao.contagens["falhas"]["TSTE3"].startswith(
        "banco offline indisponível"
    )
    assert execucao.contagens["sem_lentes"] == {}
    assert [i["tipo"] for i in execucao.incidentes] == ["falha_de_execucao"]


def test_fechamento_sem_coleta_nao_conta_no_gate(conn, tmp_path):
    execucao = _executar(conn, tmp_path, sem_coleta=True)
    assert conn.execute("SELECT estado, no_prazo FROM fechamentos").fetchone() == (
        fechamento.CONCLUIDO, 0,
    )  # fmt: skip
    assert [a["tipo"] for a in execucao.avisos] == ["sem_coleta"]
    assert fechamento._sequencia_dos_pregoes(conn, [D]) == 0


def test_comando_sem_coleta_de_hoje_nao_conta_no_gate(tmp_path, capsys):
    assert _cli(tmp_path) == fechamento.SAIDA_OK
    with sqlite3.connect(tmp_path / "banco.db") as banco:
        assert banco.execute(
            "SELECT retroativo, no_prazo FROM fechamentos"
        ).fetchone() == (0, 0)


# --- F4-3a (BUG-4-68): remontagens da CVM divididas só nas análises ---------------------------


def test_comando_divide_as_remontagens_so_depois_da_coleta(
    tmp_path, monkeypatch, capsys
):
    from sentinela import cli
    from sentinela.services import historico
    from sentinela.services.analyze_asset import AnalysisService

    vistas = {"coleta": [], "analise": []}

    def coletar():
        vistas["coleta"].append(historico._REMONTAGENS.get())
        return {}

    fonte = fechamento.Fonte(
        "falsa", coletar, lambda d: True, lambda c: None, lambda d: d, 1
    )
    monkeypatch.setattr(cli, "_fontes_reais", lambda *a, **k: [fonte])
    original = AnalysisService.analisar

    def analisar(self, ticker, as_of=None, **kwargs):
        vistas["analise"].append(historico._REMONTAGENS.get())
        return original(self, ticker, as_of, **kwargs)

    monkeypatch.setattr(AnalysisService, "analisar", analisar)
    vigiados = tmp_path / "watchlist.txt"
    vigiados.write_text("TSTE3\nTSTF3\nTSTG3\n", encoding="utf-8")
    cli.main(
        ["fechamento", "--banco", str(tmp_path / "banco.db"), "--saida",
         str(tmp_path / "saida"), "--watchlist", str(vigiados)]
    )  # fmt: skip
    capsys.readouterr()
    assert vistas["coleta"] == [None]  # o banco da CVM muda na coleta: fora do bloco
    primeira, *demais = vistas["analise"]
    assert isinstance(primeira, dict) and len(demais) == 2
    assert all(memoria is primeira for memoria in demais)
    assert historico._REMONTAGENS.get() is None  # o bloco fecha com o fechamento


def test_comando_sem_analise_nao_abre_o_bloco(tmp_path, monkeypatch, capsys):
    from sentinela.services import historico

    entradas = []
    original = historico.remontagens_compartilhadas

    def contar():
        entradas.append(1)
        return original()

    monkeypatch.setattr(historico, "remontagens_compartilhadas", contar)
    assert _cli(tmp_path, "--as-of", "2026-12-01T07:00:00-03:00") == fechamento.SAIDA_OK
    capsys.readouterr()
    assert (
        entradas == []
    )  # banco vazio e sem watchlist: nenhum ativo, nenhuma remontagem


# --- F4-3: script do Agendador do Windows (scripts/fechamento-wsl.sh) ----------------------

SCRIPT_WSL = Path(__file__).resolve().parents[1] / "scripts" / "fechamento-wsl.sh"


def _rodar_script(tmp_path, codigo=0, *, watchlist=False, python=None, tmpdir=None):
    """Roda o script com um intérprete falso que registra pasta, argumentos e TMPDIR."""
    import os
    import subprocess

    registro = tmp_path / "registro.txt"
    if python is None:
        python = tmp_path / "python-falso"
        python.write_text(
            "#!/bin/sh\n"
            '[ "$3" = backup ] && exit 0\n'  # o lançador chama o backup depois (F4-P07)
            'printf "%s\\n" "$PWD" "$TMPDIR" "$@" > "$REGISTRO"\n'
            "echo 'saída do fechamento'\n"
            "echo 'erro do fechamento' >&2\n"
            f"exit {codigo}\n",
            encoding="utf-8",
        )
        python.chmod(0o755)
    home = tmp_path / "home"
    if watchlist:
        (home / ".config" / "sentinela").mkdir(parents=True)
        (home / ".config" / "sentinela" / "watchlist.txt").write_text("TSTE3\n")
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "REGISTRO": str(registro),
        "SENTINELA_PYTHON": str(python),
        "SENTINELA_LOGS": str(tmp_path / "logs"),
        "SENTINELA_LOGS_BACKUP": str(tmp_path / "logs-backup"),
    }
    if tmpdir is not None:
        env["TMPDIR"] = tmpdir
    antes = set((tmp_path / "logs").glob("fechamento-*.log"))
    feito = subprocess.run(
        ["/bin/sh", str(SCRIPT_WSL)], cwd=tmp_path, env=env, capture_output=True,
        text=True, timeout=30, check=False,
    )  # fmt: skip
    (log,) = set((tmp_path / "logs").glob("fechamento-*.log")) - antes
    linhas = registro.read_text().splitlines() if registro.exists() else []
    return feito.returncode, log.read_text(), linhas


def test_script_wsl_roda_da_raiz_e_registra_o_codigo(tmp_path):
    codigo, log, (pasta, tmpdir, *argumentos) = _rodar_script(tmp_path)
    assert codigo == 0
    assert pasta == str(SCRIPT_WSL.parents[1])  # caminhos relativos do projeto (F4-1)
    assert argumentos == ["-m", "sentinela.cli", "fechamento", "--automatico"]  # sem watchlist local
    assert tmpdir == str(
        tmp_path / "home" / ".cache" / "sentinela-fechamento"
    )  # nunca /tmp
    assert (tmp_path / "home" / ".cache" / "sentinela-fechamento").is_dir()
    linhas = log.splitlines()
    assert linhas[0].startswith("inicio=") and linhas[-2].startswith("fim=")
    assert linhas[-1] == "codigo_saida=0"
    assert "saída do fechamento" in log and "erro do fechamento" in log


@pytest.mark.parametrize(
    "codigo", [fechamento.SAIDA_BLOQUEIO, fechamento.SAIDA_SOBREPOSICAO, 1]
)
def test_script_wsl_devolve_a_falha_ao_agendador(tmp_path, codigo):
    saida, log, _ = _rodar_script(tmp_path, codigo)
    assert saida == codigo
    assert log.splitlines()[-1] == f"codigo_saida={codigo}"


def test_script_wsl_sem_interpretador_falha_com_log(tmp_path):
    saida, log, linhas = _rodar_script(tmp_path, python=tmp_path / "nao-existe")
    assert saida != 0 and linhas == []
    assert log.splitlines()[-1] == f"codigo_saida={saida}"


def test_script_wsl_passa_a_watchlist_local(tmp_path):
    _, _, (_, _, *argumentos) = _rodar_script(tmp_path, watchlist=True)
    arquivo = tmp_path / "home" / ".config" / "sentinela" / "watchlist.txt"
    assert argumentos == [
        "-m",
        "sentinela.cli",
        "fechamento",
        "--automatico",
        "--watchlist",
        str(arquivo),
    ]


def test_script_wsl_respeita_o_tmpdir_dado(tmp_path):
    _, _, (_, tmpdir, *_) = _rodar_script(tmp_path, tmpdir=str(tmp_path / "temp"))
    assert tmpdir == str(tmp_path / "temp")


def test_script_wsl_um_log_por_execucao(tmp_path):
    _rodar_script(tmp_path)
    _rodar_script(tmp_path, 2)
    logs = sorted((tmp_path / "logs").glob("fechamento-*.log"))
    assert len(logs) == 2
    assert {log.read_text().splitlines()[-1] for log in logs} == {
        "codigo_saida=0", "codigo_saida=2"
    }  # fmt: skip


def test_script_wsl_falha_de_infraestrutura_tem_codigo_proprio(tmp_path):
    """Sem pasta de log, o script sai com 4, nunca com o 2 do bloqueio (revisão do F4-3)."""
    import os
    import subprocess

    ocupado = tmp_path / "arquivo"
    ocupado.write_text("não é pasta")
    feito = subprocess.run(
        ["/bin/sh", str(SCRIPT_WSL)], cwd=tmp_path, check=False, timeout=30,
        env={"PATH": os.environ["PATH"], "HOME": str(tmp_path),
             "SENTINELA_PYTHON": "/bin/true", "SENTINELA_LOGS": str(ocupado / "logs")},
        capture_output=True, text=True,
    )  # fmt: skip
    assert feito.returncode == 4


def test_script_wsl_log_sem_escrita_tem_codigo_proprio(tmp_path):
    """Pasta de log sem escrita: sai com 4, não com o 2 do bloqueio (revisão 2 do F4-3)."""
    import os
    import subprocess

    logs = tmp_path / "logs"
    logs.mkdir()
    logs.chmod(0o555)
    try:
        feito = subprocess.run(
            ["/bin/sh", str(SCRIPT_WSL)], cwd=tmp_path, check=False, timeout=30,
            env={"PATH": os.environ["PATH"], "HOME": str(tmp_path),
                 "SENTINELA_PYTHON": "/bin/true", "SENTINELA_LOGS": str(logs)},
            capture_output=True, text=True,
        )  # fmt: skip
    finally:
        logs.chmod(0o755)
    assert feito.returncode == 4
