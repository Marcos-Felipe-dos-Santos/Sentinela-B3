"""BUG-4-41 (F4-C29; auditoria Codex 6; ficha F4-D01b, C8): evento de componente perde o emissor.

O F4-C20 (BUG-4-35) passou a contar o evento em ações da componente da unit só com o código CVM
do emissor do ativo. Mas `eventos_societarios` deduplica pela raiz e pelo hash do JSON: quando
outro código CVM da mesma raiz grava primeiro o mesmo JSON, a declaração posterior do próprio
emissor é descartada como repetida, e a guarda só vê o código alheio. O retorno que devia abster
pelo evento da própria componente sai calculado.

Regra (decisão do Marcos de 03/12/2026, auditoria Codex 6): a deduplicação inclui o código CVM
(migração 013). O mesmo evento gravado pelos dois códigos, nas duas ordens, mantém a declaração
da própria componente e o retorno abstém; com declaração só alheia, o retorno fica intacto. O
evento continua um só na leitura (o fator não entra duas vezes), com os códigos que o
declararam. Pelos produtores reais: `coletar`, `gravar_proventos`, `gravar_eventos`, COTAHIST,
FCA, `eventos_ate` e `_retornos`.
"""

import shutil
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import (
    CD_CVM,
    COLETA,
    ON,
    PN,
    REFERENCIA,
    _cotahist,
    _fca,
    _obter,
    _retorno,
    conn,  # noqa: F401
)
from regressao.test_bug_4_35_evento_alheio_na_componente_unit import (
    ALHEIO,
    _bonificacao,
    _gravar,
)

from backtesting.backtest_pit import MOTIVO_EVENTO_DE_COMPONENTE
from sentinela.data.providers import b3_proventos
from sentinela.data.store import migracoes

ANTES = datetime(2026, 11, 1, 18, tzinfo=UTC)  # a coleta alheia é anterior à do ativo


def _gravar_nas_duas(conn, ordem):  # noqa: F811
    gravacoes = {
        "alheio": (ALHEIO, ANTES, [_bonificacao(PN)]),
        "proprio": (CD_CVM, COLETA, [_bonificacao(PN)]),
    }
    for quem in ordem:
        _gravar(conn, *gravacoes[quem])


def test_mesmo_evento_gravado_antes_pelo_alheio_mantem_o_do_emissor(conn, tmp_path):  # noqa: F811
    _gravar_nas_duas(conn, ("alheio", "proprio"))
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    assert _retorno(conn, tmp_path)["abstencao"] == MOTIVO_EVENTO_DE_COMPONENTE


def test_mesmo_evento_gravado_antes_pelo_emissor_abstem(conn, tmp_path):  # noqa: F811
    _gravar_nas_duas(conn, ("proprio", "alheio"))
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    assert _retorno(conn, tmp_path)["abstencao"] == MOTIVO_EVENTO_DE_COMPONENTE


@pytest.mark.parametrize(
    "ordem",
    [("alheio", "proprio"), ("proprio", "alheio")],
    ids=["alheio-antes", "emissor-antes"],
)
def test_um_evento_com_os_dois_codigos(conn, ordem):  # noqa: F811
    _gravar_nas_duas(conn, ordem)
    (evento,) = b3_proventos.eventos_ate(conn, "TAEE", date(2026, 12, 1))["eventos"]
    assert evento["cd_cvms"] == sorted([str(ALHEIO), str(CD_CVM)])


def test_declaracao_so_alheia_preserva_o_retorno(conn, tmp_path):  # noqa: F811
    _gravar(conn, ALHEIO, ANTES, [_bonificacao(PN)])
    _gravar(conn, CD_CVM, COLETA, [])
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path)
    retorno = _retorno(conn, tmp_path)
    assert retorno["abstencao"] is None, retorno
    assert retorno["retorno"] == pytest.approx(REFERENCIA, rel=1e-12)


