"""D27 do BUG-4-114: o fechamento esperava a trava da coleta só 20 min.

A coleta separada pode durar até 1500 s (D11), mais o último complemento de até 120 s, e a
tarefa do Agendador vai até 40 min (D14). Com as duas tarefas disparadas juntas no logon, o
fechamento desistia aos 20 min com saída 3, sem linha em `fechamentos`. D15 de 18/12/2026
(noite): a espera passa a 45 min, mais que o limite da tarefa de coleta.
"""

import fcntl

import pytest

from sentinela.services import fechamento

MINUTO = 60


@pytest.fixture
def coleta_em_curso(tmp_path, monkeypatch):
    """Uma coleta segura a trava e a solta aos `duracao` minutos do relógio simulado."""
    banco = tmp_path / "sentinela_store.db"
    agora = [0.0]
    trava = open(f"{banco}.proventos.lock", "ab")  # noqa: SIM115 - fechada pela coleta
    fcntl.flock(trava, fcntl.LOCK_EX | fcntl.LOCK_NB)
    estado = {"duracao": None}

    def dormir(segundos):
        agora[0] += segundos
        fim = estado["duracao"]
        if fim is not None and agora[0] >= fim * MINUTO and not trava.closed:
            trava.close()

    monkeypatch.setattr(fechamento, "monotonic", lambda: agora[0])
    monkeypatch.setattr(fechamento, "sleep", dormir)
    yield banco, estado, agora
    if not trava.closed:
        trava.close()


@pytest.mark.parametrize("duracao", [21, 27, 40, 44])
def test_fechamento_espera_a_coleta_ate_o_limite_da_tarefa(coleta_em_curso, duracao):
    banco, estado, agora = coleta_em_curso
    estado["duracao"] = duracao
    with fechamento.trava_da_coleta(banco, fechamento.ESPERA_DA_COLETA) as livre:
        assert livre is True
    assert agora[0] == duracao * MINUTO


@pytest.mark.parametrize("duracao", [5, 19])  # controle: já cabia nos 20 min
def test_coleta_curta_libera_o_fechamento(coleta_em_curso, duracao):
    banco, estado, _ = coleta_em_curso
    estado["duracao"] = duracao
    with fechamento.trava_da_coleta(banco, fechamento.ESPERA_DA_COLETA) as livre:
        assert livre is True


def test_coleta_presa_alem_de_45_min_desiste_no_prazo(coleta_em_curso):
    banco, _, agora = coleta_em_curso
    with fechamento.trava_da_coleta(banco, fechamento.ESPERA_DA_COLETA) as livre:
        assert livre is False
    assert agora[0] == 45 * MINUTO
