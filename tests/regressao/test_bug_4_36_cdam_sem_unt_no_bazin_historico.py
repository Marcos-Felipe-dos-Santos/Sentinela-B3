"""BUG-4-36 (F4-C23; auditoria Codex 5; ficha F4-D01b, D3): CDAM sem UNT no Bazin histórico.

`MotorHistorico._buscar_proventos_b3` chamava `b3_proventos.relacao_ate` com o código CVM e sem
a composição da unit (`acoes_por_unit`). Quando a relação da B3 traz só as componentes e o
provento `CDAM` do complemento só se prova pela soma da D3, a releitura da identidade ficava sem
o insumo e o Bazin da unit abstinha («provento do complemento ... ausente da relação»).

Regra (ficha D3 e decisão do Marcos de 03/12/2026): o motor histórico passa a composição
documentada no índice em D à leitura da relação; com 1 ON a R$ 1,00 e 2 PN a R$ 0,60, o provento
de 12 meses da unit é R$ 2,20; sem composição, abstém. Pelos produtores reais (`coletar`,
`gravar_proventos`, COTAHIST, o bloco do motor histórico e `proventos_b3.entradas`).
"""

from datetime import UTC, date, datetime
from unittest.mock import Mock

import pandas as pd
import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    APROVACAO,
    CD_CVM,
    DATA_COM,
    ON,
    PN,
    UNIT,
    _cotahist,
    _gravar_coleta,
    conn,  # noqa: F401
)
from test_b3_identidade_emissor import IDENTIDADE

from sentinela.data import proventos_b3
from sentinela.data.providers import b3_proventos
from sentinela.services import historico

AS_OF = datetime(2026, 11, 2, 15, tzinfo=UTC)


def _linha(especie, valor, data_com=DATA_COM, aprovacao=APROVACAO):
    return {
        "typeStock": especie,
        "corporateAction": "DIVIDENDO",
        "lastDatePriorEx": data_com,
        "dateApproval": aprovacao,
        "valueCash": valor,
        "quotedPerShares": "1",
    }


def _evento(isin, valor):
    return {
        "label": "DIVIDENDO",
        "lastDatePrior": DATA_COM,
        "approvedOn": APROVACAO,
        "rate": valor,
        "isinCode": isin,
    }


def _bazin(conn, tmp_path, acoes_por_unit):  # noqa: F811
    _gravar_coleta(
        conn,
        [
            _linha("ON", "1,00"),  # só as componentes, sem UNT
            _linha("PN", "0,60"),
            # antes da janela de 12 meses: a cobertura da série (fora da soma)
            _linha("ON", "0,10", "13/06/2025", "30/05/2025"),
            _linha("PN", "0,10", "13/06/2025", "30/05/2025"),
        ],
        [_evento(ON, "1,00"), _evento(PN, "0,60"), _evento(UNIT, "2,20")],
    )
    _cotahist(conn, tmp_path)
    motor = historico.MotorHistorico(conn, AS_OF, tmp_path, pd.DataFrame())
    dados = {
        "classe_ativo": "UNIT",
        "especie": "UNT",
        "modelo_bpp": "empresa",
        "fonte_preco": historico.FONTE_PRECO,
        "fechamentos_brutos": {"2026-10-30": 42.0},
        "cd_cvm": CD_CVM,
        "acoes_por_unit": acoes_por_unit,
        "disponibilidade_por_publicacao": True,
    }
    motor._buscar_proventos_b3("TAEE11", dados, as_of=AS_OF)
    return dados, proventos_b3.entradas(dados, AS_OF)


def test_cdam_sem_unt_reconcilia_pela_composicao_no_bazin_historico(conn, tmp_path):  # noqa: F811
    dados, resultado = _bazin(conn, tmp_path, {"ON": 1, "PN": 2})
    assert "abstencao" not in dados["proventos_b3"], dados["proventos_b3"]
    assert resultado["serie"]["d_bruto_12m"] == pytest.approx(2.20, abs=1e-12)
    assert resultado["dy"] == pytest.approx(2.20 / 42.0, rel=1e-12)


def test_sem_composicao_abstem(conn, tmp_path):  # noqa: F811
    dados, resultado = _bazin(conn, tmp_path, None)
    assert dados["proventos_b3"] == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: {IDENTIDADE}: provento "
        f"do complemento DIVIDENDO {DATA_COM} ausente da relação"
    }
    assert isinstance(resultado, proventos_b3.Abstencao)


