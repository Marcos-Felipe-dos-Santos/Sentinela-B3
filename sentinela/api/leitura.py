"""Leitura dos fechamentos gravados, para a API e as telas (Fase 7).

Nada aqui analisa ou grava. O banco abre em modo somente leitura, com uma conexão curta
por pedido, e o digest vem do arquivo `<saida>/digest/<D>.json`. O que falta sai com o motivo,
nunca como zero ou lista vazia sem explicação.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import date
from pathlib import Path
from typing import Any

from sentinela.data.store import resultados

# Estados com resultado completo do dia; iguais a `fechamento.ESTADOS_DO_GATE` (há teste), sem
# importar o serviço, que carrega `config` e o pandas.
ESTADOS_TERMINADOS = ("concluido", "concluido_com_falhas")
ESPERA_DO_BANCO = 2.0

COM_VALOR = "com_valor"
SO_ABSTENCOES = "so_abstencoes"
SEM_LENTES = "sem_lentes"
FALHA = "falha"
NAO_ANALISADO = "nao_analisado"

MOTIVO_AVISOS = (
    "os avisos dos motores (métodos divergentes, dívida elevada, liquidez não medida) "
    "ainda não são gravados pelo fechamento"
)
MOTIVO_NAO_ANALISADO = "ativo sem registro neste fechamento"
MOTIVO_SEM_CONTAGENS = "contagens do dia não gravadas"

MOTIVO_SEM_RELATORIO = "o risco da carteira ainda não foi calculado"

_COLUNAS_DO_DIA = (
    "dia, estado, as_of, inicio, fim, janela, retroativo, versao_codigo, contagens_json"
)


class BancoIndisponivel(RuntimeError):
    """O banco não existe, não abre ou não tem as tabelas esperadas."""


class SemFechamento(LookupError):
    """O dia pedido não tem fechamento, ou o banco não tem nenhum terminado."""


@contextmanager
def abrir(banco: Path) -> Iterator[sqlite3.Connection]:
    """Conexão somente leitura; qualquer erro do SQLite vira `BancoIndisponivel`."""
    if not banco.is_file():
        raise BancoIndisponivel(f"banco não encontrado: {banco}")
    try:
        with closing(
            sqlite3.connect(
                f"{banco.resolve().as_uri()}?mode=ro", uri=True, timeout=ESPERA_DO_BANCO
            )
        ) as conn:
            conn.execute("PRAGMA query_only = ON")
            yield conn
    except sqlite3.Error as erro:
        raise BancoIndisponivel(f"banco ilegível: {erro}") from erro


def _nao_finito(texto: str) -> None:
    raise ValueError(f"número não finito: {texto}")


def _objeto(texto: str) -> dict:
    """JSON de um objeto, sem `NaN` nem infinito; fora disso, `ValueError`."""
    valor = json.loads(texto, parse_constant=_nao_finito)
    if not isinstance(valor, dict):
        raise ValueError("não é um objeto JSON")
    return valor


def _contagens(texto: str | None) -> tuple[dict | None, str | None]:
    try:
        contagens = _objeto(texto or "{}")
    except ValueError as erro:
        return None, f"contagens do dia ilegíveis: {erro}"
    return (contagens, None) if contagens else (None, MOTIVO_SEM_CONTAGENS)


def _ativos_contados(contagens: dict | None) -> dict | None:
    ativos = (contagens or {}).get("ativos")
    return ativos if isinstance(ativos, dict) else None


def _mapa_de_motivos(contagens: dict | None, chave: str) -> dict[str, str]:
    mapa = (contagens or {}).get(chave)
    return {str(t): str(m) for t, m in mapa.items()} if isinstance(mapa, dict) else {}


def _dia(linha: tuple) -> dict[str, Any]:
    dia, estado, as_of, inicio, fim, janela, retroativo, versao, _ = linha
    return {
        "dia": dia,
        "estado": estado,
        "terminado": estado in ESTADOS_TERMINADOS,
        "as_of": as_of,
        "inicio": inicio,
        "fim": fim,
        "janela": janela,
        "retroativo": bool(retroativo),
        "versao_codigo": versao,
    }


# --- Fechamentos -----------------------------------------------------------------------------


def listar_fechamentos(conn: sqlite3.Connection, limite: int) -> list[dict]:
    """Os dias gravados, do mais novo para o mais antigo."""
    dias = []
    for linha in conn.execute(
        f"SELECT {_COLUNAS_DO_DIA} FROM fechamentos ORDER BY dia DESC LIMIT ?",
        (limite,),
    ):
        contagens, motivo = _contagens(linha[-1])
        ativos = _ativos_contados(contagens)
        dias.append(
            _dia(linha)
            | {
                "ativos": ativos,
                "motivo_ativos": None if ativos else motivo or MOTIVO_SEM_CONTAGENS,
            }
        )
    return dias


def ultimo_terminado(conn: sqlite3.Connection) -> str | None:
    """O dia mais recente com o fechamento terminado."""
    linha = conn.execute(
        "SELECT MAX(dia) FROM fechamentos WHERE estado IN (?, ?)", ESTADOS_TERMINADOS
    ).fetchone()
    return linha[0]


def resolver_dia(conn: sqlite3.Connection, dia: date | None) -> tuple[str, str]:
    """O dia pedido (ou o último terminado) e o estado dele."""
    texto = ultimo_terminado(conn) if dia is None else dia.isoformat()
    if texto is None:
        raise SemFechamento("nenhum fechamento terminado no banco")
    linha = conn.execute(
        "SELECT estado FROM fechamentos WHERE dia = ?", (texto,)
    ).fetchone()
    if linha is None:
        raise SemFechamento(f"sem fechamento registrado em {texto}")
    return texto, linha[0]


def situacao(conn: sqlite3.Connection, hoje: date) -> dict[str, Any]:
    """O dia mostrado por padrão, a idade dele e a execução mais recente.

    A execução mais recente pode ser outra: o fechamento de hoje em andamento ou que falhou não
    substitui o último terminado, e quem lê precisa saber dos dois.
    """
    ultimo = ultimo_terminado(conn)
    recente = conn.execute(
        "SELECT dia, estado FROM fechamentos ORDER BY dia DESC LIMIT 1"
    ).fetchone()
    return {
        "hoje": hoje.isoformat(),
        "ultimo_terminado": ultimo,
        "idade_dias": None
        if ultimo is None
        else (hoje - date.fromisoformat(ultimo)).days,
        "mais_recente": None
        if recente is None
        else {"dia": recente[0], "estado": recente[1]},
    }


def _digest(saida: Path, dia: str) -> tuple[dict | None, str | None]:
    caminho = saida / "digest" / f"{dia}.json"
    try:
        conteudo = _objeto(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, "digest do dia não encontrado na pasta de saída"
    except (OSError, ValueError) as erro:
        return None, f"digest do dia ilegível: {erro}"
    if conteudo.get("dia") != dia:
        return None, f"digest ilegível: o arquivo é do dia {conteudo.get('dia')!r}"
    return conteudo, None


def fechamento_do_dia(conn: sqlite3.Connection, saida: Path, dia: str) -> dict | None:
    """O resumo do dia: o estado vem do banco e o restante, do digest gravado."""
    linha = conn.execute(
        f"SELECT {_COLUNAS_DO_DIA} FROM fechamentos WHERE dia = ?", (dia,)
    ).fetchone()
    if linha is None:
        return None
    contagens, motivo_contagens = _contagens(linha[-1])
    conteudo, motivo_digest = _digest(saida, dia)
    registro = _dia(linha)
    do_digest = ((conteudo or {}).get("estado") or {}).get("estado")
    aviso = None
    if conteudo is not None and do_digest != registro["estado"]:
        aviso = (
            f"o digest registra o estado {do_digest!r} e o banco, "
            f"{registro['estado']!r}; vale o do banco"
        )
    return registro | {
        "contagens": contagens,
        "motivo_contagens": motivo_contagens,
        "digest": conteudo,
        "motivo_digest": motivo_digest,
        "aviso_digest": aviso,
    }


# --- Ativos ----------------------------------------------------------------------------------


def _situacao_do_ativo(
    ticker: str, lentes: list[bool], falhas: dict, sem_lentes: dict
) -> tuple[str, str | None]:
    """A situação do ativo no dia e o motivo, quando não há lente com valor."""
    if ticker in falhas:
        return FALHA, falhas[ticker]
    if any(lentes):
        return COM_VALOR, None
    if lentes:
        return SO_ABSTENCOES, None
    if ticker in sem_lentes:
        return SEM_LENTES, sem_lentes[ticker]
    return NAO_ANALISADO, MOTIVO_NAO_ANALISADO


def _contagens_do_dia(conn: sqlite3.Connection, dia: str) -> dict | None:
    linha = conn.execute(
        "SELECT contagens_json FROM fechamentos WHERE dia = ?", (dia,)
    ).fetchone()
    return _contagens(linha[0] if linha else None)[0]


def ativos_do_dia(conn: sqlite3.Connection, dia: str) -> list[dict]:
    """Todos os ativos do dia em ordem alfabética, inclusive os que falharam ou sem lentes."""
    contagens = _contagens_do_dia(conn, dia)
    falhas = _mapa_de_motivos(contagens, "falhas")
    sem_lentes = _mapa_de_motivos(contagens, "sem_lentes")
    por_ticker: dict[str, list[dict]] = {t: [] for t in (*falhas, *sem_lentes)}
    for ticker, metodo, versao, motivo in conn.execute(
        "SELECT ticker, metodo, versao, motivo_abstencao FROM resultados_analise "
        "WHERE as_of = ? AND tipo = ? AND execucao_id LIKE ? ORDER BY ticker, metodo, id",
        (dia, resultados.ORIGINAL, resultados.PREFIXO_FECHAMENTO + "%"),
    ):
        por_ticker.setdefault(ticker, []).append(
            {"lente": metodo, "versao": versao, "abstencao": motivo}
        )
    ativos = []
    for ticker, lentes in sorted(por_ticker.items()):
        nome, motivo = _situacao_do_ativo(
            ticker, [x["abstencao"] is None for x in lentes], falhas, sem_lentes
        )
        ativos.append(
            {"ticker": ticker, "situacao": nome, "motivo": motivo, "lentes": lentes}
        )
    return ativos


def filtrar(ativos: list[dict], busca: str, situacao: str | None) -> list[dict]:
    """Os ativos com o trecho no ticker e na situação pedida, na mesma ordem."""
    trecho = busca.strip().upper()
    return [
        a for a in ativos if trecho in a["ticker"] and situacao in (None, a["situacao"])
    ]


def _registro(registro: resultados.Registro) -> dict[str, Any]:
    return {
        "id": registro.id,
        "dia": registro.as_of,
        "lente": registro.metodo,
        "versao": registro.versao,
        "tipo": registro.tipo,
        "abstencao": registro.motivo_abstencao,
        "resultado": registro.resultado,
        "hash_resultado": registro.hash_resultado,
        "execucao_id": registro.execucao_id,
        "proveniencia": registro.proveniencia,
    }


def _do_fechamento(registros: list[resultados.Registro]) -> list[resultados.Registro]:
    prefixo = resultados.PREFIXO_FECHAMENTO
    return [r for r in registros if r.execucao_id.startswith(prefixo)]


def ativo_no_dia(conn: sqlite3.Connection, ticker: str, dia: str) -> dict[str, Any]:
    """As lentes do ativo no dia.

    Vale o registro original de cada lente e versão, como no digest. O recálculo do mesmo dia
    com outro resultado é uma divergência: acompanha a lente, sem substituir o original.
    """
    registros = _do_fechamento(
        resultados.buscar(conn, ticker, as_of=date.fromisoformat(dia))
    )
    lentes = []
    for original in (r for r in registros if r.tipo == resultados.ORIGINAL):
        recalculos = [
            _registro(r)
            for r in registros
            if r.tipo == resultados.RECALCULO
            and (r.metodo, r.versao) == (original.metodo, original.versao)
        ]
        lentes.append(_registro(original) | {"recalculos": recalculos})
    contagens = _contagens_do_dia(conn, dia)
    nome, motivo = _situacao_do_ativo(
        ticker,
        [x["abstencao"] is None for x in lentes],
        _mapa_de_motivos(contagens, "falhas"),
        _mapa_de_motivos(contagens, "sem_lentes"),
    )
    return {
        "ticker": ticker,
        "dia": dia,
        "situacao": nome,
        "motivo": motivo,
        "divergente": any(x["recalculos"] for x in lentes),
        "avisos": None,
        "motivo_avisos": MOTIVO_AVISOS,
        "lentes": lentes,
    }


def lentes_do_ativo(conn: sqlite3.Connection, ticker: str) -> list[str]:
    """As lentes que os fechamentos já gravaram para o ativo, em ordem alfabética."""
    return [
        nome
        for (nome,) in conn.execute(
            "SELECT DISTINCT metodo FROM resultados_analise "
            "WHERE ticker = ? AND execucao_id LIKE ? ORDER BY metodo",
            (ticker, resultados.PREFIXO_FECHAMENTO + "%"),
        )
    ]


def historico_do_ativo(
    conn: sqlite3.Connection, ticker: str, lente: str | None, limite: int
) -> dict[str, Any]:
    """Originais e recálculos dos fechamentos, do mais novo para o mais antigo."""
    registros = _do_fechamento(resultados.buscar(conn, ticker, metodo=lente))
    registros.sort(key=lambda r: (r.as_of, r.id), reverse=True)
    return {
        "ticker": ticker,
        "lente": lente,
        "total": len(registros),
        "registros": [_registro(r) for r in registros[:limite]],
    }


def carteira(conn: sqlite3.Connection) -> dict[str, Any]:
    """As posições cadastradas e o fechamento de cada uma no último pregão gravado.

    O pregão é um só para todas: ativo sem negócio nele fica sem preço, e não com um mais antigo.
    """
    ultimo = conn.execute(
        "SELECT data FROM precos WHERE tipo_mercado = '010' ORDER BY data DESC LIMIT 1"
    ).fetchone()
    pregao = ultimo[0] if ultimo else None
    posicoes = []
    for ticker, quantidade, preco_medio, desde in conn.execute(
        "SELECT ticker, quantidade, preco_medio, data_aporte FROM carteira_real "
        "ORDER BY ticker"
    ).fetchall():
        preco = conn.execute(
            "SELECT fechamento_centavos / 100.0 / fator_cotacao FROM precos "
            "WHERE codigo_negociacao = ? AND tipo_mercado = '010' AND data = ?",
            (ticker, pregao),
        ).fetchone()
        posicoes.append(
            {
                "ticker": ticker,
                "quantidade": quantidade,
                "preco_medio": preco_medio,
                "desde": desde,
                "preco": preco[0] if preco else None,
            }
        )
    return {"pregao": pregao, "posicoes": posicoes}


def relatorio_de_risco(saida: Path) -> dict[str, Any]:
    """O relatório de risco mais novo, `<saida>/risco/relatorio-<D>.json`, ou o motivo.

    Quem grava é `sentinela.cli risco`. Um arquivo ilegível não é trocado pelo anterior.
    """
    dias = []
    for arquivo in (saida / "risco").glob("relatorio-*.json"):
        texto = arquivo.stem.removeprefix("relatorio-")
        try:
            if date.fromisoformat(texto).isoformat() == texto:
                dias.append(texto)
        except ValueError:
            continue
    if not dias:
        return {"dia": None, "relatorio": None, "motivo": MOTIVO_SEM_RELATORIO}
    dia = max(dias)
    try:
        relatorio = _objeto(
            (saida / "risco" / f"relatorio-{dia}.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as erro:
        return {"dia": dia, "relatorio": None, "motivo": f"relatório ilegível: {erro}"}
    return {"dia": dia, "relatorio": relatorio, "motivo": None}
