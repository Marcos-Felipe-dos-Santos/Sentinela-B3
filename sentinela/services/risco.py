"""Risco descritivo da carteira (F4-7; ficha `docs/metodologia/risco.md`, aprovada em 07/12/2026).

Retrata exposições da carteira no fechamento D: concentração por ativo, classe, setor e grupo
(emissor pelo mesmo CNPJ), volatilidade, drawdown, correlação e sensibilidade observada a juros,
cada quadro com cobertura e motivo. Sem pontuação única, otimização ou indicação operacional.

A parte pura (concentração e estatísticas) não lê banco nem relógio; a leitura do banco fica nas
funções `*_do_banco`. A execução com a carteira real é só local, em `outputs/risco/`.
"""

from __future__ import annotations

import math
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from itertools import pairwise
from statistics import stdev

# Ficha §2: limiares operacionais de leitura aprovados para o piloto (disparo estritamente acima)
LIMITES = {"ativo": 0.15, "classe": 0.70, "setor": 0.35, "grupo": 0.25}
DIMENSOES = ("ativo", "classe", "setor", "grupo")
CLASSES_NO_ESCOPO = frozenset({"STOCK", "UNIT", "FII"})
CLASSES_RETORNO_TOTAL = frozenset({"STOCK", "UNIT"})

CLASSE_NAO_DEMONSTRADA = "classe não demonstrada"
SETOR_NAO_DEMONSTRADO = "setor não demonstrado"
GRUPO_NAO_DEMONSTRADO = "grupo não demonstrado"
INDETERMINADAS = frozenset(
    {CLASSE_NAO_DEMONSTRADA, SETOR_NAO_DEMONSTRADO, GRUPO_NAO_DEMONSTRADO}
)

# Ficha §3 e §4
JANELA_PREGOES = 756
MIN_RETORNOS = 504
PREGOES_POR_ANO = 252
MAX_SEMANAS = 156
MIN_SEMANAS = 104

ROTULO_FII = "retorno de preço, sem proventos"
ROTULO_CARTEIRA = (
    "série hipotética da composição em D (pesos de D constantes); "
    "não é o retorno realizado da carteira"
)
MOTIVO_SEM_IFIX = (
    "IFIX sem série oficial integrada: comparação de FII com benchmark abstida"
)
MOTIVO_COTA_FII = (
    "eventos de cota de FII sem carga no banco (decisão de 07/12/2026: carga na Fase 5): "
    "base de cotas comparável não demonstrada"
)
MOTIVO_CLASSE = "classe não demonstrada no índice em D: regra de retorno indeterminada"
MOTIVO_FORA_DO_ESCOPO = "fora do escopo da primeira versão (ações, units e FIIs)"
MOTIVO_VENDIDA = "posição vendida fora do escopo da primeira versão"
MOTIVO_RETROATIVO = "carteira sem histórico datado no banco: o quadro de um D passado não fixa as posições em D"


@dataclass(frozen=True)
class Posicao:
    """Uma posição comprada no corte de D, com a identidade do índice oficial em D."""

    ticker: str
    quantidade: float
    preco: float | None
    data_preco: date | None
    classe: str | None = None
    setor: str | None = None
    cnpj: str | None = None


def _positivo(valor: object) -> bool:
    return (
        isinstance(valor, (int, float))
        and not isinstance(valor, bool)
        and math.isfinite(valor)
        and valor > 0
    )


def _abstencao(motivo: str, **extra) -> dict:
    return {"motivo": motivo, **extra}


# --- Concentração (ficha §2) -----------------------------------------------------------------


