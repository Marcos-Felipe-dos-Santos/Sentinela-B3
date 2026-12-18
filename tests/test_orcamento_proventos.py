"""Orçamento da fila de proventos: limites, mensagem e contadores por endpoint (D10)."""

import pytest
from requests.exceptions import HTTPError, ReadTimeout

from sentinela.data.providers import b3_proventos
from sentinela.services import proventos_semanais
from sentinela.services.proventos_semanais import Orcamento

COMPLEMENTO = b3_proventos.url("GetListedSupplementCompany", {"issuingCompany": "X"})


@pytest.fixture
def agora(monkeypatch):
    relogio = [0.0]
    monkeypatch.setattr(proventos_semanais, "monotonic", lambda: relogio[0])
    monkeypatch.setattr(proventos_semanais, "perf_counter", lambda: relogio[0])
    return relogio


def test_limite_de_requisicoes_esgota_no_valor_exato(agora):
    orcamento = Orcamento(2, 900, lambda url: ({}, {}))
    orcamento.obter(COMPLEMENTO)
    assert not orcamento.esgotado()
    orcamento.obter(COMPLEMENTO)
    assert orcamento.esgotado()
    with pytest.raises(TimeoutError, match="^orçamento de proventos esgotado$"):
        orcamento.obter(COMPLEMENTO)
    assert orcamento.requisicoes == 2


def test_prazo_esgota_no_instante_exato(agora):
    orcamento = Orcamento(300, 900, lambda url: ({}, {}))
    agora[0] = 899.9
    assert not orcamento.esgotado()
    agora[0] = 900
    assert orcamento.esgotado()
    assert orcamento.encerrado()


def test_erro_que_nao_e_timeout_tambem_zera_o_contador(agora):
    respostas = iter(["timeout", "timeout", "http", "timeout", "timeout"])

    def transporte(url):
        resposta = next(respostas)
        if resposta == "timeout":
            raise ReadTimeout("lento")
        raise HTTPError("500")

    orcamento = Orcamento(300, 900, transporte)
    for _ in range(5):
        with pytest.raises((ReadTimeout, HTTPError)):
            orcamento.obter(COMPLEMENTO)
    assert orcamento.timeouts == {"GetListedSupplementCompany": 2}
    assert not orcamento.encerrado()


def test_endpoint_da_url():
    assert b3_proventos.endpoint(COMPLEMENTO) == "GetListedSupplementCompany"
    assert b3_proventos.endpoint(b3_proventos.url("GetDetail", {})) == "GetDetail"


def test_endpoint_com_barra_no_base64():
    """O base64 do parâmetro com "/" não confunde o nome do método."""
    base = f"{b3_proventos.URL_BASE}/GetListedCashDividends/"
    endereco = next(
        url
        for n in range(1, 30)
        if "/"
        in (
            url := b3_proventos.url(
                "GetListedCashDividends", {"tradingName": "NOME" + "?" * n}
            )
        ).removeprefix(base)
    )
    assert b3_proventos.endpoint(endereco) == "GetListedCashDividends"
    assert b3_proventos.timeout_de(endereco) == 30


def test_fonte_traz_a_url_consultada(monkeypatch):
    class Resposta:
        content = b"[]"

        def raise_for_status(self):
            pass

    monkeypatch.setattr(
        b3_proventos.requests, "get", lambda endereco, timeout: Resposta()
    )
    corpo, fonte = b3_proventos.obter_json(COMPLEMENTO)
    assert corpo == []
    assert fonte["url"] == COMPLEMENTO
    assert fonte["bytes"] == 2


@pytest.mark.parametrize(
    ("erro", "resultado"),
    [
        (ReadTimeout("lento"), "timeout"),
        (HTTPError("503"), "http"),
        (ValueError("JSON ilegível"), "leiaute"),
        (TypeError("corpo"), "leiaute"),
        (OSError("conexão recusada"), "conexao"),
    ],
)
def test_registro_classifica_a_falha(agora, erro, resultado):
    def transporte(url):
        agora[0] += 0.12345
        raise erro

    orcamento = Orcamento(300, 900, transporte)
    orcamento.emissor = 7
    with pytest.raises(type(erro)):
        orcamento.obter(COMPLEMENTO)
    assert orcamento.registro == [
        {
            "endpoint": "GetListedSupplementCompany",
            "emissor": 7,
            "duracao_s": 0.123,
            "resultado": resultado,
        }
    ]


def test_recusa_de_leiaute_so_marca_o_proprio_emissor(agora):
    orcamento = Orcamento(300, 900, lambda url: ({}, {}))
    orcamento.recusar_leiaute(1)  # sem requisição, nada a marcar
    assert orcamento.registro == []
    orcamento.emissor = 1
    orcamento.obter(COMPLEMENTO)
    orcamento.recusar_leiaute(2)
    assert orcamento.registro[-1]["resultado"] == "sucesso"
    orcamento.recusar_leiaute(1)
    assert orcamento.registro[-1]["resultado"] == "leiaute"
