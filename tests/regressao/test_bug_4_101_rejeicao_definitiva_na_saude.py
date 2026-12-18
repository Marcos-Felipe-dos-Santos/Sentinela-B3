"""BUG-4-101 (D5, 17/12/2026): a saúde dos proventos ignorava as rejeições definitivas.

Em 12 e 13/12/2026, 179 tentativas deram 79 confirmações, 95 rejeições em que a B3 respondeu
(identidade não comprovada ou cadastro incompleto) e 5 timeouts. A cobertura contava só as
confirmações (~44%), e o emissor rejeitado voltava à frente dos confirmados na fila.
"""

import json
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from shutil import copyfile

import pytest
from requests.exceptions import ConnectionError as ErroDeRede
from requests.exceptions import HTTPError, ReadTimeout

from sentinela.data import proventos_b3
from sentinela.data.store import migracoes
from sentinela.reports import digest
from sentinela.services import coleta_proventos, fechamento
from sentinela.services.proventos_semanais import Fila
from tests import test_fechamento
from tests.regressao.test_pre_piloto_proventos import B3
from tests.test_fechamento import _as_of, _executar

conn = test_fechamento.conn

DIA = date(2026, 12, 18)
SEM_CADASTRO = (
    "RejeicaoDefinitiva: cadastro da B3 sem nome de pregão ou código do emissor"
)
SEM_ISIN = (
    "RejeicaoDefinitiva: identidade do emissor não comprovada: GetDetail sem ISIN da "
    "companhia"
)


class B3Mista(B3):
    """Cadastro vazio ou sem ISIN (a B3 respondeu) e erros de transporte, por emissor."""

    def __init__(self, *, sem_cadastro=(), sem_isin=(), erros=None, **opcoes):
        super().__init__(**opcoes)
        self.sem_cadastro = sem_cadastro
        self.sem_isin = sem_isin
        self.erros = erros or {}

    def __call__(self, url):
        corpo, fonte = super().__call__(url)
        if "/GetDetail/" in url:
            codigo = self.codigos[-1]
            if codigo in self.erros:
                raise self.erros[codigo]
            if codigo in self.sem_cadastro:
                return {}, fonte  # o corpo real da B3, com HTTP 200
            if codigo in self.sem_isin:
                return corpo | {"otherCodes": []}, fonte
        return corpo, fonte


def _fila(conn, universo, b3, dia=DIA, **opcoes):
    instante = _as_of(dia)
    return Fila(conn, universo, instante, b3, relogio=lambda: instante, **opcoes)


def _fontes(conn, fila, dia=DIA, watchlist=()):
    fontes = fechamento.fontes_padrao(
        conn, backfill=None, provedor_macro=None, obter_indice=lambda: None, dia=dia,
        coleta=fila.inicio, universo_cvm=fila.universo, watchlist_cvm=watchlist,
        fila_proventos=fila,
    )  # fmt: skip
    return [fonte for fonte in fontes if fonte.nome.startswith("proventos_")]


def _rejeicoes(conn):
    return conn.execute(
        "SELECT cd_cvm, rejeicao, rejeitado_em FROM proventos_fila "
        "WHERE rejeicao IS NOT NULL ORDER BY cd_cvm"
    ).fetchall()


def test_95_rejeicoes_contam_e_5_timeouts_nao(conn, tmp_path):
    """As 179 tentativas de 12 e 13/12: 79 confirmadas, 95 rejeitadas e 5 timeouts."""
    timeouts = range(20, 180, 40)  # 20, 60, 100, 140: isolados, sem acionar o corte
    timeouts = [*timeouts, 179]
    demais = [c for c in range(1, 180) if c not in timeouts]
    b3 = B3Mista(
        sem_cadastro=demais[:7],
        sem_isin=demais[7:95],
        erros={c: ReadTimeout("simulado") for c in timeouts},
    )
    fila = _fila(conn, range(1, 180), b3, limite_requisicoes=1000)
    resultado = _executar(conn, tmp_path, dia=DIA, fontes=_fontes(conn, fila))
    saude = resultado.saude["proventos_universo"]
    resumo = saude["resumo"]
    assert resumo["confirmados_recentes"] == 79
    assert resumo["cobertura_pct"] == pytest.approx(100 * 174 / 179)
    assert resumo["rejeitados_recentes"] == 95
    assert (len(resumo["rejeitados"]), len(resumo["falhas"])) == (95, 5)
    assert saude["estado"] == "ok"
    assert saude["motivo"] == (
        "79/179 emissores confirmados e 95/179 rejeitados nos últimos 14 dias. "
        "5 emissores com falha de coleta"
    )
    assert not [i for i in resultado.incidentes if i["origem"] == "proventos_universo"]
    (pagina,) = (tmp_path / "digest").glob("*.md")
    assert "confirmados 79 · rejeitados 95 · emissores 179" in pagina.read_text()