def agregar(
    posicoes: Iterable[Posicao],
) -> tuple[list[Posicao], list[dict], str | None]:
    """Lotes da mesma identidade somados; fora do escopo à parte; motivo se não agregável.

    Devolve (posições no escopo, fora do escopo com motivo, motivo de abstenção ou `None`).
    """
    no_escopo: dict[str, Posicao] = {}
    fora: list[dict] = []
    for p in posicoes:
        vendida = (
            isinstance(p.quantidade, (int, float))
            and not isinstance(p.quantidade, bool)
            and math.isfinite(p.quantidade)
            and p.quantidade < 0
        )
        if vendida:
            fora.append(
                {"ticker": p.ticker, "classe": p.classe, "motivo": MOTIVO_VENDIDA}
            )
            continue
        if not _positivo(p.quantidade):
            return [], fora, f"quantidade não positiva ou não finita: {p.ticker}"
        # classe demonstrada fora do escopo sai do denominador; classe ausente (sem vínculo no
        # índice em D) fica nele, como «classe não demonstrada» (ficha §1: resíduo com peso)
        if p.classe is not None and p.classe not in CLASSES_NO_ESCOPO:
            fora.append(
                {
                    "ticker": p.ticker,
                    "classe": p.classe,
                    "motivo": MOTIVO_FORA_DO_ESCOPO,
                }
            )
            continue
        anterior = no_escopo.get(p.ticker)
        if anterior is None:
            no_escopo[p.ticker] = p
            continue
        if (anterior.preco, anterior.data_preco, anterior.classe, anterior.setor,
                anterior.cnpj) != (p.preco, p.data_preco, p.classe, p.setor, p.cnpj):  # fmt: skip
            return [], fora, f"lotes do mesmo ativo com corte divergente: {p.ticker}"
        no_escopo[p.ticker] = Posicao(
            p.ticker, anterior.quantidade + p.quantidade, p.preco, p.data_preco,
            p.classe, p.setor, p.cnpj,
        )  # fmt: skip
    return [no_escopo[t] for t in sorted(no_escopo)], fora, None


def _categoria(p: Posicao, dimensao: str) -> str:
    if dimensao == "ativo":
        return p.ticker
    if dimensao == "classe":
        return p.classe or CLASSE_NAO_DEMONSTRADA
    if dimensao == "setor":
        return p.setor or SETOR_NAO_DEMONSTRADO
    return p.cnpj or GRUPO_NAO_DEMONSTRADO


def concentracao(
    posicoes: Iterable[Posicao], limites: Mapping[str, float] = LIMITES
) -> dict:
    """Pesos por ativo, classe, setor e grupo e os alertas estritamente acima do limite.

    Sem denominador completo (cotação ausente ou de outro pregão), abstém o quadro inteiro. Uma
    categoria «não demonstrada» tem peso informado, mas nunca alerta.
    """
    validas, fora, motivo = agregar(posicoes)
    if motivo:
        return _abstencao(motivo, fora_do_escopo=fora)
    if not validas:
        return _abstencao("carteira sem posição no escopo", fora_do_escopo=fora)
    for p in validas:
        if not _positivo(p.preco) or p.data_preco is None:
            return _abstencao(
                f"cotação ausente no pregão do corte: {p.ticker}", fora_do_escopo=fora
            )
    datas = {p.data_preco for p in validas}
    if len(datas) != 1:
        return _abstencao(
            "cotações de pregões diferentes no corte", fora_do_escopo=fora
        )
    valores = {p.ticker: p.quantidade * p.preco for p in validas}
    total = math.fsum(valores.values())
    if not math.isfinite(total) or total <= 0:  # estouro ou produto que zera
        return _abstencao(
            "valor total da carteira não representável", fora_do_escopo=fora
        )
    pesos: dict[str, dict[str, float]] = {}
    alertas: list[dict] = []
    for dimensao in DIMENSOES:
        somas: dict[str, list[float]] = defaultdict(list)
        for p in validas:
            somas[_categoria(p, dimensao)].append(valores[p.ticker])
        pesos[dimensao] = {c: math.fsum(v) / total for c, v in sorted(somas.items())}
        limite = limites[dimensao]
        alertas += [
            {"dimensao": dimensao, "categoria": c, "peso": peso, "limite": limite}
            for c, peso in pesos[dimensao].items()
            if c not in INDETERMINADAS and peso > limite
        ]
    return {
        "motivo": None,
        "data_preco": datas.pop().isoformat(),
        "valor_total": total,
        "pesos": pesos,
        "alertas": alertas,
        "limites": dict(limites),
        "fora_do_escopo": fora,
    }


