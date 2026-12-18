"""D27 do BUG-4-112: a rodada não registrava as requisições, e o diagnóstico de 18/12/2026
teve de reconstruir o endpoint de cada timeout pelos intervalos entre os emissores.

D12 de 18/12/2026: cada rodada grava em `<banco>.proventos.rodadas`, por requisição, o
endpoint, o emissor, a duração e o resultado (sucesso, timeout, HTTP, leiaute).
"""

import base64
import json
import sqlite3

import pytest
from requests.exceptions import HTTPError, ReadTimeout

from sentinela.data.store import migracoes
from sentinela.services import proventos_semanais
from sentinela.services.proventos_semanais import Fila
from tests.regressao.test_pre_piloto_proventos import B3
from tests.test_fechamento import _as_of

DETALHE, RELACAO, COMPLEMENTO = (
    "GetDetail",
    "GetListedCashDividends",
    "GetListedSupplementCompany",
)


@pytest.fixture
def conn(tmp_path):
    conexao = sqlite3.connect(tmp_path / "sentinela_store.db")
    migracoes.aplicar(conexao)
    yield conexao
    conexao.close()


def _transporte(monkeypatch):
    """1 confirma; 2 tem HTTP na relação; 3 estoura o complemento; 4 traz cadastro malformado."""
    agora = [0.0]
    monkeypatch.setattr(proventos_semanais, "perf_counter", lambda: agora[0])
    b3 = B3()

    def obter(url):
        _, metodo, codificado = url.rsplit("/", 2)
        parametros = json.loads(base64.b64decode(codificado))
        if metodo == DETALHE and parametros["codeCVM"] == "4":
            agora[0] += 0.5
            return [], {"url": url}
        corpo = b3(url)
        codigo = b3.codigos[-1]
        if codigo == 2 and metodo == RELACAO:
            agora[0] += 1.5
            raise HTTPError("503")
        if codigo == 3 and metodo == COMPLEMENTO:
            agora[0] += 120
            raise ReadTimeout("lento")
        agora[0] += 0.25
        return corpo

    return obter


def test_rodada_registra_cada_requisicao(conn, tmp_path, monkeypatch):
    fila = Fila(conn, [1, 2, 3, 4], _as_of(), _transporte(monkeypatch))
    resumo = fila.coletar()
    assert resumo["confirmados_na_fila"] == 1

    arquivo = tmp_path / "sentinela_store.db.proventos.rodadas"
    (rodada,) = [json.loads(linha) for linha in arquivo.read_text().splitlines()]
    assert rodada["requisicoes"] == [
        {"endpoint": DETALHE, "emissor": 1, "duracao_s": 0.25, "resultado": "sucesso"},
        {"endpoint": RELACAO, "emissor": 1, "duracao_s": 0.25, "resultado": "sucesso"},
        {
            "endpoint": COMPLEMENTO,
            "emissor": 1,
            "duracao_s": 0.25,
            "resultado": "sucesso",
        },
        {"endpoint": DETALHE, "emissor": 2, "duracao_s": 0.25, "resultado": "sucesso"},
        {"endpoint": RELACAO, "emissor": 2, "duracao_s": 1.5, "resultado": "http"},
        {"endpoint": DETALHE, "emissor": 3, "duracao_s": 0.25, "resultado": "sucesso"},
        {"endpoint": RELACAO, "emissor": 3, "duracao_s": 0.25, "resultado": "sucesso"},
        {
            "endpoint": COMPLEMENTO,
            "emissor": 3,
            "duracao_s": 120,
            "resultado": "timeout",
        },
        {"endpoint": DETALHE, "emissor": 4, "duracao_s": 0.5, "resultado": "leiaute"},
    ]
    assert len(rodada["requisicoes"]) == resumo["requisicoes"]
    # A leitura da D6 continua com as três chaves de antes.
    assert {k: rodada[k] for k in ("confirmados", "rejeitados")} == {
        "confirmados": 1,
        "rejeitados": 0,
    }