def test_motivo_e_data_ficam_na_fila(conn):
    fila = _fila(conn, [1, 2, 3], B3Mista(sem_cadastro=[1], sem_isin=[2]))
    resumo = fila.coletar()
    assert resumo["confirmados_na_fila"] == 1
    assert resumo["rejeitados"] == {"1": SEM_CADASTRO, "2": SEM_ISIN}
    assert resumo["falhas"] == {}
    instante = _as_of(DIA).isoformat()
    assert _rejeicoes(conn) == [(1, SEM_CADASTRO, instante), (2, SEM_ISIN, instante)]
    # A análise não muda: rejeitado não ganha coleta.
    assert conn.execute("SELECT emissor, cd_cvm FROM proventos_coletas").fetchall() == [
        ("TES3", "3")
    ]


@pytest.mark.parametrize(
    "erro",
    [
        ReadTimeout("simulado"),
        ErroDeRede("sem rota"),
        HTTPError("503 Server Error"),
        json.JSONDecodeError("corpo vazio", "", 0),
    ],
)
def test_transporte_nao_e_rejeicao(conn, erro):
    fila = _fila(conn, [1], B3Mista(erros={1: erro}))
    resumo = fila.coletar()
    assert (list(resumo["falhas"]), resumo["rejeitados"]) == (["1"], {})
    assert _rejeicoes(conn) == []
    assert fila.rejeitados(DIA) == (0, None)


@pytest.mark.parametrize("corpo", [None, [], "manutenção"])
def test_cadastro_que_nao_e_objeto_nao_e_rejeicao(conn, corpo):
    fila = _fila(conn, [1], lambda url: (corpo, {"url": url, "sha256": "h"}))
    assert list(fila.coletar()["falhas"]) == ["1"]
    assert _rejeicoes(conn) == []


def test_paginacao_incompleta_nao_e_rejeicao(conn):
    """Relação truncada não prova nada, nem com a identidade também reprovada."""
    fila = _fila(conn, [1], B3Mista(sem_isin=[1], incompleta=True))

    def truncada(url, obter=fila.obter):
        corpo, fonte = obter(url)
        if "/GetListedCashDividends/" in url:
            corpo["page"]["totalRecords"] = 5
        return corpo, fonte

    fila.obter = truncada
    assert "paginação de proventos incompleta" in fila.coletar()["falhas"]["1"]
    assert _rejeicoes(conn) == []


def test_codigo_cvm_divergente_e_rejeicao(conn, monkeypatch):
    monkeypatch.setattr(proventos_b3, "conferir_emissor", lambda *_: None)
    b3 = B3()

    def outro_emissor(url):
        corpo, fonte = b3(url)
        return (corpo | {"codeCVM": 99} if "/GetDetail/" in url else corpo), fonte

    resumo = _fila(conn, [1], outro_emissor).coletar()
    assert resumo["rejeitados"] == {
        "1": "RejeicaoDefinitiva: código CVM divergente no GetDetail"
    }


PROVENTO = {"typeStock": "ON", "lastDatePriorEx": "10/12/2026", "valueCash": "0,5"}
COMPLEMENTO = {
    "isinCode": "BRTES1ACNOR1", "lastDatePrior": "11/12/2026", "rate": "0,5",
    "approvedOn": "01/12/2026", "label": "DIVIDENDO",
}  # fmt: skip


def _recusada(detalhe=None, registro=PROVENTO, complemento=COMPLEMENTO):
    """Relação que a guarda recusa (datas com diferentes), com um campo trocado por vez."""
    b3 = B3()

    def obter(url):
        corpo, fonte = b3(url)
        if "/GetDetail/" in url:
            corpo = corpo | (detalhe or {})
            corpo = {k: v for k, v in corpo.items() if v != "ausente"}
        elif "/GetListedCashDividends/" in url:
            corpo = {
                "results": [registro],
                "page": {"totalRecords": 1, "totalPages": 1},
            }
        else:
            corpo = [{"stockDividends": [], "cashDividends": [complemento]}]
        return corpo, fonte

    return obter


