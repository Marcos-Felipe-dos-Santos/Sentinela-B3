"""BUG-4-53 (F4-D13, L5; regra existente DD-39): IPCA anterior à agenda do IBGE.

A agenda estruturada do IBGE começa na referência 12/2016 (divulgada em 11/01/2017). O IPCA sai
em ordem: com 12/2016 divulgado antes de D, todo mês anterior já estava publicado em D, como em
`macro_por_data.ipca_publicado`. Mesmo assim, `gravar_series` só gravava do SIDRA os meses com
data na agenda, e `indices_ipca` recusava o mês sem data guardada; Graham e Lynch abstinham em
toda janela com exercício anterior a 2016.
Dados no formato oficial do IBGE, com valores sintéticos (1% ao mês); não são dados do mercado.
"""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime

import pytest

from sentinela.data.providers import macro, tesouro
from sentinela.data.store import migracoes

COLETA = datetime(2026, 3, 1, 12, tzinfo=UTC)
JANELA = (date(2011, 12, 1), date(2015, 12, 31))
EXERCICIOS = [{"fim": f"{ano}-12-31"} for ano in range(2011, 2016)]
PRIMEIRA_DIVULGACAO = "2017-01-11"


def _sidra():
    # O SIDRA pode devolver meses antes da janela, inclusive sem valor ("...", 12/1979).
    linhas = [{"D1C": "1", "D2C": "63", "D3C": "197912", "MN": "", "V": "..."}]
    for numero in range(2011 * 12 + 11, 2017 * 12 + 1):
        ano, mes = divmod(numero, 12)
        referencia = f"{ano:04}{mes + 1:02}"
        linhas.append({"D1C": "1", "D2C": "63", "D3C": referencia, "MN": "%", "V": "1"})
    return linhas


def _agenda():
    """Como a API do IBGE: só a partir da referência 12/2016."""
    eventos = []
    for numero in range(2016 * 12 + 11, 2017 * 12 + 1):
        ano, mes = divmod(numero, 12)
        mes += 1
        ano_pub, mes_pub = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
        eventos.append(
            {
                "produto_id": 9256,
                "ano_referencia_inicio": ano,
                "mes_referencia_inicio": mes,
                "data_divulgacao": f"11/{mes_pub:02}/{ano_pub} 09:00:00",
            }
        )
    return eventos


@pytest.fixture
def conn():
    with closing(sqlite3.connect(":memory:")) as conexao:
        migracoes.aplicar(conexao)
        yield conexao


@pytest.fixture
def provedor(monkeypatch):
    """IBGE e SIDRA pelo conteúdo acima; as outras famílias falham e ficam no resumo."""
    provedor = macro.MacroProvider()

    def baixar(url, instante):
        if url == macro.IBGE_CALENDARIO:
            conteudo = {"items": _agenda()}
        elif "apisidra" in url:
            conteudo = _sidra()
        else:
            raise OSError("família fora deste teste")
        return macro.SnapshotMacro(
            json.dumps(conteudo), url, instante.isoformat(), "c" * 64
        )

    def sem_tesouro(self, instante):
        raise OSError("Tesouro fora deste teste")

    monkeypatch.setattr(provedor, "baixar", baixar)
    monkeypatch.setattr(tesouro.TesouroProvider, "baixar", sem_tesouro)
    return provedor


def _gravar(conn, provedor, coleta=COLETA):
    return macro.gravar_series(
        conn, provedor, coleta=coleta, datas=[coleta.date()], janela=JANELA
    )


def test_produtor_grava_os_meses_anteriores_a_agenda(conn, provedor):
    resumo = _gravar(conn, provedor)

    meses = [
        linha[0]
        for linha in conn.execute(
            "SELECT data FROM series_macro WHERE serie = 'ipca_sidra' ORDER BY data"
        )
    ]
    assert meses[0] == "2011-12-01", resumo
    assert len(meses) == 62  # 12/2011 a 01/2017
    assert "2016-11-01" in meses


