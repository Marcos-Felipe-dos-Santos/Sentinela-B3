"""D27, BUG-4-103: campos malformados do cadastro e da relação viravam rejeição definitiva.

Auditoria Codex 14 (17/12/2026): `issuingCompany` como objeto, espécie vazia e lista de ISINs
mista (um item válido e outro fora do leiaute) eram classificados como rejeição, e um emissor
assim levava a cobertura de 14 dias a 100%, com saúde `ok` e nenhum aviso. Decisão do Marcos de
17/12/2026 (noite): validação estrita do formato antes de classificar como rejeição.
"""

import pytest

from tests import test_fechamento
from tests.regressao.test_bug_4_101_rejeicao_definitiva_na_saude import (
    CADASTRO,
    DIA,
    ISINS,
    PROVENTO,
    RELACAO,
    _fila,
    _fontes,
    _recusada,
    _rejeicoes,
)
from tests.test_fechamento import _executar

conn = test_fechamento.conn
VALIDO = {"isin": "BRTES1ACNOR1"}


@pytest.mark.parametrize(
    ("opcoes", "motivo"),
    [
        ({"detalhe": {"issuingCompany": {"codigo": "TES1"}}}, CADASTRO),
        ({"detalhe": {"issuingCompany": 1}}, CADASTRO),
        ({"detalhe": {"issuingCompany": ["TES1"]}}, CADASTRO),
        ({"detalhe": {"tradingName": 1}}, CADASTRO),
        ({"registro": PROVENTO | {"typeStock": ""}}, RELACAO),
        ({"registro": PROVENTO | {"typeStock": "  "}}, RELACAO),
        ({"detalhe": {"otherCodes": [VALIDO, {"isin": "BRTES1ACNOR"}]}}, ISINS),
        ({"detalhe": {"otherCodes": [VALIDO, {"isin": 1}]}}, ISINS),
        ({"detalhe": {"otherCodes": [VALIDO, {"codigo": "TES1"}]}}, ISINS),
        ({"detalhe": {"otherCodes": [VALIDO, "BRTES1ACNOR1"]}}, ISINS),
        ({"detalhe": {"otherCodes": [VALIDO, None]}}, ISINS),
        ({"detalhe": {"otherCodes": [VALIDO, {"isin": "brtes1acnor1"}]}}, ISINS),
        ({"detalhe": {"otherCodes": [VALIDO, {"isin": "BRTES1ACNORX"}]}}, ISINS),
    ],
)
def test_formato_invalido_e_falha_sem_rejeicao(conn, opcoes, motivo):
    fila = _fila(conn, [1], _recusada(**opcoes))
    resumo = fila.coletar()
    assert (resumo["falhas"], resumo["rejeitados"]) == ({"1": motivo}, {})
    assert resumo["confirmados_na_fila"] == 0
    assert _rejeicoes(conn) == []
    assert fila.rejeitados(DIA) == (0, None)


@pytest.mark.parametrize(
    "opcoes",
    [
        {"detalhe": {"issuingCompany": {"codigo": "TES1"}}},
        {"registro": PROVENTO | {"typeStock": ""}},
        {"detalhe": {"otherCodes": [VALIDO, {"isin": "BRTES1ACNOR"}]}},
    ],
)
def test_os_tres_casos_da_auditoria_nao_contam_na_cobertura(conn, tmp_path, opcoes):
    fila = _fila(conn, [1], _recusada(**opcoes))
    resultado = _executar(conn, tmp_path, dia=DIA, fontes=_fontes(conn, fila))
    saude = resultado.saude["proventos_universo"]
    resumo = saude["resumo"]
    assert (resumo["cobertura_pct"], resumo["rejeitados_recentes"]) == (0, 0)
    assert resumo["rejeitados"] == {}
    assert list(resumo["falhas"]) == ["1"]
    assert saude["estado"] == "falha"


@pytest.mark.parametrize(
    "opcoes",
    [
        {"detalhe": {"otherCodes": [VALIDO, {"isin": "BRTES2ACNOR8"}]}},
        {"detalhe": {"issuingCompany": ""}},
        {"detalhe": {"issuingCompany": None}},
        {"registro": PROVENTO | {"typeStock": "PNA"}},
    ],
)
def test_formato_valido_continua_rejeicao(conn, opcoes):
    resumo = _fila(conn, [1], _recusada(**opcoes)).coletar()
    assert (list(resumo["rejeitados"]), resumo["falhas"]) == (["1"], {})
