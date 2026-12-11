"""Atualização das séries diárias SGS usadas pelo fechamento."""

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from random import uniform
from sqlite3 import Connection
from time import monotonic, sleep

import requests

from sentinela.data import macro_por_data
from sentinela.data.providers import macro

ORCAMENTO_SEGUNDOS = 180
TRANSITORIOS = {408, 429, 500, 502, 503, 504}
DIA = timedelta(days=1)


def _obter(url: str, prazo: float) -> requests.Response:
    for tentativa in range(3):
        restante = prazo - monotonic()
        if restante <= 0:
            raise requests.Timeout("orçamento de coleta SGS esgotado")
        try:
            resposta = requests.get(url, timeout=min(15, restante))
            resposta.raise_for_status()
            return resposta
        except (requests.Timeout, requests.ConnectionError, requests.HTTPError) as erro:
            if isinstance(erro, requests.HTTPError) and (
                erro.response is None or erro.response.status_code not in TRANSITORIOS
            ):
                raise
            espera = 2**tentativa + uniform(0, 1)
            if tentativa == 2 or monotonic() + espera >= prazo:
                raise
            sleep(espera)
    raise AssertionError("tentativas SGS esgotadas")


def _lacunas(datas: set[date], inicio: date, fim: date, serie: int) -> list[tuple[date, date]]:
    """Agrupa faltas por mês para limitar requisições sem atravessar meses completos."""
    meses: dict[tuple[int, int], tuple[date, date]] = {}
    for dias in range((fim - inicio).days + 1):
        dia = inicio + timedelta(days=dias)
        if dia in datas or (serie == macro_por_data.CDI and not macro._dia_util_cdi(dia)):
            continue
        mes = (dia.year, dia.month)
        primeiro, _ = meses.get(mes, (dia, dia))
        meses[mes] = (primeiro, dia)
    return list(meses.values())


def atualizar(
    conn: Connection, provedor: macro.MacroProvider, serie: int, fim: date, inicio_job: datetime,
    *, relogio: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> dict:
    """Grava janelas válidas separadamente e confirma a revisão só quando todas terminam."""
    prazo = monotonic() + ORCAMENTO_SEGUNDOS
    inicio = macro_por_data.INICIO_SERIE[serie]
    recente = max(inicio, fim - timedelta(days=29))
    mes = macro._local(inicio_job).strftime("%Y-%m")
    revisao = conn.execute(
        "SELECT 1 FROM sgs_revisoes WHERE serie = ? AND mes = ?", (serie, mes)
    ).fetchone() is None
    cdi = serie == macro_por_data.CDI
    if cdi:
        consulta = "SELECT DISTINCT data FROM benchmarks WHERE serie = ? AND data <= ?"
        nome = "CDI"
    else:
        consulta = "SELECT DISTINCT data FROM series_macro WHERE serie = ? AND data <= ?"
        nome = "sgs_432"
    existentes = {date.fromisoformat(d) for (d,) in conn.execute(consulta, (nome, fim.isoformat()))}
    # O calendário atual do CDI não comprova os dias negociados em décadas anteriores.
    # Uma revisão mensal consulta o arquivo histórico inteiro, inclusive esses períodos.
    historico = (
        macro_por_data.janelas(inicio, recente - DIA) if revisao else
        _lacunas(existentes, max(inicio, date(2024, 1, 1)) if cdi else inicio, recente - DIA, serie)
    )
    janelas = [(recente, fim), *historico]
    total = 0
    for de, ate in janelas:
        url = f"{macro.SGS.format(serie=serie)}&dataInicial={de:%d/%m/%Y}&dataFinal={ate:%d/%m/%Y}"
        snapshot = provedor.baixar(url, inicio_job, obter=lambda uri: _obter(uri, prazo), relogio=relogio)
        observacoes = macro_por_data.ler_sgs(snapshot.conteudo)
        if snapshot.aviso or not observacoes or any(not de <= o.data <= ate for o in observacoes):
            raise ValueError(f"janela SGS inválida: {url}")
        coleta = datetime.fromisoformat(snapshot.coleta)
        with conn:
            conn.execute(
                "INSERT OR IGNORE INTO sgs_janelas VALUES (?, ?, ?, ?, ?, ?)",
                (serie, de.isoformat(), ate.isoformat(), url, snapshot.coleta, snapshot.hash_sha256),
            )
            if cdi:
                dados = {"observacoes": observacoes, "proveniencia": [snapshot.proveniencia()]}
                total += macro.gravar_cdi(conn, provedor, ate, coleta, dados=dados)["inseridos"]
            else:
                total += macro._inserir(conn, [
                    (nome, o.data.isoformat(), o.valor, None, "{}", url,
                     snapshot.coleta, snapshot.hash_sha256)
                    for o in observacoes
                ])
    if revisao:
        with conn:
            conn.execute(
                "INSERT OR IGNORE INTO sgs_revisoes VALUES (?, ?, ?)",
                (serie, mes, coleta.isoformat()),
            )
    return {"linhas": total, "janelas": len(janelas), "revisao_historica": revisao}
