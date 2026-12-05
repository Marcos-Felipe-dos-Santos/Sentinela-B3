"""Demonstrações individuais sem controladas (decisão 55, F4-D14; ficha por ação F4-D01d e D5).

A exceção vale para a DFP sem BPP consolidado entregue: o BPP e a DRE individuais do mesmo
documento servem ao modelo e às contas quando o BPA individual prova a ausência de controladas.
A prova exige ao menos um par aplicável do modelo, numérico, finito e igual a zero; uma linha
aplicável não nula, inválida ou conflitante impede a prova, mesmo ao lado de uma linha zerada.
Conta ausente abstém por falta de evidência. Coligadas, o total de Investimentos e o setor não
são prova substituta. Funções puras: sem rede, banco ou relógio.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from sentinela.data.contas_cvm import Conta, normalizar_descricao

PROVENIENCIA = "individual, sem controladas"
CAMPO_CONTROLADAS = "participacoes_controladas"
MOTIVO_SEM_PROVA = (
    "ausência de controladas não provada no BPA individual (conta ausente)"
)
MOTIVO_CONTROLADAS = (
    "BPA individual com participação em controladas não nula, inválida ou conflitante"
)
MOTIVO_MODELO = "BPP individual sem PL só de empresa ou só de banco"
MOTIVO_EXERCICIO = "DRE individual fora do exercício do balanço"
MOTIVO_ABERTURA_NAO_DEMONSTRADA = "perímetro de abertura não demonstrado"
MOTIVO_ABERTURA_INCOMPATIVEL = "perímetro de abertura incompatível"


@dataclass(frozen=True)
class Prova:
    modelo: str
    contas: tuple[str, ...]


def _zero(valor: object) -> bool:
    try:
        numero = float(str(valor).strip()) if isinstance(valor, str) else float(valor)
    except (TypeError, ValueError):
        return False
    return math.isfinite(numero) and numero == 0


def sem_controladas(
    linhas: list[dict], modelo: str, tabela: tuple[Conta, ...]
) -> Prova | str:
    """A prova pelo BPA individual de um só documento e data de saldo, ou o motivo."""
    pares = [c for c in tabela if c.campo == CAMPO_CONTROLADAS and c.modelo == modelo]
    zeradas = []
    for conta in pares:
        for linha in linhas:
            if str(linha.get("CD_CONTA")).strip() != conta.codigo:
                continue
            zero = _zero(linha.get("VL_CONTA"))
            if normalizar_descricao(linha.get("DS_CONTA")) != conta.descricao:
                if not zero:  # o mesmo código com outra descrição e valor: conflitante
                    return MOTIVO_CONTROLADAS
                continue
            if not zero:
                return MOTIVO_CONTROLADAS
            zeradas.append(f"{conta.codigo} {conta.descricao} = 0")
    if not zeradas:
        return MOTIVO_SEM_PROVA
    return Prova(modelo, tuple(dict.fromkeys(zeradas)))


def abertura(linhas: list[dict], modelo: str, tabela: tuple[Conta, ...]) -> str | None:
    """`None` com a abertura provada sem controladas; senão o motivo da ficha de bancos (D5)."""
    prova = sem_controladas(linhas, modelo, tabela)
    if isinstance(prova, Prova):
        return None
    if prova == MOTIVO_CONTROLADAS:
        return MOTIVO_ABERTURA_INCOMPATIVEL
    return MOTIVO_ABERTURA_NAO_DEMONSTRADA
