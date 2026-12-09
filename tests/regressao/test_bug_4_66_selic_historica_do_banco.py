"""BUG-4-66 (F4-H09a): a Selic do contexto do FII numa data passada vem do banco, até D.

No caminho histórico, o `FIIEngine` montava a Selic líquida por `MacroContext(as_of=D)`, que
consulta o SGS corrente (rede ou cache), e não o `sgs_432` do `series_macro`; com a lente
abstida, a Selic ficava nula mesmo com a série no banco. Aceite: `sgs_432` do banco até D,
sem rede nem cache corrente; a ausência abstém o contexto, com motivo, sem bloquear a lente.

Pelo produtor real: os recortes públicos do PVBI11 (`test_servico_historico._analisar_fii`),
com o SGS 432 gravado por `macro.gravar_series` e lido pelo serviço histórico.
"""

from datetime import date, datetime

import pytest
import test_servico_historico as servico_historico

import config
import fii_engine
from fii_engine import FIIEngine
from sentinela.data import macro_por_data
from sentinela.data.providers import macro as macro_provider
from sentinela.methods.fii_yield import FiiYield

DIA = date(2026, 1, 2)


@pytest.fixture
def consultas(monkeypatch):
    """Datas pedidas à fábrica `fii_engine.MacroContext` (o SGS corrente) durante a análise.

    Embrulha a fábrica que estiver no módulo (a do `conftest`, com a Selic semeada), que é a
    que o motor de FII chama; espiar `config.MacroContext` não veria a consulta.
    """
    pedidos = []
    fabrica = fii_engine.MacroContext

    def contexto(*args, **kwargs):
        pedidos.append(kwargs.get("as_of"))
        return fabrica(*args, **kwargs)

    monkeypatch.setattr(fii_engine, "MacroContext", contexto)
    return pedidos


def _sem_selic_no_banco(monkeypatch):
    """A coleta do SGS 432 abstém na gravação: o `series_macro` fica sem `sgs_432`."""
    original = macro_provider.MacroProvider.serie_sgs

    def serie_sgs(self, serie, *args, **kwargs):
        if serie == macro_por_data.SELIC_META:
            return {"abstencao": "SGS 432 indisponível na coleta"}
        return original(self, serie, *args, **kwargs)

    monkeypatch.setattr(macro_provider.MacroProvider, "serie_sgs", serie_sgs)


def test_selic_do_contexto_vem_do_banco_sem_fonte_corrente(
    tmp_path, monkeypatch, consultas
):
    raw = servico_historico._analisar_fii(tmp_path, monkeypatch, DIA)
    assert raw["lentes"][FiiYield.nome]["abstencao"] is None
    assert consultas == []
    # Recorte público: meta Selic de 15,00% em 01/01/2026, última observação antes de D.
    assert raw["selic_contexto"]["valor"] == pytest.approx(0.15)
    assert raw["selic_contexto"]["data"] == "2026-01-01"
    assert raw["selic_liquida"] == pytest.approx(0.15 * config.MACRO.FII_FATOR_IR)


def test_sem_selic_no_banco_abstem_o_contexto_e_a_lente_fica(
    tmp_path, monkeypatch, consultas
):
    _sem_selic_no_banco(monkeypatch)
    raw = servico_historico._analisar_fii(tmp_path, monkeypatch, DIA)
    assert raw["lentes"][FiiYield.nome]["abstencao"] is None
    assert consultas == []
    assert raw["selic_contexto"] == {
        "abstencao": f"sgs_432 sem observação no banco até {DIA.isoformat()}"
    }
    assert raw["selic_liquida"] is None


@pytest.mark.parametrize(
    ("contexto", "esperada"),
    [
        ({"valor": 0.1, "data": "2024-01-19"}, 0.1),
        # a ausência já saía nula com a lente abstida; fica como guarda
        ({"abstencao": "sem Selic"}, None),
    ],
)
def test_lente_abstida_usa_a_selic_do_banco(monkeypatch, contexto, esperada):
    """Com a lente abstida no histórico, o contexto também lê `selic_contexto`."""

    def sem_fonte_corrente(*args, **kwargs):
        raise AssertionError("SGS corrente consultado no contexto histórico")

    monkeypatch.setattr(fii_engine, "MacroContext", sem_fonte_corrente)
    dados = {
        "disponibilidade_por_publicacao": True,
        "pvp": 0.9,
        "selic_contexto": contexto,
    }
    instante = datetime.fromisoformat("2024-01-20T15:00:00+00:00")
    resultado = FIIEngine()._contexto_descritivo(dados, instante, consultar_selic=False)
    selic = None if esperada is None else esperada * config.MACRO.FII_FATOR_IR
    assert resultado == {"pvp": 0.9, "selic_liquida": selic}