# --- Séries (ficha §3) -----------------------------------------------------------------------

Serie = Sequence[tuple[date, float | None]]


def _valido(r: object) -> bool:
    return isinstance(r, (int, float)) and not isinstance(r, bool) and math.isfinite(r)


def _cobertura(serie: Serie) -> dict:
    validos = [d for d, r in serie if _valido(r)]
    return {
        "pregoes": len(serie),
        "validos": len(validos),
        "proporcao": len(validos) / len(serie) if serie else 0.0,
        "inicio": validos[0].isoformat() if validos else None,
        "fim": validos[-1].isoformat() if validos else None,
    }


def volatilidade(serie: Serie) -> dict:
    """Desvio amostral (ddof=1) dos retornos diários válidos vezes √252; mínimo de 504."""
    cobertura = _cobertura(serie)
    valores = [r for _, r in serie if _valido(r)]
    if len(valores) < MIN_RETORNOS:
        return _abstencao(
            f"retornos válidos insuficientes: {len(valores)} < {MIN_RETORNOS}",
            cobertura=cobertura,
        )
    return {
        "motivo": None,
        "valor": stdev(valores) * math.sqrt(PREGOES_POR_ANO),
        "n": len(valores),
        "cobertura": cobertura,
    }


def drawdown(serie: Serie) -> dict:
    """`min_t (W_t / max_{s≤t} W_s − 1)` com W_0 = 1, numa janela contínua de ≥ 504 retornos.

    A janela vai do primeiro ao último retorno válido; lacuna interna abstém.
    """
    cobertura = _cobertura(serie)
    indices = [i for i, (_, r) in enumerate(serie) if _valido(r)]
    if not indices:
        return _abstencao("sem retorno válido na janela", cobertura=cobertura)
    janela = serie[indices[0] : indices[-1] + 1]
    if len(indices) != len(janela):
        return _abstencao("lacuna interna na janela do drawdown", cobertura=cobertura)
    if len(janela) < MIN_RETORNOS:
        return _abstencao(
            f"janela contínua insuficiente: {len(janela)} < {MIN_RETORNOS}",
            cobertura=cobertura,
        )
    riqueza, pico, pior = 1.0, 1.0, 0.0
    for _, r in janela:
        riqueza *= 1 + r
        pico = max(pico, riqueza)
        pior = min(pior, riqueza / pico - 1)
    return {
        "motivo": None,
        "valor": pior,
        "n": len(janela),
        "intervalo": [janela[0][0].isoformat(), janela[-1][0].isoformat()],
        "cobertura": cobertura,
    }


def correlacao(a: Serie, b: Serie) -> dict:
    """Pearson sobre a interseção de datas válidas, sem preencher lacunas; ≥ 504 pares."""
    da = {d: r for d, r in a if _valido(r)}
    pares = [(da[d], r) for d, r in b if _valido(r) and d in da]
    datas = sorted(d for d, r in b if _valido(r) and d in da)
    janela = [datas[0].isoformat(), datas[-1].isoformat()] if datas else None
    if len(pares) < MIN_RETORNOS:
        return _abstencao(
            f"pares válidos insuficientes: {len(pares)} < {MIN_RETORNOS}",
            n=len(pares),
            janela=janela,
        )
    xs, ys = zip(*pares, strict=True)
    mx, my = math.fsum(xs) / len(xs), math.fsum(ys) / len(ys)
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    syy = math.fsum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return _abstencao("variância nula numa das séries", n=len(pares), janela=janela)
    sxy = math.fsum((x - mx) * (y - my) for x, y in pares)
    return {
        "motivo": None,
        "valor": sxy / math.sqrt(sxx * syy),
        "n": len(pares),
        "janela": janela,
    }


