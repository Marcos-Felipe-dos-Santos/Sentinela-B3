"""BUG-4-85 (G4): observações macro entram no corte pela publicação."""

import sqlite3
from contextlib import closing
from datetime import date, datetime

from sentinela.data.providers import macro
from sentinela.data.store import migracoes
from sentinela.services import fechamento
from tests.test_risco import _tesouro
from tests.test_servico_historico import _selic_gravada


def test_selic_aceita_coleta_posterior_com_data_anterior_a_d():
    instante = datetime(2026, 12, 9, 9, tzinfo=fechamento.FUSO)
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        _selic_gravada(
            conn,
            [
                ("2026-12-08", 12.5, "2026-12-10T15:00:00+00:00"),
                ("2026-12-09", 13.5, "2026-12-10T15:00:00+00:00"),
            ],
        )
        assert macro.selic_do_banco(conn, instante)["data"] == "2026-12-08"


def test_tesouro_respeita_as_07h21_sem_usar_hora_da_coleta():
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        _tesouro(conn, date(2026, 12, 8), {("Tesouro IPCA+", "15/05/2045"): "6,50"})
        antes = datetime(2026, 12, 9, 7, 21, tzinfo=fechamento.FUSO)
        assert macro.registro_do_banco(conn, antes) == {
            "abstencao": macro.SEM_NTNB_NO_BANCO
        }


def test_cdi_usa_limite_conservador_da_publicacao_apos_o_fim_de_semana():
    segunda = datetime(2026, 12, 7, 14, 16, tzinfo=fechamento.FUSO)
    assert macro.ultima_data_publicada(segunda, macro.PUBLICACAO_CDI) == date(2026, 12, 3)
    assert macro.ultima_data_publicada(
        segunda.replace(minute=17), macro.PUBLICACAO_CDI
    ) == date(2026, 12, 4)


def test_publicacao_usa_hora_de_sao_paulo_em_entrada_utc(monkeypatch):
    import time
    from datetime import UTC
    from zoneinfo import ZoneInfo

    try:
        with monkeypatch.context() as contexto:
            contexto.setenv("TZ", "UTC")
            if hasattr(time, "tzset"):
                time.tzset()
            instante = datetime(2026, 12, 9, 10, 21, tzinfo=UTC)
            for entrada in (instante, instante.astimezone(ZoneInfo("Asia/Tokyo"))):
                assert macro.ultima_data_publicada(
                    entrada, macro.PUBLICACAO_TESOURO
                ) == date(2026, 12, 7)
    finally:
        if hasattr(time, "tzset"):
            time.tzset()


def test_publicacao_recua_um_dia_ao_cruzar_feriado_isolado():
    antes = datetime(2026, 4, 22, 7, 21, tzinfo=fechamento.FUSO)
    assert macro.ultima_data_publicada(antes, macro.PUBLICACAO_TESOURO) == date(2026, 4, 17)


def test_publicacao_apos_feriado_na_sexta_preserva_a_quinta():
    apos = datetime(2026, 4, 6, 7, 22, tzinfo=fechamento.FUSO)
    assert macro.ultima_data_publicada(apos, macro.PUBLICACAO_TESOURO) == date(2026, 4, 2)
