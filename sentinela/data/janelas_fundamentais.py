"""Janelas aprovadas em28/10: cálculo puro, com evidência explícita por documento.

A presença de cinco números não prova comparabilidade nem cobertura de eventos.
Fontes recusadas conservam motivo; a falta de IPCA não apaga o CAGR nominal.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sentinela.data.fatores_acoes_b3 import (
    fator_ate_o_preco,
    fator_do_lpa,
    fatores_da_relacao,
    relacao_por_publicacao,
)
from sentinela.data.proventos_b3 import ler_data
from sentinela.data.series_cvm import _meses

FUSO = ZoneInfo("America/Sao_Paulo")
CRESCIMENTO_MAXIMO_SEM_FATOR = 1.1
MOTIVO_BASE_ACUMULADA = (
    "ações cresceram {pct:.0%} em cinco exercícios sem evento oficial B3 que explique"
)
AVISO_DFP_NAO_ENTREGUE = (
    "demonstração anual de {usada} em uso: a de {esperada} ainda não foi entregue à CVM"
)


def _mapa(valor: object) -> Mapping:
    if not isinstance(valor, Mapping):
        raise TypeError("registro de fonte ausente ou inválido")
    return valor


def _numero(valor: object) -> float:
    if (
        isinstance(valor, bool)
        or not isinstance(valor, (int, float))
        or not math.isfinite(valor)
    ):
        raise ValueError("insumo numérico ausente ou não finito")
    return float(valor)


def _fonte(
    registro: Mapping,
    instante: datetime,
    campo: str = "coleta",
    por_publicacao: bool = False,
) -> None:
    """Fonte demonstrada e coleta com fuso; até o as_of, salvo numa data passada (decisão 40),
    em que a disponibilidade é a data de publicação, conferida por quem chama."""
    if not registro.get("fonte"):
        raise ValueError("fonte não demonstrada")
    coleta = datetime.fromisoformat(str(registro.get(campo)))
    if coleta.tzinfo is None or coleta.utcoffset() is None:
        raise ValueError("coleta sem fuso ou posterior ao as_of")
    if not por_publicacao and coleta > instante:
        raise ValueError("coleta sem fuso ou posterior ao as_of")


def _acoes_documentais(registros: list[dict]) -> list[float]:
    quantidades = []
    for e in registros:
        try:
            quantidades.append(_numero(e.get("acoes")))
        except ValueError as erro:
            motivo = (e.get("motivos") or {}).get("acoes") or str(erro)
            raise ValueError(
                f"ações do exercício {e.get('exercicio')}: {motivo}"
            ) from erro
    if any(q <= 0 for q in quantidades):
        raise ValueError("ações do documento não positivas")
    return quantidades


def fatores_da_base(
    registros: list[dict],
    reconciliacao: object,
    instante: datetime,
    por_publicacao: bool = False,
) -> dict[str, float]:
    """Ficha2.1: quantidades já escaladas por documento, razão estrita ou fator B3."""
    quantidades = _acoes_documentais(registros)
    incompativeis = [
        i
        for i in range(1, len(quantidades))
        if not 0.9 < quantidades[i] / quantidades[i - 1] < 1.1
    ]
    # Decisão de 27/12/2026: a bonificação de até 10% também leva o fator oficial.
    com_evento = isinstance(reconciliacao, Mapping) and any(
        par.get("fator") != 1 for par in reconciliacao.get("evidencias") or ()
    )
    if not incompativeis and not com_evento:
        return {str(e["exercicio"]): 1.0 for e in registros}
    if not isinstance(reconciliacao, Mapping):
        raise TypeError("base de ações incompatível sem fator oficial B3")
    _fonte(reconciliacao, instante, por_publicacao=por_publicacao)
    if date.fromisoformat(reconciliacao["inicio"]) > date.fromisoformat(
        registros[0]["inicio"]
    ) or date.fromisoformat(reconciliacao["fim"]) < date.fromisoformat(
        registros[-1]["fim"]
    ):
        raise ValueError("eventos sem cobertura da janela")
    fatores = _mapa(reconciliacao.get("fatores"))
    resultado = {}
    for e in registros:
        fator = _numero(fatores.get(str(e["exercicio"])))
        if fator <= 0:
            raise ValueError("fator oficial de evento não positivo")
        resultado[str(e["exercicio"])] = fator
    return resultado


def _eventos_do_par(reconciliacao: Mapping, i: int) -> list:
    evidencias = reconciliacao.get("evidencias") or ()
    return evidencias[i]["eventos"] if i < len(evidencias) else []


def _so_depois_da_entrega(eventos: list, fator: float, entrega: date) -> bool:
    """Evento pequeno aprovado depois da entrega: o LPA publicado não pode já incluí-lo.

    Até 10%, o lucro ÷ ações não distingue o evento de recompra ou de média ponderada.
    """
    return (
        bool(eventos)
        and 0.9 < fator < 1.1
        and all(ler_data(e.get("approvedOn")) > entrega for e in eventos)
    )


def entradas(dados: Mapping, instante: datetime) -> dict:
    """Insumos de Graham/Lynch separados, sem reservar valores em múltiplos."""
    cobertura = {"esperados": 5, "disponiveis": 0}
    meta = {"avisos": ["reorganização societária no período não é detectada"]}
    por_publicacao = dados.get("disponibilidade_por_publicacao") is True  # decisão 40
    try:
        if instante.tzinfo is None or instante.utcoffset() is None:
            raise ValueError("as_of exige fuso horário")
        dia = instante.astimezone(FUSO).date()
        serie = _mapa(dados.get("serie_cvm"))
        registros = serie.get("exercicios")
        if not isinstance(registros, (list, tuple)):
            raise TypeError("série anual ausente")
        cobertura["disponiveis"] = len(registros)
        registros = sorted(registros, key=lambda e: _mapa(e)["exercicio"])
        if registros:
            meta.update(
                {
                    "inicio": registros[0].get("inicio"),
                    "fim": registros[-1].get("fim"),
                    "exercicios": [e.get("exercicio") for e in registros],
                    "fontes_documentais": [e.get("proveniencia") for e in registros],
                }
            )
        if len(registros) != 5:
            raise ValueError("exige cinco exercícios completos contínuos")
        reconciliacao = dados.get("reconciliacao_serie")
        da_relacao_historica = False
        if reconciliacao is None:
            _acoes_documentais(registros)
            reconciliacao = fatores_da_relacao(dados, registros, instante)
            if "abstencao" in reconciliacao:
                raise ValueError(
                    f"fator oficial B3 indisponível: {reconciliacao['abstencao']}"
                )
            da_relacao_historica = relacao_por_publicacao(dados)
        # o fator do bloco do banco numa data passada vale pela publicação (BUG-3-53); o da
        # relação corrente e o injetado mantêm a guarda de coleta (DD-65)
        fatores = fatores_da_base(
            registros, reconciliacao, instante, por_publicacao=da_relacao_historica
        )
        # F4B-03: do exercício final até a base do preço, para LPA e VPA.
        base_do_preco = fator_ate_o_preco(dados, registros[-1], instante)
        ate_o_preco = base_do_preco["fator"]
        unidades = dados.get("acoes_por_unit") if dados.get("classe_ativo") == "UNIT" else None
        por_papel = sum(unidades.values()) if unidades else 1
        perimetros = set()
        lpas, meses, por_exercicio = [], [], []
        anterior = None
        for i, e in enumerate(registros):
            inicio, fim = date.fromisoformat(e["inicio"]), date.fromisoformat(e["fim"])
            if _meses(inicio, fim) != 12 or fim >= dia:
                raise ValueError("exercício incompleto ou posterior ao corte")
            if anterior is not None and inicio != anterior + timedelta(days=1):
                raise ValueError("exercícios não contíguos")
            if e["exercicio"] != fim.year:
                raise ValueError("identidade do exercício incompatível")
            anterior = fim
            prov = _mapa(e.get("proveniencia"))
            _fonte(prov, instante, "data_coleta", por_publicacao)
            if date.fromisoformat(prov["data_entrega"]) >= dia:
                raise ValueError("documento não entregue até o corte")
            perimetros.add(e.get("perimetro") or "controladores")
            fator = _numero(fatores.get(str(e["exercicio"])))
            if fator <= 0:
                raise ValueError("fator oficial de evento não positivo")
            # O evento logo depois do exercício pode já estar no LPA publicado (F4B-03).
            seguinte = (
                ate_o_preco
                if e is registros[-1]
                else fator / _numero(fatores[str(registros[i + 1]["exercicio"])])
            )
            falta = (
                seguinte
                if _so_depois_da_entrega(
                    base_do_preco["eventos"]
                    if e is registros[-1]
                    else _eventos_do_par(reconciliacao, i),
                    seguinte,
                    date.fromisoformat(prov["data_entrega"]),
                )
                else fator_do_lpa(e, seguinte, por_papel)
            )
            lpas.append(_numero(e.get("lpa")) / (fator * ate_o_preco) * (seguinte / falta))
            meses.append(fim.strftime("%Y-%m"))
            por_exercicio.append(
                {
                    "exercicio": e["exercicio"],
                    "acoes": e.get("acoes"),
                    "lpa_publicado": e["lpa"],
                    "fator": fator,
                    "lpa_na_base_do_preco": lpas[-1],
                }
            )
    except (ValueError, TypeError, KeyError, OverflowError) as erro:
        motivo = {**meta, "abstencao": str(erro)}
        return {
            "graham": {**motivo, "regime": "nominal na moeda final"},
            "lynch": {**motivo, "regime": "nominal"},
            "cobertura": cobertura,
        }

    meta = {
        "inicio": registros[0]["inicio"],
        "fim": registros[-1]["fim"],
        "perimetro": "; ".join(sorted(perimetros)),
        "exercicios": [e["exercicio"] for e in registros],
        "fontes_documentais": [e["proveniencia"] for e in registros],
        "por_exercicio": por_exercicio,  # F4B-11: o LPA de cada ano, para refazer a conta
        "fonte_eventos": (reconciliacao or {}).get(
            "fonte", "Composição do Capital de cada documento"
        ),
        "avisos": ["reorganização societária no período não é detectada"],
    }
    if ate_o_preco != 1:
        meta["base_do_preco"] = base_do_preco
        meta["avisos"].append(
            "LPA e VPA ajustados por evento oficial B3 depois do exercício"
        )
    motivos_dos_pares = [
        par["motivo"] for par in reconciliacao.get("evidencias") or () if par.get("motivo")
    ]
    if motivos_dos_pares:
        meta["avisos"].append(
            f"evento em ações dentro da janela não aplicado: {motivos_dos_pares[0]}"
        )
    sem_fator = reconciliacao.get("crescimento_sem_fator", 1)
    base_acumulada = None
    if sem_fator > CRESCIMENTO_MAXIMO_SEM_FATOR:
        base_acumulada = MOTIVO_BASE_ACUMULADA.format(pct=sem_fator - 1)
        meta["avisos"].append(base_acumulada)
    if registros[-1]["exercicio"] == dia.year - 2:
        meta["avisos"].append(
            AVISO_DFP_NAO_ENTREGUE.format(usada=dia.year - 2, esperada=dia.year - 1)
        )
    # Só na cascata real, que sempre traz as ações do documento recente; o cálculo isolado não
    # tem relação nenhuma para conferir. O aviso vai ao resultado gravado pelo fechamento.
    if not base_do_preco["conferido"] and "acoes_do_documento_recente" in dados:
        meta["avisos"].append(
            f"evento em ações entre a DFP e o preço não conferido: {base_do_preco['motivo']}"
        )
    try:
        if base_acumulada:
            raise ValueError(base_acumulada)
        if lpas[0] <= 0 or lpas[-1] <= 0:
            raise ValueError("CAGR exige extremos positivos")
        crescimento = (lpas[-1] / lpas[0]) ** 0.25 - 1
        if not math.isfinite(crescimento):
            raise ValueError("CAGR não finito")
        lynch = {
            "lpa": lpas[-1],
            "crescimento_lpa": crescimento,
            "regime": "nominal",
            **meta,
        }
    except (ValueError, OverflowError, ZeroDivisionError) as erro:
        lynch = {**meta, "regime": "nominal", "abstencao": str(erro)}
    try:
        ipca = _mapa(dados.get("ipca_serie"))
        if ipca.get("abstencao"):
            raise ValueError(ipca["abstencao"])
        _fonte(ipca, instante, por_publicacao=por_publicacao)
        indices = _mapa(ipca.get("indices"))
        publicacoes = _mapa(ipca.get("publicacoes"))
        valores = []
        for mes in meses:
            indice = _numero(indices.get(mes))
            if indice <= 0 or date.fromisoformat(publicacoes[mes]) >= dia:
                raise ValueError("IPCA de fim de exercício inválido ou futuro")
            valores.append(indice)
        media = (
            math.fsum(
                lpa * valores[-1] / indice
                for lpa, indice in zip(lpas, valores, strict=True)
            )
            / 5
        )
        vpa = _numero(registros[-1].get("vpa")) / ate_o_preco
        if media <= 0 or vpa <= 0 or not math.isfinite(media):
            raise ValueError("LPA médio ou VPA não positivo ou inválido")
        graham = {
            "lpa": media,
            "vpa": vpa,
            "regime": "nominal na moeda final",
            "fonte_ipca": ipca["fonte"],
            "ipca_ate_o_fim": {
                str(ano): valores[-1] / indice
                for ano, indice in zip(meta["exercicios"], valores, strict=True)
            },
            **meta,
        }
    except (ValueError, TypeError, KeyError, OverflowError) as erro:
        graham = {**meta, "regime": "nominal na moeda final", "abstencao": str(erro)}
    return {"graham": graham, "lynch": lynch, "cobertura": cobertura}
