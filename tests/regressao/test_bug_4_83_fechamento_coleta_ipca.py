"""BUG-4-83 (G1): saúde do IPCA exige coleta dos índices mensais."""

import sqlite3
from contextlib import closing
from datetime import date


from sentinela.data.providers import macro
from sentinela.data.store import migracoes
from sentinela.services import fechamento
from tests.test_fechamento import D, _as_of, _fontes_padrao


def test_fechamento_pede_sidra_e_mede_mes_real(monkeypatch):
    competencia = "2026-10-01"
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        fontes, _ = _fontes_padrao(conn, monkeypatch)

        def gravar(conexao, _provedor, *, coleta, datas, janela=None):
            assert datas == [D]
            assert (
                janela is not None
                and janela[0] <= date.fromisoformat(competencia) <= janela[1]
            )
            conexao.executemany(
                "INSERT INTO series_macro "
                "(serie, data, valor, divulgacao, detalhe_json, fonte, coleta, hash_sha256) "
                "VALUES (?, ?, ?, ?, '{}', 'fonte', ?, 'hash')",
                [
                    (
                        "ipca_divulgacao",
                        competencia,
                        None,
                        "2026-11-10",
                        coleta.isoformat(),
                    ),
                    ("ipca_sidra", competencia, 100, None, coleta.isoformat()),
                ],
            )
            return {"ipca": 2}

        monkeypatch.setattr(macro, "gravar_series", gravar)
        saude, _ = fechamento.coletar_e_medir(conn, [fontes["ipca"]], D, _as_of())
    assert saude["ipca"]["ultima_data_coberta"] == competencia
    assert saude["ipca"]["esperada"] == competencia
    assert saude["ipca"]["atraso"] == 0
