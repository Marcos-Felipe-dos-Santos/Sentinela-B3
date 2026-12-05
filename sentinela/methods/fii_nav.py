"""Lente de P/VP do FII 1.3.0 (ficha FII 1.4, F4-A07b): P/VP descritivo, sem faixa.

O patrimônio não forma valor justo: a lente devolve o P/VP como contexto descritivo, sem
faixa nem alerta de prêmio ou desconto e sem efeito na lente de rendimento; abstém-se com
P/VP não positivo. Não usa taxa de desconto.
"""

from __future__ import annotations

from dataclasses import dataclass

from sentinela.domain.enums import AssetType, Regime
from sentinela.methods.base import (
    Abstention,
    MethodInputs,
    MethodResult,
    ValuationMethod,
)


@dataclass(frozen=True)
class FiiNavParams:
    """Sem parâmetros: a faixa de prêmio e desconto saiu na ficha FII 1.4."""


class FiiNav(ValuationMethod):
    nome = "P/VP do FII"
    version = "1.3.0"
    regime = Regime.SEM_TAXA
    requires = ("pvp",)
    assumptions = ("P/VP descritivo; não forma preço monetário, score ou sinal",)
    applies_to = frozenset({AssetType.FII})
    params_type = FiiNavParams

    def _calcular(
        self, inputs: MethodInputs, params: FiiNavParams
    ) -> MethodResult | Abstention:
        pvp = inputs.pvp.valor
        if pvp <= 0:
            return Abstention(self.nome, self.version, "P/VP ≤ 0")
        return MethodResult(metodo=self.nome, versao=self.version, valor=inputs.pvp)
