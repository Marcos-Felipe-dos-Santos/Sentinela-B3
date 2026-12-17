"""F4-D12b: carga do Formulário de Referência no banco único (ficha F4-D01c, decisão 45).

ZIP sintético no leiaute dos dados abertos da CVM (`fre_cia_aberta_AAAA.zip`): o índice de
entregas, a seção `informacao_financeira` (item 3.1) e uma seção ignorada. Valores sintéticos.
"""

import io
import json
import sqlite3
import zipfile
from contextlib import closing

import pytest

from sentinela.data.pit import carga_cvm
from sentinela.data.store import migracoes

FONTE = (
    "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/fre_cia_aberta_2016.zip"
)
COLETA = "2026-11-16T17:51:58+00:00"
CNPJ = "11.111.111/0001-11"
INDICE = ["CNPJ_CIA", "DT_REFER", "VERSAO", "DENOM_CIA", "CD_CVM", "CATEG_DOC", "ID_DOC",
          "DT_RECEB", "LINK_DOC"]  # fmt: skip
SECAO = ["CNPJ_Companhia", "Data_Referencia", "Versao", "ID_Documento", "Nome_Companhia",
         "Data_Inicio_Exercicio_Social", "Data_Fim_Exercicio_Social", "Codigo_Conta",
         "Descricao_Conta", "Valor", "Informacao_Financeira", "Tipo_Moeda",
         "Escala_Moeda"]  # fmt: skip


def _entrega(versao="3", id_doc="700", receb="2016-05-30"):
    return [CNPJ, "2016-01-01", versao, "CIA SINTETICA SA", "012345", "FRE", id_doc, receb,
            f"http://rad/{id_doc}"]  # fmt: skip


def _conta(conta="f", valor="2000000.00000000", versao="3", perimetro="Consolidado"):
    return [CNPJ, "2016-01-01", versao, "700", "CIA SINTETICA SA", "2015-01-01", "2015-12-31",
            conta, "Número de Ações, Ex-Tesouraria", valor, perimetro, "Real",
            "Unidade"]  # fmt: skip


def _csv(cabecalho, linhas):
    texto = io.StringIO()
    for linha in [cabecalho, *linhas]:
        texto.write(";".join(linha) + "\r\n")
    return texto.getvalue().encode("latin-1")


def _zip(caminho, entregas=None, contas=None, extra=True):
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr("fre_cia_aberta_2016.csv", _csv(INDICE, entregas or [_entrega()]))
        zf.writestr(
            "fre_cia_aberta_informacao_financeira_2016.csv",
            _csv(
                SECAO,
                contas
                or [
                    _conta(),
                    _conta("a", "65206000.0"),
                    _conta(perimetro="Individual"),
                ],
            ),
        )
        if extra:
            zf.writestr("fre_cia_aberta_capital_social_2016.csv", _csv(["X"], [["1"]]))
    return caminho


@pytest.fixture
def conn():
    with closing(sqlite3.connect(":memory:")) as conexao:
        migracoes.aplicar(conexao)
        yield conexao


def _carregar(conn, arquivo, **kw):
    return carga_cvm.carregar(
        conn, arquivo, tipo="FRE", fonte=FONTE, coleta=COLETA, **kw
    )


def test_grava_o_indice_com_o_link_e_as_linhas_do_item_3_1(conn, tmp_path):
    resumo = _carregar(conn, _zip(tmp_path / "fre.zip"))

    assert resumo.para_dict()["inseridas"] == {"fre_linhas": 3, "fre_entregas": 1}
    assert resumo.ignorados == ["fre_cia_aberta_capital_social_2016.csv"]
    assert resumo.so_ultima_versao is True
    assert conn.execute(
        "SELECT cnpj, dt_refer, versao, cd_cvm, categoria, id_documento, dt_receb, "
        "link_documento, valores_na_fonte, fonte, coleta FROM fre_entregas"
    ).fetchall() == [
        (CNPJ, "2016-01-01", 3, "012345", "FRE", "700", "2016-05-30", "http://rad/700", 1,
         FONTE, COLETA)
    ]  # fmt: skip
    linhas = conn.execute(
        "SELECT codigo_conta, linha_json, hash_sha256 FROM fre_linhas ORDER BY codigo_conta, linha_json"
    ).fetchall()
    assert [conta for conta, *_ in linhas] == ["a", "f", "f"]
    assert {json.loads(texto)["Informacao_Financeira"] for conta, texto, _ in linhas if conta == "f"} == {
        "Consolidado", "Individual"}  # fmt: skip
    assert json.loads(linhas[1][1])["Valor"] == "2000000.00000000"  # como declarado
    assert {h for *_, h in linhas} == {resumo.hash_sha256}
    assert conn.execute(
        "SELECT tipo, arquivo, fonte, coleta FROM cargas_arquivo"
    ).fetchall() == [("FRE", "fre.zip", FONTE, COLETA)]


