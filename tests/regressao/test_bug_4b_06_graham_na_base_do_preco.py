"""Graham e Lynch usavam a base de ações da DFP com o preço de depois do evento (F4B-03).

SBSP3: desdobramento 1:5 em 28/04/2026, valor quase cinco vezes maior do que o da base do
preço. SIMH3 e CYRE3 publicaram o LPA de 2025 já na base nova, com as ações na antiga.
"""

import pytest

from market_engine import RISCO_EVENTO_NAO_CONFERIDO, MarketEngine
from sentinela.data import fatores_acoes_b3 as fa
from sentinela.data.janelas_fundamentais import entradas
from tests.test_janelas_fundamentais import AS_OF, dados_exemplo

ISIN = "BRTESTACNOR0"


def _evento(rotulo="DESDOBRAMENTO", fator="400", com="28/04/2026", **campos):
    return {
        "label": rotulo, "factor": fator, "isinCode": ISIN, "assetIssued": ISIN,
        "approvedOn": "27/04/2026", "lastDatePrior": com, **campos,
    }  # fmt: skip


def _dados(*eventos, recente=None, lucros=None, abstencao=None):
    d = dados_exemplo() | {
        "especie": "ON",
        "classe_ativo": "STOCK",
        "data_preco": "2026-10-19",
        "proventos_b3": {"abstencao": abstencao}
        if abstencao
        else {
            "coleta": AS_OF.isoformat(),
            "proveniencia": {"fonte": "B3 sintética"},
            "isins_emissor": [ISIN],
            "eventos_acoes": list(eventos),
        },
    }
    d.pop("reconciliacao_serie")
    for e in d["serie_cvm"]["exercicios"]:
        e["lucro_controladores"] = 100.0 * e["lpa"]
    if lucros:
        d["serie_cvm"]["exercicios"][-1]["lucro_controladores"] = lucros
    if recente:
        razao, ate = recente
        d["base_acionaria_gordon"] = {
            "razao": razao,
            "proveniencia": {"periodo_referencia": ate},
        }
    return d


def _abstem(dados, trecho):
    r = entradas(dados, AS_OF)
    assert trecho in r["graham"]["abstencao"] and trecho in r["lynch"]["abstencao"]
    assert "lpa" not in r["graham"] and "vpa" not in r["graham"]


@pytest.mark.parametrize(
    ("evento", "fator"),
    [
        (_evento(), 5),
        (_evento("GRUPAMENTO", "0,5"), 0.5),
        (_evento("BONIFICACAO", "10"), 1.1),
    ],
)
def test_evento_depois_do_exercicio_muda_o_valor_na_mesma_proporcao(evento, fator):
    r = entradas(_dados(evento, recente=(fator, "2026-06-30")), AS_OF)
    assert r["graham"]["lpa"] == pytest.approx(3.2 / fator)
    assert r["graham"]["vpa"] == pytest.approx(20 / fator)
    assert r["lynch"]["lpa"] == pytest.approx(5 / fator)
    assert r["lynch"]["crescimento_lpa"] == pytest.approx(5**0.25 - 1)
    assert r["graham"]["base_do_preco"]["fator"] == pytest.approx(fator)
    assert any("ajustados por evento oficial" in a for a in r["graham"]["avisos"])


def test_sem_evento_nada_muda():
    r = entradas(_dados(recente=(1.02, "2026-06-30")), AS_OF)
    assert (r["graham"]["lpa"], r["graham"]["vpa"]) == (pytest.approx(3.2), 20)
    assert "base_do_preco" not in r["graham"] and len(r["graham"]["avisos"]) == 1


def test_lpa_ja_na_base_nova_nao_e_ajustado_duas_vezes():
    # SIMH3: grupamento 2:1; LPA publicado é o dobro do lucro ÷ ações do documento.
    d = _dados(_evento("GRUPAMENTO", "0,5"), lucros=250.0)
    r = entradas(d, AS_OF)
    assert r["lynch"]["lpa"] == pytest.approx(5)
    assert r["graham"]["vpa"] == pytest.approx(40)
    # Os quatro anteriores estão na base antiga e dobram.
    assert r["graham"]["lpa"] == pytest.approx((2 * (1.2 + 2.3 + 3.3 + 4.2) + 5) / 5)