def serie_carteira(
    pesos: Mapping[str, float], retornos: Mapping[str, Serie], datas: Sequence[date]
) -> list[tuple[date, float | None]]:
    """`r_p,t = Σ w_i r_i,t` só nos pregões em que todas as posições têm retorno válido."""
    por_ativo = {t: {d: r for d, r in s if _valido(r)} for t, s in retornos.items()}
    serie = []
    for dia in datas:
        if all(dia in por_ativo[t] for t in pesos):
            serie.append(
                (dia, math.fsum(w * por_ativo[t][dia] for t, w in pesos.items()))
            )
        else:
            serie.append((dia, None))
    return serie


# --- Sensibilidade a juros (ficha §4) --------------------------------------------------------


def ultimos_da_semana(datas: Sequence[date]) -> list[date]:
    """O último pregão de cada semana ISO, em ordem."""
    por_semana: dict[tuple[int, int], date] = {}
    for dia in sorted(datas):
        por_semana[dia.isocalendar()[:2]] = dia
    return [por_semana[s] for s in sorted(por_semana)]


def semanal(
    serie: Serie, fechamentos: Sequence[date]
) -> list[tuple[date, float | None]]:
    """Retorno entre fechamentos semanais consecutivos, encadeando os diários do intervalo.

    Um retorno diário ausente no intervalo deixa a semana ausente (sem atravessar lacunas).
    """
    diarios = dict(serie)
    ordenadas = sorted(diarios)
    saida = []
    for anterior, atual in pairwise(fechamentos):
        dentro = [d for d in ordenadas if anterior < d <= atual]
        if not dentro or not all(_valido(diarios[d]) for d in dentro):
            saida.append((atual, None))
            continue
        saida.append((atual, math.prod(1 + diarios[d] for d in dentro) - 1))
    return saida


def variacao_da_taxa(
    taxas: Mapping[date, tuple[float, object] | None], fechamentos: Sequence[date]
) -> list[tuple[date, float | None]]:
    """Δ da taxa real (pp) entre fechamentos semanais, com cesta comparável nos dois pontos.

    `taxas[d]` é (taxa em pp, chave da composição da cesta) observada no próprio pregão `d`.
    """
    saida = []
    for anterior, atual in pairwise(fechamentos):
        a, b = taxas.get(anterior), taxas.get(atual)
        if (
            a is None
            or b is None
            or a[1] != b[1]
            or not (_valido(a[0]) and _valido(b[0]))
        ):
            saida.append((atual, None))
            continue
        saida.append((atual, b[0] - a[0]))
    return saida


def sensibilidade(
    retorno: Serie, delta_taxa: Serie, controles: Sequence[Serie]
) -> dict:
    """MQO com intercepto: retorno semanal ~ Δ taxa real (pp) + benchmarks de controle.

    Usa as últimas 156 semanas com todos os termos válidos, mínimo de 104 pares, variância
    positiva da taxa e posto completo. O coeficiente sai em pp de retorno por +1 pp de taxa.
    """
    import numpy as np

    dt = {d: v for d, v in delta_taxa if _valido(v)}
    cs = [{d: v for d, v in c if _valido(v)} for c in controles]
    linhas = [
        (d, y, dt[d], *(c[d] for c in cs))
        for d, y in retorno
        if _valido(y) and d in dt and all(d in c for c in cs)
    ][-MAX_SEMANAS:]
    if len(linhas) < MIN_SEMANAS:
        return _abstencao(
            f"semanas válidas insuficientes: {len(linhas)} < {MIN_SEMANAS}",
            n=len(linhas),
        )
    y = np.array([linha[1] for linha in linhas])
    x = np.array([[1.0, *linha[2:]] for linha in linhas])
    if (
        len(set(x[:, 1].tolist())) < 2
    ):  # valores todos iguais, sem resíduo de ponto flutuante
        return _abstencao("variância nula da taxa real", n=len(linhas))
    if np.linalg.matrix_rank(x) < x.shape[1]:
        return _abstencao("regressão singular: posto incompleto", n=len(linhas))
    beta, *_ = np.linalg.lstsq(x, y, rcond=None)
    residuo = y - x @ beta
    total = float(np.sum((y - y.mean()) ** 2))
    r2 = 1 - float(np.sum(residuo**2)) / total if total > 0 else None
    return {
        "motivo": None,
        "coeficiente_pp": float(beta[1]) * 100,
        "r2": r2,
        "n": len(linhas),
        "janela": [linhas[0][0].isoformat(), linhas[-1][0].isoformat()],
        "aviso": (
            "associação histórica descritiva, com risco de confundimento e mudança de "
            "regime; sem uso em valuation ou no limiar de concentração"
        ),
    }


