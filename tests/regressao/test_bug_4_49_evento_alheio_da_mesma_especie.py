"""BUG-4-49 (auditoria Codex 8, ressalva do F4-C36; decisão (c) do Marcos de 04/12/2026).

O F4-C36 (BUG-4-46) passou a abster o retorno quando um evento em ações da mesma espécie do
ticker aparece sob outro ISIN sem vínculo oficial. A guarda comparava só ISIN e espécie: em raiz
reciclada, `eventos_ate` lê pela raiz e traz também o evento declarado exclusivamente pelo outro
emissor (outro código CVM), que derrubava um retorno antes calculável.
Regra: o evento declarado só por outro emissor da mesma raiz (pelo `cd_cvm`/`cd_cvms`) preserva
o retorno do controle sem evento; a declaração da própria companhia sob o ISIN novo sem vínculo
oficial continua abstendo (BUG-4-46). Sem código declarante, o evento continua abstendo.
"""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import conn  # noqa: F401
from regressao.test_bug_4_46_evento_da_raiz_ligada_no_retorno import (
    BONIFICACAO,
    _EventosTrocados,
    _retorno,
)
from test_raiz_ligada_por_codigo_cvm import (
    NOVO,
    _bonificacao,
    _complemento,
    _obter,
    _registro,
)

from backtesting.backtest_pit import MOTIVO_EVENTO_SOB_OUTRO_ISIN
from sentinela.data.providers import b3_proventos
from sentinela.data.store import migracoes

ALHEIO = BONIFICACAO | {"cd_cvm": "99999", "data_ex": "2025-04-15"}
PROPRIO = BONIFICACAO | {"data_ex": "2025-04-15"}


def _controle(tmp_path):
    """O retorno do controle sem evento, num banco próprio."""
    pasta = tmp_path / "controle"
    pasta.mkdir()
    with closing(sqlite3.connect(":memory:")) as outro:
        migracoes.aplicar(outro)
        retorno, _ = _retorno(
            outro, pasta, com_evento=False,
            provedor=_EventosTrocados({"eventos": [], "sem_prova": []}),
        )  # fmt: skip
    assert retorno["retorno"] is not None
    return retorno["retorno"]


@pytest.mark.parametrize(
    "eventos",
    [
        {"eventos": [ALHEIO], "sem_prova": []},
        {
            "eventos": [ALHEIO | {"cd_cvm": None, "cd_cvms": ["99999", "77777"]}],
            "sem_prova": [],
        },
        {"eventos": [ALHEIO | {"data_ex": None}], "sem_prova": []},
        {"eventos": [], "sem_prova": [ALHEIO]},
    ],
    ids=["data-ex", "cd-cvms", "sem-data-ex", "sem-prova"],
)
def test_evento_so_de_outro_emissor_preserva_o_retorno(conn, tmp_path, eventos):  # noqa: F811
    controle = _controle(tmp_path)
    retorno, evidencia = _retorno(
        conn, tmp_path, com_evento=False, provedor=_EventosTrocados(eventos)
    )

    assert retorno.get("abstencao") is None, (retorno, evidencia)
    assert retorno["retorno"] == pytest.approx(controle)


@pytest.mark.parametrize(
    "evento",
    [
        PROPRIO,
        PROPRIO | {"cd_cvm": "018821"},  # zero à esquerda: o mesmo emissor
        PROPRIO | {"cd_cvm": None, "cd_cvms": ["99999", "18821"]},
        PROPRIO | {"cd_cvm": None},  # sem declarante: não se prova alheio
    ],
    ids=["proprio", "zero-a-esquerda", "entre-os-declarantes", "sem-declarante"],
)
def test_declaracao_da_propria_companhia_ou_sem_declarante_continua_abstendo(
    conn,  # noqa: F811
    tmp_path,
    evento,
):
    retorno, _ = _retorno(
        conn, tmp_path, com_evento=False,
        provedor=_EventosTrocados({"eventos": [evento], "sem_prova": []}),
    )  # fmt: skip

    assert retorno["retorno"] is None
    assert retorno["abstencao"] == MOTIVO_EVENTO_SOB_OUTRO_ISIN


# Revisão Codex 9 (bloqueio do F4-C42; decisão do Marcos de 04/12/2026): o evento só é ignorado
# com a exclusividade do declarante alheio demonstrada. Pela leitura real do SQLite: o mesmo
# evento declarado por um código vazio e pelo alheio saía com `cd_cvms=['99999']`, e o
# desconhecido sumia na agregação do `eventos_ate`.
ANTES = datetime(2025, 3, 20, 12, tzinfo=UTC)
COM_DATA_EX, SEM_DATA_EX = (
    "14/04/2025",
    "27/04/2025",
)  # 27/04: pregão anterior a 12 dias


