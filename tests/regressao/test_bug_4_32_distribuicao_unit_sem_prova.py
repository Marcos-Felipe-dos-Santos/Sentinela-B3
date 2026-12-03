"""BUG-4-32 (F4-C17; auditoria Codex 5; ficha F4-D01b, D3): distribuição de unit sem prova.

`BacktestPIT._retornos` somava toda parcela das espécies da composição. A presença de todas as
componentes só era exigida quando havia linha UNT na mesma data ex e natureza, e o conjunto de
espécies não percebia duas linhas da mesma componente. Assim, uma distribuição com uma só
componente elegível em T (a outra aprovada depois de T), sem linha UNT, entrava parcial no
retorno; e duas linhas ON da mesma data ex e natureza entravam as duas.

Regra (ficha D3 e decisão do Marcos de 03/12/2026): a distribuição da unit (data ex e natureza)
só entra com todas as componentes da composição elegíveis em T e uma linha por componente;
senão, abstém. Com as duas representações válidas (linha UNT e componentes), conta uma vez.
Pelos produtores reais: `coletar`, `gravar_proventos`, COTAHIST, FCA e o próprio `_retornos`.
"""

import zipfile

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    CD_CVM,
    CNPJ,
    COLETA,
    ON,
    REFERENCIA,
    D,
    T,
    _cadastro,
    _complemento,
    _cotahist,
    _fca,
    _gravar_coleta,
    _registro,
    _registros,
    _retorno,
    conn,  # noqa: F401
)
from test_cotahist import _linha
from test_universo_pit import _fca_sintetico

from backtesting.backtest_pit import (
    MOTIVO_UNIT_AMBIGUA,
    MOTIVO_UNIT_SEM_COMPONENTES,
    BacktestPIT,
)
from sentinela.data.providers import b3_cotahist, b3_proventos


def _preparar(conn, tmp_path, registros):  # noqa: F811
    _gravar_coleta(conn, registros, _complemento())
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    return _retorno(conn, tmp_path)


@pytest.mark.parametrize(
    "com_unt", [False, True], ids=["sem-linha-unt", "com-linha-unt"]
)
def test_so_uma_componente_elegivel_em_t_abstem(conn, tmp_path, com_unt):  # noqa: F811
    """O dividendo PN aprovado depois de T: só a ON do dividendo é elegível no horizonte."""
    registros = [
        {**r, "dateApproval": "05/11/2026"}
        if r["typeStock"] in ("PN", "UNT") and r["corporateAction"] == "DIVIDENDO"
        else r
        for r in _registros(com_unt=com_unt)
    ]
    assert _preparar(conn, tmp_path, registros)["abstencao"] == (
        MOTIVO_UNIT_SEM_COMPONENTES
    )


def test_dois_pares_da_mesma_componente_abstem(conn, tmp_path):  # noqa: F811
    """Duas linhas ON do dividendo na mesma data ex: a distribuição não é identificada."""
    registros = [*_registros(), _registro("ON", "DIVIDENDO", "0,05")]
    assert _preparar(conn, tmp_path, registros)["abstencao"] == MOTIVO_UNIT_AMBIGUA


@pytest.mark.parametrize(
    "com_unt", [True, False], ids=["com-linha-unt", "sem-linha-unt"]
)
def test_distribuicao_completa_entra_uma_vez(conn, tmp_path, com_unt):  # noqa: F811
    retorno = _preparar(conn, tmp_path, _registros(com_unt=com_unt))
    assert retorno["abstencao"] is None, retorno
    assert retorno["retorno"] == pytest.approx(REFERENCIA, rel=1e-12)


