"""F4-D17 (L6-B): comando da coleta da B3 para as companhias sem coleta (adendo 1, A3).

Sem rede: o leitor da B3 é o falso do BUG-4-27, no leiaute real; o banco é o das migrações, e o
vínculo ticker → código CVM vem da carga real do FCA (`_fca_sintetico`).
"""

import json
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    _complemento,
    _obter,
    _registros,
    conn,  # noqa: F401
)
from test_universo_pit import _fca_sintetico

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import coletar_proventos_b3 as cp

from sentinela.data.store import migracoes

AGORA = datetime(2026, 12, 3, 18, tzinfo=UTC)
CNPJ = "03.983.431/0001-03"


def _linha(ticker, referencia, cnpj=CNPJ):
    return {"CNPJ_Companhia": cnpj, "Data_Referencia": referencia, "Versao": "1",
            "Codigo_Negociacao": ticker, "Valor_Mobiliario": "Ações Ordinárias",
            "Data_Inicio_Negociacao": "2005-01-01"}  # fmt: skip


def test_vinculo_pela_referencia_mais_nova_do_fca(conn, tmp_path):  # noqa: F811
    _fca_sintetico(
        conn,
        tmp_path,
        [
            (CNPJ, "2021-01-01", "1", "2021-02-01", "019763"),
            (CNPJ, "2022-01-01", "1", "2022-02-01", "019763"),
        ],
        [_linha("ENBR3", "2021-01-01"), _linha("ENBR3", "2022-01-01")],
    )
    assert cp.vinculo_pelo_fca(conn, "ENBR3") == {
        "cnpj": CNPJ,
        "referencia": "2022-01-01",
        "cd_cvm": 19763,
    }
    assert cp.vinculo_pelo_fca(conn, "XXXX3") is None


def test_codigos_diferentes_na_referencia_nao_vinculam(conn, tmp_path):  # noqa: F811
    _fca_sintetico(
        conn,
        tmp_path,
        [
            (CNPJ, "2022-01-01", "1", "2022-02-01", "019763"),
            (CNPJ, "2022-01-01", "2", "2022-03-01", "055555"),
        ],
        [_linha("ENBR3", "2022-01-01")],
    )
    assert cp.vinculo_pelo_fca(conn, "ENBR3") is None


def test_coleta_grava_com_proveniencia_e_registra_falhas(conn, tmp_path):  # noqa: F811
    _fca_sintetico(
        conn,
        tmp_path,
        [
            (CNPJ, "2022-01-01", "1", "2022-02-01", "019763"),
            ("60.933.603/0001-78", "2021-01-01", "1", "2021-02-01", "002577"),
        ],
        [
            _linha("ENBR3", "2022-01-01"),
            _linha("CESP6", "2021-01-01", "60.933.603/0001-78"),
        ],
    )
    obter = _obter(_registros(), _complemento())
    pedidos, pausas = [], []

    def obter_registrando(endereco):
        pedidos.append(endereco)
        if "GetDetail" in endereco and len(pedidos) > 1:  # a CESP6 sem relação na B3
            raise OSError("404 sem relação")
        return obter(endereco)

    resultados = cp.coletar(
        conn, ("ENBR3", "CESP6", "SEMF3"), AGORA, obter_registrando, pausas.append, 0.5
    )
    primeiro, segundo, terceiro = resultados
    assert primeiro["ticker"] == "ENBR3" and primeiro["cd_cvm"] == 19763
    assert primeiro["emissor"] == "TAEE" and primeiro["identidade"] is None
    assert primeiro["proventos"]["inseridos"] == len(_registros())
    assert segundo["ticker"] == "CESP6" and segundo["cd_cvm"] == 2577
    assert segundo["erro"] == "OSError: 404 sem relação"
    assert terceiro == {"ticker": "SEMF3", "erro": "sem vínculo único no FCA"}
    assert pausas == [0.5] * (len(pedidos) - 1)  # um pedido de cada vez, com pausa
    (fonte,) = {f for (f,) in conn.execute("SELECT fonte FROM proventos_coletas")}
    assert "GetDetail" in fonte
    assert conn.execute("SELECT cd_cvm FROM proventos_coletas").fetchall() == [
        ("19763",)
    ]


def test_main_exige_backup_verificado_com_dados(tmp_path):
    banco = tmp_path / "sentinela_store.db"
    with closing(sqlite3.connect(banco)) as c:
        migracoes.aplicar(c)
        c.execute(
            "INSERT INTO analises (ticker, data_analise) VALUES ('X', '2026-01-01')"
        )
        c.commit()
    with pytest.raises(RuntimeError, match="backup"):
        cp.main(["--banco", str(banco), "--saida", str(tmp_path / "r.json")])
    assert not (tmp_path / "r.json").exists()


def test_main_nao_sobrescreve_o_resultado(tmp_path):
    saida = tmp_path / "r.json"
    saida.write_text(json.dumps([]))
    with pytest.raises(FileExistsError):
        cp.main(["--banco", str(tmp_path / "b.db"), "--saida", str(saida)])


def test_falha_entre_as_gravacoes_nao_deixa_eventos(conn, tmp_path, monkeypatch):  # noqa: F811
    """Eventos gravados e proventos recusados no mesmo ticker: nada dele vai para o commit do
    ticker seguinte."""
    _fca_sintetico(
        conn,
        tmp_path,
        [
            (CNPJ, "2022-01-01", "1", "2022-02-01", "019763"),
            ("60.933.603/0001-78", "2021-01-01", "1", "2021-02-01", "002577"),
        ],
        [
            _linha("ENBR3", "2022-01-01"),
            _linha("CESP6", "2021-01-01", "60.933.603/0001-78"),
        ],
    )
    bonificacao = {"label": "BONIFICACAO", "factor": "10,0", "isinCode": "BRTAEEACNOR9",
                   "assetIssued": "BRTAEEACNOR9", "approvedOn": "30/07/2026",
                   "lastDatePrior": "14/08/2026"}  # fmt: skip
    gravar = cp.b3_proventos.gravar_proventos

    def gravar_falhando_na_primeira(conexao, relacao, cd_cvm):
        if str(cd_cvm) == "19763":
            raise RuntimeError("falha simulada")
        return gravar(conexao, relacao, cd_cvm)

    monkeypatch.setattr(
        cp.b3_proventos, "gravar_proventos", gravar_falhando_na_primeira
    )
    resultados = cp.coletar(
        conn,
        ("ENBR3", "CESP6"),
        AGORA,
        _obter(_registros(), _complemento(), eventos_acoes=[bonificacao]),
        lambda _: None,
    )
    assert resultados[0]["erro"] == "RuntimeError: falha simulada"
    assert "erro" not in resultados[1]
    assert conn.execute(
        "SELECT DISTINCT cd_cvm FROM eventos_societarios"
    ).fetchall() == [("2577",)]


def test_codigo_nao_numerico_nao_vincula(conn, tmp_path):  # noqa: F811
    _fca_sintetico(
        conn,
        tmp_path,
        [(CNPJ, "2022-01-01", "1", "2022-02-01", "X9763")],
        [_linha("ENBR3", "2022-01-01")],
    )
    assert cp.vinculo_pelo_fca(conn, "ENBR3") is None