# --- Leitura do banco ------------------------------------------------------------------------

VERSAO = "1.0.0"
MOTIVO_SEM_CARTEIRA = "carteira sem posição registrada no banco"


def pregoes_do_banco(conn, dia: date, n: int = JANELA_PREGOES) -> list[date]:
    """Calendário dos últimos pregões encerrados antes de D, desde o início da carga."""
    from sentinela.services.fechamento import dia_util_anterior

    (primeira,) = conn.execute(
        "SELECT MIN(data) FROM precos WHERE tipo_mercado = '010' AND data < ?",
        (dia.isoformat(),),
    ).fetchone()
    if primeira is None:
        return []
    inicio = date.fromisoformat(primeira)
    pregoes = []
    atual = dia_util_anterior(dia)
    while atual >= inicio and len(pregoes) < n:
        pregoes.append(atual)
        atual = dia_util_anterior(atual)
    return pregoes[::-1]


def carteira_do_banco(conn) -> list[tuple[str, float]]:
    """(ticker, quantidade) de `carteira_real`; sem a tabela, carteira vazia."""
    try:
        linhas = conn.execute(
            "SELECT ticker, quantidade FROM carteira_real ORDER BY ticker"
        ).fetchall()
    except sqlite3.OperationalError as erro:
        if "no such table" not in str(erro):
            raise
        return []
    return [(str(t).strip().upper(), q) for t, q in linhas]


def posicoes_do_banco(
    conn, carteira: Iterable[tuple[str, float]], pregao: date | None, indice
) -> list[Posicao]:
    """Posições com o fechamento do pregão do corte e a identidade do índice oficial em D."""
    posicoes = []
    for ticker, quantidade in carteira:
        preco = None
        if pregao is not None:
            linha = conn.execute(
                "SELECT fechamento_centavos, fator_cotacao FROM precos "
                "WHERE codigo_negociacao = ? AND tipo_mercado = '010' AND data = ?",
                (ticker, pregao.isoformat()),
            ).fetchone()
            if linha is not None:  # `fator_cotacao > 0` pela CHECK da migração
                preco = linha[0] / 100 / linha[1]
        registro = indice.buscar(ticker)
        posicoes.append(
            Posicao(
                ticker, quantidade, preco, pregao,
                getattr(registro, "classe", None), getattr(registro, "setor", None),
                getattr(registro, "cnpj", None),
            )
        )  # fmt: skip
    return posicoes


def concentracao_do_banco(conn, dia: date, indice, *, retroativo: bool = False) -> dict:
    """O quadro de concentração de D com a carteira do banco (a parte que vai ao digest).

    A `carteira_real` não guarda histórico: num D passado (`retroativo`), abstém.
    """
    if retroativo:
        return _abstencao(MOTIVO_RETROATIVO, fora_do_escopo=[])
    carteira = carteira_do_banco(conn)
    if not carteira:
        return _abstencao(MOTIVO_SEM_CARTEIRA, fora_do_escopo=[])
    pregoes = pregoes_do_banco(conn, dia, 1)
    pregao = pregoes[-1] if pregoes else None
    return concentracao(posicoes_do_banco(conn, carteira, pregao, indice))