def test_mesmo_arquivo_nao_e_lido_de_novo_e_reler_so_conta_repetidas(conn, tmp_path):
    arquivo = _zip(tmp_path / "fre.zip")
    _carregar(conn, arquivo)

    assert _carregar(conn, arquivo).ja_carregado is True
    relido = _carregar(conn, arquivo, reler=True)
    assert relido.relido is True
    assert relido.para_dict()["repetidas"] == {"fre_linhas": 3, "fre_entregas": 1}
    assert conn.execute("SELECT COUNT(*) FROM fre_linhas").fetchone() == (3,)
    assert conn.execute("SELECT COUNT(*) FROM cargas_arquivo").fetchone() == (1,)


def test_entrega_repetida_com_dados_diferentes_vira_conflito_e_fica_a_primeira(
    conn, tmp_path
):
    arquivo = _zip(tmp_path / "fre.zip", entregas=[_entrega(), _entrega(id_doc="701")])

    resumo = _carregar(conn, arquivo)

    assert resumo.para_dict()["total_conflitos"] == 1
    assert conn.execute("SELECT id_documento FROM fre_entregas").fetchall() == [
        ("700",)
    ]
    assert conn.execute("SELECT COUNT(*) FROM conflitos_carga").fetchone() == (1,)


def test_linha_sem_codigo_da_conta_e_recusada_e_o_resto_entra(conn, tmp_path):
    arquivo = _zip(tmp_path / "fre.zip", contas=[_conta(), _conta(conta="")])

    resumo = _carregar(conn, arquivo)

    assert resumo.para_dict()["total_recusadas"] == 1
    assert conn.execute("SELECT COUNT(*) FROM fre_linhas").fetchone() == (1,)


def test_duas_versoes_no_conteudo_tiram_a_marca_da_ultima(conn, tmp_path):
    arquivo = _zip(
        tmp_path / "fre.zip",
        entregas=[_entrega(), _entrega(versao="2", id_doc="650")],
        contas=[_conta(), _conta(versao="2")],
    )

    resumo = _carregar(conn, arquivo)

    assert resumo.so_ultima_versao is False
    assert conn.execute(
        "SELECT versao, valores_na_fonte FROM fre_entregas ORDER BY versao"
    ).fetchall() == [(2, 1), (3, 1)]


def test_tabelas_do_fre_sao_so_de_insercao(conn, tmp_path):
    _carregar(conn, _zip(tmp_path / "fre.zip"))

    for comando in (
        "UPDATE fre_entregas SET dt_receb = '2016-01-01'",
        "DELETE FROM fre_entregas",
        "UPDATE fre_linhas SET codigo_conta = 'x'",
        "DELETE FROM fre_linhas",
        "INSERT INTO fre_linhas SELECT * FROM fre_linhas",
        "INSERT INTO fre_entregas SELECT * FROM fre_entregas",
    ):
        with pytest.raises(sqlite3.DatabaseError, match="só de inserção"):
            conn.execute(comando)