def test_acao_comum_com_duas_linhas_na_mesma_data_nao_abstem(conn, tmp_path):  # noqa: F811
    """Controle: a regra é da unit; fora dela, duas linhas da mesma data seguem a regra antiga."""
    registros = [*_registros(), _registro("ON", "DIVIDENDO", "0,05")]
    _gravar_coleta(conn, registros, _complemento())
    caminho = tmp_path / "COTAHIST_TAEE3.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            "\n".join(
                _linha(DATA=d, CODNEG="TAEE3", CODISI=ON, PREULT=f"{4000:013d}")
                for d in ("20260629", "20260630", "20260814", "20260817", "20261030")
            ).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    _fca_sintetico(  # vínculo do TAEE3 ao CNPJ e ao código CVM (BUG-4-33)
        conn,
        tmp_path,
        [(CNPJ, "2026-01-01", "1", "2026-02-01", str(CD_CVM))],
        [
            {
                "CNPJ_Companhia": CNPJ,
                "Data_Referencia": "2026-01-01",
                "Versao": "1",
                "Codigo_Negociacao": "TAEE3",
                "Valor_Mobiliario": "Ações Ordinárias",
                "Data_Inicio_Negociacao": "2006-10-27",
            }
        ],
    )
    executor = BacktestPIT(
        conn, _cadastro(), hoje=D.replace(month=12, day=3), cache_dir=tmp_path / "c"
    )
    retorno, *_ = executor._retornos(
        "TAEE3", CNPJ, D, T, [], {"IBOV": [], "CDI": []}, b3_proventos
    )
    assert retorno["abstencao"] is None, retorno
    # três parcelas ON: 0,08025458488 + 0,05 + 0,11982485996, reinvestidas a R$ 40
    assert retorno["retorno"] == pytest.approx(
        (1 + (0.08025458488 + 0.05 + 0.11982485996) / 40) - 1, rel=1e-12
    )


def _so_unt_no_jcp(data_com):
    """Dividendo com as componentes; JCP só pela linha UNT, na data com pedida."""
    registros = [
        r
        for r in _registros()
        if r["corporateAction"] == "DIVIDENDO" or r["typeStock"] == "UNT"
    ]
    registros = [
        {**r, "lastDatePriorEx": data_com}
        if r["corporateAction"] == "JRS CAP PROPRIO"
        else r
        for r in registros
    ]
    complemento = [
        {**e, "lastDatePrior": data_com} if e["label"] == "JRS CAP PROPRIO" else e
        for e in _complemento()
        if e["label"] == "DIVIDENDO" or e["isinCode"].endswith("CDAM10")
    ]
    return registros, complemento


@pytest.mark.parametrize(
    ("data_com", "pregao_extra", "motivo"),
    [
        # data ex no horizonte (D, T]: a linha UNT sem componentes abstém
        ("14/08/2026", None, MOTIVO_UNIT_SEM_COMPONENTES),
        # data ex em T, o fim do horizonte: ainda dentro, abstém
        ("29/10/2026", "20261029", MOTIVO_UNIT_SEM_COMPONENTES),
        # data ex em D, fora do horizonte: sem efeito
        ("29/06/2026", None, None),
    ],
)
def test_linha_unt_sem_nenhuma_componente(
    conn,  # noqa: F811
    tmp_path,
    data_com,
    pregao_extra,
    motivo,
):
    registros, complemento = _so_unt_no_jcp(data_com)
    _gravar_coleta(conn, registros, complemento)
    _cotahist(conn, tmp_path)
    if pregao_extra:
        caminho = tmp_path / "COTAHIST_EXTRA.ZIP"
        with zipfile.ZipFile(caminho, "w") as zf:
            zf.writestr(
                "COTAHIST.TXT",
                _linha(DATA=pregao_extra, CODNEG="TAEE3", CODISI=ON).encode("latin-1"),
            )
        b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    _fca(conn, tmp_path)
    retorno = _retorno(conn, tmp_path)
    assert retorno["abstencao"] == motivo, retorno
    if motivo is None:
        # só o dividendo, pelas componentes: 3 × 0,08025458488 reinvestidos a R$ 39
        assert retorno["retorno"] == pytest.approx(
            (1 + 0.24076375464 / 39) * 42 / 40 - 1, rel=1e-12
        )