@pytest.mark.parametrize(
    "opcoes",
    [
        {},
        {"detalhe": {"otherCodes": None}},
        {"detalhe": {"codeCVM": "000099"}},
        {"detalhe": {"codeCVM": "ausente"}},
        {"detalhe": {"otherCodes": []}},
        {"detalhe": {"tradingName": None, "issuingCompany": None}},
        {"detalhe": {"tradingName": ""}},
        {"registro": PROVENTO | {"typeStock": "PN"}},
    ],
)
def test_recusa_com_a_resposta_no_leiaute_e_rejeicao(conn, opcoes):
    resumo = _fila(conn, [1], _recusada(**opcoes)).coletar()
    assert (list(resumo["rejeitados"]), resumo["falhas"]) == (["1"], {})


CADASTRO = "ValueError: cadastro da B3 fora do leiaute"
CODIGO = "ValueError: código CVM do GetDetail fora do leiaute"
ISINS = "ValueError: ISINs do GetDetail fora do leiaute"
RELACAO = "ValueError: relação de proventos da B3 fora do leiaute"
COMPLEMENTAR = "ValueError: complemento da B3 fora do leiaute"


@pytest.mark.parametrize(
    ("opcoes", "motivo"),
    [
        ({"detalhe": {"tradingName": "ausente"}}, CADASTRO),
        ({"detalhe": {"issuingCompany": "ausente"}}, CADASTRO),
        ({"detalhe": {"tradingName": {"pt": "X"}}}, CADASTRO),
        ({"detalhe": {"otherCodes": "ausente"}}, ISINS),
        ({"detalhe": {"otherCodes": "BRTES1ACNOR1"}}, ISINS),
        ({"detalhe": {"otherCodes": [{"codigo": "BRTES1ACNOR1"}]}}, ISINS),
        ({"registro": "x"}, RELACAO),
        ({"registro": PROVENTO | {"typeStock": None}}, RELACAO),
        ({"registro": PROVENTO | {"lastDatePriorEx": "2026-12"}}, RELACAO),
        ({"registro": PROVENTO | {"valueCash": None}}, RELACAO),
        ({"registro": PROVENTO | {"valueCash": 0.5}}, RELACAO),
        ({"registro": PROVENTO | {"valueCash": "R$ 0,50"}}, RELACAO),
        ({"complemento": "x"}, COMPLEMENTAR),
        ({"complemento": COMPLEMENTO | {"lastDatePrior": None}}, COMPLEMENTAR),
        ({"complemento": COMPLEMENTO | {"rate": None}}, COMPLEMENTAR),
        ({"complemento": COMPLEMENTO | {"rate": 0.5}}, COMPLEMENTAR),
        ({"complemento": COMPLEMENTO | {"rate": "R$ 0,50"}}, COMPLEMENTAR),
        ({"detalhe": {"codeCVM": None}}, CODIGO),
        ({"detalhe": {"codeCVM": "CVM-1"}}, CODIGO),
    ],
)
def test_recusa_por_mudanca_de_leiaute_e_falha(conn, opcoes, motivo):
    """Um campo renomeado na B3 não pode virar cobertura de 100% sem alarme."""
    fila = _fila(conn, [1], _recusada(**opcoes))
    resumo = fila.coletar()
    assert (resumo["falhas"], resumo["rejeitados"]) == ({"1": motivo}, {})
    assert _rejeicoes(conn) == []
    assert fila.rejeitados(DIA) == (0, None)


