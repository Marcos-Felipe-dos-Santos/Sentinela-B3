import logging
import math
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from config import MACRO, MacroContext, _normalizar_dy
from config import (
    get_selic_atual as get_selic_atual,  # noqa: PLC0414 — reexportação pública legada
)
from sentinela.data import liquidez, rendimento_fii
from sentinela.domain.apresentacao import bloco, finalizar
from sentinela.domain.enums import AssetType
from sentinela.domain.units import BRL, RateReal, Ratio
from sentinela.methods.base import Abstention, MethodInputs, MethodResult
from sentinela.methods.fii_nav import FiiNav, FiiNavParams
from sentinela.methods.fii_yield import FiiYield, FiiYieldParams

logger = logging.getLogger("FII")

_FII_YIELD = FiiYield()
_FII_NAV = FiiNav()


class FIIEngine:
    def _calcular_rendimento(self, dados, p, instante):
        """Lente de rendimento (F2B-2): Informe e B3 pela cascata, NTN-B real e spread datado.

        Grava `dados['rendimento_fii_cvm']` (o rendimento elegível ou a abstenção) e devolve o
        resultado do método, ou a abstenção das entradas. A Selic não entra.
        """
        entradas = rendimento_fii.entradas(dados, instante)
        if isinstance(entradas, rendimento_fii.Abstencao):
            dados["rendimento_fii_cvm"] = {"abstencao": entradas.motivo}
            return entradas
        dados["rendimento_fii_cvm"] = entradas
        # F2B-58 (BUG-2B-46): a NTN-B já vem conferida pelo corte temporal das entradas.
        inputs = MethodInputs(
            as_of=instante.astimezone(ZoneInfo("America/Sao_Paulo")).date(),
            preco=BRL(p),
            dy=Ratio(entradas["dy"]),
            ntnb_real=RateReal(entradas["ntnb_real"]),
            classe_ativo=AssetType.FII,  # F2B-4: motor de FII, classe oficial FII
        )
        return _FII_YIELD.calcular(
            inputs, FiiYieldParams(spread=getattr(MACRO, "FII_SPREAD_TIJOLO", None))
        )

    def _lente_pvp(self, pvp, *, as_of: datetime | None = None):
        """Lente de P/VP descritiva (ficha FII 1.4, sem faixa); None quando o P/VP não é
        finito (a lente não é calculada)."""
        if not math.isfinite(pvp):
            return None
        return _FII_NAV.calcular(
            MethodInputs(
                as_of=date.today()  # noqa: DTZ011 — padrão legado, as_of explícito usa fuso
                if as_of is None
                else as_of.astimezone(ZoneInfo("America/Sao_Paulo")).date(),
                pvp=Ratio(pvp),
                classe_ativo=AssetType.FII,
            ),
            FiiNavParams(),
        )

    def _contexto_descritivo(
        self, dados: dict, instante: datetime, *, consultar_selic: bool = True
    ) -> dict[str, float | None]:
        """P/VP e Selic líquida de referência para o resultado descritivo do FII."""
        try:
            pvp = float(dados.get("pvp") or 0)
        except (TypeError, ValueError):
            pvp = 0.0
        if pvp <= 0 or not math.isfinite(pvp):
            pvp = None
        selic_liquida = None
        if "selic_contexto" in dados:
            # F4-H09a: no histórico, a Selic do `series_macro` até D, nunca a fonte corrente
            selic = (dados["selic_contexto"] or {}).get("valor")
            if isinstance(selic, (int, float)) and math.isfinite(selic):
                selic_liquida = selic * MACRO.FII_FATOR_IR
        elif consultar_selic:
            selic = MacroContext(
                as_of=instante.astimezone(ZoneInfo("America/Sao_Paulo")).date()
            ).selic
            if isinstance(selic, (int, float)) and math.isfinite(selic):
                selic_liquida = selic * MACRO.FII_FATOR_IR
        return {"pvp": pvp, "selic_liquida": selic_liquida}

    def analisar(self, dados: dict, as_of: datetime | None = None) -> dict | None:
        instante = as_of if as_of is not None else datetime.now(UTC)
        resultado = self._analisar_lentes(dados, as_of=instante)
        if resultado is None:
            return None
        if "pvp" not in resultado:
            # O contexto adicional na abstenção histórica não abre fonte corrente.
            consultar_selic = dados.get("disponibilidade_por_publicacao") is not True
            resultado.update(
                self._contexto_descritivo(
                    dados, instante, consultar_selic=consultar_selic
                )
            )
        return finalizar(resultado, dados, instante)

    def _analisar_lentes(self, dados: dict, as_of: datetime) -> dict | None:
        if not dados:
            return None

        p = float(dados.get("preco_atual", 0) or 0)
        if p <= 0 or not math.isfinite(p):
            # F2A-24 e F2B-20: preço não finito ou negativo, como preço zero, não é analisado.
            return None

        ticker = dados.get("ticker", "")

        gate_liquidez = (
            liquidez.avaliar(
                dados.get("liquidez"),
                janela=MACRO.LIQUIDEZ_JANELA,
                presenca_min=MACRO.LIQUIDEZ_PRESENCA_MIN,
                volume_min=MACRO.LIQUIDEZ_VOLUME_FII_MIN,
            )
            if "liquidez" in dados
            else None
        )
        if gate_liquidez and "abstencao" in gate_liquidez:
            return {
                "abstencao": gate_liquidez["abstencao"],
                "metodos_usados": "",
                "perfil": "LIQUIDEZ INSUFICIENTE",
                "pl_confiavel": False,
                "dy_confiavel": False,
                "confianca": 0,
                "riscos": [gate_liquidez["abstencao"]],
                "lentes": {
                    _FII_YIELD.nome: bloco(
                        _FII_YIELD,
                        Abstention(
                            _FII_YIELD.nome,
                            _FII_YIELD.version,
                            gate_liquidez["abstencao"],
                        ),
                        p,
                        {},
                    )
                },
            }

        rendimento = None

        def _com_aviso(resultado: dict) -> dict:
            # F2B-45 (auditoria D30 do Claude): o aviso fica num campo próprio, fora de
            # `riscos`, como o `perfil_fonte`; liquidez não medida não muda a classificação.
            if gate_liquidez and "aviso" in gate_liquidez:
                resultado["aviso_liquidez"] = gate_liquidez["aviso"]
            motivo = resultado.get("metodos_usados", "lente não calculada")
            resultado["lentes"] = {
                _FII_YIELD.nome: bloco(
                    _FII_YIELD,
                    rendimento
                    or Abstention(_FII_YIELD.nome, _FII_YIELD.version, motivo),
                    p,
                    (dados.get("rendimento_fii_cvm") or {})
                    if rendimento is not None
                    else {},
                )
            }
            return resultado

        # ── INVARIANTE DO DY ──────────────────────────────────────────────────
        # O DY chega em razão; a conversão é da fronteira do provedor (F2A-4).
        dy_raw = float(dados.get("dy", 0) or 0)
        dy, dy_confiavel = _normalizar_dy(dy_raw)
        if not dy_confiavel:
            logger.warning(
                f"[FII {ticker}] DY={dy_raw:.4f} fora de 0 a 25% "
                "— dado suspeito. Desconsiderado."
            )

        # BUG-4-02: a lente corrente pode usar o Informe mesmo sem DY da cascata.
        # No caminho por publicação, o MotorHistorico já faz a derivação no corte.
        dy_invalido = dy == 0 or not dy_confiavel
        historico = dados.get("disponibilidade_por_publicacao") is True
        if historico and dy_invalido:
            return _com_aviso(
                {
                    "perfil": "FII",
                    "metodos_usados": "Dados insuficientes (DY ausente ou inválido)",
                }
            )

        # ── Rendimento do FII (F2B-2; ficha FII 1.1) ─────────────────────────
        # Preço justo = rendimento de 12 meses do Informe ÷ (NTN-B real + spread), em
        # sentinela/methods/fii_yield.py. Selic líquida permanece contexto nominal,
        # sem pontuar. Vacância sem fonte oficial não altera o rendimento.
        instante = as_of if as_of is not None else datetime.now(UTC)
        rendimento = self._calcular_rendimento(dados, p, instante)
        if isinstance(rendimento, MethodResult):
            preco_justo = rendimento.valor.valor
            if not historico:
                dy = dados["rendimento_fii_cvm"]["dy"]
        elif dy_invalido:
            rendimento = None
            return _com_aviso(
                {
                    "perfil": "FII",
                    "metodos_usados": "Dados insuficientes (DY ausente ou inválido)",
                }
            )
        else:
            # Lente não calculada (fora do escopo, sem Informe elegível, sem NTN-B ou spread,
            # resultado não finito): o resultado do DY inválido, com o motivo.
            motivo = rendimento.motivo
            return _com_aviso(
                {
                    "perfil": "FII",
                    "metodos_usados": f"Dados insuficientes ({_FII_YIELD.nome}: {motivo})",
                }
            )

        contexto = self._contexto_descritivo(dados, instante)
        pvp = contexto["pvp"]
        dy_efetivo = dy
        # O patrimônio e a taxa nominal permanecem contexto, sem pontos ou sinais.
        if pvp is not None:
            self._lente_pvp(pvp, as_of=instante)
        tipo = str(dados.get("tipo") or "TIPO INDISPONÍVEL")

        return _com_aviso(
            {
                "tipo": tipo,
                "perfil": "FII",
                "metodos_usados": f"{_FII_YIELD.nome}: R${preco_justo:.2f}",
                "dy": dy,
                "dy_efetivo": dy_efetivo,
                **contexto,
                "avisos_rendimento": list(
                    dados["rendimento_fii_cvm"].get("avisos", ())
                ),
            }
        )