def test_regravar_pelo_mesmo_codigo_continua_repetido(conn):  # noqa: F811
    """Controle da chave: o mesmo evento pelo mesmo código CVM, de novo, é repetido."""
    _gravar(conn, CD_CVM, ANTES, [_bonificacao(PN)])
    relacao = b3_proventos.coletar(
        CD_CVM,
        COLETA,
        _obter([], [], eventos_acoes=[_bonificacao(PN)]),
        relogio=lambda: COLETA,
    )
    assert b3_proventos.gravar_eventos(conn, relacao, CD_CVM) == {
        "inseridos": 0,
        "repetidos": 1,
        "sem_fator": 0,
    }


def test_migracao_013_copia_as_linhas_e_mantem_so_insercao(tmp_path):
    """A migração 013 refaz a tabela com o código CVM na chave, sem mudar as linhas gravadas
    pela chave antiga, e mantém os gatilhos de só inserção (agora pelo código CVM)."""
    antigas = tmp_path / "ate-012"
    antigas.mkdir()
    for numero, arquivo in migracoes.listar():
        if numero <= 12:
            shutil.copy(arquivo, antigas / arquivo.name)
    with closing(sqlite3.connect(":memory:")) as banco:
        assert migracoes.aplicar(banco, antigas)[-1] == 12
        _gravar(banco, CD_CVM, COLETA, [_bonificacao(PN), _bonificacao(ON)])
        consulta = "SELECT * FROM eventos_societarios ORDER BY emissor, linha_sha256"
        antes = banco.execute(consulta).fetchall()
        assert len(antes) == 2
        # F4-D12b: aplica só até a 013, para a 014 em diante não mudar o que este teste mede
        ate_013 = tmp_path / "ate-013"
        ate_013.mkdir()
        for numero, arquivo in migracoes.listar():
            if numero <= 13:
                shutil.copy(arquivo, ate_013 / arquivo.name)
        assert migracoes.aplicar(banco, ate_013) == [13]
        assert banco.execute(consulta).fetchall() == antes
        chave = [
            linha[1]
            for linha in sorted(
                (linha[5], linha[1])
                for linha in banco.execute("PRAGMA table_info(eventos_societarios)")
                if linha[5]
            )
        ]
        assert chave == ["emissor", "cd_cvm", "linha_sha256"]
        indices = {
            linha[1]
            for linha in banco.execute("PRAGMA index_list(eventos_societarios)")
        }
        assert "idx_eventos_societarios_isin" in indices
        for comando in (
            "UPDATE eventos_societarios SET rotulo = 'x'",
            "DELETE FROM eventos_societarios",
        ):
            with pytest.raises(sqlite3.IntegrityError, match="só de inserção"):
                banco.execute(comando)
        emissor, linha, codigo = antes[0][:3]
        repetida = (
            "INSERT INTO eventos_societarios SELECT emissor, linha_sha256, ?, rotulo, isin, "
            "ativo_emitido, data_com, aprovacao, fator_declarado, fator, motivo_sem_fator, "
            "linha_json, fonte, coleta, hash_sha256 FROM eventos_societarios "
            "WHERE emissor = ? AND linha_sha256 = ?"
        )
        with pytest.raises(sqlite3.IntegrityError, match="só de inserção"):
            banco.execute(repetida, (codigo, emissor, linha))
        banco.execute(repetida, (str(ALHEIO), emissor, linha))  # outro código: grava
        assert banco.execute("SELECT COUNT(*) FROM eventos_societarios").fetchone() == (
            3,
        )


def test_codigo_com_zero_a_esquerda_e_final_zero(conn, tmp_path):  # noqa: F811
    """Código gravado no leiaute da CVM (`020250`) e terminado em zero: a leitura normaliza
    só os zeros à esquerda, e a guarda reconhece a declaração do próprio emissor."""
    _gravar(conn, ALHEIO, ANTES, [_bonificacao(PN)])
    _gravar(conn, "020250", COLETA, [_bonificacao(PN)])
    (evento,) = b3_proventos.eventos_ate(conn, "TAEE", date(2026, 12, 1))["eventos"]
    assert evento["cd_cvms"] == ["20250", str(ALHEIO)]
    _cotahist(conn, tmp_path)
    _fca(conn, tmp_path, cd_cvm=20250)
    assert (
        _retorno(conn, tmp_path, cd_cvm_do_ativo=20250)["abstencao"]
        == MOTIVO_EVENTO_DE_COMPONENTE
    )
