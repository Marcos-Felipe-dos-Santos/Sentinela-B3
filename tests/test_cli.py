"""Contratos da linha de comando e do caminho offline pelo produtor real."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from typing import ClassVar
from zoneinfo import ZoneInfo

import pytest
from test_backtest_pit_e2e import PASTA, banco_publico  # noqa: F401

from sentinela.services import historico

AS_OF = "2022-03-31T20:00:00-03:00"


def _cli():
    assert find_spec("sentinela.cli") is not None, "falta o ponto de entrada da CLI"
    return import_module("sentinela.cli")


def test_offline_no_dia_de_hoje_pelo_produtor_real(
    banco_publico,  # noqa: F811
    tmp_path,
    monkeypatch,
    capsys,
):
    cli = _cli()

    class Relogio(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2022, 3, 31, 21, tzinfo=ZoneInfo("America/Sao_Paulo"))

    banco = tmp_path / "publico.db"
    with closing(sqlite3.connect(banco)) as copia:
        banco_publico.backup(copia)
    bytes_antes = banco.read_bytes()
    monkeypatch.setattr(cli, "datetime", Relogio)
    monkeypatch.setattr(historico, "CADASTRO", PASTA / "cad_cia_aberta_abev.csv")
    monkeypatch.setattr(historico, "DIRETORIO", tmp_path / "pit")

    assert (
        cli.main(
            ["analisar", "ABEV3", "--offline", "--banco", str(banco), "--as-of", AS_OF]
        )
        == 0
    )
    saida = json.loads(capsys.readouterr().out)
    assert saida["as_of"] == AS_OF
    assert saida["raw"]["fonte_preco"] == historico.FONTE_PRECO
    assert saida["raw"]["lentes"]["Gordon"]["abstencao"] is None
    assert banco.read_bytes() == bytes_antes


@pytest.mark.parametrize("criar", [True, False], ids=["vazio", "ausente"])
def test_offline_sem_banco_util_devolve_motivo(tmp_path, capsys, criar):
    caminho = tmp_path / "vazio.db"
    if criar:
        caminho.touch()
    cli = _cli()
    assert cli.main(["analisar", "TSTE3", "--offline", "--banco", str(caminho)]) == 1
    saida = json.loads(capsys.readouterr().out)
    assert saida["success"] is False
    assert "banco offline" in saida["error"]
    assert caminho.exists() == criar


def test_relatorio_sem_banco_informa_e_sai_com_um(tmp_path, capsys):
    banco = tmp_path / "nao-existe.db"
    assert _cli().main(["relatorio", "--banco", str(banco)]) == 1
    assert capsys.readouterr().err == f"banco não encontrado: {banco.resolve()}\n"
    assert not (tmp_path / "rastreabilidade").exists()


def test_backfill_delega_argumentos_sem_modificar(tmp_path, monkeypatch):
    from scripts import backfill_fase3

    args = ["--banco", str(tmp_path / "banco.db"), "--reler"]
    recebido = []

    def executar(argumentos):
        recebido.extend(argumentos)
        return 13

    monkeypatch.setattr(backfill_fase3, "main", executar)
    assert _cli().main(["backfill", *args]) == 13
    assert recebido == args


@pytest.mark.parametrize("as_of", ["data inválida", "2022-03-31T20:00:00"])
def test_cli_recusa_as_of_sem_instante_comprovado(as_of, capsys):
    with pytest.raises(SystemExit) as erro:
        _cli().main(["analisar", "TSTE3", "--as-of", as_of])
    assert erro.value.code == 2
    assert "fuso" in capsys.readouterr().err


def test_offline_recusa_data_futura(tmp_path, capsys):
    banco = tmp_path / "inexistente.db"
    assert (
        _cli().main(
            [
                "analisar",
                "TSTE3",
                "--offline",
                "--banco",
                str(banco),
                "--as-of",
                "2090-01-01T00:00:00Z",
            ]
        )
        == 1
    )
    assert "data futura" in json.loads(capsys.readouterr().out)["error"]
    assert not banco.exists()


def test_banco_explicito_e_exclusivo_do_modo_offline(tmp_path, capsys):
    with pytest.raises(SystemExit) as erro:
        _cli().main(["analisar", "TSTE3", "--banco", str(tmp_path / "banco.db")])
    assert erro.value.code == 2
    assert "--banco exige --offline" in capsys.readouterr().err


def test_banco_migrado_sem_pregao_informa_ausencia_do_preco(tmp_path, capsys):
    from sentinela.data.store import migracoes

    banco = tmp_path / "sem-precos.db"
    with closing(sqlite3.connect(banco)) as conn:
        migracoes.aplicar(conn)
    assert (
        _cli().main(
            ["analisar", "TSTE3", "--offline", "--banco", str(banco), "--as-of", AS_OF]
        )
        == 1
    )
    assert historico.MOTIVO_SEM_PRECO == json.loads(capsys.readouterr().out)["error"]


# --- Reforço da mutação (F4-1): borda da CLI e flags do caminho offline -------------------

FUSO = ZoneInfo("America/Sao_Paulo")


class _Relogio(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2022, 3, 31, 21, tzinfo=FUSO)


class _Servico:
    """Espião do serviço: registra a construção e a chamada, devolve o resultado dado."""

    chamadas: ClassVar[list] = []

    def __init__(self, resultado):
        self.resultado = resultado

    def fabrica(self, mercado, valuation, fii, tecnico, *, hoje):
        _Servico.chamadas.append(
            {"mercado": mercado, "fii": fii, "tecnico": tecnico, "hoje": hoje}
        )
        return self

    def analisar(self, ticker, instante, **kwargs):
        _Servico.chamadas.append({"ticker": ticker, "instante": instante, **kwargs})
        return self.resultado


@pytest.fixture
def servico_espiao(monkeypatch):
    import fii_engine
    import market_engine
    import technical_engine
    from sentinela.domain.models import AnalysisResult
    from sentinela.services import analyze_asset

    cli = _cli()
    _Servico.chamadas = []
    espiao = _Servico(AnalysisResult(ticker="TSTE3", success=True))
    monkeypatch.setattr(cli, "datetime", _Relogio)
    monkeypatch.setattr(analyze_asset, "AnalysisService", espiao.fabrica)
    monkeypatch.setattr(market_engine, "MarketEngine", lambda: "mercado-corrente")
    monkeypatch.setattr(fii_engine, "FIIEngine", lambda: "motor-fii")
    monkeypatch.setattr(technical_engine, "TechnicalEngine", lambda: "motor-tecnico")
    return cli, espiao


@pytest.fixture
def relogio_local_utc():
    """Fuso local da máquina em UTC, para que só o fuso de São Paulo decida o dia."""
    import os
    import time

    anterior = os.environ.get("TZ")
    os.environ["TZ"] = "UTC"
    time.tzset()
    yield
    if anterior is None:
        del os.environ["TZ"]
    else:
        os.environ["TZ"] = anterior
    time.tzset()


@pytest.mark.parametrize(
    ("as_of", "mercado"),
    [
        # 22h de SP em 31/03 é 01h UTC de 01/04: o dia é o de SP, ainda hoje
        ("2022-04-01T01:00:00+00:00", "mercado-corrente"),
        # 02h UTC de 31/03 é 23h de SP em 30/03: dia passado, sem fonte corrente
        ("2022-03-31T02:00:00+00:00", None),
    ],
    ids=["hoje-em-sp", "ontem-em-sp"],
)
def test_fonte_corrente_so_no_dia_de_hoje_em_sao_paulo(
    servico_espiao, relogio_local_utc, as_of, mercado
):
    cli, _ = servico_espiao
    assert cli.main(["analisar", "tste3", "--as-of", as_of]) == 0
    construcao, chamada = _Servico.chamadas
    assert construcao == {
        "mercado": mercado,
        "fii": "motor-fii",
        "tecnico": "motor-tecnico",
        "hoje": _Relogio.now().date(),
    }
    assert chamada["use_ai"] is False
    assert chamada["offline"] is False
    assert chamada["banco_offline"] is None
    assert chamada["instante"] == datetime.fromisoformat(as_of)


def test_offline_nao_constroi_fonte_corrente_e_repassa_o_banco(
    servico_espiao, tmp_path
):
    cli, _ = servico_espiao
    banco = tmp_path / "local.db"
    assert cli.main(["analisar", "TSTE3", "--offline", "--banco", str(banco)]) == 0
    construcao, chamada = _Servico.chamadas
    assert construcao["mercado"] is None
    assert chamada["offline"] is True
    assert chamada["banco_offline"] == banco
    assert chamada["use_ai"] is False
    assert chamada["instante"] == _Relogio.now()


def test_saida_json_estrita_e_sem_escape_de_acentos(servico_espiao, capsys):
    cli, espiao = servico_espiao
    espiao.resultado.raw = {
        "motivo": "análise",
        "valores": [float("nan"), float("inf"), 1.5],
        "lentes": {"Graham": {"valor": float("-inf")}},
    }
    assert cli.main(["analisar", "TSTE3"]) == 0
    texto = capsys.readouterr().out
    assert "análise" in texto
    saida = json.loads(texto, parse_constant=pytest.fail)
    assert saida["raw"]["valores"] == [None, None, 1.5]
    assert saida["raw"]["lentes"] == {"Graham": {"valor": None}}


def test_resultado_sem_sucesso_sai_com_codigo_um(servico_espiao, capsys):
    cli, espiao = servico_espiao
    espiao.resultado.success = False
    assert cli.main(["analisar", "TSTE3"]) == 1
    assert json.loads(capsys.readouterr().out)["success"] is False


def test_argv_do_processo_e_lido_sem_o_nome_do_programa(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv", ["sentinela", "relatorio", "--banco", "/nao-existe/b.db"]
    )
    assert _cli().main() == 1
    assert capsys.readouterr().err == "banco não encontrado: /nao-existe/b.db\n"


def test_sem_comando_recusa(capsys):
    with pytest.raises(SystemExit) as erro:
        _cli().main([])
    assert erro.value.code == 2
    assert "sentinela" in capsys.readouterr().err


def test_ajuda_lista_comandos_e_descricoes(capsys):
    cli = _cli()
    with pytest.raises(SystemExit) as erro:
        cli.main(["--help"])
    assert erro.value.code == 0
    ajuda = capsys.readouterr().out
    assert ajuda.startswith("usage: sentinela ")
    assert cli.__doc__ in ajuda
    for texto in (
        "analisa um ativo no corte informado",
        "chama o produtor de dados históricos",
        "fechamento diário e digest",
        "rastreabilidade do universo pelos fechamentos gravados",
    ):
        assert texto in ajuda
    with pytest.raises(SystemExit):
        cli.main(["analisar", "--help"])
    ajuda = capsys.readouterr().out
    assert "lê somente o histórico local" in ajuda
    assert "arquivo SQLite para a análise offline" in ajuda


@pytest.mark.parametrize(
    ("as_of", "mensagem"),
    [
        ("data inválida", "informe uma data ISO 8601 com fuso"),
        ("2022-03-31T20:00:00", "as-of exige fuso horário"),
    ],
)
def test_mensagem_exata_do_as_of_recusado(as_of, mensagem, capsys):
    with pytest.raises(SystemExit):
        _cli().main(["analisar", "TSTE3", "--as-of", as_of])
    assert capsys.readouterr().err.rstrip().endswith(f"argument --as-of: {mensagem}")


def test_mensagem_exata_do_banco_sem_offline(tmp_path, capsys):
    with pytest.raises(SystemExit):
        _cli().main(["analisar", "TSTE3", "--banco", str(tmp_path / "b.db")])
    assert capsys.readouterr().err.rstrip().endswith("error: --banco exige --offline")


# --- Serviço: caminho offline ------------------------------------------------------------


def _servico_real(**kwargs):
    from sentinela.services.analyze_asset import AnalysisService

    return AnalysisService(None, None, None, None, hoje=_Relogio.now().date(), **kwargs)


def test_offline_sem_banco_explicito_usa_o_banco_unico(tmp_path, monkeypatch):
    from sentinela.data.store import unico

    ausente = tmp_path / "unico.db"
    monkeypatch.setattr(unico, "BANCO_UNICO", str(ausente))
    resultado = _servico_real().analisar(
        " tste3 ", datetime.fromisoformat(AS_OF), offline=True
    )
    assert resultado.success is False
    assert resultado.ticker == "TSTE3"
    assert resultado.error.startswith("banco offline indisponível ou incompleto: ")
    assert resultado.raw == {
        "abstencao": resultado.error,
        "lentes": {},
        "erro_de_execucao": resultado.error,  # F4-2: o fechamento conta como falha
    }
    assert not ausente.exists()


def test_offline_executa_sem_ia_sem_persistir_e_sem_pares(tmp_path, monkeypatch):
    from sentinela.data.store import migracoes
    from sentinela.domain.models import AnalysisResult
    from sentinela.services import analyze_asset

    banco = tmp_path / "migrado.db"
    with closing(sqlite3.connect(banco)) as conn:
        migracoes.aplicar(conn)
    recebido = {}
    abstencao = {"abstencao": "motivo do motor", "lentes": {}}

    def executar(self, ticker, **kwargs):
        recebido.update(ticker=ticker, **kwargs)
        return AnalysisResult(ticker=ticker, success=False, error="x", raw=abstencao)

    monkeypatch.setattr(analyze_asset.AnalysisService, "_executar", executar)
    monkeypatch.setattr(historico, "motor_do_banco", lambda conn, as_of: "motor")
    instante = datetime.fromisoformat(AS_OF)
    resultado = _servico_real().analisar(
        "tste3", instante, offline=True, banco_offline=banco
    )
    assert recebido == {
        "ticker": "TSTE3",
        "use_ai": False,
        "persist": False,
        "as_of": instante,
        "market_engine": "motor",
        "pares": False,
    }
    # o motivo do motor é preservado; só o resultado vazio recebe o motivo de preço
    assert resultado.raw == abstencao
    assert resultado.error == "x"
    assert resultado.as_of == AS_OF
    assert resultado.execucao_id


def test_offline_resultado_vazio_recebe_motivo_de_preco(tmp_path, monkeypatch):
    from sentinela.data.store import migracoes
    from sentinela.domain.models import AnalysisResult
    from sentinela.services import analyze_asset

    banco = tmp_path / "migrado.db"
    with closing(sqlite3.connect(banco)) as conn:
        migracoes.aplicar(conn)
    monkeypatch.setattr(
        analyze_asset.AnalysisService,
        "_executar",
        lambda self, ticker, **kw: AnalysisResult(ticker=ticker, success=False),
    )
    resultado = _servico_real().analisar(
        "TSTE3", datetime.fromisoformat(AS_OF), offline=True, banco_offline=banco
    )
    assert resultado.error == historico.MOTIVO_SEM_PRECO
    assert resultado.raw == {"abstencao": historico.MOTIVO_SEM_PRECO, "lentes": {}}


def test_offline_nao_grava_resultados(tmp_path, monkeypatch):
    from sentinela.domain.models import AnalysisResult
    from sentinela.services import analyze_asset

    gravacoes = []
    monkeypatch.setattr(
        analyze_asset.AnalysisService,
        "_analisar_offline",
        lambda self, t, a, b: AnalysisResult(ticker=t),
    )
    monkeypatch.setattr(
        analyze_asset.AnalysisService,
        "_gravar_resultados",
        staticmethod(lambda *a: gravacoes.append(a)),
    )
    _servico_real().analisar("TSTE3", datetime.fromisoformat(AS_OF), offline=True)
    assert gravacoes == []


@pytest.mark.parametrize("ticker", ["XYZ", "", "PETR4; DROP"])
def test_offline_ticker_invalido_tem_motivo_proprio(tmp_path, ticker):
    from sentinela.services.analyze_asset import MOTIVO_TICKER_INVALIDO

    banco = tmp_path / "nao-aberto.db"
    resultado = _servico_real().analisar(
        ticker, datetime.fromisoformat(AS_OF), offline=True, banco_offline=banco
    )
    assert resultado.success is False
    assert resultado.error == MOTIVO_TICKER_INVALIDO
    assert resultado.raw == {"abstencao": MOTIVO_TICKER_INVALIDO, "lentes": {}}
    assert not banco.exists()


# --- Argumentos e ajuda de cada comando (F4-P06) --------------------------------------------

_COLETA = {
    "proventos_limite_requisicoes": 300,
    "proventos_limite_segundos": 900,
    "brutos": Path("data/fontes/backfill"),
    "indice": Path("data/referencia/indice.json"),
}
_BASE = {"banco": None, "saida": Path("outputs")}
_PADROES = {
    # D11: a coleta separada tem 1500 s; o fechamento mantém 900 s.
    "proventos": _BASE | _COLETA | {"watchlist": None, "proventos_limite_segundos": 1500},
    "fechamento": _BASE | _COLETA | {
        "watchlist": None, "as_of": None, "sem_coleta": False, "automatico": False,
    },
    "backup": _BASE | {
        "destino": Path("/mnt/e/sentinela-backups"),
        "local": Path.home() / ".cache" / "sentinela-backup", "restauracao_completa": False,
        "apos_fechamento": False,
    },
    "relatorio": _BASE | {"ate": None},
    "risco": _BASE | {"ate": None},
}  # fmt: skip
_INSTANTE = datetime(2026, 12, 8, 18, tzinfo=ZoneInfo("America/Sao_Paulo"))
_COLETA_DADA = (
    "--proventos-limite-requisicoes 7 --proventos-limite-segundos 8 --brutos b --indice i "
    "--watchlist w"
)
_COLETA_LIDA = {
    "proventos_limite_requisicoes": 7, "proventos_limite_segundos": 8, "brutos": Path("b"),
    "indice": Path("i"), "watchlist": Path("w"),
}  # fmt: skip


@pytest.mark.parametrize(
    ("comando", "opcoes", "lidas"),
    [
        *[(comando, "", {}) for comando in _PADROES],
        ("proventos", _COLETA_DADA, _COLETA_LIDA),
        (
            "fechamento",
            f"{_COLETA_DADA} --as-of 2026-12-08T18:00:00-03:00 --sem-coleta --automatico",
            _COLETA_LIDA | {"as_of": _INSTANTE, "sem_coleta": True, "automatico": True},
        ),
        (
            "backup",
            "--destino d --local l --restauracao-completa --apos-fechamento",
            {"destino": Path("d"), "local": Path("l"), "restauracao_completa": True,
             "apos_fechamento": True},
        ),
        ("relatorio", "--ate 2026-12-08", {"ate": "2026-12-08"}),
        ("risco", "--ate 2026-12-08", {"ate": "2026-12-08"}),
    ],
)
def test_argumentos_e_destino_de_cada_comando(
    tmp_path, monkeypatch, comando, opcoes, lidas
):
    cli = _cli()
    recebidos = []
    monkeypatch.setattr(
        cli, f"_{comando}", lambda args: recebidos.append(vars(args)) or 7
    )
    argumentos = [comando, *opcoes.split()]
    if lidas:
        argumentos += ["--banco", "x.db", "--saida", str(tmp_path)]
        lidas = lidas | {"banco": Path("x.db"), "saida": tmp_path}
    assert cli.main(argumentos) == 7
    assert recebidos == [_PADROES[comando] | lidas | {"comando": comando}]


@pytest.mark.parametrize(
    ("comando", "textos"),
    [
        (
            None,
            (
                "analisa um ativo no corte informado",
                "chama o produtor de dados históricos",
                "fechamento diário e digest",
                "só a fila de proventos da B3, sem análise (F4-P06)",
                "backup diário verificado (F4-5)",
                "rastreabilidade do universo pelos fechamentos gravados (F4-4)",
                "risco descritivo da carteira em D, só local em outputs/ (F4-7)",
            ),
        ),
        (
            "proventos",
            ("banco único (padrão: o do projeto)", "um ticker por linha, arquivo local"),
        ),
        (
            "fechamento",
            (
                "retroativo, pedido pelo Marcos",
                "banco único (padrão: o do projeto)",
                "um ticker por linha, arquivo local",
                "só analisa o banco",
            ),
        ),
        (
            "backup",
            (
                "banco único (padrão: o do projeto)",
                "raiz dos backups; o diário fica em <destino>/diario",
                "snapshot e restauração de teste, no disco do WSL (nunca o /tmp)",
                "faz a restauração completa de teste mesmo fora do domingo",
                "backup encadeado ao fechamento: espera até 20 min a trava de outro backup",
            ),
        ),
        (
            "relatorio",
            (
                "banco único (padrão: o do projeto)",
                "último dia D (AAAA-MM-DD; padrão: hoje)",
            ),
        ),
        ("risco", ("banco único (padrão: o do projeto)", "dia D (AAAA-MM-DD; padrão: hoje)")),
    ],
)
def test_ajuda_de_cada_comando(monkeypatch, capsys, comando, textos):
    monkeypatch.setenv("COLUMNS", "400")
    with pytest.raises(SystemExit) as erro:
        _cli().main([comando, "--help"] if comando else ["--help"])
    assert erro.value.code == 0
    ajuda = capsys.readouterr().out
    for texto in textos:
        assert f"  {texto}\n" in ajuda
    assert "automatico" not in ajuda
