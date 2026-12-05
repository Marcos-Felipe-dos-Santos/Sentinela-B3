import dataclasses
from datetime import date

import pytest

import sentinela.methods.fii_nav as modulo
from sentinela.domain.enums import AssetType, Regime
from sentinela.domain.units import Ratio
from sentinela.methods.base import Abstention, MethodInputs, MethodResult
from sentinela.methods.fii_nav import FiiNav, FiiNavParams

# F2B-4: classe oficial FII (sem BPP de companhia).
ESCOPO = {"classe_ativo": AssetType.FII}

PARAMS = FiiNavParams()


def _nav(pvp):
    return FiiNav().calcular(
        MethodInputs(**ESCOPO, as_of=date(2026, 10, 2), pvp=Ratio(pvp)), PARAMS
    )


@pytest.mark.parametrize(
    "pvp", [3.0, 2.0, 1.1501, 1.15, 1.1, 1.0501, 1.05, 1.0, 0.85, 0.8499, 0.5, 1e-9]
)
def test_pvp_descritivo_sem_faixa_nem_alerta(pvp):
    # Ficha FII 1.4 (F4-A07b): os antigos limites da faixa não geram alerta.
    r = _nav(pvp)
    assert isinstance(r, MethodResult)
    assert r.valor == Ratio(pvp)
    assert r.alertas == ()
    assert r.intermediarios == ()
    assert (r.metodo, r.versao) == ("P/VP do FII", "1.3.0")


def test_faixa_aposentada():
    assert not [nome for nome in vars(modulo) if nome.startswith("FAIXA_")]
    assert dataclasses.fields(FiiNavParams) == ()
    assert FiiNav().assumptions == (
        "P/VP descritivo; não forma preço monetário, score ou sinal",
    )


def test_pvp_ausente_abstem_se():
    r = FiiNav().calcular(MethodInputs(**ESCOPO, as_of=date(2026, 10, 2)), PARAMS)
    assert isinstance(r, Abstention)
    assert r.motivo == "insumo ausente: pvp"
    assert (r.metodo, r.versao) == ("P/VP do FII", "1.3.0")


def test_metadados():
    m = FiiNav()
    assert m.nome == "P/VP do FII"
    assert m.version == "1.3.0"
    assert m.regime is Regime.SEM_TAXA
    assert m.requires == ("pvp",)
    assert m.applies_to == frozenset({AssetType.FII})
    assert m.params_type is FiiNavParams
    assert m.assumptions
    assert all(isinstance(a, str) and a for a in m.assumptions)


@pytest.mark.parametrize("pvp", [0.0, -1.0])
def test_pvp_nao_positivo_se_abstem_com_motivo(pvp: float) -> None:
    r = _nav(pvp)
    assert isinstance(r, Abstention)
    assert r.motivo == "P/VP ≤ 0"
    assert (r.metodo, r.versao) == ("P/VP do FII", "1.3.0")
