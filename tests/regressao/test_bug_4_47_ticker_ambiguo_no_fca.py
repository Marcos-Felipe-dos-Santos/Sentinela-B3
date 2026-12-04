"""BUG-4-47: ticker com dois CNPJs na mesma referência do FCA escolhe o código pela ordem.

`scripts/coletar_proventos_b3.vinculo_pelo_fca` ficava com a primeira linha empatada na
referência mais nova e só conferia os códigos CVM daquele CNPJ: com dois CNPJs trazendo o
mesmo ticker na mesma referência, o código saía 123 ou 456 conforme a ordem de leitura do
SQLite, e a coleta podia disparar para o emissor errado (auditoria Codex 7, F4-D17). Decisão
do Marcos de 04/12/2026 (3): erro por ticker, nenhuma chamada à B3 e nenhuma gravação, nas
duas ordens de leitura.

Banco das migrações e FCA pela carga real (`_fca_sintetico`); sem rede.
"""

import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import conn  # noqa: F401
from test_universo_pit import _fca_sintetico

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import coletar_proventos_b3 as cp

AGORA = datetime(2026, 12, 4, 18, tzinfo=UTC)
UM, OUTRO = "03.983.431/0001-03", "60.933.603/0001-78"


def _linha(cnpj):
    return {"CNPJ_Companhia": cnpj, "Data_Referencia": "2022-01-01", "Versao": "1",
            "Codigo_Negociacao": "ENBR3", "Valor_Mobiliario": "Ações Ordinárias",
            "Data_Inicio_Negociacao": "2005-01-01"}  # fmt: skip


@pytest.mark.parametrize(
    "ordem", [(UM, OUTRO), (OUTRO, UM)], ids=["um-primeiro", "outro-primeiro"]
)
def test_ticker_com_dois_cnpjs_na_referencia_da_erro_sem_chamar_a_b3(
    conn,  # noqa: F811
    tmp_path,
    ordem,
):
    codigos = {UM: "000123", OUTRO: "000456"}
    _fca_sintetico(
        conn,
        tmp_path,
        [(cnpj, "2022-01-01", "1", "2022-02-01", codigos[cnpj]) for cnpj in ordem],
        [_linha(cnpj) for cnpj in ordem],
    )
    chamadas = []

    def obter(endereco):
        chamadas.append(endereco)
        raise AssertionError("não devia chamar a B3")

    assert cp.vinculo_pelo_fca(conn, "ENBR3") is None
    (resultado,) = cp.coletar(conn, ("ENBR3",), AGORA, obter, dormir=lambda s: None)

    assert resultado == {"ticker": "ENBR3", "erro": "sem vínculo único no FCA"}
    assert chamadas == []
    for tabela in (
        "proventos_coletas",
        "proventos",
        "proventos_vistos",
        "proventos_complemento",
        "eventos_societarios",
    ):
        assert conn.execute(f"SELECT count(*) FROM {tabela}").fetchone() == (0,)


def test_ambiguidade_so_em_referencia_antiga_nao_impede_o_vinculo(conn, tmp_path):  # noqa: F811
    """Só a referência mais nova conta: dois CNPJs em 2021 e um só em 2022 vinculam pela 2022."""
    linhas = [_linha(UM) | {"Data_Referencia": "2021-01-01"}]
    linhas += [_linha(OUTRO) | {"Data_Referencia": "2021-01-01"}, _linha(UM)]
    _fca_sintetico(
        conn,
        tmp_path,
        [
            (UM, "2021-01-01", "1", "2021-02-01", "000123"),
            (OUTRO, "2021-01-01", "1", "2021-02-01", "000456"),
            (UM, "2022-01-01", "1", "2022-02-01", "000123"),
        ],
        linhas,
    )

    assert cp.vinculo_pelo_fca(conn, "ENBR3") == {
        "cnpj": UM,
        "referencia": "2022-01-01",
        "cd_cvm": 123,
    }