def test_desvio_de_leiaute_recusa_ate_a_relacao_comprovada(conn):
    """O desvio recusa a relação mesmo com a identidade provada (BUG-4-104, 17/12 à noite)."""
    fila = _fila(conn, [1], B3())
    obter = fila.obter

    def com_linha_sem_data(url):
        corpo, fonte = obter(url)
        if "/GetListedSupplementCompany/" in url:
            corpo[0]["cashDividends"] = [COMPLEMENTO | {"lastDatePrior": "10/12/2026"}]
        elif "/GetListedCashDividends/" in url:
            corpo = {
                "results": [PROVENTO, PROVENTO | {"lastDatePriorEx": None}],
                "page": {"totalRecords": 2, "totalPages": 1},
            }
        return corpo, fonte

    fila.obter = com_linha_sem_data
    resumo = fila.coletar()
    assert resumo["confirmados_na_fila"] == 0
    assert (resumo["falhas"], resumo["rejeitados"]) == ({"1": RELACAO}, {})


@pytest.mark.parametrize(("rejeitados", "nivel"), [(2, "incidente"), (3, "aviso")])
def test_rebaixamento_da_watchlist_usa_a_cobertura_da_d5(
    conn, tmp_path, rejeitados, nivel
):
    """D1: a falha da watchlist é aviso com 75% de cobertura, que agora soma os rejeitados."""
    universo = [1, 2, 3, 4]
    b3 = B3Mista(
        sem_cadastro=universo[:rejeitados],
        erros={c: ReadTimeout("simulado") for c in universo[rejeitados:]},
    )
    fila = _fila(conn, universo, b3)
    fontes = _fontes(conn, fila, watchlist=[1])
    resultado = _executar(conn, tmp_path, dia=DIA, fontes=fontes)
    ocorrencias = {"incidente": resultado.incidentes, "aviso": resultado.avisos}
    com_watchlist = [
        n
        for n, lista in ocorrencias.items()
        if any(o["origem"] == "proventos_watchlist" for o in lista)
    ]
    assert com_watchlist == [nivel]


def test_rejeitado_vai_ao_fim_da_fila_e_e_reconsultado(conn):
    universo = [1, 2, 3, 4]
    ontem = DIA - timedelta(days=1)
    primeira = B3Mista(sem_cadastro=[1, 2], erros={4: ReadTimeout("simulado")})
    _fila(conn, universo, primeira, ontem - timedelta(days=1)).coletar()
    # Só o 4 segue sem resposta; confirmados e rejeitados concorrem pela última tentativa.
    assert _fila(conn, universo, B3())._pendentes() == [4, 1, 2, 3]
    _fila(conn, [1], B3Mista(sem_cadastro=[1]), ontem).coletar()
    b3 = B3()
    assert _fila(conn, universo, b3).coletar()["confirmados_na_fila"] == 4
    assert b3.codigos == [4, 2, 3, 1]
    assert _rejeicoes(conn) == []  # a confirmação substitui a rejeição


def test_timeout_depois_da_rejeicao_preserva_a_resposta(conn):
    ontem = DIA - timedelta(days=1)
    _fila(conn, [1], B3Mista(sem_cadastro=[1]), ontem).coletar()
    fila = _fila(conn, [1], B3Mista(erros={1: ReadTimeout("simulado")}))
    fila.coletar()
    assert fila.rejeitados(DIA) == (1, "2026-12-17T10:00:00.000Z")


@pytest.mark.parametrize(("idade", "contados"), [(-1, 0), (0, 1), (14, 1), (15, 0)])
def test_janela_de_14_dias_vale_para_a_rejeicao(conn, idade, contados):
    quando = DIA - timedelta(days=idade)
    fila = _fila(conn, [1], B3Mista(sem_cadastro=[1]), quando)
    fila.coletar()
    assert fila.rejeitados(DIA)[0] == contados
    assert fila.cobertura(DIA)[:2] == (0, 1)


def test_confirmado_e_rejeitado_na_janela_conta_uma_vez(conn):
    _fila(conn, [1, 2], B3(), DIA - timedelta(days=3)).coletar()
    fila = _fila(conn, [1, 2], B3Mista(sem_cadastro=[1]))
    fila.coletar()
    assert fila.cobertura(DIA)[:2] == (2, 2)
    assert fila.rejeitados(DIA)[0] == 0
    # Vencida a confirmação, fica a rejeição.
    depois = DIA + timedelta(days=12)
    assert fila.cobertura(depois)[:2] == (1, 2)  # o 2 foi reconfirmado
    assert fila.rejeitados(depois)[0] == 1


def test_rejeitado_fora_do_universo_nao_conta(conn):
    _fila(conn, [1, 9], B3Mista(sem_cadastro=[1, 9])).coletar()
    assert _fila(conn, [1], B3()).rejeitados(DIA)[0] == 1