def _declarar(conn, codigo, instante, data_com):  # noqa: F811
    """Só o evento em ações, gravado pelo produtor real sob o código CVM dado."""
    bonificacao = _bonificacao() | {"lastDatePrior": data_com}
    obter = _obter(
        [_registro()], _complemento(), isins=(NOVO,), eventos_acoes=[bonificacao]
    )

    def obter_da_raiz(endereco):
        corpo, fonte = obter(endereco)
        if "/GetDetail/" in endereco:
            corpo = corpo | {"tradingName": "MOTIVA SA", "issuingCompany": "MOTV"}
        return corpo, fonte

    relacao = b3_proventos.coletar(
        codigo, instante, obter_da_raiz, relogio=lambda: instante
    )
    b3_proventos.gravar_eventos(conn, relacao, codigo)


def _pelo_banco(conn, tmp_path, declaracoes, data_com):  # noqa: F811
    for i, codigo in enumerate(declaracoes):
        _declarar(conn, codigo, ANTES + timedelta(hours=i), data_com)
    retorno, evidencia = _retorno(conn, tmp_path, com_evento=False)
    return retorno, evidencia


@pytest.mark.parametrize(
    "data_com", [COM_DATA_EX, SEM_DATA_EX], ids=["data-ex", "sem-data-ex"]
)
@pytest.mark.parametrize(
    "declaracoes", [("", 99999), (99999, "")], ids=["vazio-antes", "alheio-antes"]
)
def test_alheio_com_declarante_desconhecido_continua_abstendo(
    conn,  # noqa: F811
    tmp_path,
    declaracoes,
    data_com,
):
    retorno, evidencia = _pelo_banco(conn, tmp_path, declaracoes, data_com)

    assert retorno["retorno"] is None, (retorno, evidencia)
    esperado = (
        MOTIVO_EVENTO_SOB_OUTRO_ISIN
        if data_com == COM_DATA_EX
        else b3_proventos.MOTIVO_SEM_CALENDARIO  # sem data ex: o motivo do produtor
    )
    assert retorno["abstencao"] == esperado, retorno


@pytest.mark.parametrize(
    "data_com", [COM_DATA_EX, SEM_DATA_EX], ids=["data-ex", "sem-data-ex"]
)
@pytest.mark.parametrize(
    ("declaracoes", "abstem"),
    [((99999,), False), ((99999, 77777), False), ((99999, 18821), True), (("",), True)],
    ids=["um-alheio", "dois-alheios", "misto-com-a-propria", "so-desconhecido"],
)
def test_pelo_banco_so_alheios_demonstrados_preservam_o_retorno(
    conn,  # noqa: F811
    tmp_path,
    declaracoes,
    abstem,
    data_com,
):
    retorno, evidencia = _pelo_banco(conn, tmp_path, declaracoes, data_com)

    if abstem:
        assert retorno["retorno"] is None, (retorno, evidencia)
        assert retorno["abstencao"] == (
            MOTIVO_EVENTO_SOB_OUTRO_ISIN
            if data_com == COM_DATA_EX
            else b3_proventos.MOTIVO_SEM_CALENDARIO
        ), retorno
    else:
        assert retorno.get("abstencao") is None, (retorno, evidencia)
        assert retorno["retorno"] == pytest.approx(_controle(tmp_path))


@pytest.mark.parametrize(
    "evento",
    [
        ALHEIO | {"cd_cvm": "", "cd_cvms": []},
        ALHEIO | {"cd_cvm": None, "cd_cvms": ["99999", ""]},
        ALHEIO
        | {"cd_cvm": None, "cd_cvms": ["99999"], "declarante_indeterminado": True},
        ALHEIO | {"cd_cvm": None, "cd_cvms": None},
        ALHEIO | {"cd_cvm": None, "cd_cvms": "99999"},
    ],
    ids=[
        "vazio",
        "lista-com-vazio",
        "marcado-indeterminado",
        "lista-nula",
        "lista-texto",
    ],
)
def test_declarante_vazio_ou_indeterminado_na_entrada_abstem(conn, tmp_path, evento):  # noqa: F811
    retorno, _ = _retorno(
        conn, tmp_path, com_evento=False,
        provedor=_EventosTrocados({"eventos": [evento], "sem_prova": []}),
    )  # fmt: skip

    assert retorno["abstencao"] == MOTIVO_EVENTO_SOB_OUTRO_ISIN
