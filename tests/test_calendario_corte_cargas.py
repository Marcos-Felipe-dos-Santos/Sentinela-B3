"""Corte das cargas do COTAHIST no calendário (ficha FII 1.4, D2; F4-D02a e F4-D02d).

Pelo produtor real: ZIPs anuais no leiaute oficial carregados por `b3_cotahist.carregar` no
banco único e lidos por `proventos_b3.calendario_do_banco(..., dia=D)`. Pela decisão do Marcos
de 05/12/2026 (noite), que substitui o corte por geração de 03/12/2026, a linha de um pregão
anterior a D vale mesmo vinda de arquivo gerado em D ou depois: a publicação é a data do
pregão (decisão 40), e o hash do arquivo entra na proveniência. Os casos do corte antigo foram
reescritos para a regra nova e ficam em xfail estrito até o F4-D02e (BUG-4-56).
"""

import sqlite3
from contextlib import closing
from datetime import date

import pytest
from test_calendario_proventos import COLETA, _anual, _dias_uteis

from sentinela.data import proventos_b3
from sentinela.data.providers import b3_cotahist
from sentinela.data.store import migracoes

D = date(2024, 3, 20)  # quarta-feira
ULTIMO = date(2024, 3, 19)  # o último pregão anterior a D
INICIO = date(2024, 3, 1)
ANTERIOR, POSTERIOR = date(2024, 3, 19), date(2024, 3, 25)  # gerações


def _banco(tmp_path, *cargas):
    """Carrega, na ordem, um ZIP anual de 2024 por `(geração, último dia guardado)`."""
    conn = sqlite3.connect(":memory:")
    migracoes.aplicar(conn)
    for n, (geracao, ate) in enumerate(cargas):
        pasta = tmp_path / str(n)
        pasta.mkdir(parents=True)
        arquivo = _anual(pasta, 2024, geracao, ate=ate)
        b3_cotahist.carregar(conn, arquivo, fonte=f"b3:{arquivo.name}", coleta=COLETA)
    return conn


def _hash(conn, geracao):
    (h,) = conn.execute(
        "SELECT hash_sha256 FROM cargas_cotahist WHERE data_geracao = ?",
        (geracao.isoformat(),),
    ).fetchone()
    return h


XFAIL_CORTE = pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="BUG-4-56: o corte por geração recusa o pregão publicado antes de D (F4-D02e)",
)


def _sem_prova(data):
    return proventos_b3.MOTIVO_CALENDARIO_INELEGIVEL.format(data=data.isoformat())


def test_i_carga_anterior_a_d_suficiente_passa(tmp_path):
    with closing(_banco(tmp_path, (ANTERIOR, ANTERIOR))) as conn:
        lido = proventos_b3.calendario_do_banco(conn, INICIO, D, dia=D)
        assert lido["pregoes"] == [d.isoformat() for d in _dias_uteis(INICIO, ULTIMO)]
        assert lido["fim"] == ULTIMO.isoformat()
        assert lido["cargas"] == {_hash(conn, ANTERIOR): ANTERIOR.isoformat()}


@XFAIL_CORTE
def test_ii_carga_gerada_em_d_ou_depois_prova_os_pregoes_anteriores_a_d(tmp_path):
    for geracao in (D, POSTERIOR):
        with closing(
            _banco(tmp_path / geracao.isoformat(), (geracao, geracao))
        ) as conn:
            lido = proventos_b3.calendario_do_banco(conn, INICIO, D, dia=D)
            assert not isinstance(lido, proventos_b3.Abstencao), lido
            assert lido["pregoes"] == [
                d.isoformat() for d in _dias_uteis(INICIO, ULTIMO)
            ]
            assert lido["fim"] == ULTIMO.isoformat()
            assert lido["cargas"] == {_hash(conn, geracao): geracao.isoformat()}


def test_iii_anterior_carregada_primeiro_usa_so_a_anterior(tmp_path):
    with closing(
        _banco(tmp_path, (ANTERIOR, ANTERIOR), (POSTERIOR, POSTERIOR))
    ) as conn:
        lido = proventos_b3.calendario_do_banco(conn, INICIO, D, dia=D)
        assert lido["pregoes"][-1] == ULTIMO.isoformat()
        assert lido["cargas"] == {_hash(conn, ANTERIOR): ANTERIOR.isoformat()}
        assert _hash(conn, POSTERIOR) not in lido["fonte"]
        assert _hash(conn, ANTERIOR) in lido["fonte"]


@XFAIL_CORTE
def test_iii_posterior_carregada_primeiro_prova_com_o_proprio_hash(tmp_path):
    with closing(
        _banco(tmp_path, (POSTERIOR, POSTERIOR), (ANTERIOR, ANTERIOR))
    ) as conn:
        # As linhas do intervalo ficaram com o hash da posterior, que vai à proveniência.
        (linhas,) = conn.execute(
            "SELECT COUNT(*) FROM precos WHERE hash_sha256 = ?",
            (_hash(conn, ANTERIOR),),
        ).fetchone()
        assert linhas == 0
        lido = proventos_b3.calendario_do_banco(conn, INICIO, D, dia=D)
        assert not isinstance(lido, proventos_b3.Abstencao), lido
        assert lido["pregoes"][-1] == ULTIMO.isoformat()
        assert lido["cargas"] == {_hash(conn, POSTERIOR): POSTERIOR.isoformat()}
        assert _hash(conn, POSTERIOR) in lido["fonte"]