def test_data_da_analise_e_a_do_motor():
    """Controle do cenário: o motor responde pelo dia de São Paulo do as_of."""
    assert AS_OF.astimezone(historico._FUSO).date() == date(2026, 11, 2)


# --- Controles do bloco do Bazin histórico (mutação de `_buscar_proventos_b3`) -------------


def _dados(**extra):
    return {
        "classe_ativo": "STOCK",
        "modelo_bpp": "empresa",
        "fonte_preco": historico.FONTE_PRECO,
        "fechamentos_brutos": {"2026-10-30": 42.0},
        "cd_cvm": CD_CVM,
    } | extra


@pytest.mark.parametrize(
    ("extra", "motivo"),
    [
        ({"modelo_bpp": "banco"}, "fora do escopo do Bazin: modelo banco"),
        ({"modelo_bpp": None}, "modelo empresa não demonstrado no BPP consolidado"),
        ({"fonte_preco": "yfinance"}, proventos_b3.MOTIVO_PRECO),
        ({"fechamentos_brutos": {}}, proventos_b3.MOTIVO_PRECO),
        ({"fechamentos_brutos": [("2026-10-30", 42.0)]}, proventos_b3.MOTIVO_PRECO),
        # o fechamento do próprio dia de D ainda não está encerrado
        (
            {"fechamentos_brutos": {"2026-11-02": 42.0}},
            proventos_b3.MOTIVO_PRECO_NAO_ENCERRADO,
        ),
    ],
)
def test_bloco_abstem_antes_da_relacao(conn, tmp_path, monkeypatch, extra, motivo):  # noqa: F811
    lido = Mock()
    monkeypatch.setattr(historico.b3_proventos, "relacao_ate", lido)
    dados = _dados(**extra)
    historico.MotorHistorico(
        conn, AS_OF, tmp_path, pd.DataFrame()
    )._buscar_proventos_b3("TAEE3", dados)
    assert dados["proventos_b3"] == {"abstencao": motivo}
    lido.assert_not_called()


def test_bloco_fora_de_acao_e_unit_nao_e_montado(conn, tmp_path):  # noqa: F811
    dados = _dados(classe_ativo="FII")
    historico.MotorHistorico(
        conn, AS_OF, tmp_path, pd.DataFrame()
    )._buscar_proventos_b3("TAEE3", dados)
    assert "proventos_b3" not in dados


def test_bloco_passa_ticker_codigo_e_composicao_e_monta_os_pregoes(
    conn,  # noqa: F811
    tmp_path,
    monkeypatch,
):
    lido = Mock(return_value={"registros": [{"r": 1}], "total": 1, "coleta": "c"})
    pregoes = Mock(return_value=["2026-08-17"])
    monkeypatch.setattr(historico.b3_proventos, "relacao_ate", lido)
    monkeypatch.setattr(historico.b3_proventos, "pregoes_da_data_ex", pregoes)
    dados = _dados(
        classe_ativo="UNIT",
        acoes_por_unit={"ON": 1, "PN": 2},
        fechamentos_brutos={"2026-10-29": 41.0, "2026-10-30": 42.0, "2026-11-02": 43.0},
    )
    historico.MotorHistorico(
        conn, AS_OF, tmp_path, pd.DataFrame()
    )._buscar_proventos_b3("TAEE11", dados)
    assert lido.call_args.args == (conn, "TAEE", date(2026, 11, 2))
    assert lido.call_args.kwargs == {
        "ticker": "TAEE11",
        "cd_cvm": CD_CVM,
        "acoes_por_unit": {"ON": 1, "PN": 2},
        "cnpj": None,  # F4-D11 (decisão 54): o CNPJ do índice, ausente neste cenário
    }
    # os pregões da data ex até o último fechamento encerrado antes de D
    assert pregoes.call_args.args == (conn, [{"r": 1}], date(2026, 10, 30))
    assert dados["proventos_b3"] == {
        "registros": [{"r": 1}],
        "total": 1,
        "coleta": "c",
        "fechamentos": dados["fechamentos_brutos"],
        "pregoes": ["2026-08-17"],
        "conferencia_yfinance": None,
    }
