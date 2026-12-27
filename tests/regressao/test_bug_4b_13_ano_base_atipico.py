"""BUG-4B-13: o Gordon projetava o payout de 2025 sem avisar que o ano foi atípico.

A Lei 15.270/2025 levou companhias a antecipar dividendos. Decisão do Marcos de 27/12/2026: só
avisar, com a mediana de 2021 a 2024; o valor não muda.
"""

import pytest

from sentinela.data.gordon_cvm import ano_base_atipico
from tests.test_gordon_motor import Instante
from tests.test_market_engine_acoes_cvm import CNPJ, _ind, _motor


def _fonte(proventos=80.0, **campos):
    return {
        "modelo": "empresa",
        "fim": "2025-12-31",
        "lucro_controladores": 100.0,
        "proventos_controladores": proventos,
        **campos,
    }


def _serie(*payouts, lucro=100.0):
    return [
        {
            "exercicio": ano,
            "lucro_controladores": lucro,
            "proventos": None if p is None else p * lucro,
        }
        for ano, p in zip(range(2021, 2026), (*payouts, 0.80), strict=True)
    ]


def test_payout_de_2025_bem_acima_da_mediana_avisa():
    r = ano_base_atipico(_fonte(), _serie(0.20, 0.30, 0.24, 0.26))
    assert r["payout"] == pytest.approx(0.80) and r["mediana"] == pytest.approx(0.25)
    assert set(r["anteriores"]) == {"2021", "2022", "2023", "2024"}
    assert "payout de 2025 de 80%" in r["aviso"] and "25% de 2021 a 2024" in r["aviso"]


@pytest.mark.parametrize(
    "fonte, serie",
    [
        (_fonte(44.0), _serie(0.25, 0.25, 0.25, 0.25)),  # 1,76 vez, só 19 pontos
        (_fonte(70.0), _serie(0.48, 0.48, 0.48, 0.48)),  # 22 pontos, só 1,46 vez
        (_fonte(), _serie(0.25, 0.25, None, None)),  # dois anos anteriores
        (_fonte(), _serie(0.25, 0.25, 0.25, 0.25, lucro=-100.0)),
        (_fonte(fim="2026-12-31"), _serie(0.25, 0.25, 0.25, 0.25)),
        (_fonte(modelo="banco"), _serie(0.25, 0.25, 0.25, 0.25)),
        (_fonte(lucro_controladores=-1.0), _serie(0.25, 0.25, 0.25, 0.25)),
    ],
)
def test_fora_do_criterio_nao_avisa(fonte, serie):
    assert ano_base_atipico(fonte, serie) is None


@pytest.mark.parametrize("anterior, avisa", [(0.25, True), (0.70, False)])
def test_aviso_chega_a_fonte_da_lente_sem_mudar_os_insumos(
    monkeypatch, anterior, avisa
):
    monkeypatch.setattr("market_engine.datetime", Instante)
    motor = _motor(monkeypatch, _ind())
    fato = _fonte(cnpj=CNPJ, versao="1", inicio="2025-01-01")
    motor.cvm.gordon_do_documento = lambda *a: dict(fato)
    dados = {
        "cd_cvm": 9999,
        "preco_atual": 20.0,
        "especie": "ON",
        "classe_ativo": "STOCK",
        "serie_cvm": {"exercicios": _serie(*[anterior] * 4)},
    }
    assert motor._buscar_cvm("TSTA3", dados) is True
    fonte = dados["gordon_cvm"]
    assert any("ano-base atípico" in a for a in fonte["avisos"]) is avisa
    assert fonte["proventos_controladores"] == 80.0
