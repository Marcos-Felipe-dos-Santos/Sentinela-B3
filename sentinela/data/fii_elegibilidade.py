"""Elegibilidade do FII para a lente de rendimento (F2B-2; ficha FII 1.1, §2 a §4 e §3a).

- **Tipo** pela composição do `ativo_passivo` do Informe Mensal (regra do universo inicial):
  fração da soma de recebíveis ("papel"), de imóveis, terrenos, direitos reais e participações
  imobiliárias ("tijolo") e de cotas de FII ("fundo de fundos"); o tipo é o que passa de 50%.
  Caixa e renda fixa ficam fora da base. Célula vazia conta zero; negativa, não numérica,
  base zero ou sem maioria estrita: classificação desconhecida.
- **Eventos de cota** pela relação da B3 (`fundsCall`, `stockDividends`): desdobramento ou
  grupamento com data na janela abstém; resposta inválida é fonte indisponível (§3a, (b)).
- **Conferência** do rendimento reconstruído com o rendimento oficial por cota da B3
  (`cashDividends`), mês a mês, arredondado a duas casas: diferença gera aviso, sem
  abstenção (§3a, (a)).

Função pura: sem rede, sem relógio, sem `config`.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from itertools import pairwise

TOTAL_IMOVEIS = "Direitos_Bens_Imoveis"
# Subitens do total acima: nas 8.360 linhas de 2026 com imóveis, o total é sempre a soma deles.
SUBITENS_IMOVEIS = (
    "Terrenos",
    "Imoveis_Renda_Acabados",
    "Imoveis_Renda_Construcao",
    "Imoveis_Venda_Acabados",
    "Imoveis_Venda_Construcao",
    "Outros_Direitos_Reais",
)
TOLERANCIA_IMOVEIS = 0.01  # diferença relativa entre o total e a soma dos subitens
TIJOLO = (
    TOTAL_IMOVEIS,
    *SUBITENS_IMOVEIS,
    "Acoes_Sociedades_Atividades_FII",
    "Cotas_Sociedades_Atividades_FII",
)
PAPEL = ("CRI", "CRI_CRA", "Letras_Hipotecarias", "LCI", "LCI_LCA", "LIG")
FUNDO_DE_FUNDOS = ("FII",)
_GRUPOS = (("tijolo", TIJOLO), ("papel", PAPEL), ("fundo de fundos", FUNDO_DE_FUNDOS))

MOTIVO_TIPO_DESCONHECIDO = "classificação de FII desconhecida"
EVENTOS_DE_BASE = {"DESDOBRAMENTO": "desdobramento", "GRUPAMENTO": "grupamento"}
AVISO_SEM_CONFERENCIA = "conferência do rendimento com a B3 indisponível"
MESES = (
    "JANEIRO",
    "FEVEREIRO",
    "MARÇO",
    "ABRIL",
    "MAIO",
    "JUNHO",
    "JULHO",
    "AGOSTO",
    "SETEMBRO",
    "OUTUBRO",
    "NOVEMBRO",
    "DEZEMBRO",
)


@dataclass(frozen=True)
class Abstencao:
    motivo: str


def _numero(bruto: object) -> float | None:
    """Número do CSV ou da B3 (vírgula ou ponto decimal); `None` sem número finito."""
    if isinstance(bruto, bool):
        return None
    try:
        numero = float(str(bruto).strip().replace(",", "."))
    except ValueError:
        return None
    return numero if math.isfinite(numero) else None


def _vazio(bruto: object) -> bool:
    return (
        bruto is None
        or (isinstance(bruto, float) and math.isnan(bruto))
        or (isinstance(bruto, str) and not bruto.strip())
    )


def forma(bruto: object) -> tuple:
    """Vazio, número ou inválido, separados, para comparar células (F2B-57, BUG-2B-37)."""
    if _vazio(bruto):
        return ("vazio",)
    numero = _numero(bruto)
    return (
        ("numero", numero) if numero is not None else ("invalido", str(bruto).strip())
    )


def posicoes(linha: Mapping) -> tuple:
    """As posições da classificação, cada uma pela `forma`, para comparar composições."""
    return tuple(forma(linha.get(c)) for _, colunas in _GRUPOS for c in colunas)


def tipo_pela_composicao(linha: Mapping) -> str | Abstencao:
    """Tijolo, papel ou fundo de fundos pela maioria estrita da base; senão, abstenção."""
    somas = {}
    valores = {}
    for tipo, colunas in _GRUPOS:
        soma = 0.0
        for coluna in colunas:
            bruto = linha.get(coluna)
            if _vazio(bruto):
                continue
            valor = _numero(bruto)
            if valor is None:
                return Abstencao(f"{MOTIVO_TIPO_DESCONHECIDO}: {coluna} não numérico")
            if valor < 0:
                return Abstencao(f"{MOTIVO_TIPO_DESCONHECIDO}: {coluna} negativo")
            valores[coluna] = valor
            soma += valor
        somas[tipo] = soma
    # F4B-24: imóveis entram uma vez, pelo total ou pelos subitens, nunca pelos dois.
    total = valores.get(TOTAL_IMOVEIS, 0.0)
    subitens = sum(valores.get(c, 0.0) for c in SUBITENS_IMOVEIS)
    if total and subitens:
        if abs(total - subitens) > TOLERANCIA_IMOVEIS * max(total, subitens):
            return Abstencao(
                f"{MOTIVO_TIPO_DESCONHECIDO}: total de imóveis difere da soma dos subitens"
            )
        somas["tijolo"] -= subitens
    base = sum(somas.values())
    if not math.isfinite(base) or base <= 0:
        return Abstencao(f"{MOTIVO_TIPO_DESCONHECIDO}: base zero")
    for tipo, soma in somas.items():
        if soma / base > 0.5:
            return tipo
    return Abstencao(f"{MOTIVO_TIPO_DESCONHECIDO}: sem maioria estrita")


def resposta_b3_valida(resposta: object, codigo: str) -> bool:
    """Sucesso com a estrutura esperada e o próprio fundo (complemento (b) da §3a).

    Código desconhecido da B3 devolve um registro genérico ("ISIN GENERIC") com listas
    vazias: não é o fundo e não prova ausência de evento.
    """
    return (
        isinstance(resposta, Mapping)
        and isinstance(resposta.get("cashDividends"), list)
        and isinstance(resposta.get("stockDividends"), list)
        and str(resposta.get("code") or "").strip().upper() == codigo.upper()
        and str(resposta.get("fund") or "").strip().upper() != "ISIN GENERIC"
    )


def ler_data(bruto: object) -> date | None:
    texto = str(bruto or "").strip()
    try:
        dia, mes, ano = (int(p) for p in texto.split("/"))
        return date(ano, mes, dia)
    except ValueError:
        return None


def evento_de_cota(
    stock_dividends: Iterable[Mapping], inicio: date, fim: date
) -> str | None:
    """Motivo da abstenção por desdobramento ou grupamento oficial em [inicio, fim], ou `None`.

    Evento de base com data ilegível não demonstra continuidade: também abstém.
    """
    for evento in stock_dividends:
        nome = EVENTOS_DE_BASE.get(str(evento.get("label") or "").strip().upper())
        if nome is None:
            continue
        dia = ler_data(evento.get("lastDatePrior"))
        if dia is None:
            return f"{nome} com data ilegível: continuidade da base não demonstrável"
        if inicio <= dia <= fim:
            return f"{nome} oficial na janela ({dia.isoformat()}): base de cota incompatível"
    return None


def _mes_da_b3(relacionado: object) -> str | None:
    """ "SETEMBRO/2026" → "2026-09"."""
    try:
        nome, ano = str(relacionado or "").strip().upper().split("/")
        return f"{int(ano):04d}-{MESES.index(nome) + 1:02d}"
    except ValueError:
        return None


def conferencia_b3(
    rendimentos: Mapping[str, float],
    cash_dividends: Iterable[Mapping] | None,
    isin: str | None,
) -> list[str]:
    """Avisos da conferência mês a mês (AAAA-MM → R$/cota) com a B3, em duas casas."""
    if cash_dividends is None or not isin:
        return [AVISO_SEM_CONFERENCIA]
    da_b3: dict[str, float] = {}
    for pagamento in cash_dividends:
        if str(pagamento.get("isinCode") or "").strip() != isin:
            continue
        mes = _mes_da_b3(pagamento.get("relatedTo"))
        valor = _numero(pagamento.get("rate"))
        if mes is None or valor is None:
            continue
        da_b3[mes] = da_b3.get(mes, 0.0) + valor
    divergentes, sem_b3 = [], []
    for mes, valor in sorted(rendimentos.items()):
        if mes not in da_b3:
            sem_b3.append(mes)
        elif round(valor, 2) != round(da_b3[mes], 2):
            divergentes.append(
                f"{mes} Informe R$ {valor:.2f}, B3 R$ {da_b3[mes]:.2f}".replace(
                    ".", ","
                )
            )
    avisos = []
    if divergentes:
        avisos.append("rendimento do Informe diverge da B3: " + "; ".join(divergentes))
    if sem_b3:
        avisos.append("rendimento sem valor da B3 para conferir: " + ", ".join(sem_b3))
    return avisos


# ── Ficha FII 1.4 (§3d, aprovada pelo Marcos em 05/12/2026): caminho histórico sem a B3 ──
# D1: continuidade por cota pelo Informe; D2: cobertura de preço pelo COTAHIST até D.

BANDA_VP = 0.25  # D1: −0,25 ≤ v ≤ 0,25, inclusiva
BANDA_PRECO = 0.25  # D2: −0,25 ≤ P_t/P_(t−1) − 1 ≤ 0,25
# Só arredondamento de ponto flutuante: um 5 para 4 tem `p = 0` exato na conta, mas
# `1,25 × 0,8` sobre VPs reais sai com resíduo da ordem de 1e-16. Não é parâmetro econômico.
TOLERANCIA_NUMERICA = 1e-12
# Aprovado pelo Marcos em 05/12/2026 (noite), depois da calibração do F4-D02c (ficha 1.4, D1).
K_PL_APROVADO: float | None = 0.5
# Variação relativa de cotas abaixo disto é resíduo de cotas fracionárias e conta como cotas
# constantes, nos dois sentidos (decisão do Marcos de 05/12/2026, noite; DD-108).
DE_MINIMIS_COTAS = 1e-6
MOTIVO_SALTO_VP = "salto de VP por cota fora da banda de ±25% ({mes})"
MOTIVO_REDUCAO = "redução de cotas ({mes}): continuidade não demonstrável"
MOTIVO_EMISSAO = (
    "evento de cotas inexplicado ({mes}): aumento de cotas sem k_PL aprovado"
)
MOTIVO_PL_NAO_FINITO = "PL implícito não finito na continuidade de cotas ({mes})"
MOTIVO_SUSPEITA = (
    "suspeita de desdobramento ou bonificação: PL sem aumento compatível ({mes})"
)
MOTIVO_SEM_ISIN = "ISIN do Informe ausente: identidade com o COTAHIST não demonstrada"
MOTIVO_SEM_ANCORA = "sem fechamento elegível do fundo no mês final do Informe ({mes})"
MOTIVO_LACUNA = (
    "{faltantes} pregão(ões) esperado(s) sem negociação ou registro válido do fundo "
    "de {inicio} a {fim} (tolerância zero): {causa}"
)
CAUSA_SEM_NEGOCIO = "falta de negócio do fundo"
CAUSA_PRECO_INVALIDO = "preço inválido"
MOTIVO_SALTO_PRECO = "salto de preço fora da banda de ±25% de {antes} a {depois}"
MOTIVO_PRECO_FORA = "preço de análise fora da cobertura elegível do COTAHIST"


def _aporte_abaixo_do_limiar(
    q0: float, q1: float, vp0: float, vp1: float, k_pl: float
) -> bool:
    """Compara p/q pela forma algébrica exata dos números decimais do Informe."""
    cotas0, cotas1, valor0, valor1 = (
        Fraction(str(valor)) for valor in (q0, q1, vp0, vp1)
    )
    aporte = cotas1 * valor1 - cotas0 * valor0
    base = (cotas1 - cotas0) * valor0
    return aporte < Fraction(str(k_pl)) * base


def continuidade_de_cotas(
    serie: list[tuple[str, float, float]], k_pl: float | None = K_PL_APROVADO
) -> list[dict] | Abstencao:
    """D1 sobre `(mês, cotas, VP por cota)` do mais antigo ao mais recente, ou a abstenção.

    Para cada par adjacente, `q`, `v` e `p` da ficha. Fora da banda de VP abstém; `|q|`
    abaixo de `DE_MINIMIS_COTAS` conta como cotas constantes; `q < 0` abstém; `q > 0` com `p ≤ 0` abstém por suspeita de desdobramento ou bonificação; com
    `p > 0`, sem `k_pl` aprovado abstém por evento inexplicado, e com ele exige `p/q ≥ k_pl`.
    Devolve, por par, cotas, VP e PL dos dois meses e `q`, `v` e `p`. Pré-condição: cotas e
    VP positivos e finitos (garantidos pelas guardas do Informe em `rendimento_fii.avaliar`).
    """
    pares = []
    for (_, q0, vp0), (mes, q1, vp1) in pairwise(serie):
        q, v = q1 / q0 - 1, vp1 / vp0 - 1
        pl0, pl1 = q0 * vp0, q1 * vp1
        p = pl1 / pl0 - 1 if pl0 else math.nan
        if not all(map(math.isfinite, (pl0, pl1, p))):
            return Abstencao(MOTIVO_PL_NAO_FINITO.format(mes=mes))
        if not -BANDA_VP <= v <= BANDA_VP:
            return Abstencao(MOTIVO_SALTO_VP.format(mes=mes))
        if q <= -DE_MINIMIS_COTAS:
            return Abstencao(MOTIVO_REDUCAO.format(mes=mes))
        if q >= DE_MINIMIS_COTAS:
            if p <= TOLERANCIA_NUMERICA or (
                k_pl is not None and _aporte_abaixo_do_limiar(q0, q1, vp0, vp1, k_pl)
            ):
                return Abstencao(MOTIVO_SUSPEITA.format(mes=mes))
            if k_pl is None:
                return Abstencao(MOTIVO_EMISSAO.format(mes=mes))
        pares.append(
            {
                "mes": mes,
                "cotas": (q0, q1),
                "vp": (vp0, vp1),
                "pl": (pl0, pl1),
                "q": q,
                "v": v,
                "p": p,
            }
        )
    return pares


def cobertura_de_precos(
    calendario: object,
    fechamentos: Mapping[str, list[float]],
    *,
    ancora: str,
    preco: object,
    data_preco: object,
) -> dict | Abstencao:
    """D2: cada pregão esperado depois da âncora, até o último pregão anterior a D, com
    negociação e fechamento válido do fundo (tolerância zero) e salto de no máximo ±25%.

    `calendario`: o de `proventos_b3.calendario_do_banco(..., dia=D)` a partir da âncora;
    `fechamentos`: `{data: [fechamentos]}` do fundo, só das cargas elegíveis e do mesmo ISIN.
    O preço de análise precisa ser o fechamento do último pregão do intervalo.
    """
    if not isinstance(calendario, Mapping):  # a abstenção do calendário, com o motivo
        return Abstencao(str(getattr(calendario, "motivo", calendario)))
    if len(set(fechamentos.get(ancora) or ())) != 1 or not positivo(
        fechamentos[ancora][0]
    ):
        return Abstencao(MOTIVO_SEM_ANCORA.format(mes=ancora[:7]))
    esperados = [d for d in calendario["pregoes"] if d > ancora]
    sem_negocio = [d for d in esperados if not fechamentos.get(d)]
    invalidos = [
        d
        for d in esperados
        if fechamentos.get(d)
        and (len(set(fechamentos[d])) != 1 or not positivo(fechamentos[d][0]))
    ]
    if sem_negocio or invalidos:
        return Abstencao(
            MOTIVO_LACUNA.format(
                faltantes=len(sem_negocio) + len(invalidos),
                inicio=ancora,
                fim=calendario["fim"],
                causa=CAUSA_SEM_NEGOCIO if sem_negocio else CAUSA_PRECO_INVALIDO,
            )
        )
    serie = [ancora, *esperados]
    for antes, depois in pairwise(serie):
        salto = fechamentos[depois][0] / fechamentos[antes][0] - 1
        if not -BANDA_PRECO <= salto <= BANDA_PRECO:
            return Abstencao(MOTIVO_SALTO_PRECO.format(antes=antes, depois=depois))
    ultimo = serie[-1]
    if data_preco != ultimo or preco != fechamentos[ultimo][0]:
        return Abstencao(MOTIVO_PRECO_FORA)
    return {
        "ancora": ancora,
        "fim": ultimo,
        "pregoes": len(esperados),
        "fonte": calendario["fonte"],
        "cargas": calendario["cargas"],
    }


def positivo(valor: object) -> bool:
    """Número finito e positivo (fechamento válido)."""
    return isinstance(valor, (int, float)) and math.isfinite(valor) and valor > 0
