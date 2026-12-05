"""Lucro e PL dos controladores, com as reservas da D20 (F2A-37, ADR-0003; ficha por ação, 7.2).

Funções puras sobre as leituras da tabela de contas (`contas_cvm.ler_conta`): sem rede, sem
banco, sem relógio.

- **Ausente:** linha não encontrada.
- **Sem correspondência:** o código presente só com outra descrição (D20: abstenção com motivo,
  nunca reserva).
- **Inválida:** valor não numérico, NaN, infinito, ou o mesmo par com valores diferentes. Valor
  inválido nunca autoriza reserva: o campo se abstém.
- **Reserva:** o total (lucro consolidado ou PL consolidado) no lugar do dos controladores, só
  sem evidência de minoritários na DRE nem no balanço (F2A-41). Cada reserva usada volta com o
  texto que vai para a proveniência do campo.
"""

from __future__ import annotations

from dataclasses import dataclass

from sentinela.data.contas_cvm import (
    MOTIVO_LINHA_AUSENTE,
    MOTIVO_LINHAS_DIVERGENTES,
    MOTIVO_SEM_CORRESPONDENCIA,
    MOTIVO_VALOR_INVALIDO,
    Abstencao,
    Leitura,
)

MOTIVO_LUCRO_COM_MINORITARIOS = (
    "lucro dos controladores ausente, com lucro de não controladores no documento"
)
MOTIVO_LUCRO_NAO_SEPARADO = "lucro dos controladores não separado no documento, com não controladores no balanço"
MOTIVO_LUCRO_INVALIDO = "lucro dos controladores com valor inválido no documento"
MOTIVO_LUCRO_SEM_CORRESPONDENCIA = "lucro dos controladores com conta de outra descrição no documento (sem correspondência)"
MOTIVO_LUCRO_SEM_TOTAL = "lucro dos controladores ausente, sem lucro consolidado válido"
MOTIVO_PL_COM_MINORITARIOS = (
    "PL dos controladores não separado, com lucro de não controladores no documento"
)
MOTIVO_PL_INVALIDO = "PL dos controladores com valor inválido no documento"
MOTIVO_PL_SEM_CORRESPONDENCIA = "PL dos controladores com conta de outra descrição no documento (sem correspondência)"
RESERVA_LUCRO_SEM_LINHA = (
    "lucro total: documento sem a linha dos controladores e sem minoritários"
)
RESERVA_LUCRO_NAO_SEPARADO = (
    "lucro total: linhas dos controladores e dos não controladores zeradas, sem minoritários "
    "no balanço"
)
RESERVA_PL = "PL total: participação e lucro de não controladores ausentes ou zerados"


@dataclass(frozen=True)
class Resultado:
    valor: float | None
    reserva: str | None = None
    motivo: str | None = None


def _ausente(leitura: Leitura | Abstencao) -> bool:
    return isinstance(leitura, Abstencao) and leitura.motivo == MOTIVO_LINHA_AUSENTE


def _invalida(leitura: Leitura | Abstencao) -> bool:
    """Abstenção que não é linha ausente: valor inválido ou par sem correspondência."""
    return isinstance(leitura, Abstencao) and leitura.motivo != MOTIVO_LINHA_AUSENTE


def _abstencao(
    leitura: Leitura | Abstencao, motivo_invalido: str, motivo_sem_correspondencia: str
) -> Resultado | None:
    """A abstenção do campo quando a leitura não autoriza nada; `None` se ela é usável."""
    if not _invalida(leitura):
        return None
    if leitura.motivo == MOTIVO_SEM_CORRESPONDENCIA:
        return Resultado(None, motivo=motivo_sem_correspondencia)
    return Resultado(None, motivo=motivo_invalido)


def _ausente_ou_zerada(leitura: Leitura | Abstencao) -> bool:
    return _ausente(leitura) or (isinstance(leitura, Leitura) and leitura.valor == 0)