def retornos_do_ibovespa(
    conn, pregoes: Sequence[date]
) -> list[tuple[date, float | None]]:
    """Variação do Ibovespa entre pregões adjacentes; um fechamento ausente deixa o dia ausente."""
    from sentinela.data.providers import b3_indices

    if not pregoes:
        return []
    fim = pregoes[-1]
    valores = {
        date.fromisoformat(r["data"]): r["valor"]
        for r in b3_indices.benchmarks_ate(
            conn, "IBOV", date.fromordinal(fim.toordinal() + 1)
        )
    }
    saida = []
    for anterior, atual in pairwise(pregoes):
        a, b = valores.get(anterior), valores.get(atual)
        saida.append((atual, b / a - 1 if _positivo(a) and _positivo(b) else None))
    return saida


def retornos_totais(
    calcular, ticker: str, cnpj: str | None, pregoes: Sequence[date], *,
    com_carga: set[date] | None = None,
) -> tuple[list[tuple[date, float | None]], dict[str, int]]:
    """Retorno total nominal entre pregões adjacentes pela regra do backtest (F3-8).

    `calcular(ticker, cnpj, inicio, fim)` devolve o dicionário de `retorno_total` (retorno ou
    abstenção). Os motivos das abstenções são contados.
    """
    serie, motivos = [], defaultdict(int)
    for anterior, atual in pairwise(pregoes):
        if com_carga is not None and (anterior not in com_carga or atual not in com_carga):
            serie.append((atual, None))
            motivos["pregão oficial sem carga COTAHIST"] += 1
            continue
        resultado = calcular(ticker, cnpj, anterior, atual)
        valor = resultado.get("retorno")
        if _valido(valor):
            serie.append((atual, valor))
        else:
            serie.append((atual, None))
            motivos[resultado.get("abstencao") or "retorno indisponível"] += 1
    return serie, dict(motivos)


def ntnb_por_pregao(
    conn, dia: date, datas: Iterable[date]
) -> dict[date, tuple[float, tuple]]:
    """Taxa real média da cesta NTN-B (pp) observada em cada pregão, com a chave da cesta.

    A cesta é a da ficha 1.1 (`tesouro.selecionar_ofertas`), lida do `series_macro` até D; só
    entra o pregão cuja data-base é o próprio pregão.
    """
    import json

    from sentinela.data.providers import macro
    from sentinela.data.providers.tesouro import ler_csv, selecionar_ofertas

    linhas = macro._ultimas(  # a mesma leitura do `registro_do_banco` (BUG-3-23)
        conn,
        "s.serie LIKE 'tesouro|%' AND s.data <= ? AND s.coleta = ("
        "SELECT MAX(t.coleta) FROM series_macro t WHERE t.serie LIKE 'tesouro|%')",
        (macro.ultima_data_publicada(
            datetime.combine(dia, time.min, macro.FUSO), macro.PUBLICACAO_TESOURO
        ).isoformat(),),
    )
    if not linhas:
        return {}
    detalhes = [json.loads(linha[4]) for linha in linhas]
    texto = (
        "\n".join([detalhes[0]["cabecalho"], *(d["linha"] for d in detalhes)]) + "\n"
    )
    titulos = ler_csv(texto, as_of=dia, validar_aplicacao=False)
    taxas = {}
    for alvo in sorted(set(datas)):
        cesta = selecionar_ofertas(tuple(t for t in titulos if t.data_base <= alvo))
        if cesta.motivo or cesta.data_base != alvo or not cesta.titulos:
            continue
        valores = [t.taxa_aplicacao.valor for t in cesta.titulos]
        if not all(_valido(v) for v in valores):
            continue
        chave = tuple(sorted((t.tipo, t.vencimento.isoformat()) for t in cesta.titulos))
        taxas[alvo] = (math.fsum(valores) / len(valores) * 100, chave)
    return taxas


# --- Relatório completo (local, `outputs/risco/`) --------------------------------------------


