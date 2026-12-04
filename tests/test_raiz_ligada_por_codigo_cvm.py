"""F4-D11 (decisão 54, L6-A): ticker que mudou de raiz sem trocar de companhia.

A coleta da B3 fica gravada sob a raiz atual do emissor (a CCR virou Motiva: CCRO3 até 30/04/2025,
com ISIN `BRCCROACNOR2`; coleta sob MOTV, código CVM 18821, GetDetail só com `BRMOTVACNOR7`).
Sem coleta sob a raiz do ticker, `proventos_ate`, `relacao_ate` e `eventos_ate` usam a coleta
gravada sob outra raiz com o mesmo código CVM, só se for uma única raiz e se as entregas do FCA
anteriores a D com esse código forem todas do CNPJ do ativo; o ISIN do pregão com a raiz antiga
e o do GetDetail com a raiz nova são aceitos como do mesmo emissor. Sem coleta nova. Pelos
produtores reais: `coletar`, `gravar_proventos`, `gravar_eventos`, COTAHIST, carga do FCA,
`proventos_ate`, `relacao_ate`, `eventos_ate` e o bloco Bazin do `MotorHistorico`.
"""

import zipfile
from datetime import UTC, date, datetime

import pandas as pd
import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (  # noqa: F401
    _obter,
    conn,
)
from test_cotahist import _linha
from test_universo_pit import _fca_sintetico

from sentinela.data.providers import b3_cotahist, b3_proventos
from sentinela.services import historico

CNPJ = "02.846.056/0001-97"
OUTRO_CNPJ = "11.111.111/0001-11"
CODIGO = 18821
ANTIGO, NOVO = "BRCCROACNOR2", "BRMOTVACNOR7"
COLETA = datetime(2026, 11, 19, 19, tzinfo=UTC)
DIA = date(2025, 6, 2)
APROVACAO, DATA_COM = "10/03/2025", "14/04/2025"
SEM_COLETA = {"abstencao": b3_proventos.MOTIVO_PROVENTO_SEM_COLETA}


def _registro(valor="0,25"):
    return {
        "typeStock": "ON",
        "corporateAction": "DIVIDENDO",
        "lastDatePriorEx": DATA_COM,
        "dateApproval": APROVACAO,
        "valueCash": valor,
        "quotedPerShares": "1",
    }


def _complemento(valor="0,25"):
    return [
        {
            "label": "DIVIDENDO",
            "lastDatePrior": DATA_COM,
            "approvedOn": APROVACAO,
            "rate": valor,
            "isinCode": NOVO,
        }
    ]


def _bonificacao():
    return {
        "label": "BONIFICACAO",
        "factor": "10,00000000000",
        "isinCode": NOVO,
        "assetIssued": NOVO,
        "approvedOn": APROVACAO,
        "lastDatePrior": DATA_COM,
    }


def _gravar(conn, raiz="MOTV", codigo=CODIGO, instante=COLETA, valor="0,25"):  # noqa: F811
    obter = _obter([_registro(valor)], _complemento(valor), isins=(NOVO,),
                   eventos_acoes=[_bonificacao()])  # fmt: skip

    def obter_da_raiz(endereco):
        corpo, fonte = obter(endereco)
        if "/GetDetail/" in endereco:
            corpo = corpo | {"tradingName": "MOTIVA SA", "issuingCompany": raiz}
        return corpo, fonte

    relacao = b3_proventos.coletar(
        codigo, instante, obter_da_raiz, relogio=lambda: instante
    )
    assert relacao.emissor == raiz and relacao.identidade is None
    b3_proventos.gravar_proventos(conn, relacao, codigo)
    b3_proventos.gravar_eventos(conn, relacao, codigo)


def _cenario(conn, tmp_path, entregas=None):  # noqa: F811
    _gravar(conn)
    caminho = tmp_path / "COTAHIST_CCRO3.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            "\n".join(
                _linha(DATA=d, CODNEG="CCRO3", CODISI=ANTIGO)
                for d in ("20250410", "20250414", "20250415", "20250430")
            ).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    _fca_sintetico(
        conn,
        tmp_path,
        [(CNPJ, "2025-01-01", "1", "2025-02-01", "018821")]
        if entregas is None
        else entregas,
        [],
    )


def _ler(conn, cd_cvm=CODIGO, cnpj=CNPJ, ticker="CCRO3"):  # noqa: F811
    return b3_proventos.proventos_ate(
        conn, "CCRO", DIA, por_publicacao=True, ticker=ticker, cd_cvm=cd_cvm, cnpj=cnpj
    )


def test_ticker_renomeado_le_a_coleta_da_raiz_nova(conn, tmp_path):  # noqa: F811
    _cenario(conn, tmp_path)
    lidos = _ler(conn)
    assert "abstencao" not in lidos, lidos
    assert lidos["coleta"] == COLETA.isoformat()
    assert [
        (p["especie"], p["data_com"], p["valor_bruto"]) for p in lidos["proventos"]
    ] == [("ON", "2025-04-14", "0,25")]


@pytest.mark.parametrize(
    ("cd_cvm", "cnpj"),
    [(99999, CNPJ), (CODIGO, OUTRO_CNPJ), (CODIGO, None), (None, CNPJ)],
    ids=["codigo-diferente", "cnpj-diferente", "sem-cnpj", "sem-codigo"],
)
def test_sem_o_mesmo_codigo_e_cnpj_nada_e_ligado(conn, tmp_path, cd_cvm, cnpj):  # noqa: F811
    _cenario(conn, tmp_path)
    assert _ler(conn, cd_cvm=cd_cvm, cnpj=cnpj) == SEM_COLETA