def test_lpa_ja_ajustado_no_meio_da_serie():
    # Desdobramento 2:1 em 2024; o LPA de 2023 já saiu na base nova.
    d = _dados(_evento(fator="100", com="15/03/2024", approvedOn="01/03/2024"))
    exercicios = d["serie_cvm"]["exercicios"]
    for e in exercicios[3:]:
        e["acoes"], e["lucro_controladores"] = 200, 200.0 * e["lpa"]
    exercicios[2]["lucro_controladores"] = 600.0
    r = entradas(d, AS_OF)
    esperado = (1.2 / 2 + 2.3 / 2 + 3.3 + 4.2 + 5) / 5
    assert r["graham"]["lpa"] == pytest.approx(esperado)


def test_base_do_lpa_sem_demonstracao_abstem():
    _abstem(_dados(_evento(), lucros=1_000.0), "base do LPA do exercício 2025")


@pytest.mark.parametrize(
    "dados",
    [
        _dados(recente=(1.24, "2026-09-30")),  # EGIE3: oferta de ações, sem evento
        _dados(_evento("GRUPAMENTO", "0,5"), recente=(0.6687, "2026-09-30")),  # SIMH3
        _dados(abstencao="B3 fora do ar", recente=(5.0, "2026-06-30")),
        _dados(
            _evento(), recente=(5.0, "2026-03-31")
        ),  # o documento é anterior ao evento
    ],
)
def test_base_divergente_sem_fator_abstem(dados):
    _abstem(dados, fa.MOTIVO_BASE_DO_PRECO)


def test_evento_depois_do_documento_recente_vale():
    r = entradas(_dados(_evento(), recente=(1.0, "2026-03-31")), AS_OF)
    assert r["graham"]["vpa"] == pytest.approx(4)


def test_relacao_abstida_sem_divergencia_mantem_o_valor_com_aviso():
    for dados, avisa in ((_dados(abstencao="B3 fora do ar"), True), (_dados(), False)):
        MarketEngine.__new__(MarketEngine)._contexto_janelas(dados, AS_OF)
        assert dados["janelas_fundamentais"]["graham"]["lpa"] == pytest.approx(3.2)
        riscos = dados.get("riscos_dados") or []
        assert riscos == (
            [f"{RISCO_EVENTO_NAO_CONFERIDO}: B3 fora do ar"] if avisa else []
        )


def test_preco_da_data_com_ainda_esta_na_base_antiga():
    d = _dados(_evento()) | {"data_preco": "2026-04-28"}
    assert entradas(d, AS_OF)["graham"]["vpa"] == 20
    d["data_preco"] = "2026-04-29"
    assert entradas(d, AS_OF)["graham"]["vpa"] == pytest.approx(4)


@pytest.mark.parametrize("com", ["27/12/2025", "30/12/2025", "31/12/2025"])
def test_evento_junto_do_encerramento_abstem(com):
    _abstem(_dados(_evento(com=com, approvedOn="01/12/2025")), fa.MOTIVO_ENCERRAMENTO)


def test_evento_antes_da_folga_pertence_ao_documento():
    d = _dados(_evento(com="26/12/2025", approvedOn="01/12/2025"))
    assert entradas(d, AS_OF)["graham"]["vpa"] == 20


def test_bonificacao_em_outra_especie_abstem():
    # CYRE3: recebe CYRE4, sem fator para a ON.
    _abstem(
        _dados(_evento("BONIFICACAO", "18,958333333", assetIssued="BRTESTACNPR7")),
        "espécie distinta",
    )


def test_unit_confere_o_lpa_por_acao():
    e = {"exercicio": 2025, "lucro_controladores": 300.0, "acoes": 100.0, "lpa": 9.0}
    assert fa.fator_do_lpa(e, 2.0, 3) == 2.0  # 3,0 por ação × 3 = 9,0: base antiga
    assert fa.fator_do_lpa(e | {"lpa": 4.5}, 2.0, 3) == 1.0
    assert (
        fa.fator_do_lpa(e | {"lpa": -9.0}, 2.0, 3) == 2.0
    )  # sinais opostos: não confere