def lucro_dos_controladores(
    controladores: Leitura | Abstencao,
    nao_controladores: Leitura | Abstencao,
    consolidado: Leitura | Abstencao,
    pl_nao_controladores: Leitura | Abstencao,
) -> Resultado:
    """Lucro atribuído à controladora, ou o consolidado quando a D20 e a decisão 7.2 permitem."""
    if abstencao := _abstencao(
        controladores, MOTIVO_LUCRO_INVALIDO, MOTIVO_LUCRO_SEM_CORRESPONDENCIA
    ):
        return abstencao
    if isinstance(controladores, Leitura) and controladores.valor != 0:
        return Resultado(controladores.valor)
    if abstencao := _abstencao(
        nao_controladores, MOTIVO_LUCRO_INVALIDO, MOTIVO_LUCRO_SEM_CORRESPONDENCIA
    ):
        return abstencao
    if not _ausente_ou_zerada(nao_controladores):
        if _ausente(controladores):
            return Resultado(None, motivo=MOTIVO_LUCRO_COM_MINORITARIOS)
        return Resultado(controladores.valor)
    if not isinstance(consolidado, Leitura):
        if _ausente(controladores):
            return Resultado(None, motivo=MOTIVO_LUCRO_SEM_TOTAL)
        return Resultado(controladores.valor)
    if _ausente(controladores):
        if not _ausente_ou_zerada(pl_nao_controladores):
            return Resultado(None, motivo=MOTIVO_LUCRO_NAO_SEPARADO)
        return Resultado(consolidado.valor, reserva=RESERVA_LUCRO_SEM_LINHA)
    if consolidado.valor == 0:
        return Resultado(0.0)
    if not _ausente_ou_zerada(pl_nao_controladores):
        return Resultado(None, motivo=MOTIVO_LUCRO_NAO_SEPARADO)
    return Resultado(consolidado.valor, reserva=RESERVA_LUCRO_NAO_SEPARADO)


def pl_dos_controladores(
    pl_total: Leitura | Abstencao,
    pl_nao_controladores: Leitura | Abstencao,
    lucro_nao_controladores: Leitura | Abstencao,
) -> Resultado:
    """PL total menos não controladores; o PL total só sem nenhuma evidência de minoritários.

    Sem o par do PL total no modelo (a 2.03 do banco é "Provisões"), `None` sem motivo: o PL
    dos bancos é do F2A-9. PL total com valor inválido: `None` com o motivo (F2A-41).
    """
    if not isinstance(pl_total, Leitura):
        if pl_total.motivo in (MOTIVO_VALOR_INVALIDO, MOTIVO_LINHAS_DIVERGENTES):
            return Resultado(None, motivo=MOTIVO_PL_INVALIDO)
        return Resultado(None)
    if abstencao := _abstencao(
        pl_nao_controladores, MOTIVO_PL_INVALIDO, MOTIVO_PL_SEM_CORRESPONDENCIA
    ):
        return abstencao
    if isinstance(pl_nao_controladores, Leitura) and pl_nao_controladores.valor != 0:
        return Resultado(pl_total.valor - pl_nao_controladores.valor)
    if abstencao := _abstencao(
        lucro_nao_controladores, MOTIVO_PL_INVALIDO, MOTIVO_PL_SEM_CORRESPONDENCIA
    ):
        return abstencao
    if not _ausente_ou_zerada(lucro_nao_controladores):
        return Resultado(None, motivo=MOTIVO_PL_COM_MINORITARIOS)
    return Resultado(pl_total.valor, reserva=RESERVA_PL)


def do_emissor(total: Leitura | Abstencao, rotulo: str) -> Resultado:
    """Individual sem controladas (F4-D14): o total é do próprio emissor, sem subcontas de não
    controladores nem reserva D20; sem a leitura, a abstenção com o motivo dela."""
    if isinstance(total, Leitura):
        return Resultado(total.valor)
    return Resultado(None, motivo=f"{rotulo} individual: {total.motivo}")
