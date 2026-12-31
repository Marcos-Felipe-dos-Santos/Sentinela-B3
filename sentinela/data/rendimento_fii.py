"""Rendimento de 12 meses do FII pelo Informe Mensal da CVM (F2B-28; insumo da [FII], F2B-2).

O motor de FII lê por `entradas` (F2B-2), com as guardas de `avaliar`. O complemento do Informe não tem o valor distribuído por cota; o
rendimento do mês é reconstruído pelo DY do mês × valor patrimonial da cota do fim do mês
anterior, a base que a norma define (Resolução CVM 175, anexo da 184; F2B-21, pergunta 4).
`Percentual_Dividend_Yield_Mes` vem em razão (F2B-21, pergunta 4) e passa pela fronteira de
`sentinela/data/normalizacao.py`, provedor `cvm_fii`.

Doze meses consecutivos terminando no último mês do Informe, cada um com o DY e com o valor
da cota do mês anterior (13 valores de cota); mês com mais de uma versão usa a maior
`Versao` (duas linhas diferentes nela: abstenção). Faltou algum: abstenção, com o
motivo. O DY de 12 meses é a soma dos rendimentos ÷ o preço, que vem de outra fonte.

Função pura: sem rede, sem relógio, sem `config`.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from itertools import pairwise
from statistics import median
from zoneinfo import ZoneInfo

from sentinela.data import fii_elegibilidade, normalizacao

PROVEDOR = "cvm_fii"
MESES = 12
BASE = (
    "valor patrimonial da cota do fim do mês anterior (Resolução CVM 175, anexo da 184)"
)
MOTIVO_SEM_MESES = "Informe sem meses do fundo"
MOTIVO_MESES_INCOMPLETOS = "menos de 12 meses com DY e valor da cota do mês anterior"
MOTIVO_PRECO = "preço ausente ou não positivo"
MOTIVO_NAO_FINITO = "resultado não finito: rendimento de 12 meses do FII"
MOTIVO_CONFLITO = "Informe com linhas conflitantes da mesma versão"
MOTIVO_VERSAO_ILEGIVEL = "versão do Informe ilegível, sem identidade documental"
# Ficha FII 1.3 (BUG-2B-37, reaberto): todo campo usado do complemento entra no conflito.
_COLUNAS_DA_CONTA = (
    "Percentual_Dividend_Yield_Mes",
    "Valor_Patrimonial_Cotas",
    "Cotas_Emitidas",
    "Percentual_Amortizacao_Cotas_Mes",
)


@dataclass(frozen=True)
class Abstencao:
    motivo: str


def _numero(bruto: object) -> float | None:
    """Número finito do CSV (vírgula ou ponto decimal); `None` sem número.

    Pelo texto: `None` e booleano viram "None", "True" e "False", que não são número.
    """
    try:
        numero = float(str(bruto).replace(",", "."))
    except ValueError:
        return None
    return numero if math.isfinite(numero) else None


def versao_ilegivel(registro: Mapping) -> bool:
    """Versão presente e não numérica: explicitamente ilegível (F3-P08, BUG-2C-27).

    O dicionário da CVM traz `Versao` numérica; texto não vazio que não é número finito não
    demonstra identidade documental. Ausência legada (sem a chave, `None`, vazio ou `NaN`)
    não entra aqui e segue o escopo ratificado no F2C-47 (regra 2).
    """
    bruto = registro.get("Versao")
    if bruto is None or (isinstance(bruto, float) and math.isnan(bruto)):
        return False
    if isinstance(bruto, str) and not bruto.strip():
        return False
    return _numero(bruto) is None


def _versao(registro: Mapping) -> float:
    versao = _numero(registro.get("Versao"))
    return versao if versao is not None else float("-inf")


def _mes(registro: Mapping) -> tuple[int, int] | None:
    texto = str(registro.get("Data_Referencia") or "")[:7]
    try:
        ano, mes = texto.split("-")
        chave = (int(ano), int(mes))
    except ValueError:
        return None
    return chave if 1 <= chave[1] <= 12 else None


def _anterior(mes: tuple[int, int]) -> tuple[int, int]:
    ano, m = mes
    return (ano - 1, 12) if m == 1 else (ano, m - 1)


def _por_mes(
    registros: Iterable[Mapping], *, colunas: tuple[str, ...] = _COLUNAS_DA_CONTA,
) -> tuple[dict[tuple[int, int], Mapping], set[tuple[int, int]]]:
    """Um registro por mês, o de maior `Versao` (versão ilegível perde), e os meses em conflito.

    O consumidor pode incluir outros campos usados, como patrimônio líquido, em `colunas`.
    Duas linhas da maior versão do mês com DY, valor da cota, cotas ou amortização diferentes
    são conflito (F2B-54 e F2B-57, BUG-2B-37): nenhuma vence pela ordem do arquivo. Duplicata
    nessas colunas não é conflito, nem com célula vazia (as duas vazias); vazio contra
    inválido é conflito (`fii_elegibilidade.forma`). No empate entre versão ilegível e linha
    sem versão (as duas sem número), fica a ilegível, que abstém: o resultado não depende da
    ordem do arquivo (BUG-3-05).
    """
    escolhidos: dict[tuple[int, int], Mapping] = {}
    conflitos: set[tuple[int, int]] = set()
    for registro in registros:
        mes = _mes(registro)
        if mes is None:
            continue
        atual = escolhidos.get(mes)
        if atual is None or _versao(registro) > _versao(atual):
            escolhidos[mes] = registro
            conflitos.discard(mes)
        elif _versao(registro) == _versao(atual):
            if any(
                fii_elegibilidade.forma(registro.get(c))
                != fii_elegibilidade.forma(atual.get(c))
                for c in colunas
            ):
                conflitos.add(mes)
            if versao_ilegivel(registro) and not versao_ilegivel(atual):
                escolhidos[mes] = registro
    return escolhidos, conflitos


def rendimento_12_meses(
    registros: Iterable[Mapping], preco: object
) -> dict | Abstencao:
    """DY de 12 meses sobre o preço, com os meses, a base e a representação usada."""
    meses, conflitos = _por_mes(registros)
    if not meses:
        return Abstencao(MOTIVO_SEM_MESES)
    preco_valor = _numero(preco)
    if preco_valor is None or preco_valor <= 0:
        return Abstencao(MOTIVO_PRECO)
    final = max(meses)
    mes, rendimentos, por_mes = final, [], {}
    for _ in range(MESES):  # `mes` sempre existe: o final, ou o `anterior` com cota
        anterior = _anterior(mes)
        dy = normalizacao.dy_na_fronteira(
            _numero(meses[mes].get("Percentual_Dividend_Yield_Mes")), PROVEDOR
        ).valor
        cota = _numero(meses.get(anterior, {}).get("Valor_Patrimonial_Cotas"))
        if dy is None or cota is None or cota <= 0:
            return Abstencao(MOTIVO_MESES_INCOMPLETOS)
        for usado in (mes, anterior):
            if usado in conflitos:
                return Abstencao(f"{MOTIVO_CONFLITO}: {usado[0]:04d}-{usado[1]:02d}")
        rendimentos.append(dy * cota)
        por_mes[f"{mes[0]:04d}-{mes[1]:02d}"] = dy * cota
        mes = anterior
    rendimento = sum(rendimentos)
    dy_12m = rendimento / preco_valor
    # F2B-54 (BUG-2B-36): entradas finitas podem transbordar no produto, na soma ou na divisão.
    if not all(math.isfinite(v) for v in (*rendimentos, rendimento, dy_12m)):
        return Abstencao(MOTIVO_NAO_FINITO)
    return {
        "dy": dy_12m,
        "rendimento_12m": rendimento,
        "rendimentos": dict(sorted(por_mes.items())),
        "meses": MESES,
        "mes_final": f"{final[0]:04d}-{final[1]:02d}",
        "base": BASE,
        "conversao": normalizacao.proveniencia_dy(PROVEDOR),
    }


# ── guardas da ficha FII 1.2 (F2B-2, F2B-55) ──────────────────────────────────

MOTIVO_IDADE = "Informe mais recente com mais de 3 meses"
MOTIVO_DY_NEGATIVO = "DY mensal negativo declarado no Informe"
MOTIVO_AMORTIZACAO = (
    "amortização na janela: devolução de capital, fluxo não representativo"
)
MOTIVO_AMORTIZACAO_INVALIDA = "amortização inválida no Informe"
MOTIVO_COTAS = "cotas emitidas inválidas: base de cota incompatível"
MOTIVO_VP = "valor patrimonial da cota inválido no Informe"
MOTIVO_SEM_COMPOSICAO = "composição do Informe do mês final indisponível"
MOTIVO_EVENTOS_INDISPONIVEIS = (
    "fonte de eventos de cota indisponível: continuidade não demonstrável"
)
MOTIVO_RENDIMENTO_NAO_POSITIVO = "rendimento anual não positivo"
MOTIVO_DY_NAO_CONFIAVEL = "rendimento não confiável: DY de 12 meses acima de 25%"
MOTIVO_DY_ZERO_SUSPEITO = (
    "DY zero declarado com rendimento a distribuir no mesmo mês do Informe"
)
# F4B-25 (decisão de 31/12/2026): fração do DY mensal mediano positivo da janela.
FRACAO_A_DISTRIBUIR = 0.25
DY_MAXIMO = 0.25
IDADE_MAXIMA_MESES = 3


def _entregue(registro: Mapping, dia_as_of: date) -> bool:
    """Entrega anterior a D ou versão exploratória validada para esse mesmo dia."""
    # Declaração exclusiva do leitor PIT exploratório, já selecionada e rotulada.
    # A data original permanece no registro; CSV literal não produz o booleano True.
    if (
        registro.get("_pit_exploratorio") is True
        and registro.get("_pit_dia") == dia_as_of.isoformat()
    ):
        return True
    try:
        return date.fromisoformat(str(registro.get("Data_Entrega"))[:10]) < dia_as_of
    except ValueError:
        return False


def mes_final(registros: Iterable[Mapping], dia_as_of: date) -> str | None:
    """O mês final da janela (`AAAA-MM`): o mais recente entre as versões entregues antes do
    dia, como em `avaliar`; sem nenhuma, `None`."""
    meses, _ = _por_mes([r for r in registros if _entregue(r, dia_as_of)])
    return _rotulo(max(meses)) if meses else None


def _rotulo(mes: tuple[int, int]) -> str:
    return f"{mes[0]:04d}-{mes[1]:02d}"


def dy_entregue_ate(
    registros: Iterable[Mapping], preco: object, dia_as_of: date
) -> dict | Abstencao:
    """`rendimento_12_meses` só com as versões do Informe entregues antes do dia (F3-8g).

    É o DY do campo `dy` da cascata numa data passada, para a guarda de entrada do motor de
    FII. Da ficha FII 1.3 vale aqui a idade (mês final até 3 meses antes do as_of); a faixa de
    0 a 25% é a do DY de 12 meses (o mês negativo e as demais guardas seguem em `avaliar`).
    """
    elegiveis = [r for r in registros if _entregue(r, dia_as_of)]
    meses = [m for m in map(_mes, elegiveis) if m is not None]
    if (
        meses
        and (dia_as_of.year * 12 + dia_as_of.month)
        - (max(meses)[0] * 12 + max(meses)[1])
        > IDADE_MAXIMA_MESES
    ):
        return Abstencao(MOTIVO_IDADE)
    medida = rendimento_12_meses(elegiveis, preco)
    if isinstance(medida, Abstencao):
        return medida
    if medida["dy"] < 0:
        return Abstencao(MOTIVO_DY_NEGATIVO)
    if medida["dy"] > DY_MAXIMO:
        return Abstencao(MOTIVO_DY_NAO_CONFIAVEL)
    return medida


def _dy_zero_suspeito(
    meses: Mapping, janela: Iterable[tuple[int, int]], composicoes: Iterable[Mapping]
) -> tuple[int, int] | None:
    """O primeiro mês com DY zero e `Rendimentos_Distribuir` relevante (F4B-25).

    Relevante é o valor a distribuir ÷ patrimônio (cotas × VP do mês) a partir de
    `FRACAO_A_DISTRIBUIR` do DY mensal mediano positivo da janela. Só a composição da versão
    selecionada conta; sem ela ou sem número, não há o que contradiga o zero declarado.
    """
    dys = {
        mes: _numero(meses[mes].get("Percentual_Dividend_Yield_Mes")) for mes in janela
    }
    positivos = [dy for dy in dys.values() if dy is not None and dy > 0]
    if not positivos:
        return None
    limite = FRACAO_A_DISTRIBUIR * median(positivos)
    for linha in composicoes:
        mes = _mes(linha)
        if (
            dys.get(mes) != 0
            or versao_ilegivel(linha)
            or _versao(linha) != _versao(meses[mes])
        ):
            continue
        a_distribuir = _numero(linha.get("Rendimentos_Distribuir"))
        patrimonio = _numero(meses[mes].get("Cotas_Emitidas")) * _numero(
            meses[mes].get("Valor_Patrimonial_Cotas")
        )
        if a_distribuir is not None and a_distribuir >= limite * patrimonio:
            return mes
    return None


def avaliar(
    registros: Iterable[Mapping],
    composicoes: Iterable[Mapping],
    *,
    b3: object,
    codigo: str,
    isin: str | None,
    preco: object,
    dia_as_of: date,
    continuidade: Mapping | None = None,
) -> dict | Abstencao:
    """Rendimento de 12 meses do FII com as guardas da ficha FII 1.2, ou a abstenção.

    Sem resposta válida da B3, `continuidade` (o caminho histórico da ficha FII 1.4, §3d,
    montado pelo `MotorHistorico`: o mês final e a cobertura do COTAHIST até D) substitui
    os eventos de cota: D1 sobre as cotas e os VPs da janela e a cobertura D2 já medida.

    Só as linhas do Informe entregues antes do dia do as_of; janela terminada no último mês
    elegível, até 3 meses civis antes do as_of; DY mensal negativo, amortização e cotas
    não positivas abstêm (a fração vale, ficha FII 1.2); só tijolo pela composição do mês final; desdobramento ou grupamento
    da B3 na janela (do primeiro VP ao as_of), ou a B3 sem resposta válida, abstêm. A
    conferência com o rendimento da B3 só gera aviso. Emissões ficam em contexto.
    Conflitos da mesma versão abstêm; coleta e taxa são conferidas em `entradas`.
    """
    elegiveis = [r for r in registros if _entregue(r, dia_as_of)]
    meses, conflitos = _por_mes(elegiveis)
    if not meses:
        return Abstencao(MOTIVO_SEM_MESES)
    final = max(meses)
    if (dia_as_of.year * 12 + dia_as_of.month) - (final[0] * 12 + final[1]) > (
        IDADE_MAXIMA_MESES
    ):
        return Abstencao(MOTIVO_IDADE)
    janela = [final]
    while len(janela) < MESES + 1:
        janela.append(_anterior(janela[-1]))
    cotas_por_mes, vp_por_mes = {}, {}
    for mes in janela:
        linha = meses.get(mes)
        if linha is None:
            return Abstencao(MOTIVO_MESES_INCOMPLETOS)
        if mes in conflitos:
            return Abstencao(f"{MOTIVO_CONFLITO}: {_rotulo(mes)}")
        # F3-P08 e BUG-3-04 (ficha FII 1.3, §3): mês da janela só com versões
        # explicitamente ilegíveis (a válida venceria na seleção) não demonstra a versão.
        if versao_ilegivel(linha):
            return Abstencao(f"{MOTIVO_VERSAO_ILEGIVEL}: {_rotulo(mes)}")
        # F2B-60 (BUG-2B-48): os 13 VPs da janela, inclusive o do mês final.
        vp = _numero(linha.get("Valor_Patrimonial_Cotas"))
        if vp is None or vp <= 0:
            return Abstencao(f"{MOTIVO_VP}: {_rotulo(mes)}")
        cotas = _numero(linha.get("Cotas_Emitidas"))
        if cotas is None or cotas <= 0:
            return Abstencao(MOTIVO_COTAS)
        # Ficha FII 1.2: quantidade fracionária vale; só detecta eventos (emissões).
        cotas_por_mes[mes] = int(cotas) if cotas.is_integer() else cotas
        vp_por_mes[mes] = vp
        if mes == janela[-1]:
            continue  # o 13º mês só dá o VP
        dy_mes = _numero(linha.get("Percentual_Dividend_Yield_Mes"))
        if dy_mes is not None and dy_mes < 0:
            return Abstencao(MOTIVO_DY_NEGATIVO)
        amortizacao = linha.get("Percentual_Amortizacao_Cotas_Mes")
        if not (
            amortizacao is None
            or (isinstance(amortizacao, float) and math.isnan(amortizacao))
            or (isinstance(amortizacao, str) and not amortizacao.strip())
        ):
            valor = _numero(amortizacao)
            if valor is None or valor < 0:
                return Abstencao(MOTIVO_AMORTIZACAO_INVALIDA)
            if valor > 0:
                return Abstencao(MOTIVO_AMORTIZACAO)
    medida = rendimento_12_meses(
        [r for r in elegiveis if _mes(r) in set(janela)], preco
    )
    if isinstance(medida, Abstencao):
        return medida
    # F2B-59 (BUG-2B-47; ficha 1.3, §3c): só a composição da versão do complemento
    # selecionado no mês final; de outra versão não classifica o fundo.
    # F3-P08 (BUG-2C-27): composição ilegível não casa por -inf (a versão de cada mês da
    # janela já foi conferida acima).
    selecionada = _versao(meses[final])
    composicao = [
        c
        for c in composicoes
        if _mes(c) == final and _versao(c) == selecionada and not versao_ilegivel(c)
    ]
    if not composicao:
        return Abstencao(MOTIVO_SEM_COMPOSICAO)
    if len({fii_elegibilidade.posicoes(c) for c in composicao}) > 1:
        # F2B-57 (BUG-2B-37, reaberto): composições da mesma versão em conflito abstêm.
        return Abstencao(f"{MOTIVO_CONFLITO}: {_rotulo(final)} (composição)")
    tipo = fii_elegibilidade.tipo_pela_composicao(composicao[0])
    if isinstance(tipo, fii_elegibilidade.Abstencao):
        return Abstencao(tipo.motivo)
    if tipo != "tijolo":
        return Abstencao(f"tipo de FII fora do escopo na 2B: {tipo}")
    # F4B-25: só os 12 meses que somam rendimento; o 13º (`janela[-1]`) só dá o VP.
    suspeito = _dy_zero_suspeito(meses, janela[:-1], composicoes)
    if suspeito is not None:
        return Abstencao(f"{MOTIVO_DY_ZERO_SUSPEITO}: {_rotulo(suspeito)}")
    historica = None
    if fii_elegibilidade.resposta_b3_valida(b3, codigo):
        primeiro = janela[-1]
        evento = fii_elegibilidade.evento_de_cota(
            b3["stockDividends"], date(primeiro[0], primeiro[1], 1), dia_as_of
        )
        if evento is not None:
            return Abstencao(evento)
    elif continuidade is None:
        return Abstencao(MOTIVO_EVENTOS_INDISPONIVEIS)
    else:
        historica = _continuidade_historica(
            continuidade, final, sorted(janela), cotas_por_mes, vp_por_mes
        )
        if isinstance(historica, Abstencao):
            return historica
    if medida["rendimento_12m"] <= 0:
        return Abstencao(MOTIVO_RENDIMENTO_NAO_POSITIVO)
    if medida["dy"] > DY_MAXIMO:
        return Abstencao(MOTIVO_DY_NAO_CONFIAVEL)
    ordem = sorted(cotas_por_mes)
    emissoes = [
        {
            "mes": _rotulo(depois),
            "cotas_antes": cotas_por_mes[antes],
            "cotas_depois": cotas_por_mes[depois],
        }
        for antes, depois in pairwise(ordem)
        if cotas_por_mes[depois] != cotas_por_mes[antes]
        and (
            historica is None
            or abs(cotas_por_mes[depois] / cotas_por_mes[antes] - 1)
            >= fii_elegibilidade.DE_MINIMIS_COTAS
        )
    ]
    if historica is not None:
        return {
            **medida,
            "tipo": tipo,
            "emissoes": emissoes,
            "continuidade_historica": historica,
            "avisos": fii_elegibilidade.conferencia_b3(
                medida["rendimentos"], None, isin
            ),
        }
    return {
        **medida,
        "tipo": tipo,
        "emissoes": emissoes,
        "avisos": fii_elegibilidade.conferencia_b3(
            medida["rendimentos"], b3["cashDividends"], isin
        ),
    }


MOTIVO_COBERTURA_OUTRO_MES = (
    "cobertura do COTAHIST medida para outro mês final do Informe"
)


def _continuidade_historica(
    continuidade: Mapping,
    final: tuple[int, int],
    janela: list[tuple[int, int]],
    cotas: Mapping,
    vps: Mapping,
) -> dict | Abstencao:
    """D1 sobre a janela e a cobertura D2 do `MotorHistorico` (ficha FII 1.4, §3d)."""
    pares = fii_elegibilidade.continuidade_de_cotas(
        [(_rotulo(mes), float(cotas[mes]), vps[mes]) for mes in janela]
    )
    if isinstance(pares, fii_elegibilidade.Abstencao):
        return Abstencao(pares.motivo)
    if continuidade.get("abstencao"):
        return Abstencao(str(continuidade["abstencao"]))
    if continuidade.get("mes_final") != _rotulo(final):
        return Abstencao(MOTIVO_COBERTURA_OUTRO_MES)
    return {"pares": pares, "cobertura": continuidade.get("cobertura")}


MOTIVO_SEM_INFORME = "insumo ausente: Informe Mensal do FII"
FUSO = ZoneInfo("America/Sao_Paulo")
# F2B-58 (BUG-2B-46): o mesmo corte temporal do F2B-30 e do Gordon na lente de FII.
IDADE_MAXIMA_NTNB_DIAS_UTEIS = 5
MOTIVO_TAXA_POSTERIOR = "contexto da taxa real posterior ao as_of"
MOTIVO_TAXA_SEM_CORTE = "corte temporal da taxa real não demonstrado"
MOTIVO_COLETA_INFORME = "coleta do Informe não demonstrada até o as_of"
MOTIVO_COLETA_B3 = "coleta da B3 não demonstrada até o as_of"


def _instante(bruto: object) -> datetime | None:
    """Instante com fuso, ou `None` (ausente, ilegível ou sem fuso)."""
    try:
        valor = datetime.fromisoformat(str(bruto))
    except (TypeError, ValueError):
        return None
    return valor if valor.utcoffset() is not None else None


def ntnb_ate(taxa: object, instante: datetime) -> float | Abstencao:
    """A NTN-B real do registro da taxa, se o registro é do as_of ou de antes (F2B-58).

    Exige o instante do registro até o as_of e no mesmo dia local (o cache da taxa real é por
    dia, e a idade em dias úteis é medida no dia do registro), a data-base anterior ao dia do
    as_of e a idade até 5 dias úteis, como na cesta do F2B-30; a NTN-B finita.
    """
    if not isinstance(taxa, Mapping) or not taxa:
        return Abstencao("insumo ausente: taxa real")
    if "abstencao" in taxa:
        return Abstencao(f"taxa real indisponível: {taxa['abstencao']}")
    corte = _instante(taxa.get("as_of"))
    if corte is None:
        return Abstencao(MOTIVO_TAXA_SEM_CORTE)
    if corte > instante:
        return Abstencao(MOTIVO_TAXA_POSTERIOR)
    if corte.astimezone(FUSO).date() != instante.astimezone(FUSO).date():
        return Abstencao(f"{MOTIVO_TAXA_SEM_CORTE}: registro de outro dia")
    try:
        data_base = date.fromisoformat(str(taxa.get("data_base")))
    except ValueError:
        return Abstencao(f"{MOTIVO_TAXA_SEM_CORTE}: data-base ilegível")
    if data_base >= instante.astimezone(FUSO).date():
        return Abstencao(f"{MOTIVO_TAXA_SEM_CORTE}: data-base não anterior ao as_of")
    idade = taxa.get("dias_uteis")
    if (
        isinstance(idade, bool)
        or not isinstance(idade, int)
        or not 0 <= idade <= IDADE_MAXIMA_NTNB_DIAS_UTEIS
    ):
        return Abstencao(f"{MOTIVO_TAXA_SEM_CORTE}: idade da NTN-B")
    ntnb = taxa.get("ntnb")
    if (
        isinstance(ntnb, bool)
        or not isinstance(ntnb, (int, float))
        or not math.isfinite(ntnb)
    ):
        return Abstencao("NTN-B real inválida no registro da taxa")
    return float(ntnb)


def entradas(dados: Mapping, instante: datetime) -> dict | Abstencao:
    """`avaliar` sobre o que a cascata gravou (`informe_fii`, `b3_fundo`, preço), no as_of.

    O dia do as_of é o de Brasília; as_of sem fuso abstém.
    Confere conflitos, instante de coleta e validade da taxa; usa `ntnb_real` explícita.
    """
    if instante.tzinfo is None or instante.utcoffset() is None:
        return Abstencao("as_of exige fuso horário")
    informe = dados.get("informe_fii")
    if not isinstance(informe, Mapping) or "registros" not in informe:
        motivo = informe.get("abstencao") if isinstance(informe, Mapping) else None
        return Abstencao(
            f"{MOTIVO_SEM_INFORME}: {motivo}" if motivo else MOTIVO_SEM_INFORME
        )
    prov = informe.get("proveniencia")
    coleta = _instante(prov.get("data_coleta")) if isinstance(prov, Mapping) else None
    # decisão 40: numa data passada, a disponibilidade é a `Data_Entrega` de cada versão
    # (conferida nos registros); a coleta continua na proveniência, sem ser critério
    por_publicacao = dados.get("disponibilidade_por_publicacao") is True
    if not por_publicacao and (coleta is None or coleta > instante):
        return Abstencao(MOTIVO_COLETA_INFORME)
    b3 = dados.get("b3_fundo")
    resposta = b3.get("resposta") if isinstance(b3, Mapping) else None
    if resposta is not None:
        coleta_b3 = _instante(b3.get("coleta"))
        if coleta_b3 is None or coleta_b3 > instante:
            return Abstencao(MOTIVO_COLETA_B3)
    medida = avaliar(
        informe.get("registros") or (),
        informe.get("composicoes") or (),
        b3=resposta,
        codigo=str(dados.get("ticker") or "")[:4],
        isin=informe.get("isin"),
        preco=dados.get("preco_atual"),
        dia_as_of=instante.astimezone(FUSO).date(),
        continuidade=dados.get("continuidade_fii"),
    )
    if isinstance(medida, Abstencao):
        return medida
    # Revisão do F2B-58: o escopo e as guardas do Informe vêm antes da taxa.
    ntnb = ntnb_ate(dados.get("taxa_real"), instante)
    if isinstance(ntnb, Abstencao):
        return ntnb
    return {**medida, "ntnb_real": ntnb}