@XFAIL_CORTE
@pytest.mark.parametrize("perdido", [1, 2], ids=["so-o-ultimo", "dois-pregoes"])
def test_iv_ultimo_pregao_so_na_posterior_prova_sem_encurtar(tmp_path, perdido):
    # A anterior (gerada em 19/03) parou antes do fim; a posterior é a única a mostrar o
    # último pregão anterior a D, nas duas ordens de carga. O intervalo vai até ele.
    ate = _dias_uteis(INICIO, ULTIMO)[-1 - perdido]
    for pasta, cargas in (
        (tmp_path / "posterior-primeiro", ((POSTERIOR, POSTERIOR), (ANTERIOR, ate))),
        (tmp_path / "anterior-primeiro", ((ANTERIOR, ate), (POSTERIOR, POSTERIOR))),
    ):
        with closing(_banco(pasta, *cargas)) as conn:
            lido = proventos_b3.calendario_do_banco(conn, INICIO, D, dia=D)
            assert not isinstance(lido, proventos_b3.Abstencao), lido
            assert lido["pregoes"] == [
                d.isoformat() for d in _dias_uteis(INICIO, ULTIMO)
            ]
            assert lido["fim"] == ULTIMO.isoformat()
            assert _hash(conn, POSTERIOR) in lido["cargas"]


def test_d_fica_fora_do_intervalo(tmp_path):
    # Com a geração anterior a D, o pregão de D não existe na carga; pedido depois de D, o
    # intervalo para no último pregão anterior a D.
    with closing(_banco(tmp_path, (ANTERIOR, ANTERIOR))) as conn:
        lido = proventos_b3.calendario_do_banco(conn, INICIO, date(2024, 3, 31), dia=D)
        assert lido["fim"] == ULTIMO.isoformat()


def test_carga_sem_geracao_nao_e_elegivel(tmp_path):
    with closing(_banco(tmp_path, (ANTERIOR, ANTERIOR))) as conn:
        cargas = [{"arquivo": "COTAHIST_A2024.ZIP", "data_geracao": None,
                   "hash_sha256": _hash(conn, ANTERIOR)}]  # fmt: skip
        assert proventos_b3.cargas_elegiveis(cargas, D) == {}


def test_sem_o_corte_o_calendario_nao_muda(tmp_path):
    with closing(
        _banco(tmp_path, (POSTERIOR, POSTERIOR), (ANTERIOR, ANTERIOR))
    ) as conn:
        lido = proventos_b3.calendario_do_banco(conn, INICIO, ULTIMO)
        assert lido["pregoes"][-1] == ULTIMO.isoformat()
        assert "cargas" not in lido


def test_intervalo_sem_pregao_antes_de_d_abstem(tmp_path):
    with closing(_banco(tmp_path, (ANTERIOR, ANTERIOR))) as conn:
        lido = proventos_b3.calendario_do_banco(conn, date(2024, 3, 23), D, dia=D)
        assert lido == proventos_b3.Abstencao(proventos_b3.MOTIVO_CALENDARIO_VAZIO)


@XFAIL_CORTE
def test_carga_ilegivel_nao_interrompe_as_seguintes():
    cargas = [
        {"data_geracao": "sem data", "hash_sha256": "a"},
        {"data_geracao": "2024-03-19", "hash_sha256": "b"},
        {"data_geracao": "2024-03-20", "hash_sha256": "c"},
    ]
    # Pela data do pregão, a carga gerada em D também vale (a ilegível continua fora).
    assert proventos_b3.cargas_elegiveis(cargas, D) == {
        "b": "2024-03-19",
        "c": "2024-03-20",
    }


def test_linha_depois_da_geracao_da_carga_nao_prova(tmp_path):
    # A carga gerada em 15/03 não pode provar 18 e 19/03, mesmo trazendo essas linhas.
    with closing(_banco(tmp_path, (date(2024, 3, 15), ULTIMO))) as conn:
        lido = proventos_b3.calendario_do_banco(conn, INICIO, D, dia=D)
        assert lido == proventos_b3.Abstencao(_sem_prova(ULTIMO))


def test_linha_de_carga_fora_de_cargas_cotahist_nao_prova(tmp_path):
    with closing(_banco(tmp_path, (ANTERIOR, date(2024, 3, 18)))) as conn:
        conn.execute(
            "INSERT INTO precos SELECT ?, codigo_negociacao, tipo_mercado, codbdi, prazo, "
            "especificacao, isin, abertura_centavos, maxima_centavos, minima_centavos, "
            "media_centavos, fechamento_centavos, negocios, quantidade, volume_centavos, "
            "fator_cotacao, fonte, coleta, 'hash-sem-carga' FROM precos WHERE data = ?",
            (ULTIMO.isoformat(), "2024-03-18"),
        )
        lido = proventos_b3.calendario_do_banco(conn, INICIO, D, dia=D)
        assert lido == proventos_b3.Abstencao(_sem_prova(ULTIMO))