def test_so_rejeicoes_nao_geram_aviso_com_a_cobertura_em_dia(conn):
    fila = _fila(conn, [1, 2], B3Mista(sem_cadastro=[1, 2]))
    (fonte,) = [f for f in _fontes(conn, fila) if f.nome == "proventos_universo"]
    registro = {"resumo": dict(fonte.coletar())}
    assert fechamento._saude_proventos(fonte, DIA, registro, None) == []
    assert registro["estado"] == "ok"
    assert registro["resumo"]["cobertura_pct"] == 100.0


@pytest.mark.parametrize(
    ("rejeitados", "estado", "nivel"),
    [(34, "falha", "incidente"), (35, "atrasada", "aviso"), (50, "ok", None)],
)
def test_faixas_usam_a_soma(rejeitados, estado, nivel):
    fonte = fechamento.Fonte(
        "proventos_universo", dict, lambda _: True, lambda _: None, lambda d: d, 14,
        cobertura_emissores=lambda _: (40, 100, None),
        rejeitados_emissores=lambda _: (rejeitados, None),
    )  # fmt: skip
    registro = {}
    ocorrencias = fechamento._saude_proventos(fonte, DIA, registro, None)
    assert registro["estado"] == estado
    assert registro["resumo"]["cobertura_pct"] == 40 + rejeitados
    assert [o["nivel"] for o in ocorrencias] == ([nivel] if nivel else [])


@pytest.mark.parametrize("watchlist", [(), (1,)])
def test_coleta_separada_so_com_rejeicoes_nao_e_falha(conn, watchlist):
    fila = _fila(conn, [1, 2], B3Mista(sem_cadastro=[1, 2]))
    saida, registro = coleta_proventos.executar(
        _fontes(conn, fila, watchlist=watchlist),
        agora=fila.inicio,
        relogio_fim=lambda: fila.inicio,
    )
    assert (saida, registro["estado"]) == (0, "concluida")
    assert registro["confirmados_recentes"] == 0
    assert registro["rejeitados_recentes"] == 2
    assert registro["cobertura_pct"] == 100.0
    assert registro["ultima_confirmacao"] is None
    assert registro["ultima_rejeicao"] == "2026-12-18T10:00:00.000Z"


def test_coleta_separada_sem_resposta_nova_continua_falha(conn):
    _fila(conn, [1, 2], B3Mista(sem_cadastro=[1]), DIA - timedelta(days=1)).coletar()
    fila = _fila(conn, [1, 2], B3(fora=(1, 2)))
    saida, registro = coleta_proventos.executar(
        _fontes(conn, fila), agora=fila.inicio, relogio_fim=lambda: fila.inicio
    )
    assert (saida, registro["estado"]) == (2, "sem_confirmacao")
    assert registro["cobertura_pct"] == 100.0


def test_migracao_preserva_a_fila_e_exige_motivo_com_data(tmp_path):
    antigas = tmp_path / "migracoes"
    antigas.mkdir()
    for versao, arquivo in migracoes.listar():
        if versao <= 19:
            copyfile(arquivo, antigas / arquivo.name)
    with closing(sqlite3.connect(":memory:")) as banco:
        migracoes.aplicar(banco, antigas)
        banco.execute(
            "INSERT INTO proventos_fila (cd_cvm, tentativas, ultima_tentativa) "
            "VALUES (1, 4, '2026-12-17T08:00:00-03:00')"
        )
        banco.commit()
        assert migracoes.aplicar(banco) == [20]
        assert banco.execute("SELECT * FROM proventos_fila").fetchall() == [
            (1, 4, None, None, "2026-12-17T08:00:00-03:00", None, None)
        ]
        for coluna in ("rejeicao", "rejeitado_em"):
            with pytest.raises(sqlite3.IntegrityError):
                banco.execute(f"UPDATE proventos_fila SET {coluna} = 'x'")


def test_digest_so_mostra_a_divisao_na_fonte_que_a_mede():
    comum = dict.fromkeys(("ultima_data_coberta", "esperada", "atraso", "tolerancia"))
    assert digest._divisao_dos_emissores({"estado": "ok"} | comum) == ""
    assert digest._divisao_dos_emissores({"resumo": {"emissores": 3}} | comum) == ""
