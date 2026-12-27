"""BUG-4B-14: bonificações de até 10% passavam sem ajuste e se acumulavam na janela.

ITSA4 bonificou 10%, 5%, 5% e 2% depois de 2021: cada par de anos cabe na tolerância, mas a base
cresce 23,7%. Decisão do Marcos de 27/12/2026: fator oficial em qualquer tamanho; sem ele e com a
base mais de 10% maior, o Lynch se abstém e o Graham avisa.
"""

import pytest

from sentinela.data.janelas_fundamentais import entradas
from tests.regressao.test_bug_4b_06_graham_na_base_do_preco import _dados, _evento
from tests.test_janelas_fundamentais import AS_OF

LPAS = [
    1.2,
    2.3,
    3.3,
    4.2,
    5.0,
]  # já corrigidos pelo IPCA; em moeda do ano: 1, 2, 3, 4 e 5


def _bonificacao(ano, pct="5", com="15/11"):
    return _evento("BONIFICACAO", pct, com=f"{com}/{ano}", approvedOn=f"01/11/{ano}")


def _serie(dados, *acoes):
    for e, q in zip(dados["serie_cvm"]["exercicios"], acoes, strict=True):
        e["acoes"], e["lucro_controladores"] = q, q * e["lpa"]
    return dados


def _quatro_de_cinco_por_cento():
    return [100 * 1.05**i for i in range(5)]


def test_bonificacoes_pequenas_levam_o_fator_oficial():
    d = _serie(
        _dados(*(_bonificacao(ano) for ano in range(2022, 2026))),
        *_quatro_de_cinco_por_cento(),
    )
    r = entradas(d, AS_OF)
    assert r["lynch"]["crescimento_lpa"] == pytest.approx(5**0.25 * 1.05 - 1)
    media = sum(lpa / 1.05 ** (4 - i) for i, lpa in enumerate(LPAS)) / 5
    assert r["graham"]["lpa"] == pytest.approx(media)
    assert r["graham"]["vpa"] == 20
    assert r["graham"]["fonte_eventos"] == "B3 sintética"


def test_sem_fator_o_lynch_abstem_e_o_graham_avisa():
    r = entradas(_serie(_dados(), *_quatro_de_cinco_por_cento()), AS_OF)
    assert "cresceram 22%" in r["lynch"]["abstencao"]
    assert r["graham"]["lpa"] == pytest.approx(3.2)
    assert any("cresceram 22%" in a for a in r["graham"]["avisos"])


def test_so_o_que_o_fator_nao_explica_conta():
    # Dois dos quatro eventos conhecidos: sobram 1,05² = 1,1025.
    d = _serie(
        _dados(_bonificacao(2024), _bonificacao(2025)), *_quatro_de_cinco_por_cento()
    )
    assert "cresceram 10%" in entradas(d, AS_OF)["lynch"]["abstencao"]
    d = _serie(
        _dados(*map(_bonificacao, (2023, 2024, 2025))), *_quatro_de_cinco_por_cento()
    )
    assert entradas(d, AS_OF)["lynch"]["crescimento_lpa"] == pytest.approx(
        (5 * 1.05**3) ** 0.25 - 1
    )


@pytest.mark.parametrize("acoes", [(100, 95, 90, 85, 80), (100, 102, 104, 106, 109)])
def test_recompra_ou_aumento_pequeno_nao_abstem(acoes):
    r = entradas(_serie(_dados(), *acoes), AS_OF)
    assert r["lynch"]["crescimento_lpa"] == pytest.approx(5**0.25 - 1)
    assert len(r["graham"]["avisos"]) == 1


def test_sem_a_relacao_da_b3_a_regra_da_base_acumulada_tambem_vale():
    d = _serie(_dados(abstencao="B3 fora do ar"), *_quatro_de_cinco_por_cento())
    assert "cresceram 22%" in entradas(d, AS_OF)["lynch"]["abstencao"]


def test_evento_junto_do_encerramento_nao_e_aplicado_e_avisa():
    d = _serie(_dados(_bonificacao(2023, com="29/12")), 100, 100, 100, 105, 105)
    r = entradas(d, AS_OF)
    assert r["graham"]["lpa"] == pytest.approx(3.2)
    assert any("dentro da janela não aplicado" in a for a in r["graham"]["avisos"])


def test_ruido_da_media_ponderada_nao_dispensa_o_fator():
    # Lucro ÷ ações 4% acima do LPA publicado: parece a base nova, mas o evento de novembro de
    # 2024 é posterior à entrega da DFP de 2023.
    d = _serie(_dados(_bonificacao(2024)), 100, 100, 100, 105, 105)
    d["serie_cvm"]["exercicios"][2]["proveniencia"]["data_entrega"] = "2024-02-20"
    d["serie_cvm"]["exercicios"][2]["lucro_controladores"] = 100 * 3 * 1.04
    r = entradas(d, AS_OF)
    esperado = ((1.2 + 2.3 + 3.3) / 1.05 + 4.2 + 5) / 5
    assert r["graham"]["lpa"] == pytest.approx(esperado)
