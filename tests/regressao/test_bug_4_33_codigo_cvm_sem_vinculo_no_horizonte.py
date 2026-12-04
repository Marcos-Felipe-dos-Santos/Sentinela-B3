"""BUG-4-33 (F4-C18; auditoria Codex 5; ficha F4-D01b): código CVM do retorno sem vínculo em T.

`BacktestPIT._codigo_cvm` guardava um mapa CNPJ → código do cadastro atual da CVM para todos os
horizontes, e a falta do código deixava a leitura dos proventos seguir sem a conferência. A ficha
(«Fontes, identidade e corte» e «Deslistada antes de T») exige o código do ativo no índice
vigente no corte do horizonte e, para a deslistada, a identidade do último pregão negociado,
conferida com a da entrada.

Regra: o código CVM vem da entrega do FCA (`fca_entregas.cd_cvm`) da referência mais nova que
traz o ticker para o CNPJ do ativo, entregue até o último pregão do ativo no horizonte (T, ou o
último negócio da deslistada), conferido com o mesmo vínculo antes de D. Sem vínculo, com código
diferente na entrada, ou com o ticker numa referência igual ou mais nova de outro CNPJ (raiz
reutilizada), o retorno abstém. Medição antes da correção (`outputs/F4-C18/medicao.txt`): nenhum
dos 1110 retornos com valor da sonda C3-SONDA passa a abster.
Pelos produtores reais: `coletar`, `gravar_proventos`, COTAHIST, carga do FCA e `_retornos`.
"""

import zipfile
from datetime import date

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    CD_CVM,
    CNPJ,
    COLETA,
    EX,
    ON,
    REFERENCIA,
    UNIT,
    D,
    T,
    _cadastro,
    _complemento,
    _cotahist,
    _gravar_coleta,
    _registros,
    _retorno,
    conn,  # noqa: F401
)
from test_cotahist import _linha
from test_universo_pit import _fca_sintetico

from backtesting.backtest_pit import MOTIVO_CODIGO_CVM_SEM_VINCULO, BacktestPIT
from sentinela.data import proventos_b3
from sentinela.data.providers import b3_cotahist, b3_proventos

# TAEE3 com os mesmos preços da unit: dividendo e JCP de uma ON reinvestidos a R$ 39
REFERENCIA_ON = (1 + (0.08025458488 + 0.11982485996) / 39) * 42 / 40 - 1

OUTRO_CNPJ = "22.222.222/0001-22"


def _linha_fca(cnpj, referencia, ticker="TAEE11", **campos):
    unit = ticker == "TAEE11"
    return {
        "CNPJ_Companhia": cnpj,
        "Data_Referencia": referencia,
        "Versao": "1",
        "Codigo_Negociacao": ticker,
        "Valor_Mobiliario": "Units" if unit else "Ações Ordinárias",
        "Composicao_BDR_Unit": "1 ON / 2 PN" if unit else "",
        "Data_Inicio_Negociacao": "2006-10-27",
    } | campos


def _preparar(conn, tmp_path, entregas, valores):  # noqa: F811
    _gravar_coleta(conn, _registros(), _complemento())
    _cotahist(conn, tmp_path)
    _fca_sintetico(conn, tmp_path, entregas, valores)


def _retorno_on(conn, tmp_path, entregas, valores, cd_coleta=CD_CVM):  # noqa: F811
    """TAEE3 pelos produtores reais, com os preços do cenário da unit."""
    _gravar_coleta(conn, _registros(), _complemento(), cd_cvm=cd_coleta)
    precos = {date(2026, 6, 29): 40, D: 40, date(2026, 8, 14): 40, EX: 39, T: 42}
    caminho = tmp_path / "COTAHIST_TAEE3.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            "\n".join(
                _linha(
                    DATA=dia.strftime("%Y%m%d"),
                    CODNEG="TAEE3",
                    CODISI=ON,
                    PREULT=f"{preco * 100:013d}",
                )
                for dia, preco in precos.items()
            ).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    _fca_sintetico(conn, tmp_path, entregas, valores)
    executor = BacktestPIT(
        conn,
        _cadastro(),
        hoje=date(2026, 12, 3),
        cache_dir=tmp_path / "c",
    )
    retorno, *_ = executor._retornos(
        "TAEE3", CNPJ, D, T, [], {"IBOV": [], "CDI": []}, b3_proventos
    )
    return retorno


def test_codigo_do_fca_em_t_vale_mesmo_com_cadastro_atual_diferente(conn, tmp_path):  # noqa: F811
    """O cadastro de hoje traz outro código para o CNPJ; o FCA até T liga o ticker a 20257."""
    _preparar(
        conn,
        tmp_path,
        [(CNPJ, "2026-01-01", "1", "2026-02-01", str(CD_CVM))],
        [_linha_fca(CNPJ, "2026-01-01")],
    )
    retorno = _retorno(conn, tmp_path, cd_cvm_do_ativo=99999)
    assert retorno["abstencao"] is None, retorno
    assert retorno["retorno"] == pytest.approx(REFERENCIA, rel=1e-12)