@pytest.mark.parametrize("pelo_banco", [True, False], ids=["banco", "sidra"])
def test_janela_anterior_a_agenda_tem_indices_depois_da_primeira_divulgacao(
    conn, provedor, pelo_banco
):
    _gravar(conn, provedor)
    d = datetime(2017, 6, 1, 15, tzinfo=UTC)

    serie = (
        macro.ipca_serie_do_banco(conn, EXERCICIOS, d)
        if pelo_banco
        else provedor.ipca_serie(EXERCICIOS, d)
    )

    assert "abstencao" not in serie, serie
    assert serie["indices"]["2011-12"] == 1.0
    assert serie["indices"]["2015-12"] == pytest.approx(1.01**48)
    # Mês anterior à agenda: a prova é a primeira divulgação guardada (DD-39).
    assert set(serie["publicacoes"].values()) == {PRIMEIRA_DIVULGACAO}


@pytest.mark.parametrize(
    "pelo_banco",
    [True, False],
    ids=["banco", "sidra"],
)
@pytest.mark.parametrize(
    "d",
    [datetime(2016, 6, 1, 15, tzinfo=UTC), datetime(2017, 1, 11, 23, tzinfo=UTC)],
    ids=["antes-da-agenda", "no-dia-da-primeira-divulgacao"],
)
def test_d_ate_a_primeira_divulgacao_continua_abstendo(conn, provedor, pelo_banco, d):
    _gravar(conn, provedor)
    motivo = "IPCA ausente ou não publicado na janela: 201112"

    if pelo_banco:
        assert macro.ipca_serie_do_banco(conn, EXERCICIOS, d) == {"abstencao": motivo}
    else:
        with pytest.raises(ValueError, match=motivo):
            provedor.ipca_serie(EXERCICIOS, d)


def test_coleta_antes_da_primeira_divulgacao_nao_grava_meses_sem_prova(conn, provedor):
    _gravar(conn, provedor, coleta=datetime(2017, 1, 5, 12, tzinfo=UTC))

    assert (
        conn.execute(
            "SELECT COUNT(*) FROM series_macro WHERE serie = 'ipca_sidra'"
        ).fetchone()[0]
        == 0
    )


def test_lacuna_depois_do_inicio_da_agenda_continua_abstendo():
    publicacoes = {
        f"{e['ano_referencia_inicio']:04}{e['mes_referencia_inicio']:02}": date(
            2017, 1, 11
        )
        for e in _agenda()
        if (e["ano_referencia_inicio"], e["mes_referencia_inicio"]) != (2017, 1)
    }
    finais = [date(2016, 12, 31), date(2017, 1, 31)]

    with pytest.raises(ValueError, match="201701"):
        macro.indices_ipca(_sidra(), publicacoes, finais, date(2017, 6, 1))


def test_sem_agenda_nenhum_mes_tem_prova():
    assert macro.divulgacao_provada("201112", {}) is None
    agenda = {"201612": date(2017, 1, 11)}
    assert macro.divulgacao_provada("201611", agenda) == date(2017, 1, 11)
    assert macro.divulgacao_provada("201701", agenda) is None


def test_mes_fora_da_janela_no_meio_da_resposta_nao_interrompe_a_leitura():
    """O SIDRA pode intercalar meses fora da janela: são pulados, sem parar a leitura."""
    linhas = _sidra()
    linhas = [linhas[-1], *linhas[:-1]]  # 01/2017, fora da janela, antes dos demais
    publicacoes = {"201612": date(2017, 1, 11), "201701": date(2017, 2, 11)}
    finais = [date(ano, 12, 31) for ano in range(2011, 2016)]

    indices = macro.indices_ipca(linhas, publicacoes, finais, date(2017, 6, 1))

    assert indices["2015-12"] == pytest.approx(1.01**48)
