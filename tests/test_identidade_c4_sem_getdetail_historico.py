"""F4-D05 (decisão 53, causa C4): GetDetail sem ISIN continua abstendo.

A ficha F4-D01b (D3, «C4, vínculo histórico»), aprovada pelo Marcos em 03/12/2026, só aceita o
CODISI do pregão como prova da identidade quando há uma resposta histórica oficial do GetDetail
da B3, arquivada e datada, disponível no corte, que ligue o código CVM ao ISIN completo. Na
mesma data, o Marcos decidiu: sem essa resposta no projeto, o C4 abstém sempre e o ganho
esperado do item é zero. As únicas respostas do GetDetail guardadas são as das coletas de 12,
16 e 19/11/2026 (`proventos_coletas`), atuais e não históricas. Este teste fixa a abstenção pelo
leitor real: código CVM igual e CODISI da mesma raiz não bastam; código diferente abstém pelo
código.
"""

import zipfile
from datetime import date

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    CD_CVM,
    COLETA,
    ON,
    _complemento,
    _cotahist,
    _obter,
    _registros,
    conn,  # noqa: F401
)
from test_b3_identidade_emissor import IDENTIDADE
from test_cotahist import _linha

from sentinela.data.providers import b3_cotahist, b3_proventos


@pytest.mark.parametrize(
    ("cd_cvm_do_ativo", "motivo"),
    [
        (CD_CVM, f"{IDENTIDADE}: GetDetail sem ISIN da companhia"),
        (99999, "código CVM da coleta 20257 diverge do ativo 99999"),
    ],
)
def test_getdetail_sem_isin_abstem_mesmo_com_codisi_da_raiz(
    conn,  # noqa: F811
    tmp_path,
    cd_cvm_do_ativo,
    motivo,
):
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter(_registros(), _complemento(), isins=()),
        relogio=lambda: COLETA,
    )
    assert relacao.identidade == f"{IDENTIDADE}: GetDetail sem ISIN da companhia"
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    _cotahist(conn, tmp_path)  # CODISI BRTAEECDAM10 do TAEE11 antes de D
    lidos = b3_proventos.proventos_ate(
        conn,
        "TAEE",
        date(2026, 11, 2),
        por_publicacao=True,
        ticker="TAEE11",
        cd_cvm=cd_cvm_do_ativo,
    )
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: {motivo}"
    }


def test_relacao_so_da_especie_do_ticker_tambem_abstem(conn, tmp_path):  # noqa: F811
    """O caso que a regra antiga da fila aceitaria: só ON, CODISI ON da raiz, mesmo código."""
    registros = [r for r in _registros() if r["typeStock"] == "ON"]
    complemento = [e for e in _complemento() if e["isinCode"] == ON]
    relacao = b3_proventos.coletar(
        CD_CVM, COLETA, _obter(registros, complemento, isins=()), relogio=lambda: COLETA
    )
    b3_proventos.gravar_proventos(conn, relacao, CD_CVM)
    caminho = tmp_path / "COTAHIST_TAEE3.ZIP"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(
            "COTAHIST.TXT",
            _linha(DATA="20261030", CODNEG="TAEE3", CODISI=ON).encode("latin-1"),
        )
    b3_cotahist.carregar(conn, caminho, fonte="b3", coleta=COLETA.isoformat())
    lidos = b3_proventos.proventos_ate(
        conn,
        "TAEE",
        date(2026, 11, 2),
        por_publicacao=True,
        ticker="TAEE3",
        cd_cvm=CD_CVM,
    )
    assert lidos == {
        "abstencao": f"{b3_proventos.MOTIVO_PROVENTO_IDENTIDADE}: "
        f"{IDENTIDADE}: GetDetail sem ISIN da companhia"
    }
