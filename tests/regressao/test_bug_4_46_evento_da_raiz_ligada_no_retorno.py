"""BUG-4-46: com a raiz ligada, o retorno descarta em silêncio o evento sob o ISIN novo.

O F4-D11 liga o ticker renomeado (CCRO3) à coleta da raiz nova (MOTV) pelo código CVM e pelo
CNPJ. A bonificação da própria companhia está declarada sob o ISIN novo (`BRMOTVACNOR7`), e
o ticker negocia com o ISIN antigo (`BRCCROACNOR2`): `eventos_ate` devolve o evento, mas o
consumidor do retorno (`BacktestPIT._retornos`) o pula pela diferença dos ISINs, e o retorno
sai sem o evento (auditoria Codex 7). Decisão do Marcos de 04/12/2026 (2): sem vínculo
oficial entre os ISINs (vigência e espécie na data ex), o retorno abstém explicitamente.

Coleta, COTAHIST e FCA sintéticos, gravados pelos produtores reais.
"""

import zipfile
from datetime import date

import pandas as pd
import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import conn  # noqa: F401
from regressao.test_bug_4_33_codigo_cvm_sem_vinculo_no_horizonte import _linha_fca
from test_cotahist import _linha
from test_raiz_ligada_por_codigo_cvm import (
    ANTIGO,
    CNPJ,
    CODIGO,
    COLETA,
    NOVO,
    _complemento,
    _gravar,
    _obter,
    _registro,
)
from test_universo_pit import _fca_sintetico

from backtesting.backtest_pit import MOTIVO_EVENTO_SOB_OUTRO_ISIN, BacktestPIT
from sentinela.data.providers import b3_cotahist, b3_proventos

D, T = date(2025, 4, 10), date(2025, 4, 30)
PRECOS = {
    date(2025, 4, 9): 20,
    D: 20,
    date(2025, 4, 14): 20,
    date(2025, 4, 15): 18,
    T: 19,
}


def _cadastro():
    return pd.DataFrame(
        [{"CNPJ_CIA": CNPJ, "DENOM_SOCIAL": "CCR S.A.", "SIT": "ATIVO",
          "CD_CVM": str(CODIGO), "SETOR_ATIV": None, "CONTROLE_ACIONARIO": None}]
    )  # fmt: skip


def _retorno(conn, tmp_path, com_evento=True, provedor=b3_proventos):  # noqa: F811
    _gravar(conn) if com_evento else _gravar_sem_evento(conn)
    caminho = tmp_path / "COTAHIST_CCRO3.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            "\n".join(
                _linha(
                    DATA=dia.strftime("%Y%m%d"),
                    CODNEG="CCRO3",
                    CODISI=ANTIGO,
                    PREULT=f"{preco * 100:013d}",
                )
                for dia, preco in PRECOS.items()
            ).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    _fca_sintetico(
        conn,
        tmp_path,
        [(CNPJ, "2025-01-01", "1", "2025-02-01", "018821")],
        [_linha_fca(CNPJ, "2025-01-01", ticker="CCRO3")],
    )
    executor = BacktestPIT(
        conn, _cadastro(), hoje=date(2026, 12, 3), cache_dir=tmp_path / "c"
    )
    retorno, *_, evidencia = executor._retornos(
        "CCRO3", CNPJ, D, T, [], {"IBOV": [], "CDI": []}, provedor
    )
    return retorno, evidencia


def _gravar_sem_evento(conn):  # noqa: F811
    obter = _obter([_registro()], _complemento(), isins=(NOVO,), eventos_acoes=[])

    def obter_da_raiz(endereco):
        corpo, fonte = obter(endereco)
        if "/GetDetail/" in endereco:
            corpo = corpo | {"tradingName": "MOTIVA SA", "issuingCompany": "MOTV"}
        return corpo, fonte

    relacao = b3_proventos.coletar(
        CODIGO, COLETA, obter_da_raiz, relogio=lambda: COLETA
    )
    b3_proventos.gravar_proventos(conn, relacao, CODIGO)
    b3_proventos.gravar_eventos(conn, relacao, CODIGO)


def test_evento_sob_o_isin_novo_sem_vinculo_oficial_abstem(conn, tmp_path):  # noqa: F811
    retorno, evidencia = _retorno(conn, tmp_path)

    assert retorno["retorno"] is None, retorno
    assert retorno["abstencao"] == MOTIVO_EVENTO_SOB_OUTRO_ISIN, (retorno, evidencia)


def test_sem_evento_o_retorno_da_raiz_ligada_sai(conn, tmp_path):  # noqa: F811
    """Controle: a mesma janela, sem o evento sob o ISIN novo, tem retorno."""
    retorno, evidencia = _retorno(conn, tmp_path, com_evento=False)

    assert retorno["retorno"] is not None, evidencia


class _EventosTrocados:
    """O `b3_proventos` real, com a saída do `eventos_ate` trocada pelo caso do teste."""

    def __init__(self, eventos):
        self._eventos = eventos

    def __getattr__(self, nome):
        return getattr(b3_proventos, nome)

    def eventos_ate(self, *args, **kwargs):
        return self._eventos


BONIFICACAO = {"isin": NOVO, "data_com": "2025-04-14", "fator": 1.1, "cd_cvm": "18821"}


@pytest.mark.parametrize(
    ("eventos", "motivo"),
    [
        pytest.param(
            {"eventos": [], "sem_prova": [BONIFICACAO]},
            "evento em ações sem prova no horizonte",
            id="sem-prova",
        ),
        pytest.param(
            {"eventos": [BONIFICACAO | {"data_ex": None}], "sem_prova": []},
            "evento em ações sem data ex demonstrada no horizonte",
            id="sem-data-ex",
        ),
    ],
)
def test_evento_sob_o_isin_novo_nos_outros_caminhos_tambem_abstem(
    conn,  # noqa: F811
    tmp_path,
    eventos,
    motivo,
):
    """Revisão 1: sem prova ou sem data ex, o evento sob o ISIN novo também abstém."""
    retorno, evidencia = _retorno(
        conn, tmp_path, com_evento=False, provedor=_EventosTrocados(eventos)
    )

    assert retorno["retorno"] is None, (retorno, evidencia)
    assert retorno["abstencao"] == motivo, retorno