def test_migracao_014_mantem_as_cargas_e_os_gatilhos(tmp_path):
    import shutil

    ate_013 = tmp_path / "ate-013"
    ate_013.mkdir()
    for numero, arquivo in migracoes.listar():
        if numero <= 13:
            shutil.copy(arquivo, ate_013 / arquivo.name)
    with closing(sqlite3.connect(":memory:")) as banco:
        migracoes.aplicar(banco, ate_013)
        banco.execute(
            "INSERT INTO cargas_arquivo VALUES ('h', 'FCA', 'a.zip', 'f', 'c', 1, '{}')"
        )
        banco.commit()
        antes = banco.execute("SELECT * FROM cargas_arquivo").fetchall()
        assert migracoes.aplicar(banco) == [14, 15, 16, 17, 18, 19, 20]
        assert banco.execute("SELECT * FROM cargas_arquivo").fetchall() == antes
        banco.execute(
            "INSERT INTO cargas_arquivo VALUES ('g', 'FRE', 'b.zip', 'f', 'c', 1, '{}')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            banco.execute(
                "INSERT INTO cargas_arquivo VALUES ('i', 'OUTRO', 'c.zip', 'f', 'c', 1, '{}')"
            )
        for comando in (
            "UPDATE cargas_arquivo SET tipo = 'DFP'",
            "DELETE FROM cargas_arquivo",
            "INSERT INTO cargas_arquivo VALUES ('h', 'FCA', 'a.zip', 'f', 'c', 1, '{}')",
        ):
            with pytest.raises(sqlite3.DatabaseError, match="só de inserção"):
                banco.execute(comando)


def test_zip_que_nao_e_do_fre_e_recusado_sem_gravar(conn, tmp_path):
    caminho = tmp_path / "outro.zip"
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr("fca_cia_aberta_2016.csv", _csv(INDICE, [_entrega()]))

    with pytest.raises(ValueError, match="fre_cia_aberta"):
        _carregar(conn, caminho)
    assert conn.execute("SELECT COUNT(*) FROM cargas_arquivo").fetchone() == (0,)


def test_backfill_tem_a_etapa_do_fre_por_ano(tmp_path):
    from test_backfill_fase3 import _backfill, _por_etapa, _Rede

    import scripts.backfill_fase3 as bf

    assert bf.URLS["FRE"].format(ano=2016) == FONTE
    with closing(sqlite3.connect(tmp_path / "s.db")) as banco:
        migracoes.aplicar(banco)
        executor, _ = _backfill(tmp_path, _Rede(tmp_path), banco, de=2015, ate=2016)
        relatorio = _por_etapa(executor.executar([]))
    assert {"FRE:2015", "FRE:2016"} <= set(relatorio)


@pytest.mark.parametrize(
    ("posicao", "coluna"),
    [(0, "CNPJ_Companhia"), (1, "Data_Referencia"), (2, "Versao"), (7, "Codigo_Conta")],
)
def test_campo_obrigatorio_vazio_recusa_a_linha_com_arquivo_numero_e_motivo(
    conn, tmp_path, posicao, coluna
):
    vazia = _conta()
    vazia[posicao] = ""
    arquivo = _zip(tmp_path / "fre.zip", contas=[vazia, _conta()])

    resumo = _carregar(conn, arquivo)

    assert resumo.recusadas == [
        {
            "arquivo": "fre_cia_aberta_informacao_financeira_2016.csv",
            "linha": 2,
            "motivo": f"{coluna} vazio",
        }
    ]
    assert conn.execute("SELECT COUNT(*) FROM fre_linhas").fetchone() == (1,)


def test_versao_ilegivel_no_conteudo_grava_a_linha_sem_marcar_a_entrega(conn, tmp_path):
    arquivo = _zip(tmp_path / "fre.zip", contas=[_conta(versao="v3")])

    resumo = _carregar(conn, arquivo)

    assert resumo.total_recusadas == 0
    assert conn.execute("SELECT versao FROM fre_linhas").fetchall() == [("v3",)]
    assert conn.execute("SELECT valores_na_fonte FROM fre_entregas").fetchall() == [
        (0,)
    ]


def test_conteudo_com_versao_menor_que_a_do_indice_tira_a_marca(conn, tmp_path):
    arquivo = _zip(
        tmp_path / "fre.zip",
        entregas=[_entrega(), _entrega(versao="2", id_doc="650")],
        contas=[_conta(versao="2")],
    )

    assert _carregar(conn, arquivo).so_ultima_versao is False