def test_codigo_do_fca_em_t_diferente_da_coleta_abstem(conn, tmp_path):  # noqa: F811
    """O FCA até T liga o ticker a outro código; o cadastro de hoje coincidiria com a coleta."""
    _preparar(
        conn,
        tmp_path,
        [(CNPJ, "2026-01-01", "1", "2026-02-01", "88888")],
        [_linha_fca(CNPJ, "2026-01-01")],
    )
    assert _retorno(conn, tmp_path)["abstencao"] == (
        f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: código CVM da coleta 20257 "
        "diverge do ativo 88888"
    )


@pytest.mark.parametrize(
    ("entregas", "valores"),
    [
        # sem FCA nenhum: o ticker não tem vínculo com o CNPJ
        ([], []),
        # o FCA até T traz o ticker em outro CNPJ, não no do ativo
        (
            [(OUTRO_CNPJ, "2026-01-01", "1", "2026-02-01", str(CD_CVM))],
            [_linha_fca(OUTRO_CNPJ, "2026-01-01", "TAEE3")],
        ),
        # código na entrada diferente do código em T (troca de emissor no horizonte)
        (
            [
                (CNPJ, "2025-01-01", "1", "2025-02-01", "77777"),
                (CNPJ, "2026-01-01", "1", "2026-07-15", str(CD_CVM)),
            ],
            [
                _linha_fca(CNPJ, "2025-01-01", "TAEE3"),
                _linha_fca(CNPJ, "2026-01-01", "TAEE3"),
            ],
        ),
        # raiz reutilizada: referência mais nova de outro CNPJ traz o mesmo ticker até T
        (
            [
                (CNPJ, "2026-01-01", "1", "2026-02-01", str(CD_CVM)),
                (OUTRO_CNPJ, "2026-06-01", "1", "2026-08-01", "66666"),
            ],
            [
                _linha_fca(CNPJ, "2026-01-01", "TAEE3"),
                _linha_fca(OUTRO_CNPJ, "2026-06-01", "TAEE3"),
            ],
        ),
    ],
    ids=["sem-fca", "outro-cnpj", "codigo-da-entrada-diferente", "raiz-reutilizada"],
)
def test_sem_vinculo_do_codigo_cvm_abstem(conn, tmp_path, entregas, valores):  # noqa: F811
    assert (
        _retorno_on(conn, tmp_path, entregas, valores)["abstencao"]
        == MOTIVO_CODIGO_CVM_SEM_VINCULO
    )


def test_acao_com_vinculo_no_fca_passa(conn, tmp_path):  # noqa: F811
    """Controle: o mesmo cenário da ON com o vínculo no FCA entregue antes de D."""
    retorno = _retorno_on(
        conn,
        tmp_path,
        [(CNPJ, "2026-01-01", "1", "2026-02-01", str(CD_CVM))],
        [_linha_fca(CNPJ, "2026-01-01", "TAEE3")],
    )
    assert retorno["abstencao"] is None, retorno
    assert retorno["retorno"] == pytest.approx(REFERENCIA_ON, rel=1e-12)


def test_deslistada_recupera_o_codigo_do_ultimo_pregao(conn, tmp_path):  # noqa: F811
    """Deslistada antes de T: o código vem do FCA vigente no último pregão, conferido com D.

    O cadastro de hoje traz outro código; a relação é lida pelo código da entrega do FCA."""
    _preparar(
        conn,
        tmp_path,
        [(CNPJ, "2026-01-01", "1", "2026-02-01", str(CD_CVM))],
        [_linha_fca(CNPJ, "2026-01-01", Data_Fim_Negociacao="2026-09-30")],
    )
    executor = BacktestPIT(
        conn, _cadastro(99999), hoje=date(2026, 12, 3), cache_dir=tmp_path / "c"
    )
    *_, evidencia = executor._retornos(
        "TAEE11", CNPJ, D, T, [], {"IBOV": [], "CDI": []}, b3_proventos
    )
    assert evidencia["estado_terminal"]["deslistagem"] == date(2026, 9, 30)
    assert evidencia["codigo_cvm"] == CD_CVM
    assert evidencia["motivo"] is None  # proventos lidos, sem abstenção de identidade
    assert {p["especie"] for p in evidencia["proventos"]["proventos"]} == {
        "ON",
        "PN",
        "UNT",
    }


def _on(referencia, versao="1"):
    return _linha_fca(CNPJ, referencia, "TAEE3", Versao=versao)


ANTIGA = (CNPJ, "2025-01-01", "1", "2025-02-01", "77777")
NOVA = str(CD_CVM)


