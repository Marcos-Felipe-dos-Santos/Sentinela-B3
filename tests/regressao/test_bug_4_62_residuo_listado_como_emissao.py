"""BUG-4-62 (F4-C53): resíduo bilateral do Informe fica fora da lista de emissões."""

import pytest
from test_fii_continuidade_historica import _a_partir_de_julho, _avaliar

from sentinela.data import rendimento_fii


@pytest.mark.parametrize("delta", [1, -1], ids=["mais-uma-cota", "menos-uma-cota"])
def test_residuo_fracionario_fica_fora_de_emissoes(tmp_path, delta):
    medida, _ = _avaliar(
        tmp_path,
        _a_partir_de_julho("Cotas_Emitidas", (2_800_149 + delta) / 2_800_149),
    )
    assert not isinstance(medida, rendimento_fii.Abstencao), medida
    assert medida["emissoes"] == []


def test_emissao_acima_do_de_minimis_aparece_na_saida(tmp_path):
    medida, _ = _avaliar(tmp_path, _a_partir_de_julho("Cotas_Emitidas", 1.1))
    assert not isinstance(medida, rendimento_fii.Abstencao), medida
    assert [e["mes"] for e in medida["emissoes"]] == ["2023-07"]
