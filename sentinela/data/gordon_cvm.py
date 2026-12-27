"""Perímetro DVA e entradas do Gordon, sem rede, banco ou relógio."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from statistics import median
from typing import Any
from zoneinfo import ZoneInfo

from sentinela.data import acoes_cvm, fatores_acoes_b3
from sentinela.data.contas_cvm import (
    MOTIVO_LINHA_AUSENTE,
    Leitura,
)
from sentinela.data.contas_cvm import (
    Abstencao as ContaAbstida,
)
from sentinela.domain.enums import DocumentoContabil
from sentinela.domain.units import (
    BRL,
    Escala,
    Inflacao,
    ProventosControladores,
    RateReal,
    Ratio,
)


@dataclass(frozen=True)
class Abstencao:
    motivo: str


def _ausente(linha: Leitura | ContaAbstida) -> bool:
    return isinstance(linha, ContaAbstida) and linha.motivo == MOTIVO_LINHA_AUSENTE


def _zero_ou_ausente(linha: Leitura | ContaAbstida) -> bool:
    return _ausente(linha) or (isinstance(linha, Leitura) and linha.valor == 0)


def proventos_da_dva(
    dividendos: Leitura | ContaAbstida,
    jcp: Leitura | ContaAbstida,
    participacao_dva: Leitura | ContaAbstida,
    lucro_minoritarios: Leitura | ContaAbstida,
    pl_minoritarios: Leitura | ContaAbstida,
) -> float | Abstencao:
    """Somente JCP/dividendos, nunca a parcela separada dos não controladores."""
    motivo = "estrutura da DVA não permite atribuir proventos aos controladores"
    if isinstance(participacao_dva, Leitura):
        if (
            isinstance(participacao_dva.valor, bool)
            or not math.isfinite(participacao_dva.valor)
            or participacao_dva.valor < 0
        ):
            return Abstencao(motivo)
        if participacao_dva.valor == 0 and not (
            _zero_ou_ausente(lucro_minoritarios) and _zero_ou_ausente(pl_minoritarios)
        ):
            return Abstencao(motivo)
    elif not (
        _ausente(participacao_dva)
        and _zero_ou_ausente(lucro_minoritarios)
        and _zero_ou_ausente(pl_minoritarios)
    ):
        return Abstencao(motivo)
    valores = []
    for leitura in (dividendos, jcp):
        if isinstance(leitura, Leitura):
            if (
                isinstance(leitura.valor, bool)
                or not math.isfinite(leitura.valor)
                or leitura.valor < 0
            ):
                return Abstencao("provento inválido ou negativo na DVA")
            valores.append(leitura.valor)
        elif not _ausente(leitura):
            return Abstencao("proventos incompletos: " + leitura.motivo)
    if not valores:
        return Abstencao("proventos incompletos: duas rubricas ausentes")
    try:
        total = math.fsum(valores)
    except OverflowError:
        return Abstencao("resultado não finito: proventos DVA")
    return (
        total
        if math.isfinite(total)
        else Abstencao("resultado não finito: proventos DVA")
    )


def entradas(
    dados: dict[str, Any], as_of: date | datetime, *, modelo: str = "empresa"
) -> dict | Abstencao:
    """Fronteira tipada: nenhum DY agregado substitui a prova documental.

    `modelo="banco"` (F2B-32) devolve os insumos da lente de bancos: a unit vale pela
    composição oficial, com ON e PN (VPA e dividendo por unit), e o VPA é o CVM do mesmo
    documento; classes preferenciais com direitos distintos abstêm, como no Gordon.
    """
    instante = as_of if isinstance(as_of, datetime) else None
    if instante is not None:
        if instante.tzinfo is None or instante.utcoffset() is None:
            return Abstencao("as_of exige fuso horário")
        as_of = instante.astimezone(ZoneInfo("America/Sao_Paulo")).date()
    por_publicacao = dados.get("disponibilidade_por_publicacao") is True
    fonte = dados.get("gordon_cvm") or {}
    if not fonte:
        return Abstencao("DFP anual dos controladores ausente")
    if "abstencao" in fonte:
        return Abstencao(fonte["abstencao"])
    try:
        lente = "do Gordon" if modelo == "empresa" else "da lente de bancos"
        if fonte["modelo"] != modelo or dados.get("classe_ativo") not in (
            "STOCK",
            "UNIT",
        ):
            return Abstencao(f"classe ou modelo fora do escopo {lente}")
        if (
            dados.get("classes_preferenciais")
            and len(dados["classes_preferenciais"]) > 1
        ):
            return Abstencao("classes com direitos distintos na fase 2B")
        if fonte.get("base_acionaria_compativel") is not True:
            return Abstencao("base de ações incompatível ou sem evidência vigente")
        if fonte.get("hipotese_dva_anual") is not True:
            return Abstencao("hipótese de DVA anual não demonstrada")
        if (
            fonte.get("distribuicao_extraordinaria_identificada") is True
            or fonte.get("mudanca_estrutural_sem_reconciliacao") is True
        ):
            return Abstencao(
                "fluxo não representativo: evento identificado sem reconciliação"
            )
        inicio, fim = (
            date.fromisoformat(fonte["inicio"]),
            date.fromisoformat(fonte["fim"]),
        )
        entrega = date.fromisoformat(fonte["data_entrega"])
        if entrega >= as_of or fim >= as_of:
            return Abstencao("DFP entregue após o corte de disponibilidade")
        base = dados.get("base_acionaria_gordon") or {}
        for nome, prov in (
            ("DFP", fonte.get("proveniencia")),
            ("composição", base.get("proveniencia")),
        ):
            if not isinstance(prov, dict) or any(
                not prov.get(c)
                for c in ("periodo_referencia", "data_entrega", "data_coleta")
            ):
                return Abstencao(f"proveniência temporal da {nome} ausente")
            coleta = datetime.fromisoformat(prov["data_coleta"])
            if coleta.tzinfo is None or coleta.utcoffset() is None:
                return Abstencao(f"coleta da {nome} sem fuso horário")
            if (
                date.fromisoformat(prov["periodo_referencia"]) >= as_of
                or date.fromisoformat(prov["data_entrega"]) >= as_of
                # decisão 40: numa data passada, a entrega decide; a coleta não é critério
                or (not por_publicacao and instante is not None and coleta > instante)
                or (
                    not por_publicacao
                    and instante is None
                    and coleta.astimezone(ZoneInfo("America/Sao_Paulo")).date() > as_of
                )
            ):
                return Abstencao(f"evidência da {nome} posterior ao as_of")
        # A razão acima só alcança o último documento; o evento conhecido depois dele muda a
        # base do preço e ainda não a do VPA e do provento por ação (revisão de 27/12/2026).
        if instante is not None:
            fator = fatores_acoes_b3.fator_depois_do_documento(
                dados, date.fromisoformat(base["proveniencia"]["periodo_referencia"]), instante
            )
            # a tolerância é uma só, do documento anual ao preço: dois eventos pequenos somam
            razao = base.get("razao")
            if not 0.9 < fator * (razao if razao and fator != 1 else 1) < 1.1:
                return Abstencao(MOTIVO_EVENTO_POSTERIOR)
        macro = dados.get("taxa_real")
        # F2B-51 (BUG-2B-30): a abstenção da taxa real chega com o motivo.
        if not macro:
            return Abstencao("insumo ausente: taxa real")
        if "abstencao" in macro:
            return Abstencao(f"taxa real indisponível: {macro['abstencao']}")
        if macro.get("as_of") is not None:
            corte_macro = datetime.fromisoformat(macro["as_of"])
            if corte_macro.tzinfo is None or corte_macro.utcoffset() is None:
                return Abstencao("contexto da taxa real sem fuso horário")
            if (instante is not None and corte_macro > instante) or (
                instante is None
                and corte_macro.astimezone(ZoneInfo("America/Sao_Paulo")).date() > as_of
            ):
                return Abstencao("contexto da taxa real posterior ao as_of")
        ipca, pib = macro.get("inflacao") or {}, macro.get("pib") or {}
        if "abstencao" in ipca:  # BUG-3-38: a abstenção da inflação chega com o motivo
            return Abstencao(f"inflação indisponível: {ipca['abstencao']}")
        if (
            ipca.get("inicio") != inicio.isoformat()
            or ipca.get("fim") != fim.isoformat()
        ):
            return Abstencao("inflação incompatível com a janela da DFP")
        # BUG-3-57: o insumo ausente é nomeado, em vez do `TypeError` genérico do `None`
        insumos = (
            ("lucro_controladores", fonte.get("lucro_controladores")),
            ("pl_inicial_controladores", fonte.get("pl_inicial_controladores")),
            ("fator_unit", fonte.get("fator_unit", 1)),
            ("custo_capital_real", macro.get("custo_capital_real")),
            ("inflacao.valor", ipca.get("valor")),
            ("pib.valor", pib.get("valor")),
            *((("lpa", fonte.get("lpa")),) if modelo == "empresa" else ()),
        )
        ausente = next((nome for nome, valor in insumos if valor is None), None)
        if ausente is not None:
            return Abstencao(f"insumo ausente do Gordon: {ausente}")
        lucro, pl = fonte["lucro_controladores"], fonte["pl_inicial_controladores"]
        if (
            isinstance(lucro, bool)
            or isinstance(pl, bool)
            or not math.isfinite(lucro)
            or not math.isfinite(pl)
            or lucro <= 0
            or pl <= 0
        ):
            return Abstencao(
                "lucro ou PL inicial dos controladores não positivo ou inválido"
            )
        total, acoes = fonte["proventos_controladores"], fonte["acoes_base"]
        if (
            not isinstance(acoes, (float, int))
            or isinstance(acoes, bool)
            or not math.isfinite(acoes)
            or acoes <= 0
            or acoes % 1
        ):
            return Abstencao("ações da DFP não positivas ou inválidas")
        if (
            isinstance(total, bool)
            or not isinstance(total, (float, int))
            or not math.isfinite(total)
        ):
            return Abstencao("provento DVA inválido")
        fator = fonte.get("fator_unit", 1)
        if dados["classe_ativo"] == "UNIT" and (
            (modelo == "empresa" and not fonte.get("direitos_compativeis"))
            or isinstance(fator, bool)
            or not isinstance(fator, (float, int))
            or not math.isfinite(fator)
            or fator <= 0
            or fator % 1
        ):
            return Abstencao("unit sem composição e direitos compatíveis")
        proventos = ProventosControladores(
            BRL(total / acoes * fator), Ratio(total / lucro), inicio, fim
        )
        if modelo == "banco":
            vpa = fonte.get("vpa")
            if (
                isinstance(vpa, bool)
                or not isinstance(vpa, (float, int))
                or not math.isfinite(vpa)
            ):
                return Abstencao("VPA CVM do mesmo documento ausente ou inválido")
            return {
                "vpa": BRL(vpa),
                "roe": Ratio(lucro / pl),
                "lucro_anual_controladores": BRL(lucro),
                "pl_inicial_controladores": BRL(pl),
                "documento_contabil": DocumentoContabil.DFP,
                "base_acionaria_compativel": True,
                "custo_capital_real": RateReal(macro["custo_capital_real"]),
                "inflacao": Inflacao(ipca["valor"]),
                "teto_pib_real": RateReal(pib["valor"]),
                "proventos_controladores": proventos,
            }
        return {
            "lpa": BRL(fonte["lpa"]),
            "roe": Ratio(lucro / pl),
            "custo_capital_real": RateReal(macro["custo_capital_real"]),
            "inflacao": Inflacao(ipca["valor"]),
            "teto_pib_real": RateReal(pib["valor"]),
            "proventos_controladores": proventos,
        }
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError) as erro:
        return Abstencao(f"insumo ausente ou inválido do Gordon: {erro}")


ANO_BASE_ATIPICO = 2025  # Lei 15.270/2025: dividendos antecipados (decisão de 27/12/2026)
MINIMO_DE_ANTERIORES = 3


def _numero(valor: object) -> float | None:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        return None
    return float(valor)


def ano_base_atipico(fonte: Mapping, exercicios: Iterable[Mapping]) -> dict | None:
    """Payout de 2025 bem acima da mediana de 2021 a 2024: só contexto, o valor não muda.

    Ficha Gordon, seção do ano-base: pelo menos três anos anteriores com lucro positivo e
    proventos lidos; acima de 1,5 vez a mediana e ao menos 20 pontos maior.
    """
    if fonte.get("modelo") != "empresa" or str(fonte.get("fim"))[:4] != str(ANO_BASE_ATIPICO):
        return None
    lucro, total = (
        _numero(fonte.get(c)) for c in ("lucro_controladores", "proventos_controladores")
    )
    if lucro is None or total is None or lucro <= 0:
        return None
    anteriores = {}
    for e in exercicios:
        ano = e.get("exercicio")
        lucro_do_ano, proventos = _numero(e.get("lucro_controladores")), _numero(e.get("proventos"))
        if (
            ano in range(ANO_BASE_ATIPICO - 4, ANO_BASE_ATIPICO)
            and lucro_do_ano is not None
            and lucro_do_ano > 0
            and proventos is not None
            and proventos >= 0
        ):
            anteriores[str(ano)] = proventos / lucro_do_ano
    if len(anteriores) < MINIMO_DE_ANTERIORES:
        return None
    payout, mediana = total / lucro, median(anteriores.values())
    if payout <= 1.5 * mediana or payout - mediana < 0.20:
        return None
    return {
        "payout": payout,
        "mediana": mediana,
        "anteriores": anteriores,
        "aviso": (
            f"ano-base atípico: payout de {ANO_BASE_ATIPICO} de {payout:.0%}, contra mediana de "
            f"{mediana:.0%} de {ANO_BASE_ATIPICO - 4} a {ANO_BASE_ATIPICO - 1}; o valor não foi "
            "ajustado"
        ),
    }


AVISO_EVENTOS = "evento posterior ao último documento entregue não é detectado"
MOTIVO_EVENTO_POSTERIOR = (
    "evento oficial em ações depois do último documento entregue: base do preço diferente"
)
MOTIVO_ESCALA_RECENTE = "escala das ações do documento mais recente indeterminada"


def razao_de_acoes(base: acoes_cvm.Composicao, recente: acoes_cvm.Composicao) -> float | None:
    """Ações do documento recente ÷ as do final, sem depender da escala inferida.

    Cada documento informa em mil ou em unidade: vale a diferença de escala (1, mil ou um
    milésimo) que deixa a razão mais perto de 1. Um grupamento de mil para um some aqui, mas
    não bate com o fator oficial dele.
    """
    if not all(math.isfinite(c.total) and c.total > 0 for c in (base, recente)):
        return None
    razao = recente.total / base.total
    return min((razao, razao * 1000, razao / 1000), key=lambda r: abs(math.log(r)))


def compatibilidade_base(
    base: acoes_cvm.Composicao,
    recente: acoes_cvm.Composicao,
    *,
    escala: Escala,
    escala_recente: Escala | None,
    especie: str | None,
    eh_unit: bool,
    acoes_por_unit: dict | None,
    shares_outstanding: float | None,
) -> dict:
    """Gordon1.1: composição recente/DFP em (0,9;1,1), yfinance só aviso.

    As duas composições usam a quantidade documental, líquida de tesouraria, cada uma
    convertida para unidades pela escala do próprio documento (F2B-54): a do recente é
    inferida pela regra da ficha por-ação 1.1 e, indeterminada, abstém.
    """
    avisos = [AVISO_EVENTOS]
    if escala_recente is None:
        return {
            "compativel": False,
            "motivo": MOTIVO_ESCALA_RECENTE,
            "avisos": avisos,
        }
    anterior = base.total * escala.fator
    atual = recente.total * escala_recente.fator
    if not all(math.isfinite(v) and v > 0 for v in (anterior, atual)):
        return {
            "compativel": False,
            "motivo": "base de ações incompatível",
            "avisos": avisos,
        }
    razao = atual / anterior
    resultado = {
        "compativel": 0.9 < razao < 1.1,
        "razao": razao,
        "avisos": avisos,
        "motivo": None if 0.9 < razao < 1.1 else "base de ações incompatível",
    }
    if (
        isinstance(shares_outstanding, (int, float))
        and not isinstance(shares_outstanding, bool)
        and math.isfinite(shares_outstanding)
        and shares_outstanding > 0
        and (not eh_unit or acoes_cvm._unit_valida(acoes_por_unit))
    ):
        comparacao = acoes_cvm.divergencia_acoes(
            recente,
            escala_recente,
            especie=especie,
            eh_unit=eh_unit,
            acoes_por_unit=acoes_por_unit,
            shares_outstanding=shares_outstanding,
        )
        if comparacao is not None:
            resultado["conferencia_yfinance"] = comparacao
            if (
                abs(shares_outstanding - comparacao["acoes_cvm"])
                > 0.05 * comparacao["acoes_cvm"]
            ):
                avisos.append(
                    "ações do documento mais recente divergem mais de 5% do yfinance"
                )
    return resultado