@pytest.mark.parametrize(
    ("entregas", "valores", "cd_coleta", "motivo"),
    [
        # a entrega na véspera de D vale para a entrada: o código é o mesmo em D e em T
        (
            [ANTIGA, (CNPJ, "2026-01-01", "1", "2026-06-29", NOVA)],
            [_on("2025-01-01"), _on("2026-01-01")],
            CD_CVM,
            None,
        ),
        # a entrega em D só vale para T: na entrada, o código é o da referência antiga
        (
            [ANTIGA, (CNPJ, "2026-01-01", "1", "2026-06-30", NOVA)],
            [_on("2025-01-01"), _on("2026-01-01")],
            CD_CVM,
            MOTIVO_CODIGO_CVM_SEM_VINCULO,
        ),
        # referência entregue no próprio T vale para T
        (
            [
                (CNPJ, "2025-01-01", "1", "2025-02-01", NOVA),
                (CNPJ, "2026-01-01", "1", "2026-10-30", NOVA),
            ],
            [_on("2025-01-01"), _on("2026-01-01")],
            CD_CVM,
            None,
        ),
        # outro CNPJ com o mesmo ticker na mesma referência: vínculo ambíguo
        (
            [
                (CNPJ, "2026-01-01", "1", "2026-02-01", NOVA),
                (OUTRO_CNPJ, "2026-01-01", "1", "2026-02-01", "66666"),
            ],
            [_on("2026-01-01"), _linha_fca(OUTRO_CNPJ, "2026-01-01", "TAEE3")],
            CD_CVM,
            MOTIVO_CODIGO_CVM_SEM_VINCULO,
        ),
        # duas versões da referência até T com códigos diferentes: conflito
        (
            [
                (CNPJ, "2026-01-01", "1", "2026-02-01", NOVA),
                (CNPJ, "2026-01-01", "2", "2026-03-01", "55555"),
            ],
            [_on("2026-01-01", "2")],
            CD_CVM,
            MOTIVO_CODIGO_CVM_SEM_VINCULO,
        ),
        # a segunda versão, com outro código, só chega em T+1: não conta
        (
            [
                (CNPJ, "2026-01-01", "1", "2026-02-01", NOVA),
                (CNPJ, "2026-01-01", "2", "2026-10-31", "55555"),
            ],
            [_on("2026-01-01")],
            CD_CVM,
            None,
        ),
        # entrega sem código CVM legível
        (
            [(CNPJ, "2026-01-01", "1", "2026-02-01", "")],
            [_on("2026-01-01")],
            CD_CVM,
            MOTIVO_CODIGO_CVM_SEM_VINCULO,
        ),
        # código com zero à esquerda na entrega (leiaute da CVM) e final zero
        (
            [(CNPJ, "2026-01-01", "1", "2026-02-01", "020250")],
            [_on("2026-01-01")],
            20250,
            None,
        ),
    ],
    ids=[
        "entrada-na-vespera-de-d",
        "entrega-em-d",
        "entrega-em-t",
        "outro-cnpj-mesma-referencia",
        "versoes-em-conflito",
        "versao-em-t-mais-1",
        "codigo-vazio",
        "zero-a-esquerda",
    ],
)
def test_bordas_do_vinculo(conn, tmp_path, entregas, valores, cd_coleta, motivo):  # noqa: F811
    retorno = _retorno_on(conn, tmp_path, entregas, valores, cd_coleta=cd_coleta)
    assert retorno["abstencao"] == motivo, retorno
    if motivo is None:
        assert retorno["retorno"] == pytest.approx(REFERENCIA_ON, rel=1e-12)


def test_deslistada_com_ticker_reaproveitado_depois_do_ultimo_pregao(conn, tmp_path):  # noqa: F811
    """O vínculo é o do último pregão (17/08): o ticker reaproveitado por outro CNPJ numa
    entrega de 15/09, antes de T, não tira o código da deslistada."""
    _preparar(
        conn,
        tmp_path,
        [
            (CNPJ, "2026-01-01", "1", "2026-02-01", str(CD_CVM)),
            (OUTRO_CNPJ, "2026-09-01", "1", "2026-09-15", "66666"),
        ],
        [
            _linha_fca(CNPJ, "2026-01-01", Data_Fim_Negociacao="2026-09-30"),
            _linha_fca(OUTRO_CNPJ, "2026-09-01"),
        ],
    )
    executor = BacktestPIT(
        conn, _cadastro(), hoje=date(2026, 12, 3), cache_dir=tmp_path / "c"
    )
    *_, evidencia = executor._retornos(
        "TAEE11", CNPJ, D, T, [], {"IBOV": [], "CDI": []}, b3_proventos
    )
    assert evidencia["estado_terminal"]["deslistagem"] == date(2026, 9, 30)
    assert evidencia["codigo_cvm"] == CD_CVM
    assert evidencia["motivo"] is None


