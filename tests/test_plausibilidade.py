"""F4B-10: checagem diária de plausibilidade; limites decididos em 31/12/2026."""

import json
from datetime import timedelta

import pytest

from sentinela.data.providers.b3_proventos import MOTIVO_COLETA_VELHA
from sentinela.services import fechamento, plausibilidade
from tests import test_fechamento
from tests.test_fechamento import D, _as_of, _resultado

conn = test_fechamento.conn


@pytest.mark.parametrize(
    ("pvp", "absurdo"),
    [
        (6.50 / 6592, True),  # CBAV3 antes da correção da escala; preço ilustrativo
        (0.0299, True), (0.03, False), (1.2, False), (50, False), (50.1, True),
        (None, False), (float("nan"), False), (-2.0, False), (0, False), (True, False), ("9", False),
    ],
)  # fmt: skip
def test_faixa_do_pvp(pvp, absurdo):
    assert plausibilidade.pvp_absurdo(pvp) is absurdo


def _lente(calculadas, abstidas=None):
    return {"calculadas": calculadas, "abstidas": abstidas or {}, "falhas": 0}


@pytest.mark.parametrize(
    ("antes", "hoje", "texto"),
    [
        (5, 0, "lente zerada"), (4, 0, None), (10, 8, "queda brusca"), (10, 9, None),
        (9, 7, None), (100, 80, "queda brusca"), (100, 81, None), (10, 30, None),
    ],
)  # fmt: skip
def test_lente_que_zera_ou_cai(antes, hoje, texto):
    sinais = plausibilidade.sinais(
        {"por_lente": {"Graham": _lente(hoje)}}, {"por_lente": {"Graham": _lente(antes)}}
    )
    assert [s["origem"] for s in sinais] == (["Graham"] if texto else [])
    assert texto is None or texto in sinais[0]["motivo"]


def test_lente_ausente_hoje_conta_como_zerada():
    assert plausibilidade.sinais({}, {"por_lente": {"Graham": _lente(5)}})
    assert plausibilidade.sinais({}, {}) == []


@pytest.mark.parametrize(("velhas", "avisa"), [(1, False), (2, True)])
def test_provento_velho_acima_de_10_por_cento(velhas, avisa):
    motivo = MOTIVO_COLETA_VELHA.format(coleta="2026-11-01", dia="2026-12-08")
    bazin = _lente(5, {f"insumo: {motivo}": velhas, "DY abaixo de 5%": 5 - velhas})
    assert bool(plausibilidade.sinais({"por_lente": {"Bazin": bazin}}, {})) is avisa


def _analise(pvp=1.0, *, calcula=True):
    lente = {"versao": "1", "valor": 10.0, "abstencao": None}
    resultado = _resultado(
        {"Graham": lente if calcula else {"versao": "1", "abstencao": "sem dado"}}
    )
    resultado.raw["pvp"] = pvp
    return resultado


def _fechar(conn, dia, saida, analisar):
    return fechamento.executar(
        conn, as_of=_as_of(dia), agora=_as_of(dia), saida=saida,
        tickers=["AAA3", "BBB3", "CCC3", "DDD3", "EEE3"], analisar=analisar,
    )  # fmt: skip


def test_fechamento_avisa_sem_mudar_estado_nem_valor(conn, tmp_path):
    ontem = _fechar(conn, D - timedelta(days=1), tmp_path, lambda t: _analise())
    assert [a for a in ontem.avisos if a["tipo"] == "plausibilidade"] == []
    assert "pvp_fora_da_faixa" not in ontem.contagens
    hoje = _fechar(
        conn, D, tmp_path, lambda t: _analise(0.001 if t == "AAA3" else 1.0, calcula=False)
    )
    avisos = [a for a in hoje.avisos if a["tipo"] == "plausibilidade"]
    assert [a["origem"] for a in avisos] == ["pvp", "Graham"]
    assert "AAA3 (0.001)" in avisos[0]["motivo"]
    assert hoje.estado == ontem.estado == fechamento.CONCLUIDO
    assert not [i for i in hoje.incidentes if i["tipo"] == "plausibilidade"]
    assert hoje.contagens["pvp_fora_da_faixa"] == {"AAA3": 0.001}
    digest = (tmp_path / "digest").glob(f"*{D.isoformat()}*")
    assert any("aviso: plausibilidade" in p.read_text() for p in digest)
    json.dumps(hoje.contagens, allow_nan=False)
