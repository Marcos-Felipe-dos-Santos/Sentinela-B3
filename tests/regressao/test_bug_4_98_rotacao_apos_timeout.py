"""D27: três falhas persistentes deixam de monopolizar a fila confirmada."""

from datetime import date, timedelta

from requests.exceptions import ReadTimeout

from sentinela.services.proventos_semanais import Fila
from tests import test_fechamento
from tests.regressao.test_pre_piloto_proventos import B3
from tests.test_fechamento import _as_of

conn = test_fechamento.conn


def test_timeouts_persistentes_nao_impedem_renovacao(conn):
    primeiro = date(2026, 12, 16)
    antigos = range(1, 4)
    restantes = range(4, 54)
    todos = range(1, 54)
    for idade, codigos in [(13, antigos), (10, restantes)]:
        instante = _as_of(primeiro - timedelta(days=idade))
        fila = Fila(conn, codigos, instante, B3(), relogio=lambda t=instante: t)
        assert fila.coletar()["confirmados_na_fila"] == len(codigos)

    atualizados = []
    cobertura = []
    for i in range(3):
        dia = primeiro + timedelta(days=i)
        instante = _as_of(dia)
        b3 = B3()

        def obter(url, b3=b3):
            corpo, fonte = b3(url)
            if "/GetDetail/" in url and b3.codigos[-1] in antigos:
                raise ReadTimeout("persistente")
            return corpo, fonte

        fila = Fila(conn, todos, instante, obter, relogio=lambda t=instante: t)
        atualizados.append(fila.coletar()["confirmados_na_fila"])
        cobertura.append(fila.cobertura(dia)[0])

    assert atualizados == [0, 50, 50]
    assert cobertura == [
        53,
        53,
        50,
    ]  # Só expiram as 3 confirmações que nunca responderam.
    assert conn.execute(
        "SELECT count(*) FROM proventos_fila WHERE coleta = ?",
        (_as_of(primeiro + timedelta(days=2)).isoformat(),),
    ).fetchone() == (50,)