def _metricas(serie: Serie, ibov: Serie, *, fii: bool) -> dict:
    return {
        "volatilidade": volatilidade(serie),
        "drawdown": drawdown(serie),
        "correlacao_ibovespa": (
            _abstencao(MOTIVO_SEM_IFIX) if fii else correlacao(serie, ibov)
        ),
    }


def avaliar(
    conn,
    dia: date,
    indice,
    *,
    calcular_retorno,
    carteira: Sequence[tuple[str, float]] | None = None,
    retroativo: bool = False,
) -> dict:
    """O quadro de risco de D: concentração, séries por ativo e da carteira e juros.

    `calcular_retorno(ticker, cnpj, inicio, fim)` é a regra do retorno total (backtest). FII:
    sem eventos de cota no banco até a Fase 5, as métricas de série abstêm com o motivo.
    """
    carteira = carteira_do_banco(conn) if carteira is None else list(carteira)
    pregoes = pregoes_do_banco(conn, dia)
    posicoes = posicoes_do_banco(
        conn, carteira, pregoes[-1] if pregoes else None, indice
    )
    if retroativo:
        quadro = _abstencao(MOTIVO_RETROATIVO, fora_do_escopo=[])
    elif carteira:
        quadro = concentracao(posicoes)
    else:
        quadro = _abstencao(MOTIVO_SEM_CARTEIRA, fora_do_escopo=[])
    relatorio = {
        "versao": VERSAO,
        "dia": dia.isoformat(),
        "janela": {
            "pregoes": len(pregoes),
            "inicio": pregoes[0].isoformat() if pregoes else None,
            "fim": pregoes[-1].isoformat() if pregoes else None,
        },
        "concentracao": quadro,
        "ativos": {},
        "correlacoes": {},
        "carteira": None,
        "fontes": {
            "precos": "COTAHIST (precos, mercado à vista)",
            "ibovespa": "B3 (benchmarks, IBOV)",
            "taxa_real": "Tesouro Direto (series_macro), cesta NTN-B da ficha 1.1",
            "retorno_total": "regra do backtest (backtesting.backtest_pit.retorno_total)",
        },
    }
    if quadro.get("motivo"):
        relatorio["carteira"] = _abstencao(quadro["motivo"])
        return relatorio
    pesos = quadro["pesos"]["ativo"]
    identidades = {p.ticker: p for p in posicoes}
    com_carga = {
        date.fromisoformat(data)
        for (data,) in conn.execute(
            "SELECT DISTINCT data FROM precos WHERE tipo_mercado = '010' "
            "AND data >= ? AND data < ?", (pregoes[0].isoformat(), dia.isoformat()),
        )
    }
    ibov = retornos_do_ibovespa(conn, pregoes)
    fechamentos = ultimos_da_semana(pregoes)
    ibov_semanal = semanal(ibov, fechamentos)
    delta = variacao_da_taxa(ntnb_por_pregao(conn, dia, fechamentos), fechamentos)
    series: dict[str, Serie] = {}
    tem_fii = False
    for ticker in sorted(pesos):
        posicao = identidades[ticker]
        fii = posicao.classe == "FII"
        tem_fii = tem_fii or fii
        if fii:
            relatorio["ativos"][ticker] = {
                "classe": posicao.classe,
                "rotulo": ROTULO_FII,
                "motivo": MOTIVO_COTA_FII,
                "volatilidade": _abstencao(MOTIVO_COTA_FII),
                "drawdown": _abstencao(MOTIVO_COTA_FII),
                "correlacao_ibovespa": _abstencao(MOTIVO_SEM_IFIX),
                "sensibilidade_juros": _abstencao(MOTIVO_COTA_FII),
            }
            series[ticker] = [(d, None) for d in pregoes[1:]]
            continue
        if posicao.classe not in CLASSES_RETORNO_TOTAL:
            relatorio["ativos"][ticker] = {
                "classe": posicao.classe,
                "motivo": MOTIVO_CLASSE,
                "volatilidade": _abstencao(MOTIVO_CLASSE),
                "drawdown": _abstencao(MOTIVO_CLASSE),
                "correlacao_ibovespa": _abstencao(MOTIVO_CLASSE),
                "sensibilidade_juros": _abstencao(MOTIVO_CLASSE),
            }
            series[ticker] = [(d, None) for d in pregoes[1:]]
            continue
        serie, motivos = retornos_totais(
            calcular_retorno, ticker, posicao.cnpj, pregoes, com_carga=com_carga
        )
        series[ticker] = serie
        relatorio["ativos"][ticker] = {
            "classe": posicao.classe,
            "rotulo": "retorno total nominal em reais",
            "abstencoes_diarias": motivos,
            **_metricas(serie, ibov, fii=False),
            "sensibilidade_juros": sensibilidade(
                semanal(serie, fechamentos), delta, [ibov_semanal]
            ),
        }
    tickers = sorted(pesos)
    for i, a in enumerate(tickers):
        for b in tickers[i + 1 :]:
            relatorio["correlacoes"][f"{a}|{b}"] = correlacao(series[a], series[b])
    carteira_serie = serie_carteira(pesos, series, pregoes[1:])
    relatorio["carteira"] = {
        "rotulo": ROTULO_CARTEIRA + (f"; FIIs: {ROTULO_FII}" if tem_fii else ""),
        "volatilidade": volatilidade(carteira_serie),
        "drawdown": drawdown(carteira_serie),
        "correlacao_ibovespa": correlacao(carteira_serie, ibov),
        "correlacao_ifix": _abstencao(MOTIVO_SEM_IFIX) if tem_fii else None,
        "sensibilidade_juros": (
            _abstencao("benchmark exigido ausente: " + MOTIVO_SEM_IFIX)
            if tem_fii
            else sensibilidade(
                semanal(carteira_serie, fechamentos), delta, [ibov_semanal]
            )
        ),
    }
    return relatorio