NOVO_ISIN = "BRNOVACDAM18"  # CODISI de outro emissor que reaproveita o código TAEE11


@pytest.mark.parametrize("novos", [[date(2026, 10, 15)], [date(2026, 10, 15), T]],
                         ids=["entre-o-ultimo-pregao-e-t", "tambem-em-t"])  # fmt: skip
def test_codisi_novo_entre_o_ultimo_pregao_e_t_nao_troca_a_identidade(
    conn,  # noqa: F811
    tmp_path,
    novos,
):
    """F4-C27 (auditoria Codex 6, decisão do Marcos de 03/12/2026): a deslistada tem o código
    do último pregão (EX), mas o leitor busca o CODISI do pregão mais recente antes de T+1.
    Com o código TAEE11 negociado por outro emissor (CODISI novo) depois do último pregão, o
    retorno sai com a identidade antiga ou abstém com motivo explícito; nunca com a nova."""
    _gravar_coleta(conn, _registros(), _complemento())
    antigos = {date(2026, 6, 29): 40, D: 40, date(2026, 8, 14): 40, EX: 39}
    linhas = [(dia, UNIT, preco) for dia, preco in antigos.items()]
    linhas += [(dia, NOVO_ISIN, 10) for dia in novos]
    caminho = tmp_path / "COTAHIST_TAEE11.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            "\n".join(
                _linha(
                    DATA=dia.strftime("%Y%m%d"),
                    CODNEG="TAEE11",
                    ESPECI="UNT N2",
                    CODISI=isin,
                    PREULT=f"{preco * 100:013d}",
                )
                for dia, isin, preco in linhas
            ).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    _fca_sintetico(
        conn,
        tmp_path,
        [
            (CNPJ, "2026-01-01", "1", "2026-02-01", str(CD_CVM)),
            (OUTRO_CNPJ, "2026-09-01", "1", "2026-09-15", "66666"),
        ],
        [
            _linha_fca(CNPJ, "2026-01-01", Data_Fim_Negociacao="2026-08-17"),
            _linha_fca(OUTRO_CNPJ, "2026-09-01"),
        ],
    )
    executor = BacktestPIT(
        conn, _cadastro(), hoje=date(2026, 12, 3), cache_dir=tmp_path / "c"
    )
    retorno, *_, evidencia = executor._retornos(
        "TAEE11", CNPJ, D, T, [], {"IBOV": [], "CDI": []}, b3_proventos
    )
    assert evidencia["estado_terminal"]["deslistagem"] == EX
    assert evidencia["codigo_cvm"] == CD_CVM
    assert evidencia["motivo"] == (
        f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: {proventos_b3.MOTIVO_IDENTIDADE}: "
        "ISIN do ticker TAEE11 não demonstrado da companhia antes de D"
    ), evidencia["motivo"]
    assert retorno["retorno"] is None


TERCEIRO = "BRTRCEACNOR7"  # CODISI válido de outro emissor, com outra raiz (F4-C35)


def test_raiz_ligada_nao_dispensa_a_prova_do_codisi_do_pregao(conn, tmp_path):  # noqa: F811
    """F4-C35 (auditoria Codex 7, decisão do Marcos de 04/12/2026): com a coleta da companhia
    sob a raiz nova (ligada pelo código CVM e pelo CNPJ, F4-D11) e um pregão do ticker antigo,
    antes de D, com o CODISI válido de um terceiro, o provento exige a identidade original
    demonstrada ou abstém explicitamente; a ligação nunca dispensa a prova da raiz do CODISI."""
    from test_raiz_ligada_por_codigo_cvm import DIA, _cenario, _ler

    _cenario(conn, tmp_path)
    caminho = tmp_path / "COTAHIST_CCRO3_TERCEIRO.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            _linha(DATA="20250520", CODNEG="CCRO3", CODISI=TERCEIRO).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta="2026-11-19T19:00:00+00:00")
    assert b3_proventos.isin_no_pregao(conn, "CCRO3", DIA) == TERCEIRO

    lidos = _ler(conn)

    assert "proventos" not in lidos or not lidos["proventos"], lidos
    assert lidos.get("abstencao", "").startswith(
        b3_proventos.MOTIVO_PROVENTO_IDENTIDADE
    ), lidos


def test_raiz_ligada_com_o_codisi_da_raiz_antiga_continua_lendo(conn, tmp_path):  # noqa: F811
    """Controle do F4-D11: o CODISI do pregão com a raiz antiga do próprio ticker liga."""
    from test_raiz_ligada_por_codigo_cvm import _cenario, _ler

    _cenario(conn, tmp_path)

    lidos = _ler(conn)

    assert "abstencao" not in lidos, lidos
    assert [p["valor_bruto"] for p in lidos["proventos"]] == ["0,25"]
