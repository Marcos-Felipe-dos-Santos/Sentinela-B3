"""F4B-11 e F4B-13: o valor de cada lente refeito só com o bloco gravado, e a data da moeda.

A conta é a da ficha, escrita aqui de forma independente do método, sobre os casos do golden.
"""

import json
import math
from collections import Counter

import pytest
from golden_motores import ler_golden

from tests.test_app_lentes import _helpers

REFAZER = {
    "Graham": lambda i, b: math.sqrt(22.5 * i["lpa_medio_normalizado"] * i["vpa_final"]),
    "Lynch": lambda i, b: b["janela"]["lpa"] * i["pl_justo"],
    "Gordon": lambda i, b: i["d0"] * i["payout_projetado"] / i["payout"] * (1 + i["g"])
    / (i["k"] - i["g"]),
    "Bancos": lambda i, b: (i["roe_real"] - i["g_real"]) / (i["k_real"] - i["g_real"]) * i["vpa"],
    "Bazin": lambda i, b: b["preco_do_dy"] * b["dy_bruto_12m"] / i["taxa_aplicada"],
}  # fmt: skip


def _blocos():
    for caso in ler_golden():
        for nome, bloco in ((caso["saida"] or {}).get("lentes") or {}).items():
            yield caso["id"], nome, bloco


def test_valor_refeito_so_com_o_gravado():
    vistos = Counter()
    for id_, nome, bloco in _blocos():
        if bloco["valor"] is None:
            assert (bloco["intermediarios"], bloco["alertas"]) == ({}, []), id_
            assert bloco["moeda_base"] is None, id_
            continue
        gravado = json.loads(json.dumps(bloco))
        i = gravado["intermediarios"]
        refazer = REFAZER.get(nome, lambda i, b: i["rendimento_12m"] / i["taxa"])
        assert refazer(i, gravado) == pytest.approx(bloco["valor"], rel=1e-12), id_
        vistos[nome] += 1
    assert set(REFAZER) < set(vistos) and len(vistos) == len(REFAZER) + 1, vistos


def test_moeda_base_so_nas_lentes_em_moeda_do_balanco():
    for id_, nome, bloco in _blocos():
        if bloco["valor"] is not None:
            esperada = (
                bloco["janela"].get("fim") if nome in ("Graham", "Gordon", "Bancos") else None
            )
            assert bloco["moeda_base"] == esperada, (id_, nome)


def test_lpa_medio_do_graham_refeito_pelos_anos_gravados():
    refeitos = 0
    for id_, nome, bloco in _blocos():
        janela = bloco["janela"]
        if nome != "Graham" or bloco["valor"] is None or "por_exercicio" not in janela:
            continue
        media = math.fsum(
            e["lpa_na_base_do_preco"] * janela["ipca_ate_o_fim"][str(e["exercicio"])]
            for e in janela["por_exercicio"]
        ) / len(janela["por_exercicio"])
        assert media == pytest.approx(janela["lpa"], rel=1e-12), id_
        assert all(e["acoes"] > 0 for e in janela["por_exercicio"]), id_
        refeitos += 1
    assert refeitos


def test_app_mostra_a_moeda_do_valor():
    linhas = _helpers()["_linhas_lentes"](
        {
            "lentes": {
                "Graham": {"valor": 10, "moeda_base": "2025-12-31"},
                "Lynch": {"valor": 10, "moeda_base": None},
            }
        }
    )
    assert [linha["Moeda do valor"] for linha in linhas] == ["reais de 12/2025", "—"]