def _cadastro():
    """O cadastro da CVM guardado do motor (`historico.CADASTRO`); sem arquivo, vazio."""
    import pandas as pd

    from sentinela.services import historico

    if historico.CADASTRO.is_file():
        return pd.read_csv(historico.CADASTRO, sep=";", encoding="latin-1", dtype=str)
    return pd.DataFrame(columns=["CNPJ_CIA", "DENOM_SOCIAL", "SIT", "CD_CVM",
                                 "SETOR_ATIV", "CONTROLE_ACIONARIO"])  # fmt: skip


def indice_do_banco(conn, dia: date):
    """O índice oficial em D (`universo.indice_em`), com o cadastro da CVM guardado."""
    from sentinela.data.referencia import universo

    return universo.indice_em(conn, dia, _cadastro())


def retorno_do_backtest(conn, dia: date):
    """`calcular(ticker, cnpj, inicio, fim)` pela regra de retorno total do backtest (F3-8).

    Proventos e eventos em ações com prova até o fim de cada par de pregões; o CDI e o Ibovespa
    do backtest ficam sem uso aqui.
    """
    from pathlib import Path

    from backtesting.backtest_pit import BacktestPIT
    from sentinela.data.providers import b3_indices, b3_proventos, macro

    motor = BacktestPIT(
        conn,
        _cadastro(),
        hoje=dia,
        cache_dir=Path.home() / ".cache" / "sentinela-risco",
    )
    datas = pregoes_do_banco(conn, dia, JANELA_PREGOES + 1)
    ate_cdi = macro.ultima_data_publicada(
        datetime.combine(dia, time.min, macro.FUSO), macro.PUBLICACAO_CDI
    )
    benchmarks = {
        "IBOV": b3_indices.benchmarks_ate(conn, "IBOV", dia),
        "CDI": b3_indices.benchmarks_ate(conn, "CDI", ate_cdi + timedelta(days=1)),
    }

    def calcular(ticker: str, cnpj: str | None, inicio: date, fim: date) -> dict:
        return motor._retornos(  # a regra do retorno total, sem reimplementação
            ticker, cnpj, inicio, fim, datas, benchmarks, b3_proventos
        )[0]

    return calcular
