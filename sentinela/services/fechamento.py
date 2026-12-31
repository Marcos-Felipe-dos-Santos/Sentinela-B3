"""Fechamento diário (F4-2; ficha `docs/metodologia/fechamento.md`, aprovada em 07/12/2026).

Um fechamento por dia civil D, nesta ordem (ficha §1): coleta das fontes que vencem em D,
análise do universo em D mais a watchlist pelo produtor histórico (o caminho `--offline` do
F4-1, sem fonte corrente nem pares), gravação idempotente por (ticker, lente, versão, D) e as
saídas: estado do job no banco, relatório de saúde, incidentes e o digest local.

O `as_of` é capturado uma vez na borda e repassado a todas as etapas; nada aqui lê o relógio.
O job registra incidentes e não corrige nada: não refaz carga com outro parâmetro, não troca de
fonte e não apaga linha (decisão de 07/12/2026). Uma fonte que falha não bloqueia as outras nem
a análise.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import tempfile
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from functools import cache, wraps
from pathlib import Path
from time import monotonic, monotonic_ns, sleep
from typing import TYPE_CHECKING, Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from sentinela.data.proventos_b3 import _feriados_do_listado
from sentinela.data.store import resultados
from sentinela.reports import digest
from sentinela.services import plausibilidade

if TYPE_CHECKING:
    from sentinela.services.proventos_semanais import Fila

FUSO = ZoneInfo("America/Sao_Paulo")
JANELA = (time(6, 0), time(10, 0))  # ficha §3 (decisão de 08/12/2026: até 10h00)
INICIADO = "iniciado"
CONCLUIDO = "concluido"
CONCLUIDO_COM_FALHAS = "concluido_com_falhas"
FALHOU = "falhou"
NAO_EXECUTADO = "nao_executado"
INTERROMPIDO = "interrompido"
ESTADOS_DO_GATE = frozenset({CONCLUIDO, CONCLUIDO_COM_FALHAS})
ESTADOS_APTOS_BACKUP = frozenset({CONCLUIDO, CONCLUIDO_COM_FALHAS})

SAIDA_OK = 0
SAIDA_BLOQUEIO = 2
SAIDA_SOBREPOSICAO = 3

OK = "ok"
ATRASADA = "atrasada"
FALHA = "falha"
NAO_VENCEU = "nao_venceu"
# contagem por fonte (ficha §4), além de atrasada e falha
CARREGADA = "carregada"
REAPROVEITADA = "reaproveitada_pelo_hash"

AVISO = "aviso"
INCIDENTE = "incidente"
BLOQUEIO = "bloqueio"

MOTIVO_SOBREPOSICAO = "outro fechamento em andamento (trava do banco)"
MOTIVO_COLETA_PRESA = "coleta de proventos em andamento além do prazo de espera"
# D15 de 18/12/2026 (noite): 45 min, mais que o limite de 40 min da tarefa de coleta (D14),
# que tem orçamento de 1500 s mais o último complemento de até 120 s (D9, D11).
ESPERA_DA_COLETA = 2700


@dataclass(frozen=True)
class Fonte:
    """Uma fonte do fechamento (ficha §2): quando vence, como coleta e o que o banco cobre.

    `coletar()` carrega no banco e devolve um resumo, ou levanta com o motivo. `cobertura(conn)`
    é a última data que o banco cobre (`None` sem dado). `esperada(dia)` é a última publicação
    esperada até D, e `atraso(esperada, cobertura)` conta o atraso na unidade da tolerância.
    `lacuna(conn, dia)`, quando há, aponta o buraco que a cobertura máxima esconde (o motivo
    vira incidente, revisão 3 do F4-2).
    """

    nome: str
    coletar: Callable[[], Mapping]
    vence: Callable[[date], bool]
    cobertura: Callable[[sqlite3.Connection], date | None]
    esperada: Callable[[date], date]
    tolerancia: int
    atraso: Callable[[date, date | None], int | None] = field(
        default=lambda esperada, cobertura: (
            None if cobertura is None else max((esperada - cobertura).days, 0)
        )
    )
    lacuna: Callable[[sqlite3.Connection, date], str | None] | None = None
    medir_pela_coleta: bool = False
    cobertura_emissores: Callable[[date], tuple[int, int, str | None]] | None = None
    # Rejeição definitiva recente também conta na cobertura (D5 de 17/12/2026).
    rejeitados_emissores: Callable[[date], tuple[int, str | None]] | None = None
    # Últimas confirmação e rejeição dos emissores da fonte, também fora do universo (BUG-4-107).
    ultimas_respostas: Callable[[], tuple[str | None, str | None]] | None = None
    # Rodadas recentes com mais de 80% de rejeições entre as respostas definitivas (D6).
    rodadas_rejeitadas: Callable[[], list[dict]] | None = None


@dataclass
class Execucao:
    """O que o fechamento de D produziu; `saida` é o código para o agendador (F4-3)."""

    dia: date
    estado: str
    saida: int
    contagens: dict = field(default_factory=dict)
    saude: dict = field(default_factory=dict)
    incidentes: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    bloqueios: list = field(default_factory=list)
    divergencias: list = field(default_factory=list)


def dia_local(instante: datetime) -> date:
    if instante.utcoffset() is None:
        raise ValueError("o instante do fechamento exige fuso horário")
    return instante.astimezone(FUSO).date()


def dentro_da_janela(instante: datetime) -> bool:
    """De 06h00 (inclusive) a 10h00 (exclusive), no horário de São Paulo (ficha §3)."""
    hora = instante.astimezone(FUSO).time()
    return JANELA[0] <= hora < JANELA[1]


@cache
def _feriados(ano: int) -> frozenset[date]:
    return frozenset(_feriados_do_listado(ano))


def eh_pregao(dia: date) -> bool:
    """Dia de semana fora dos feriados da B3 (DD-109; decisão do Marcos de 08/12/2026)."""
    return dia.weekday() < 5 and dia not in _feriados(dia.year)


def dia_util_anterior(dia: date) -> date:
    """O último pregão antes de D: o dia seguinte a feriado não vira atraso."""
    anterior = dia - timedelta(days=1)
    while not eh_pregao(anterior):
        anterior -= timedelta(days=1)
    return anterior


def dias_uteis_de_atraso(esperada: date, cobertura: date | None) -> int | None:
    """Pregões de `cobertura` (exclusive) até `esperada` (inclusive); 0 se em dia."""
    if cobertura is None:
        return None
    atraso, dia = 0, cobertura
    while dia < esperada:
        dia += timedelta(days=1)
        if eh_pregao(dia):
            atraso += 1
    return atraso


def ultima_segunda(dia: date) -> date:
    """A segunda-feira mais recente até D, inclusive (cadência semanal)."""
    return dia - timedelta(days=dia.weekday())


def primeiro_do_mes(dia: date) -> date:
    """O dia 1º do mês de D (cadência mensal)."""
    return dia.replace(day=1)


def ultimo_pregao_do_mes(ano: int, mes: int) -> date:
    proximo = date(ano + mes // 12, mes % 12 + 1, 1)
    return dia_util_anterior(proximo)


# --- Estado do job, trava e dias perdidos ----------------------------------------------------


def _iso(instante: datetime) -> str:
    return instante.isoformat()


def _registrar_sobreposicao(
    conn: sqlite3.Connection, dia: date, agora: datetime, motivo: str = MOTIVO_SOBREPOSICAO,
) -> None:
    conn.execute(
        "INSERT INTO fechamento_tentativas (dia, instante, motivo) VALUES (?, ?, ?)",
        (dia.isoformat(), _iso(agora), motivo),
    )


@contextmanager
def trava_da_coleta(banco: Path | str, espera: int = 0) -> Iterator[bool]:
    """Exclusão entre a coleta separada de proventos e o fechamento (BUG-4-99).

    Entrega `True` com a trava obtida, ou `False` se ela seguir ocupada depois de `espera`
    segundos. A coleta não espera; o fechamento espera, para não perder o dia.
    """
    import fcntl

    with open(f"{banco}.proventos.lock", "ab") as arquivo:
        limite = monotonic() + espera if espera else None
        while True:
            try:
                fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                if limite is None or monotonic() >= limite:
                    yield False
                    return
                sleep(1)
            else:
                yield True
                return


def _executar_com_trava(
    executar: Callable[..., Execucao],
    conn: sqlite3.Connection,
    as_of: datetime,
    agora: datetime,
    opcoes: dict[str, Any],
) -> Execucao:
    import fcntl

    _, _, banco = conn.execute("PRAGMA database_list").fetchone()
    if not banco:  # O banco em memória já é privado da conexão.
        return executar(conn, as_of=as_of, agora=agora, **opcoes)
    # Fechar um descritor para o próprio banco pode liberar as travas POSIX do SQLite.
    with open(f"{banco}.fechamento.lock", "ab") as arquivo:
        try:
            fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            dia = dia_local(as_of)
            with conn:
                _registrar_sobreposicao(conn, dia, agora)
            return Execucao(dia=dia, estado=INICIADO, saida=SAIDA_SOBREPOSICAO)
        with trava_da_coleta(banco, ESPERA_DA_COLETA) as livre:
            if livre:
                return executar(conn, as_of=as_of, agora=agora, **opcoes)
            dia = dia_local(as_of)
            with conn:
                _registrar_sobreposicao(conn, dia, agora, MOTIVO_COLETA_PRESA)
            return Execucao(dia=dia, estado=INICIADO, saida=SAIDA_SOBREPOSICAO)


def _exclusivo(executar: Callable[..., Execucao]) -> Callable[..., Execucao]:
    """Serializa o fechamento por banco durante toda a execução."""
    @wraps(executar)
    def protegido(
        conn: sqlite3.Connection, *, as_of: datetime, agora: datetime, **opcoes: Any,
    ) -> Execucao:
        return _executar_com_trava(executar, conn, as_of, agora, opcoes)

    return protegido


def _travar(conn: sqlite3.Connection, dia: date, agora: datetime) -> None:
    """Inicia ou reinicia D depois de obter a exclusão do processo."""
    with conn:
        conn.execute(
            "INSERT INTO fechamentos (dia, estado, inicio) VALUES (?, ?, ?) "
            "ON CONFLICT (dia) DO UPDATE SET estado = excluded.estado, "
            "inicio = excluded.inicio, fim = NULL",
            (dia.isoformat(), INICIADO, _iso(agora)),
        )


def _sem_estado_final(conn: sqlite3.Connection, dia: date) -> list[str]:
    """Em exclusão, toda linha iniciada de dia anterior é órfã."""
    return [
        d
        for (d,) in conn.execute(
            "SELECT dia FROM fechamentos WHERE estado = ? AND dia < ? ORDER BY dia",
            (INICIADO, dia.isoformat()),
        )
    ]


def _interrupcoes(conn: sqlite3.Connection, dia: date, agora: datetime) -> list[dict]:
    """Finaliza órfãos sob a trava do processo e preserva os incidentes no banco."""
    perdidos = _sem_estado_final(conn, dia)
    with conn:
        conn.executemany(
            "UPDATE fechamentos SET estado = ?, fim = ?, no_prazo = 0 WHERE dia = ? AND estado = ?",
            [(INTERROMPIDO, _iso(agora), perdido, INICIADO) for perdido in perdidos],
        )
        conn.executemany(
            "INSERT OR IGNORE INTO fechamento_interrupcoes (dia, detectado_em) VALUES (?, ?)",
            [(perdido, _iso(agora)) for perdido in perdidos],
        )
    return [
        {
            "nivel": INCIDENTE, "tipo": INTERROMPIDO, "origem": origem,
            "motivo": "fechamento interrompido sem processo ativo",
            "dia_ocorrencia": dia_local(datetime.fromisoformat(detectado)).isoformat(),
        }
        for origem, detectado in conn.execute(
            "SELECT dia, detectado_em FROM fechamento_interrupcoes WHERE dia < ? ORDER BY dia",
            (dia.isoformat(),),
        )
    ]


def _dias_perdidos(conn: sqlite3.Connection, dia: date) -> list[date]:
    """Dias entre o último fechamento registrado e D sem linha: viram `nao_executado`.

    Sem fechamento anterior, não há dia perdido (o primeiro fechamento não cria passado).
    """
    (ultimo,) = conn.execute(
        "SELECT MAX(dia) FROM fechamentos WHERE dia < ?", (dia.isoformat(),)
    ).fetchone()
    if ultimo is None:
        return []
    perdidos, atual = [], date.fromisoformat(ultimo) + timedelta(days=1)
    while atual < dia:
        perdidos.append(atual)
        atual += timedelta(days=1)
    with conn:
        conn.executemany(
            "INSERT OR IGNORE INTO fechamentos (dia, estado) VALUES (?, ?)",
            [(d.isoformat(), NAO_EXECUTADO) for d in perdidos],
        )
    return perdidos


def _dias_seguidos_sem_fechamento(conn: sqlite3.Connection, dia: date) -> int:
    """Quantos dias imediatamente antes de D estão como `nao_executado`."""
    seguidos, atual = 0, dia - timedelta(days=1)
    while True:
        linha = conn.execute(
            "SELECT estado FROM fechamentos WHERE dia = ?", (atual.isoformat(),)
        ).fetchone()
        if linha is None or linha[0] != NAO_EXECUTADO:
            return seguidos
        seguidos += 1
        atual -= timedelta(days=1)


def houve_pregao(conn: sqlite3.Connection, dia: date) -> bool:
    """Algum pregão no COTAHIST do banco desde o dia do último fechamento até antes de D.

    O fechamento roda antes da abertura, então o pregão do próprio dia do fechamento anterior
    conta. Sem fechamento anterior, `True`.
    """
    (anterior,) = conn.execute(
        "SELECT MAX(dia) FROM fechamentos WHERE dia < ? AND estado != ?",
        (dia.isoformat(), NAO_EXECUTADO),
    ).fetchone()
    if anterior is None:
        return True
    linha = conn.execute(
        "SELECT 1 FROM precos WHERE data >= ? AND data < ? LIMIT 1",
        (anterior, dia.isoformat()),
    ).fetchone()
    return linha is not None


REGISTRO_PILOTO = Path(__file__).resolve().parents[2] / "docs/loop/auditorias/piloto-bloco2.json"


def _git_piloto(*argumentos: str) -> str:
    return subprocess.run(
        ["git", *argumentos], cwd=REGISTRO_PILOTO.parents[3],
        capture_output=True, text=True, check=True,
    ).stdout.strip()


def sequencia_do_gate(
    conn: sqlite3.Connection, pregoes: Sequence[date], *,
    registro_piloto: Path = REGISTRO_PILOTO,
) -> int:
    """Conta pregões a partir da primeira conclusão automática após o aceite."""
    try:
        registro = json.loads(registro_piloto.read_text(encoding="utf-8"))
        inicio = date.fromisoformat(registro["data"])
        versao, aceite = registro["versao"], registro["aceite"]
        if not all(re.fullmatch(r"[0-9a-f]{40}", sha) for sha in (versao, aceite)):
            return 0
        aceito_em = datetime.fromtimestamp(int(_git_piloto("show", "-s", "--format=%ct", aceite)), UTC)
        primeiro = None
        for dia, sha, valor in conn.execute(
            "SELECT f.dia, a.key, a.value FROM fechamentos f, "
            "json_each(f.contagens_json, '$.conclusoes_automaticas') a WHERE a.type = 'text'"
        ):
            conclusao = datetime.fromisoformat(valor)
            if conclusao <= aceito_em or not re.fullmatch(r"[0-9a-f]{40}", sha):
                continue
            try:
                _git_piloto("merge-base", "--is-ancestor", aceite, sha)
            except subprocess.CalledProcessError:
                continue
            candidato = (conclusao, dia, sha)
            if primeiro is None or candidato < primeiro:
                primeiro = candidato
    except (OSError, ValueError, TypeError, KeyError, OverflowError, subprocess.CalledProcessError):
        return 0
    if primeiro is None or primeiro[1:] != (inicio.isoformat(), versao):
        return 0
    return _sequencia_dos_pregoes(conn, [p for p in pregoes if p >= inicio])


def _sequencia_dos_pregoes(conn: sqlite3.Connection, pregoes: Sequence[date]) -> int:
    """Pregões consecutivos, do mais recente para trás, com fechamento concluído (F4-9).

    Decisão de 07/12/2026: a execução atrasada no mesmo dia conta; um pregão sem nenhum
    fechamento (`nao_executado` ou sem linha) interrompe a sequência, e o retroativo feito
    depois não desfaz a interrupção. Conta o dia com `no_prazo` (um fechamento não
    retroativo concluído em D), desde que o estado final ainda seja elegível. Um dia sem
    pregão interrompe se a execução falhou e a coleta do pregão anterior ficou sem prova.
    """
    aptos = {
        dia for dia, estado, no_prazo in conn.execute(
            "SELECT dia, estado, no_prazo FROM fechamentos"
        ) if estado in ESTADOS_DO_GATE and no_prazo == 1
    }
    dias = sorted(set(pregoes), reverse=True)
    if not dias:
        return 0
    seguinte = dias[0] + timedelta(days=1)
    while not eh_pregao(seguinte):
        seguinte += timedelta(days=1)
    sequencia = 0
    for pregao in dias:
        if pregao != dia_util_anterior(seguinte):
            break
        if pregao.isoformat() not in aptos:
            break
        if _falha_sem_pregao(conn, pregao, seguinte):
            break
        sequencia += 1
        seguinte = pregao
    return sequencia


def _falha_sem_pregao(conn: sqlite3.Connection, anterior: date, seguinte: date) -> bool:
    falhas = conn.execute(
        "SELECT dia, COALESCE(fim, inicio) FROM fechamentos "
        "WHERE dia > ? AND dia < ? AND estado IN (?, ?)",
        (anterior.isoformat(), seguinte.isoformat(), FALHOU, INICIADO),
    )
    for dia, instante in falhas:
        data = date.fromisoformat(dia)
        if eh_pregao(data):
            continue
        cobertura = conn.execute(
            "SELECT 1 FROM precos WHERE data = ? AND julianday(coleta) <= julianday(?) LIMIT 1",
            (dia_util_anterior(data).isoformat(), instante),
        ).fetchone()
        if cobertura is None:
            return True
    return False


# --- Coleta e saúde --------------------------------------------------------------------------


def _ultimas_coletas_ok(conn: sqlite3.Connection, dia: date) -> dict[str, str]:
    """A última coleta bem-sucedida de cada fonte nos fechamentos antes de D."""
    ultimas: dict[str, str] = {}
    for (saude_json,) in conn.execute(
        "SELECT saude_json FROM fechamentos WHERE dia < ? ORDER BY dia",
        (dia.isoformat(),),
    ):
        for nome, registro in json.loads(saude_json).items():
            if registro.get("ultima_coleta_ok"):
                ultimas[nome] = registro["ultima_coleta_ok"]
    return ultimas


def coletar_e_medir(
    conn: sqlite3.Connection, fontes: Iterable[Fonte], dia: date, coleta: datetime,
    *, tempos_ns: dict[str, int] | None = None,
) -> tuple[dict, list[dict]]:
    """Coleta o que vence em D e mede a saúde de cada fonte (ficha §2 e §4).

    Estado `falha` quando a coleta de D levantou; senão `ok` ou `atrasada` pelo atraso da
    cobertura contra a publicação esperada ou da última consulta bem-sucedida para as
    fontes que medem a coleta. Uma etapa pulada pelo checkpoint não renova essa data.
    Atraso além do tolerado abre incidente; dentro
    dele, ou falha dentro dele, é aviso. Fonte que ainda não venceu e nunca foi coletada
    (sem cobertura) não abre nada: ainda não há o que esperar dela. `coleta` é o relógio
    de aquisição da borda, gravado como última coleta ok.
    """
    anteriores = _ultimas_coletas_ok(conn, dia)
    (saude_do_dia,) = conn.execute(
        "SELECT COALESCE((SELECT saude_json FROM fechamentos WHERE dia = ?), '{}')",
        (dia.isoformat(),),
    ).fetchone()
    saude_do_dia = json.loads(saude_do_dia)
    saude: dict[str, dict] = {}
    ocorrencias: list[dict] = []
    for fonte in fontes:
        ultima = anteriores.get(fonte.nome)
        if fonte.medir_pela_coleta:
            mesma_data = saude_do_dia.get(fonte.nome, {}).get("ultima_coleta_ok")
            if mesma_data and datetime.fromisoformat(mesma_data) <= coleta:
                ultima = mesma_data
        registro: dict[str, Any] = {"ultima_coleta_ok": ultima}
        estado = NAO_VENCEU
        if fonte.vence(dia):
            inicio = monotonic_ns()
            try:
                registro["resumo"] = dict(fonte.coletar())
                conn.commit()
            except Exception as erro:
                conn.rollback()
                if isinstance(erro, sqlite3.Error) and (
                    fonte.cobertura_emissores is not None or fonte.nome == "proventos_watchlist"
                ):
                    raise
                estado = FALHA
                registro["motivo"] = f"{type(erro).__name__}: {erro}"
            else:
                if not fonte.medir_pela_coleta or "etapa_ja_feita_em_d" not in registro["resumo"]:
                    estado = OK
                    registro["ultima_coleta_ok"] = _iso(coleta)
            finally:
                if tempos_ns is not None:
                    tempos_ns[fonte.nome] = monotonic_ns() - inicio
        cobertura = fonte.cobertura(conn)
        if fonte.cobertura_emissores is not None:
            ocorrencias.extend(_saude_proventos(fonte, dia, registro, cobertura))
            saude[fonte.nome] = registro
            continue
        if estado == OK and cobertura is None and not fonte.medir_pela_coleta:
            estado = FALHA
            registro["motivo"] = "coleta sem data de cobertura comprovada"
            registro["ultima_coleta_ok"] = anteriores.get(fonte.nome)
        esperada = fonte.esperada(dia)
        referencia = cobertura
        if fonte.medir_pela_coleta:
            instante = registro["ultima_coleta_ok"]
            referencia = dia_local(datetime.fromisoformat(instante)) if instante else None
        atraso = fonte.atraso(esperada, referencia)
        if estado != FALHA and (atraso or (fonte.medir_pela_coleta and referencia is None)):
            estado = ATRASADA
        registro |= {
            "estado": estado,
            "ultima_data_coberta": None if cobertura is None else cobertura.isoformat(),
            "esperada": esperada.isoformat(),
            "atraso": atraso,
            "tolerancia": fonte.tolerancia,
        }
        saude[fonte.nome] = registro
        lacuna = fonte.lacuna(conn, dia) if fonte.lacuna is not None else None
        if lacuna is not None:
            registro["lacuna"] = lacuna
            ocorrencias.append(
                {
                    "nivel": INCIDENTE,
                    "tipo": "lacuna",
                    "origem": fonte.nome,
                    "motivo": lacuna,
                }
            )
        if estado == NAO_VENCEU and atraso is None:
            continue
        if atraso is None or atraso > fonte.tolerancia:
            motivo = (
                ("sem coleta bem-sucedida registrada" if fonte.medir_pela_coleta
                 else "sem cobertura no banco")
                if atraso is None
                else f"atraso de {atraso} além do tolerado ({fonte.tolerancia})"
            )
            if estado == FALHA:
                motivo += f"; coleta falhou: {registro['motivo']}"
            ocorrencias.append(
                {
                    "nivel": INCIDENTE,
                    "tipo": "fonte",
                    "origem": fonte.nome,
                    "motivo": motivo,
                }
            )
        elif estado in (FALHA, ATRASADA):
            motivo = registro.get("motivo") or f"atraso de {atraso} dentro do tolerado"
            ocorrencias.append(
                {
                    "nivel": AVISO,
                    "tipo": "fonte",
                    "origem": fonte.nome,
                    "motivo": motivo,
                }
            )
    universo = saude.get("proventos_universo", {})
    watchlist = saude.get("proventos_watchlist", {})
    if watchlist.get("estado") == FALHA and universo.get("resumo", {}).get("cobertura_pct", -1) >= 75:
        for ocorrencia in ocorrencias:
            if ocorrencia["tipo"] == "fonte" and ocorrencia["origem"] == "proventos_watchlist":
                ocorrencia["nivel"] = AVISO
    return saude, ocorrencias


def _saude_proventos(
    fonte: Fonte, dia: date, registro: dict, cobertura: date | None,
) -> list[dict]:
    medir = fonte.cobertura_emissores
    assert medir is not None
    confirmados, total, ultima = medir(dia)
    rejeitados = 0
    resumo = registro.setdefault("resumo", {})
    if fonte.rejeitados_emissores is not None:
        rejeitados, _ = fonte.rejeitados_emissores(dia)
        resumo["rejeitados_recentes"] = rejeitados
    pct = 100 * (confirmados + rejeitados) / total if total else 0
    resumo.update(confirmados_recentes=confirmados, emissores=total, cobertura_pct=pct)
    nivel = None
    estado = OK
    if pct < 75:
        nivel, estado = INCIDENTE, FALHA
    elif pct < 90:
        nivel, estado = AVISO, ATRASADA
    detalhe = registro.get("motivo")
    if resumo.get("falhas"):
        detalhe = f"{len(resumo['falhas'])} emissores com falha de coleta"
    divisao = f" e {rejeitados}/{total} rejeitados" if rejeitados else ""
    motivo = (
        f"{confirmados}/{total} emissores confirmados{divisao} nos últimos "
        f"{fonte.tolerancia} dias"
    )
    if detalhe:
        motivo = f"{motivo}. {detalhe}"
        nivel = nivel or AVISO
    em_massa = fonte.rodadas_rejeitadas() if fonte.rodadas_rejeitadas else []
    if em_massa:  # D6: só o aviso; a cobertura e o estado ficam como a D5 os calcula
        from sentinela.services.proventos_semanais import aviso_da_rodada

        resumo["rodadas_com_rejeicao_em_massa"] = em_massa
        avisos = "; ".join(aviso_da_rodada(rodada) for rodada in em_massa)
        motivo = f"{motivo}. Rejeição em massa: {avisos}"
        nivel = nivel or AVISO
    registro.update(
        estado=estado, ultima_coleta_ok=ultima, esperada=dia.isoformat(), atraso=None,
        ultima_data_coberta=cobertura.isoformat() if cobertura else None, tolerancia=fonte.tolerancia,
    )
    if nivel is None:
        return []
    registro["motivo"] = motivo
    return [{"nivel": nivel, "tipo": "fonte", "origem": fonte.nome, "motivo": motivo}]


# --- Análise e gravação ----------------------------------------------------------------------

# Campos da lente que dependem do instante da execução, não de D: ficam na proveniência
# (`as_of`) e fora do resultado gravado, para a reexecução de D ser idempotente.
CAMPOS_DO_INSTANTE = ("as_of",)


def _sem_instante(lente: Mapping) -> dict:
    return {k: v for k, v in lente.items() if k not in CAMPOS_DO_INSTANTE}


def _problema_da_lente(lente: Any) -> str | None:
    """O que impede gravar a lente; conferido antes da primeira gravação do ativo."""
    if not isinstance(lente, Mapping):
        return "lente malformada"
    versao = lente.get("versao")
    if not isinstance(versao, str) or not versao.strip():
        return "lente sem versão"
    motivo = lente.get("abstencao")
    if motivo is not None and (not isinstance(motivo, str) or not motivo.strip()):
        return "motivo de abstenção vazio"
    if motivo is None:
        try:
            json.dumps(_sem_instante(lente), allow_nan=False, sort_keys=True)
        except (TypeError, ValueError) as erro:
            return f"resultado não gravável: {erro}"
    return None


def _contagens_anteriores(conn: sqlite3.Connection, dia: date) -> dict:
    """As contagens do último fechamento válido antes de D; sem nenhum, vazio."""
    linha = conn.execute(
        "SELECT contagens_json FROM fechamentos WHERE dia < ? AND estado IN (?, ?) "
        "ORDER BY dia DESC LIMIT 1",
        (dia.isoformat(), CONCLUIDO, CONCLUIDO_COM_FALHAS),
    ).fetchone()
    return json.loads(linha[0]) if linha else {}


def _contagem_da_lente(por_lente: dict, nome: str) -> dict:
    return por_lente.setdefault(nome, {"calculadas": 0, "abstidas": {}, "falhas": 0})


def analisar_e_gravar(
    conn: sqlite3.Connection,
    tickers: Sequence[str],
    analisar: Callable[[str], Any],
    dia: date,
    as_of: datetime,
    retroativo: bool = False,
    *, tempos_ns: list[int] | None = None,
) -> tuple[dict, list[dict]]:
    """Analisa cada ticker e grava por (ticker, lente, versão, D); devolve contagens e divergências.

    `analisar(ticker)` devolve o `AnalysisResult` do produtor histórico em D. Exceção da
    análise ou lente malformada (conferida antes de gravar) vira falha do ativo (ficha §4:
    erro de execução, não motivo de dado); erro do banco sobe (banco ilegível). Cada ativo cai em
    uma das três contagens, então a diferença para o universo sempre tem motivo. Ativo sem
    nenhuma lente não grava linha (a tabela é de lentes): o motivo fica nas contagens.
    """
    execucao_id = f"{resultados.PREFIXO_FECHAMENTO}{dia.isoformat()}:{uuid4()}"
    ativos = {
        "analisados": 0,
        "com_lente_calculada": 0,
        "so_abstencoes": 0,
        "falhas": 0,
    }
    por_lente: dict[str, dict] = {}
    falhas: dict[str, str] = {}
    sem_lentes: dict[str, str] = {}
    pvp_fora: dict[str, float] = {}
    divergencias: list[dict] = []
    for ticker in tickers:
        ativos["analisados"] += 1
        inicio = monotonic_ns()
        try:
            resultado = analisar(ticker)
            bruto = resultado.raw or {}
            lentes = bruto.get("lentes") or {}
        except Exception as erro:  # noqa: BLE001 - a falha de um ativo vai para o estado
            ativos["falhas"] += 1
            falhas[ticker] = f"{type(erro).__name__}: {erro}"
            continue
        finally:
            if tempos_ns is not None:
                tempos_ns.append(monotonic_ns() - inicio)
        if bruto.get(
            "erro_de_execucao"
        ):  # revisão 3 (c): erro de banco é falha, não motivo
            ativos["falhas"] += 1
            falhas[ticker] = str(bruto["erro_de_execucao"])
            continue
        if plausibilidade.pvp_absurdo(bruto.get("pvp")):
            pvp_fora[ticker] = float(bruto["pvp"])
        if not lentes:
            ativos["so_abstencoes"] += 1
            sem_lentes[ticker] = (
                resultado.error
                or bruto.get("abstencao")
                or "análise sem lentes e sem motivo"
            )
            continue
        proveniencia = {
            "fechamento": dia.isoformat(),
            "as_of": _iso(as_of),
            "retroativo": retroativo,
            "fonte_preco": bruto.get("fonte_preco"),
            "data_preco": bruto.get("data_preco"),
        }
        if isinstance(
            bruto.get("vp_fii"), dict
        ):  # F4-4: o P/VP do FII com motivo próprio
            proveniencia["vp_fii"] = bruto["vp_fii"]
        if not proveniencia["data_preco"]:
            # BUG-3-16, como no serviço: nunca `None` silencioso no registro imutável
            proveniencia["motivo_data_preco"] = (
                bruto.get("motivo_data_preco") or "data do preço não informada"
            )
        problemas = {
            nome: problema
            for nome, lente in sorted(lentes.items())
            if (problema := _problema_da_lente(lente)) is not None
        }
        if (
            problemas
        ):  # antes de gravar: a falha do ativo não deixa lente gravada pela metade
            ativos["falhas"] += 1
            falhas[ticker] = "; ".join(f"{n}: {p}" for n, p in problemas.items())
            for nome in problemas:
                _contagem_da_lente(por_lente, nome)["falhas"] += 1
            continue
        gravadas = []
        for nome, lente in sorted(lentes.items()):
            motivo = lente.get("abstencao")
            situacao, _ = resultados.gravar_do_fechamento(
                conn, ticker=ticker, dia=dia, metodo=nome, versao=lente["versao"],
                execucao_id=execucao_id, proveniencia=proveniencia,
                resultado=None if motivo else _sem_instante(lente), motivo_abstencao=motivo,
            )  # fmt: skip
            gravadas.append((nome, motivo))
            if situacao == resultados.DIVERGENTE:
                divergencias.append(
                    {"ticker": ticker, "lente": nome, "versao": lente["versao"]}
                )
        for nome, motivo in gravadas:
            contagem = _contagem_da_lente(por_lente, nome)
            if motivo is None:
                contagem["calculadas"] += 1
            else:
                contagem["abstidas"][motivo] = contagem["abstidas"].get(motivo, 0) + 1
        if any(motivo is None for _, motivo in gravadas):
            ativos["com_lente_calculada"] += 1
        else:
            ativos["so_abstencoes"] += 1
    contagens = {
        "ativos": ativos,
        "por_lente": por_lente,
        "falhas": falhas,
        "sem_lentes": sem_lentes,
    }
    if pvp_fora:
        contagens["pvp_fora_da_faixa"] = pvp_fora
    return contagens, divergencias


# --- Incidentes ------------------------------------------------------------------------------


def _gravar_atomico(caminho: Path, texto: str) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    descritor, temporario = tempfile.mkstemp(
        dir=caminho.parent, prefix=f".{caminho.name}."
    )
    with os.fdopen(descritor, "w", encoding="utf-8") as arquivo:
        arquivo.write(texto)
    os.replace(temporario, caminho)


def ler_incidentes(caminho: Path) -> list[dict]:
    if not caminho.is_file():
        return []
    return [
        json.loads(linha) for linha in caminho.read_text("utf-8").splitlines() if linha
    ]


def _incidente(ocorrencia: Mapping, dia: date) -> dict:
    texto_dia = ocorrencia.get("dia_ocorrencia", dia.isoformat())
    return {
        "tipo": ocorrencia["tipo"], "origem": ocorrencia["origem"],
        "nivel": ocorrencia["nivel"], "motivo": ocorrencia["motivo"],
        "primeiro_dia": texto_dia, "ultimo_dia": texto_dia,
        "contagem": 1, "estado": "aberto",
    }


def registrar_incidentes(
    caminho: Path, dia: date, ocorrencias: Iterable[dict]
) -> list[dict]:
    """Atualiza `incidentes.jsonl` (ficha §4) e devolve os incidentes abertos.

    Um incidente por (tipo, origem) enquanto estiver `aberto`: a ocorrência de outro dia
    atualiza o último dia e a contagem; a do mesmo dia não conta de novo (reexecução). O
    Marcos marca `resolvido`; uma ocorrência depois disso abre outro incidente. Avisos não
    viram incidente.
    """
    incidentes = ler_incidentes(caminho)
    for ocorrencia in ocorrencias:
        texto_dia = ocorrencia.get("dia_ocorrencia", dia.isoformat())
        if ocorrencia["nivel"] == AVISO:
            continue
        aberto = next(
            (
                i
                for i in incidentes
                if (i["estado"] == "aberto" or ocorrencia["tipo"] == INTERROMPIDO)
                and (i["tipo"], i["origem"])
                == (ocorrencia["tipo"], ocorrencia["origem"])
            ),
            None,
        )
        if aberto is None:
            incidentes.append(_incidente(ocorrencia, dia))
        elif aberto["ultimo_dia"] < texto_dia:
            aberto |= {
                "ultimo_dia": texto_dia,
                "contagem": aberto["contagem"] + 1,
                "motivo": ocorrencia["motivo"],
                "nivel": ocorrencia["nivel"],
            }
    _gravar_atomico(
        caminho,
        "".join(
            json.dumps(i, ensure_ascii=False, sort_keys=True) + "\n" for i in incidentes
        ),
    )
    return [i for i in incidentes if i["estado"] == "aberto"]


# --- O fechamento ----------------------------------------------------------------------------


@_exclusivo
def executar(
    conn: sqlite3.Connection,
    *,
    as_of: datetime,
    agora: datetime,
    tickers: Sequence[str] | Callable[[], Sequence[str]],
    analisar: Callable[[str], Any],
    fontes: Sequence[Fonte] = (),
    saida: Path,
    versao_codigo: str | None = None,
    retroativo: bool = False,
    watchlist: Iterable[str] = (),
    relogio_fim: Callable[[], datetime] | None = None,
    sem_coleta: bool = False,
    risco: Callable[[date], Mapping] | None = None,
    automatico: bool = False,
    tamanho_do_universo: Callable[[], int] | None = None,
) -> Execucao:
    """O fechamento de D = dia local de `as_of` (ficha §1 a §4).

    `agora` é o instante real do início, da borda: vale para a trava, o `inicio` e a janela
    (no retroativo, a janela é a da execução, não a do `as_of`). `as_of` decide o corte.
    `relogio_fim` é o relógio da borda para o `fim` (sem ele, o próprio `agora`). Com outro
    fechamento ativo, registra a tentativa e sai com `SAIDA_SOBREPOSICAO`, sem tocar em D.
    `tickers` pode ser chamável: o universo em D é lido depois da coleta. Erro do banco em
    qualquer etapa depois da trava deixa D `falhou`, com bloqueio. `sem_coleta` (o
    `--sem-coleta` da CLI) não conta no gate, com aviso (revisão 3, d). `risco(dia)` devolve o
    quadro de concentração da carteira em D (F4-7), gravado em `<saida>/risco/` e levado ao
    digest; sem ele, o digest diz que o risco não foi avaliado. `tamanho_do_universo()`, lido
    depois de `tickers`, conta só o universo em D: zero abre incidente, mesmo com watchlist
    (F4B-09).
    """
    inicio_execucao = monotonic_ns()
    dia = dia_local(as_of)
    versao_automatica = versao_codigo if automatico and not retroativo and not sem_coleta else None
    _travar(conn, dia, agora)
    ocorrencias: list[dict] = []
    bloqueios: list[str] = []
    saude: dict = {}
    contagens: dict = {}
    divergencias: list[dict] = []
    estado = FALHOU
    automaticos = None
    fases_ns: dict[str, int] = {}
    fontes_ns: dict[str, int] = {}
    ativos_ns: list[int] = []
    try:
        (automaticos,) = conn.execute(
            "SELECT json_extract(contagens_json, '$.conclusoes_automaticas') "
            "FROM fechamentos WHERE dia = ?", (dia.isoformat(),),
        ).fetchone()
        ocorrencias.extend(_interrupcoes(conn, dia, agora))
        for perdido in _dias_perdidos(conn, dia):
            ocorrencias.append(
                {"nivel": INCIDENTE, "tipo": "dia_perdido", "origem": perdido.isoformat(),
                 "motivo": "dia sem nenhum fechamento (nao_executado)"}
            )  # fmt: skip
        seguidos = _dias_seguidos_sem_fechamento(conn, dia)
        if seguidos >= 2:
            bloqueios.append(f"{seguidos} dias seguidos sem fechamento antes de {dia}")
            ocorrencias.append(
                {"nivel": BLOQUEIO, "tipo": "dias_sem_fechamento", "origem": dia.isoformat(),
                 "motivo": f"{seguidos} dias seguidos sem fechamento"}
            )  # fmt: skip
        for ocorrencia in backup_anterior(conn, saida, dia):
            ocorrencias.append(ocorrencia)
            if ocorrencia["nivel"] == BLOQUEIO:
                bloqueios.append(ocorrencia["motivo"])
        inicio = monotonic_ns()
        fases_ns["preparacao"] = inicio - inicio_execucao
        saude, de_fontes = coletar_e_medir(conn, fontes, dia, agora, tempos_ns=fontes_ns)
        ocorrencias += de_fontes
        fases_ns["coleta"] = monotonic_ns() - inicio
        inicio = monotonic_ns()
        selecionados = tickers() if callable(tickers) else tickers
        fases_ns["selecao"] = monotonic_ns() - inicio
        if tamanho_do_universo is not None and tamanho_do_universo() == 0:
            ocorrencias.append(
                {"nivel": INCIDENTE, "tipo": "universo_vazio", "origem": "analise",
                 "motivo": "nenhum ativo no universo em D: só a watchlist foi analisada"}
            )  # fmt: skip
        inicio = monotonic_ns()
        try:
            contagens, divergencias = analisar_e_gravar(
                conn, selecionados, analisar, dia, as_of, retroativo, tempos_ns=ativos_ns
            )
        finally:
            fases_ns["analise_e_gravacao"] = monotonic_ns() - inicio
        contagens["fontes"] = {nome: _contagem_da_fonte(r) for nome, r in saude.items()}
        ocorrencias += [  # F4B-10: só aviso, sem efeito no valor nem no estado de D
            {"nivel": AVISO, "tipo": "plausibilidade", **sinal}
            for sinal in plausibilidade.sinais(contagens, _contagens_anteriores(conn, dia))
        ]
        for d in divergencias:
            ocorrencias.append(
                {"nivel": INCIDENTE, "tipo": "divergencia",
                 "origem": f"{d['ticker']}/{d['lente']}/{d['versao']}",
                 "motivo": "reexecução de D com resultado diferente do gravado"}
            )  # fmt: skip
        if contagens["ativos"]["falhas"]:
            ocorrencias.append(
                {"nivel": INCIDENTE, "tipo": "falha_de_execucao", "origem": "analise",
                 "motivo": f"{contagens['ativos']['falhas']} ativos com erro de execução"}
            )  # fmt: skip
        # O Bloqueio do backup do dia anterior (F4-5) é visível (digest e saída), mas não
        # tira D de `concluido`: senão o backup de D não roda e o Bloqueio se repete.
        falhas = [
            o for o in ocorrencias if o["nivel"] != AVISO
            and o["tipo"] not in {"backup", INTERROMPIDO, "dia_perdido"}
        ]
        estado = CONCLUIDO_COM_FALHAS if falhas else CONCLUIDO
    except sqlite3.Error as erro:
        _banco_ilegivel(conn, erro, bloqueios, ocorrencias)
    except Exception as erro:  # noqa: BLE001 - D nunca fica sem estado final depois da trava
        _desfazer(conn)
        motivo = f"{type(erro).__name__}: {erro}"
        bloqueios.append(f"erro de execução do fechamento: {motivo}")
        ocorrencias.append(
            {
                "nivel": BLOQUEIO,
                "tipo": "execucao",
                "origem": "fechamento",
                "motivo": motivo,
            }
        )
    inicio_saidas = monotonic_ns()
    janela = "dentro" if dentro_da_janela(agora) else "fora"
    if automaticos is not None:
        contagens["conclusoes_automaticas"] = json.loads(automaticos)
    falhas_saida: list[str] = []
    if janela == "fora":
        ocorrencias.append(
            {"nivel": AVISO, "tipo": "janela", "origem": "fechamento",
             "motivo": "execução fora da janela de 06h00 a 10h00"}
        )  # fmt: skip
    if sem_coleta:
        ocorrencias.append(
            {"nivel": AVISO, "tipo": "sem_coleta", "origem": "fechamento",
             "motivo": "fechamento sem coleta (--sem-coleta): não conta no gate"}
        )  # fmt: skip
    if retroativo and not fontes:
        ocorrencias.append(
            {"nivel": AVISO, "tipo": "retroativo", "origem": "fechamento",
             "motivo": "fechamento retroativo sem coleta: só o banco até D"}
        )  # fmt: skip
    secao_risco = None
    if risco is not None:
        try:
            quadro = risco(dia)
        except Exception as erro:  # noqa: BLE001 - o digest registra a falha do risco
            quadro = {"motivo": f"risco da carteira indisponível: {erro}"}
        try:
            secao_risco = digest.secao_de_risco(
                quadro, dia, saida / "risco", retroativo=retroativo
            )
        except (OSError, ValueError) as erro:
            estado = FALHOU
            mensagem = f"saída ilegível: {erro}"
            falhas_saida.append(mensagem)
            bloqueios.append(mensagem)
            ocorrencias.append({
                "nivel": BLOQUEIO, "tipo": "saida_ilegivel",
                "origem": "risco", "motivo": mensagem,
            })
        except Exception as erro:  # noqa: BLE001 - o digest deve sair mesmo com erro no risco
            secao_risco = {
                "motivo": f"risco da carteira indisponível: {type(erro).__name__}: {erro}"
            }
    try:
        abertos = registrar_incidentes(
            saida / "fechamento" / "incidentes.jsonl", dia, ocorrencias
        )
        _gravar_atomico(
            saida / "fechamento" / dia.isoformat() / "saude.json",
            json.dumps(saude, ensure_ascii=False, sort_keys=True, indent=1) + "\n",
        )
    except (OSError, ValueError, TypeError) as erro:
        estado = FALHOU
        abertos = [_incidente(o, dia) for o in ocorrencias if o["nivel"] != AVISO]
        mensagem = f"saída ilegível: {erro}"
        falhas_saida.append(mensagem)
        bloqueios.append(mensagem)
    avisos = [o for o in ocorrencias if o["nivel"] == AVISO]
    try:
        fechamentos_validos = {
            data: estado_anterior in ESTADOS_DO_GATE
            for data, estado_anterior in conn.execute(
                "SELECT dia, estado FROM fechamentos WHERE dia < ?", (dia.isoformat(),)
            )
        }
        fechamentos_validos[dia.isoformat()] = estado in ESTADOS_DO_GATE
        eventos, estados = digest.transicoes(
            resultados.do_fechamento(conn, dia), dia, fechamentos=fechamentos_validos
        )
        pregao = houve_pregao(conn, dia)
    except sqlite3.Error as erro:
        estado = FALHOU
        _banco_ilegivel(conn, erro, bloqueios, [])
        eventos, estados, pregao = [], {}, True
    registro_do_dia = {
        "dia": dia.isoformat(), "estado": estado, "as_of": _iso(as_of), "janela": janela,
        "retroativo": int(retroativo), "versao_codigo": versao_codigo,
    }  # fmt: skip
    try:
        conteudo = digest.montar(
            dia=dia, estado=registro_do_dia, bloqueios=bloqueios, incidentes=abertos,
            avisos=avisos, saude=saude, eventos=eventos, estados=estados,
            watchlist=watchlist, contagens=contagens, pregao=pregao, risco=secao_risco,
        )  # fmt: skip
        digest.gravar(conteudo, saida / "digest")
    except (OSError, ValueError, TypeError) as erro:
        estado = FALHOU
        mensagem = f"saída ilegível: {erro}"
        falhas_saida.append(mensagem)
        bloqueios.append(mensagem)
    if falhas_saida:
        contagens["falhas_saida"] = falhas_saida
    fases_ns["saidas"] = monotonic_ns() - inicio_saidas
    contagens["tempos"] = {
        "fases_ns": fases_ns,
        "fontes_ns": fontes_ns,
        "ativos": {
            "quantidade": len(ativos_ns),
            "total_ns": sum(ativos_ns),
            "maximo_ns": max(ativos_ns, default=0),
        },
        "total_antes_do_estado_final_ns": monotonic_ns() - inicio_execucao,
    }
    fim = relogio_fim() if relogio_fim else agora
    if versao_automatica and estado == CONCLUIDO:
        contagens.setdefault("conclusoes_automaticas", {}).setdefault(versao_automatica, _iso(fim))
    try:
        with conn:
            conn.execute(
                "UPDATE fechamentos SET estado = ?, as_of = ?, fim = ?, janela = ?, "
                "retroativo = ?, no_prazo = MAX(no_prazo, ?), "
                "versao_codigo = ?, contagens_json = ?, saude_json = ? WHERE dia = ?",
                (
                    estado, _iso(as_of), _iso(fim),
                    janela, int(retroativo),
                    int(not retroativo and not sem_coleta and estado in ESTADOS_DO_GATE),
                    versao_codigo, json.dumps(contagens, ensure_ascii=False, sort_keys=True),
                    json.dumps(saude, ensure_ascii=False, sort_keys=True), dia.isoformat(),
                ),
            )  # fmt: skip
    except sqlite3.Error as erro:
        estado = FALHOU
        _banco_ilegivel(conn, erro, bloqueios, ocorrencias)
        try:
            abertos = registrar_incidentes(
                saida / "fechamento" / "incidentes.jsonl", dia, ocorrencias
            )
        except OSError as erro_saida:
            abertos = [_incidente(o, dia) for o in ocorrencias if o["nivel"] != AVISO]
            bloqueios.append(f"saída ilegível: {erro_saida}")
    return Execucao(
        dia=dia,
        estado=estado,
        saida=SAIDA_BLOQUEIO if bloqueios or estado == FALHOU else SAIDA_OK,
        contagens=contagens,
        saude=saude,
        incidentes=abertos,
        avisos=avisos,
        bloqueios=bloqueios,
        divergencias=divergencias,
    )


def _desfazer(conn: sqlite3.Connection) -> None:
    try:
        conn.rollback()
    except sqlite3.Error:
        pass


def backup_anterior(conn: sqlite3.Connection, saida: Path, dia: date) -> list[dict]:
    """Mantém o Bloqueio de backup até um backup verificado de data posterior.

    Se não houver Bloqueio, avisa quando o último fechamento concluído ficou sem backup.
    Um backup verificado continua válido se o fechamento de origem for reexecutado.
    """
    from sentinela.services import backup_diario

    dias = conn.execute(
        "SELECT dia, estado FROM fechamentos WHERE dia < ? ORDER BY dia DESC",
        (dia.isoformat(),),
    )
    pasta = Path(saida) / "backup"
    aviso = []
    ultimo_concluido_visto = False
    for origem, estado_fechamento in dias:
        registro = backup_diario.estado_do_dia(pasta, date.fromisoformat(origem))
        if registro is not None:
            estado = registro.get("estado")
            if estado == backup_diario.CONCLUIDO:
                break
            if estado != backup_diario.NAO_EXECUTADO:
                if estado in (backup_diario.FALHOU, backup_diario.INICIADO):
                    motivo = registro.get("motivo") or "sem estado final"
                    mensagem = f"backup de {origem} falhou: {motivo}"
                else:
                    mensagem = f"backup de {origem} em estado desconhecido: {estado}"
                return [{"nivel": BLOQUEIO, "tipo": "backup", "origem": origem,
                         "motivo": mensagem}]  # fmt: skip
        if estado_fechamento in ESTADOS_APTOS_BACKUP and not ultimo_concluido_visto:
            ultimo_concluido_visto = True
            mensagem = f"backup de {origem} não executado"
            if registro is not None:
                mensagem += ": o fechamento não estava concluído na hora do backup"
            aviso = [{"nivel": AVISO, "tipo": "backup", "origem": origem,
                      "motivo": mensagem}]  # fmt: skip
    return aviso


def _banco_ilegivel(
    conn: sqlite3.Connection, erro: sqlite3.Error, bloqueios: list, ocorrencias: list
) -> None:
    """Bloqueio do banco ilegível (ficha §4); desfaz o que a etapa deixou aberto."""
    _desfazer(conn)
    bloqueios.append(f"banco ilegível: {erro}")
    ocorrencias.append(
        {
            "nivel": BLOQUEIO,
            "tipo": "banco",
            "origem": "fechamento",
            "motivo": str(erro),
        }
    )


def _contagem_da_fonte(registro: Mapping) -> str:
    """Por fonte (ficha §4): carregada, reaproveitada pelo hash, atrasada, falha ou não venceu."""
    if registro["estado"] != OK:
        return registro["estado"]
    return REAPROVEITADA if _reaproveitou(registro.get("resumo")) else CARREGADA


def _reaproveitou(resumo: Any) -> bool:
    """O resumo da carga diz que o arquivo já estava carregado (mesmo hash)."""
    if isinstance(resumo, Mapping):
        if resumo.get("ja_carregado") is True:
            return True
        return any(_reaproveitou(v) for v in resumo.values())
    if isinstance(resumo, list | tuple):
        return any(_reaproveitou(v) for v in resumo)
    return False


# --- As fontes reais (ficha §2, aprovada com os ajustes de 07/12/2026) -----------------------


def _todo_dia(dia: date) -> bool:
    return True


def _depois_de_pregao(dia: date) -> bool:
    """Dia seguinte a um pregão da B3."""
    return eh_pregao(dia - timedelta(days=1))


def _dia_util(dia: date) -> bool:
    return eh_pregao(dia)


def _segunda(dia: date) -> bool:
    return dia.weekday() == 0


def _maximo(sql: str, parametros: tuple = ()) -> Callable[[sqlite3.Connection], date | None]:
    def cobertura(conn: sqlite3.Connection) -> date | None:
        (valor,) = conn.execute(sql, parametros).fetchone()
        return None if valor is None else date.fromisoformat(str(valor)[:10])

    return cobertura


def _no_dia(dia: date) -> date:
    return dia


def _etapa_do_backfill(backfill: Any, chave: str, executar: Callable[[], dict]):
    """A etapa do `Backfill` (savepoint e relatório); a falha registrada vira exceção."""

    def coletar() -> dict:
        if backfill.estado.get(chave) == "ok":  # já carregada nesta pasta de D
            return {"etapa_ja_feita_em_d": chave}
        backfill.etapa(chave, executar)
        registro = backfill.relatorio[-1]
        if "falha" in registro:
            raise RuntimeError(registro["falha"])
        return {k: v for k, v in registro.items() if k not in ("etapa", "inicio")}

    return coletar


def _zip_do_ano_corrente(
    conn: sqlite3.Connection, backfill: Any, tipo: str, ano: int
) -> dict:
    """O ZIP da CVM do ano de D; o 404 só é ausência enquanto nada do ano foi carregado.

    No começo do ano a CVM ainda não publicou o arquivo (BUG-4-116). Depois da primeira carga,
    o 404 volta a ser falha, como qualquer outro erro.
    """
    from sentinela.data.referencia.fontes import _nao_entregue

    try:
        return backfill._zip(tipo, ano)
    except Exception as erro:
        carregado = conn.execute(
            "SELECT 1 FROM cargas_arquivo WHERE tipo = ? AND fonte LIKE ? LIMIT 1",
            (tipo, f"%_{ano}.zip"),
        ).fetchone()
        if carregado or not _nao_entregue(erro):
            raise
        return {"arquivos": [], "lacuna": f"{tipo} de {ano} ainda não publicado pela CVM (404)"}


def _zips_da_cvm(conn: sqlite3.Connection, backfill: Any, tipo: str, ano: int):
    """Os ZIPs do ano anterior e do ano de D, cada um na sua etapa (BUG-4-116).

    O arquivo da CVM é o do ano de referência do documento: a DFP de dezembro e o Informe de
    dezembro chegam no ano seguinte, no ZIP do ano anterior. Um ano que falha não impede o outro.
    """
    etapas = {
        str(ano - 1): _etapa_do_backfill(
            backfill, f"{tipo}:{ano - 1}", lambda: backfill._zip(tipo, ano - 1)
        ),
        str(ano): _etapa_do_backfill(
            backfill, f"{tipo}:{ano}", lambda: _zip_do_ano_corrente(conn, backfill, tipo, ano)
        ),
    }

    def coletar() -> dict:
        resumos, falhas = {}, {}
        for chave, etapa in etapas.items():
            try:
                resumos[chave] = etapa()
            except Exception as erro:  # noqa: BLE001 - um ano que falha não impede o outro
                falhas[chave] = str(erro)
        if falhas:
            raise RuntimeError(f"{tipo} {falhas}")
        if all("etapa_ja_feita_em_d" in r for r in resumos.values()):
            return {"etapa_ja_feita_em_d": ", ".join(f"{tipo}:{a}" for a in resumos)}
        return resumos

    return coletar


URL_COTAHIST_MENSAL = (
    "https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_M{mes:02d}{ano}.ZIP"
)
# BUG-4-69: o mensal só sai depois do mês; no mês corrente, um arquivo por pregão
URL_COTAHIST_DIARIO = (
    "https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_D{dia:%d%m%Y}.ZIP"
)


def _tem_pregao(conn: sqlite3.Connection, pregao: date) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM precos WHERE data = ? LIMIT 1", (pregao.isoformat(),)
        ).fetchone()
        is not None
    )


def _cotahist_falta_o_mes_anterior(conn: sqlite3.Connection, dia: date) -> date | None:
    """O último pregão do mês anterior ao do esperado, se há preços no banco mas não ele."""
    esperada = dia_util_anterior(dia)
    anterior = primeiro_do_mes(esperada) - timedelta(days=1)
    ultimo = ultimo_pregao_do_mes(anterior.year, anterior.month)
    (cobertura,) = conn.execute("SELECT MAX(data) FROM precos").fetchone()
    if cobertura is None:
        return None
    if conn.execute(
        "SELECT 1 FROM precos WHERE data = ? LIMIT 1", (ultimo.isoformat(),)
    ).fetchone():
        return None
    return ultimo


def _cotahist_lacuna(conn: sqlite3.Connection, dia: date) -> str | None:
    """Revisão 3 (b): o mês novo entrou e o último pregão do anterior não (o MAX esconde)."""
    ultimo = _cotahist_falta_o_mes_anterior(conn, dia)
    if ultimo is None:
        return None
    (cobertura,) = conn.execute("SELECT MAX(data) FROM precos").fetchone()
    if str(cobertura) <= ultimo.isoformat():
        return None  # o banco parou antes: é atraso, medido pela cobertura
    return f"último pregão de {ultimo:%Y-%m} ({ultimo.isoformat()}) fora do banco"


def fontes_padrao(
    conn: sqlite3.Connection,
    *,
    backfill: Any,
    provedor_macro: Any,
    obter_indice: Callable[[], Any],
    dia: date,
    coleta: datetime,
    universo_cvm: Sequence[int],
    watchlist_cvm: Sequence[int],
    indice_salvo: Callable[[], Any] | None = None,
    sgs_incremental: bool = False,
    fila_proventos: Fila | None = None,
) -> list[Fonte]:
    """As fontes do fechamento, na ordem da tabela da ficha §2, pelas cargas que já existem.

    `coleta` é o relógio de aquisição da borda (o instante real da coleta, F4-H13), nunca um
    `as_of` retroativo. COTAHIST pelos arquivos diários no mês de D e pelo mensal nos meses
    fechados (BUG-4-69); DFP, ITR, FCA, FRE e Informe pelo `Backfill` do ano anterior
    e do ano de D (BUG-4-116), com download diário (a carga pula o hash já carregado). Eventos de cota de FII (B3) e IF.data ficam sem carga nesta fase (decisão de
    07/12/2026, Fase 5). As famílias do macro saem de uma só chamada de
    `macro.gravar_series` por D; a família que falha vira falha só dela.
    """
    from sentinela.data.providers import b3_cotahist, macro, sgs_fechamento
    from sentinela.data.referencia import universo

    ano = dia.year
    memo_macro: dict = {}
    indice: dict = {}

    def _macro(nome: str) -> dict:
        if sgs_incremental:
            return macro.gravar_series(
                conn, provedor_macro, coleta=coleta, datas=[dia],
                janela=(date(dia.year - 5, 1, 1), dia), familias=frozenset({nome}),
            )
        if "resumo" not in memo_macro:
            try:
                memo_macro["resumo"] = macro.gravar_series(
                    conn, provedor_macro, coleta=coleta, datas=[dia],
                    janela=(date(dia.year - 5, 1, 1), dia),
                )
            except Exception as erro:  # noqa: BLE001 - uma chamada só, a falha vale para todas
                memo_macro["resumo"] = erro
        if isinstance(memo_macro["resumo"], Exception):
            raise memo_macro["resumo"]
        return memo_macro["resumo"]

    def familia(nome: str) -> Callable[[], dict]:
        def coletar() -> dict:
            resumo = _macro(nome)
            falhas = {
                k: v["abstencao"]
                for k, v in resumo.items()
                if (k == nome or k.startswith(f"{nome}_"))
                and isinstance(v, dict)
                and "abstencao" in v
            }
            if falhas:
                raise ValueError(
                    "; ".join(f"{k}: {v}" for k, v in sorted(falhas.items()))
                )
            return {"linhas": resumo.get(nome)}

        return coletar

    def _cotahist() -> dict:
        """Meses fechados pelo arquivo mensal; o mês de D pelos diários até o esperado.

        Mensal: o mês anterior ao do esperado sem o seu último pregão e o mês do esperado,
        se já fechou (D no mês seguinte). Diário (BUG-4-69, decisão de 08/12/2026): cada
        pregão do mês de D até o esperado que ainda não está no banco.
        """
        esperada = dia_util_anterior(dia)
        arquivos = []
        if _cotahist_falta_o_mes_anterior(conn, dia) is not None:
            anterior = primeiro_do_mes(esperada) - timedelta(days=1)
            arquivos.append(
                (
                    f"{anterior:%Y-%m}",
                    URL_COTAHIST_MENSAL.format(mes=anterior.month, ano=anterior.year),
                )
            )
        if (esperada.year, esperada.month) != (dia.year, dia.month):
            arquivos.append(
                (
                    f"{esperada:%Y-%m}",
                    URL_COTAHIST_MENSAL.format(mes=esperada.month, ano=esperada.year),
                )
            )
        else:
            pregao = primeiro_do_mes(esperada)
            while pregao <= esperada:
                if eh_pregao(pregao) and not _tem_pregao(conn, pregao):
                    arquivos.append(
                        (pregao.isoformat(), URL_COTAHIST_DIARIO.format(dia=pregao))
                    )
                pregao += timedelta(days=1)
        if not arquivos:
            return {"etapa_ja_feita_em_d": "cotahist", "ja_carregado": True}
        resumos, falhas = {}, {}
        for chave, url in arquivos:
            destino = backfill.brutos / "cotahist" / url.rsplit("/", 1)[1]
            try:
                caminho = backfill.fontes.arquivo(url, destino)
                b3_cotahist.verificar_estrutura(caminho)
                resumo = b3_cotahist.carregar(
                    conn, caminho, fonte=url, coleta=_iso(coleta)
                )
                carga = resumo
                if resumo.get("ja_carregado"):
                    (gravado,) = conn.execute(
                        "SELECT resumo_json FROM cargas_cotahist WHERE hash_sha256 = ?",
                        (resumo["hash_sha256"],),
                    ).fetchone()
                    carga = json.loads(gravado)
                if not any(carga.get(campo) for campo in ("inseridas", "repetidas", "total_conflitos")):
                    raise ValueError("arquivo sem cotações válidas")
                resumos[chave] = resumo
            except Exception as erro:  # noqa: BLE001 - um arquivo que falha não impede o outro
                falhas[chave] = f"{type(erro).__name__}: {erro}"
        if falhas:
            raise RuntimeError(f"COTAHIST {falhas}")
        return resumos if len(resumos) > 1 else next(iter(resumos.values()))

    def _referencia() -> dict:
        resultado = obter_indice()
        indice["gerado_em"] = str(resultado.gerado_em)
        return {"gerado_em": indice["gerado_em"]}

    def _cobertura_referencia(conn: sqlite3.Connection) -> date | None:
        gerado = indice.get("gerado_em")
        if gerado is None and indice_salvo is not None:
            try:
                anterior = indice_salvo()
                if anterior is not None:
                    gerado = anterior.gerado_em
            except (OSError, ValueError, KeyError, TypeError):
                return None
        return None if gerado is None else date.fromisoformat(gerado[:10])

    def _anbima_vence(d: date) -> bool:
        """No dia 1º; se ainda não conseguiu no mês, todo dia (decisão de 08/12/2026)."""
        if d.day == 1:
            return True
        ultima = _ultimas_coletas_ok(conn, d).get("anbima")
        return ultima is None or dia_local(
            datetime.fromisoformat(ultima)
        ) < primeiro_do_mes(d)

    def _ipca_esperado(d: date) -> date:
        (mes,) = conn.execute(
            "SELECT MAX(data) FROM series_macro "
            "WHERE serie = 'ipca_divulgacao' AND divulgacao < ?",
            (d.isoformat(),),
        ).fetchone()
        return date.fromisoformat(mes) if mes is not None else d

    def _cobertura_ipca(conexao: sqlite3.Connection) -> date | None:
        (mes,) = conexao.execute(
            "SELECT MAX(data) FROM series_macro WHERE serie = 'ipca_sidra' AND data <= ?",
            (_ipca_esperado(dia).isoformat(),),
        ).fetchone()
        return date.fromisoformat(mes) if mes is not None else None

    def _proventos(companhias: Sequence[int]) -> Callable[[], dict]:
        def coletar() -> dict:
            if not companhias:
                raise ValueError("universo de emissores vazio")
            falhas = {}
            for cd_cvm in companhias:
                try:
                    backfill._proventos(cd_cvm)
                    conn.commit()
                except Exception as erro:  # noqa: BLE001 - conta a falha de cada emissor
                    conn.rollback()
                    falhas[str(cd_cvm)] = f"{type(erro).__name__}: {erro}"
            if falhas:
                raise RuntimeError(
                    f"{len(falhas)} de {len(companhias)} emissores: {falhas}"
                )
            return {"emissores": len(companhias)}

        return coletar

    def _cobertura_proventos(companhias: Sequence[int]):
        return _maximo(
        "SELECT MAX(data_com) FROM proventos WHERE date(data_com) = data_com "
            "AND data_com <= ? AND cd_cvm IN (SELECT CAST(value AS TEXT) FROM json_each(?))",
            (dia.isoformat(), json.dumps(list(companhias))),
        )

    uteis = dias_uteis_de_atraso
    ate_tesouro = macro.ultima_data_publicada(coleta, macro.PUBLICACAO_TESOURO)
    ate_cdi = macro.ultima_data_publicada_cdi(coleta)
    coletar_selic = familia("selic")
    coletar_cdi = lambda: macro.gravar_cdi(conn, provedor_macro, ate_cdi, coleta)
    if sgs_incremental:
        def coletar_selic() -> dict:
            return sgs_fechamento.atualizar(conn, provedor_macro, 432, dia - timedelta(days=1), coleta)

        def coletar_cdi() -> dict:
            return sgs_fechamento.atualizar(conn, provedor_macro, 12, ate_cdi, coleta)

    fontes = [
        Fonte(
            "cotahist", _cotahist, _depois_de_pregao,
            _maximo("SELECT MAX(data) FROM precos"), dia_util_anterior, 1, uteis,
            _cotahist_lacuna,
        ),
        Fonte(
            "ibovespa",
            _etapa_do_backfill(backfill, f"IBOV:{ano}", lambda: backfill._ibovespa(ano)),
            _depois_de_pregao,
            _maximo("SELECT MAX(data) FROM benchmarks WHERE serie = 'IBOV'"),
            dia_util_anterior, 1, uteis,
        ),
        Fonte("proventos_watchlist", _proventos(watchlist_cvm), lambda _: bool(watchlist_cvm),
              _cobertura_proventos(watchlist_cvm), _no_dia, 1),
        Fonte("proventos_universo", _proventos(universo_cvm), _segunda,
              _cobertura_proventos(universo_cvm), ultima_segunda, 7, medir_pela_coleta=True),
    ]  # fmt: skip
    if fila_proventos is not None:
        from sentinela.services.proventos_semanais import DIAS_CONFIRMACAO

        fontes[2:4] = [
            Fonte(
                "proventos_watchlist", lambda: fila_proventos.watchlist(watchlist_cvm),
                lambda _: bool(watchlist_cvm), _cobertura_proventos(watchlist_cvm), _no_dia, 1,
                medir_pela_coleta=bool(watchlist_cvm),
                ultimas_respostas=lambda: fila_proventos.ultimas_respostas(watchlist_cvm),
            ),
            Fonte(
                "proventos_universo", fila_proventos.coletar, _todo_dia,
                _cobertura_proventos(universo_cvm), _no_dia, DIAS_CONFIRMACAO,
                cobertura_emissores=fila_proventos.cobertura,
                rejeitados_emissores=fila_proventos.rejeitados,
                rodadas_rejeitadas=fila_proventos.rodadas_rejeitadas,
            ),
        ]
    entregas = {
        "DFP": _maximo("SELECT MAX(dt_receb) FROM entregas WHERE documento = ? AND dt_receb <= ?",
                       ("DFP", dia.isoformat())),
        "ITR": _maximo("SELECT MAX(dt_receb) FROM entregas WHERE documento = ? AND dt_receb <= ?",
                       ("ITR", dia.isoformat())),
        "FCA": _maximo("SELECT MAX(dt_receb) FROM fca_entregas WHERE dt_receb <= ?", (dia.isoformat(),)),
        "FRE": _maximo("SELECT MAX(dt_receb) FROM fre_entregas WHERE dt_receb <= ?", (dia.isoformat(),)),
        "FII_INFORME": _maximo("SELECT MAX(data_entrega) FROM fii_informe_linhas "
                               "WHERE data_entrega <> '' AND data_entrega <= ?", (dia.isoformat(),)),
    }
    for tipo, cobertura in entregas.items():
        fontes.append(
            Fonte(tipo.lower(), _zips_da_cvm(conn, backfill, tipo, ano), _todo_dia, cobertura,
                  _no_dia, 3, medir_pela_coleta=True)
        )
    fontes += [
        Fonte("referencia", _referencia, _todo_dia, _cobertura_referencia, _no_dia, 8),
        Fonte(
            "tesouro", familia("tesouro"), _dia_util,
            _maximo("SELECT MAX(data) FROM series_macro WHERE serie LIKE 'tesouro|%' AND data <= ?",
                    (ate_tesouro.isoformat(),)),
            dia_util_anterior, 1, uteis,
        ),
        Fonte("anbima", familia("anbima"), _anbima_vence,
              _maximo("SELECT MAX(data) FROM series_macro WHERE serie = 'anbima_ano' AND data <= ?",
                       (dia.isoformat(),)), lambda d: date(d.year, 1, 1), 31),
        Fonte("focus", familia("focus"), _todo_dia,
              _maximo("SELECT MAX(agenda.divulgacao) FROM series_macro agenda "
                      "JOIN series_macro foco ON foco.serie LIKE 'focus_pib|%' AND foco.data = agenda.data "
                      "WHERE agenda.serie = 'focus_edicao' AND julianday(agenda.divulgacao) < julianday(?)",
                      (_iso(coleta),)), _no_dia, 7),
        Fonte("ipca", familia("ipca"), _todo_dia, _cobertura_ipca, _ipca_esperado, 7),
        Fonte(
            "selic", coletar_selic, _dia_util,
            _maximo("SELECT MAX(data) FROM series_macro WHERE serie = 'sgs_432' AND data < ?",
                    (dia.isoformat(),)),
            dia_util_anterior, 1, uteis,
        ),
        Fonte(
            "cdi", coletar_cdi, _dia_util,
            _maximo("SELECT MAX(data) FROM benchmarks WHERE serie = 'CDI' AND data <= ?",
                    (ate_cdi.isoformat(),)),
            dia_util_anterior, 2, uteis,  # decisão de 08/12/2026 (tarde)
        ),
        Fonte(
            "universo", lambda: {"listagens": universo.gerar(conn, _iso(coleta))}, _todo_dia,
            _maximo("SELECT MAX(gerado_em) FROM universo"), _no_dia, 1,
        ),
    ]  # fmt: skip
    return fontes
