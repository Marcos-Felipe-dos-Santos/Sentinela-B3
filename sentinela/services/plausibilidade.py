"""Checagem diária de plausibilidade do fechamento (F4B-10): só avisa, nunca muda valor.

Limites aprovados pelo Marcos em 31/12/2026, por critério e sem medição no banco real; a
frequência dos avisos é conferida depois do piloto.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from numbers import Real

from sentinela.data.providers.b3_proventos import DIAS_DA_COLETA

# Um erro de escala de mil vezes tira qualquer P/VP usual desta faixa (caso CBAV3).
PVP_MINIMO, PVP_MAXIMO = 0.03, 50
ZERAGEM_MINIMA = 5  # calculadas no fechamento anterior para a lente zerada ser sinal
QUEDA, QUEDA_MINIMA = 0.20, 10
PROVENTO_VELHO = 0.10
MARCA_COLETA_VELHA = f"(validade de {DIAS_DA_COLETA} dias)"
ATIVOS_NO_AVISO = 10


def pvp_absurdo(pvp: object) -> bool:
    """P/VP positivo fora da faixa; ausente, inválido ou de PL negativo não é julgado."""
    return (
        isinstance(pvp, Real)
        and not isinstance(pvp, bool)
        and math.isfinite(pvp)
        and pvp > 0
        and not PVP_MINIMO <= pvp <= PVP_MAXIMO
    )


def sinais(contagens: Mapping, anterior: Mapping) -> list[dict]:
    """Os sinais do dia (`origem` e `motivo`), contra as contagens do fechamento anterior."""
    saida = []
    fora = contagens.get("pvp_fora_da_faixa") or {}
    if fora:
        lista = ", ".join(f"{t} ({fora[t]:.4g})" for t in sorted(fora)[:ATIVOS_NO_AVISO])
        resto = len(fora) - ATIVOS_NO_AVISO
        saida.append(
            {
                "origem": "pvp",
                "motivo": f"preço ÷ valor patrimonial fora de {PVP_MINIMO} a {PVP_MAXIMO} em "
                f"{len(fora)} ativos: {lista}" + (f" e mais {resto}" if resto > 0 else ""),
            }
        )
    hoje = contagens.get("por_lente") or {}
    for nome, antes in sorted((anterior.get("por_lente") or {}).items()):
        calculava = antes.get("calculadas", 0)
        calcula = hoje.get(nome, {}).get("calculadas", 0)
        zerou = calcula == 0 and calculava >= ZERAGEM_MINIMA
        caiu = calculava >= QUEDA_MINIMA and calculava - calcula >= QUEDA * calculava
        if zerou or caiu:
            saida.append(
                {
                    "origem": nome,
                    "motivo": f"{'lente zerada' if zerou else 'queda brusca de calculados'}: "
                    f"{calculava} no fechamento anterior, {calcula} hoje",
                }
            )
    bazin = hoje.get("Bazin") or {}
    abstidas = bazin.get("abstidas") or {}
    velhas = sum(n for motivo, n in abstidas.items() if MARCA_COLETA_VELHA in motivo)
    total = bazin.get("calculadas", 0) + sum(abstidas.values())
    if total and velhas > PROVENTO_VELHO * total:
        saida.append(
            {
                "origem": "proventos",
                "motivo": f"coleta de proventos com mais de {DIAS_DA_COLETA} dias em {velhas} de "
                f"{total} ações",
            }
        )
    return saida
