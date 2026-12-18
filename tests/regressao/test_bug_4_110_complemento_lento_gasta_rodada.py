"""D27 do BUG-4-110: complemento lento com o cadastro respondendo gastava a rodada pelo prazo.

Diagnóstico de 18/12/2026: o `GetListedSupplementCompany` estourava os 30 s a qualquer hora,
o `GetDetail` respondia e zerava o único contador de timeouts, e cada emissor gastava cerca de
36 s até o prazo de 900 s. D9: o complemento tem 120 s de leitura. D10: três `ReadTimeout`
consecutivos do mesmo endpoint encerram a rodada, e o sucesso de um endpoint zera só o dele.
"""

import pytest
from requests.exceptions import ReadTimeout

from sentinela.data.providers import b3_proventos
from sentinela.services import proventos_semanais
from sentinela.services.proventos_semanais import Fila
from tests import test_fechamento
from tests.regressao.test_pre_piloto_proventos import B3
from tests.test_fechamento import _as_of

conn = test_fechamento.conn

UNIVERSO = range(1, 41)


def _relogio(monkeypatch):
    agora = [0.0]
    monkeypatch.setattr(proventos_semanais, "monotonic", lambda: agora[0])
    return agora


def _lento(agora, lentos, b3=None):
    """Transporte em que os endpoints de `lentos` esgotam a leitura, como em 18/12."""
    b3 = b3 or B3()

    def obter(url):
        agora[0] += 2  # a pausa de 2 s antes de cada requisição
        if any(f"/{metodo}/" in url for metodo in lentos):
            agora[0] += 30
            raise ReadTimeout("lento")
        return b3(url)

    return obter, b3


def test_complemento_lento_encerra_a_rodada_no_terceiro_timeout(conn, monkeypatch):
    agora = _relogio(monkeypatch)
    obter, b3 = _lento(agora, {"GetListedSupplementCompany"})
    fila = Fila(conn, UNIVERSO, _as_of(), obter)

    resumo = fila.coletar()

    assert b3.codigos == [1, 2, 3]
    assert resumo["requisicoes"] == 9
    assert sorted(resumo["falhas"]) == ["1", "2", "3"]
    assert agora[0] < proventos_semanais.LIMITE_SEGUNDOS


@pytest.mark.parametrize(
    "lento",
    [
        "GetDetail",  # controle: o corte do cadastro já existia
        "GetListedCashDividends",
    ],
)
def test_cada_endpoint_tem_o_proprio_corte(conn, monkeypatch, lento):
    agora = _relogio(monkeypatch)
    obter, _ = _lento(agora, {lento})
    resumo = Fila(conn, UNIVERSO, _as_of(), obter).coletar()

    assert sorted(resumo["falhas"]) == ["1", "2", "3"]
    assert resumo["requisicoes"] == (3 if lento == "GetDetail" else 6)


def test_sucesso_de_outro_endpoint_nao_zera_o_contador(monkeypatch):
    """O `GetDetail` que responde entre os timeouts do complemento não zera o do complemento."""
    _relogio(monkeypatch)
    respostas = iter(["ok", "timeout", "ok", "timeout", "ok", "timeout"])

    def transporte(url):
        if next(respostas) == "timeout":
            raise ReadTimeout("lento")
        return {}, {}

    orcamento = proventos_semanais.Orcamento(300, 900, transporte)
    detalhe = b3_proventos.url("GetDetail", {"codeCVM": "1"})
    complemento = b3_proventos.url(
        "GetListedSupplementCompany", {"issuingCompany": "X"}
    )
    for _ in range(3):
        orcamento.obter(detalhe)
        assert not orcamento.encerrado()
        with pytest.raises(ReadTimeout):
            orcamento.obter(complemento)
    assert orcamento.encerrado()


def test_sucesso_do_proprio_endpoint_zera_o_contador(monkeypatch):
    _relogio(monkeypatch)
    respostas = iter(["timeout", "timeout", "ok", "timeout", "timeout"])

    def transporte(url):
        if next(respostas) == "timeout":
            raise ReadTimeout("lento")
        return {}, {}

    orcamento = proventos_semanais.Orcamento(300, 900, transporte)
    complemento = b3_proventos.url(
        "GetListedSupplementCompany", {"issuingCompany": "X"}
    )
    for _ in range(5):
        try:
            orcamento.obter(complemento)
        except ReadTimeout:
            pass
    assert not orcamento.encerrado()


def test_timeout_de_leitura_por_endpoint(monkeypatch):
    usados = {}

    class Resposta:
        content = b"{}"

        def raise_for_status(self):
            pass

    def get(endereco, timeout):
        usados[endereco.split("/")[-2]] = timeout
        return Resposta()

    monkeypatch.setattr(b3_proventos.requests, "get", get)
    for metodo in ("GetDetail", "GetListedCashDividends", "GetListedSupplementCompany"):
        b3_proventos.obter_json(b3_proventos.url(metodo, {}))

    assert usados == {
        "GetDetail": 30,
        "GetListedCashDividends": 30,
        "GetListedSupplementCompany": 120,
    }