def test_codigo_do_fca_em_dois_cnpjs_nao_liga(conn, tmp_path):  # noqa: F811
    _cenario(
        conn,
        tmp_path,
        [
            (CNPJ, "2025-01-01", "1", "2025-02-01", "18821"),
            (OUTRO_CNPJ, "2025-01-01", "1", "2025-02-01", "18821"),
        ],
    )
    assert _ler(conn) == SEM_COLETA


def test_fca_entregue_em_d_ou_depois_nao_liga(conn, tmp_path):  # noqa: F811
    _cenario(conn, tmp_path, [(CNPJ, "2025-01-01", "1", DIA.isoformat(), "18821")])
    assert _ler(conn) == SEM_COLETA


def test_duas_raizes_com_o_mesmo_codigo_nao_ligam(conn, tmp_path):  # noqa: F811
    _cenario(conn, tmp_path)
    _gravar(conn, raiz="MOTX", instante=datetime(2026, 11, 20, 19, tzinfo=UTC))
    assert _ler(conn) == SEM_COLETA


def test_com_coleta_sob_a_raiz_do_ticker_ela_vale(conn, tmp_path):  # noqa: F811
    """A ligação só acontece sem coleta sob a raiz do ticker: com ela, nada muda."""
    _cenario(conn, tmp_path)
    _gravar(
        conn, raiz="CCRO", instante=datetime(2026, 10, 1, 19, tzinfo=UTC), valor="0,11"
    )
    lidos = b3_proventos.proventos_ate(
        conn, "CCRO", DIA, por_publicacao=True, cd_cvm=CODIGO, cnpj=CNPJ
    )
    assert [p["valor_bruto"] for p in lidos["proventos"]] == ["0,11"]


def test_relacao_e_eventos_da_raiz_ligada(conn, tmp_path):  # noqa: F811
    _cenario(conn, tmp_path)
    relacao = b3_proventos.relacao_ate(
        conn, "CCRO", DIA, ticker="CCRO3", cd_cvm=CODIGO, cnpj=CNPJ
    )
    assert "abstencao" not in relacao, relacao
    assert [r["valueCash"] for r in relacao["registros"]] == ["0,25"]
    assert relacao["dinheiro_complemento"] == _complemento()
    assert [e["isinCode"] for e in relacao["eventos_acoes"]] == [NOVO]
    eventos = b3_proventos.eventos_ate(conn, "CCRO", DIA, cd_cvm=CODIGO, cnpj=CNPJ)
    assert [(e["rotulo"], e["isin"]) for e in eventos["eventos"]] == [
        ("BONIFICACAO", NOVO)
    ]
    assert b3_proventos.eventos_ate(conn, "CCRO", DIA) == {
        "eventos": [],
        "sem_prova": [],
    }


def test_bazin_historico_pela_raiz_ligada(conn, tmp_path):  # noqa: F811
    """[e2e] O bloco Bazin do motor histórico, com o CNPJ e o código do índice em D."""
    _cenario(conn, tmp_path)
    as_of = datetime(2025, 6, 2, 15, tzinfo=UTC)
    dados = {
        "classe_ativo": "STOCK",
        "especie": "ON",
        "modelo_bpp": "empresa",
        "fonte_preco": historico.FONTE_PRECO,
        "fechamentos_brutos": {"2025-04-30": 10.0},
        "cd_cvm": CODIGO,
        "cnpj": CNPJ,
        "disponibilidade_por_publicacao": True,
    }
    historico.MotorHistorico(
        conn, as_of, tmp_path, pd.DataFrame()
    )._buscar_proventos_b3("CCRO3", dados, as_of=as_of)
    assert "abstencao" not in dados["proventos_b3"], dados["proventos_b3"]
    # a relação da raiz ligada chega ao Bazin (a cobertura de 12 meses é outra regra)
    assert [r["valueCash"] for r in dados["proventos_b3"]["registros"]] == ["0,25"]
    assert dados["proventos_b3"]["dinheiro_complemento"] == _complemento()


def test_codigo_com_zero_a_esquerda_e_final_zero(conn, tmp_path):  # noqa: F811
    """O código no leiaute da CVM (`018820`) na coleta, no FCA e no ativo liga as raízes; só os
    zeros à esquerda são normalizados."""
    _gravar(conn, codigo="018820")
    _fca_sintetico(
        conn, tmp_path, [(CNPJ, "2025-01-01", "1", "2025-02-01", "018820")], []
    )
    assert b3_proventos._emissor_da_coleta(conn, "CCRO", DIA, "018820", CNPJ) == "MOTV"
    assert b3_proventos._emissor_da_coleta(conn, "CCRO", DIA, 18820, CNPJ) == "MOTV"
    assert b3_proventos._emissor_da_coleta(conn, "CCRO", DIA, 1882, CNPJ) == "CCRO"


def test_raiz_do_ticker_com_coleta_de_outro_codigo_nao_liga(conn, tmp_path):  # noqa: F811
    """A raiz do ticker tem coleta de outro código CVM (raiz reciclada): vale ela, e a leitura
    abstém pelo código divergente, sem ligar à raiz nova (conservador)."""
    _cenario(conn, tmp_path)
    _gravar(
        conn, raiz="CCRO", codigo=55555, instante=datetime(2026, 10, 1, 19, tzinfo=UTC)
    )
    assert b3_proventos._emissor_da_coleta(conn, "CCRO", DIA, CODIGO, CNPJ) == "CCRO"
    assert _ler(conn) == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: código CVM da coleta "
        f"55555 diverge do ativo {CODIGO}"
    }
