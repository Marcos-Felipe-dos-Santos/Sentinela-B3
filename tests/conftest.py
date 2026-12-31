import os
import re
import socket
import sqlite3
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# ── Hermeticidade ──────────────────────────────────────────────────────────────
# F3-1a (E-6 corrigido): importar `config` não faz rede; a Selic é lida sob demanda por
# `get_selic_atual`, com cache de 24 h. A semente vai direto para esse cache, válido
# pela sessão inteira, e nenhuma chamada ao BCB acontece. Quebra autorizada F3-1: muda o
# mecanismo, não o valor. O valor 14.75 (% a.a.) é igual ao SELIC_FALLBACK, para não
# mudar nenhum resultado; a fixture `_selic_semeada` confere que ela continua valendo.
SELIC_SEMENTE_PCT = "14.75"

import config  # noqa: E402

config._selic_cache_value = float(SELIC_SEMENTE_PCT) / 100
config._selic_cache_time = float("inf")

# F2B-30: semente isolada, sem contingência equivalente em produção.
TAXA_REAL_SEMENTE = {
    "ntnb": 0.07,
    "custo_capital_real": 0.12,
    "premio": 0.05,
    "vertice": "NTN-B ≥2035, pesos iguais",
    "data_base": "2026-10-15",
    "fonte": "semente de teste",
    "inflacao": {"valor": 0.055},
    "pib": {"valor": 0.02, "ano": 2030},
    "proveniencia": {"fonte": "semente de teste"},
}
config._carregar_taxa_real = lambda instante, janela, coleta=None: dict(
    TAXA_REAL_SEMENTE
)
# F3-1c: a suíte nunca abre o banco único real; teste que lê `series_macro` injeta a conexão.
# A função real fica guardada uma vez só (o conftest pode ser importado de novo, no mutmut).
if not hasattr(config, "_conexao_series_macro_real"):
    config._conexao_series_macro_real = config._conexao_series_macro
CONEXAO_SERIES_MACRO_REAL = config._conexao_series_macro_real
config._conexao_series_macro = lambda: None


@pytest.fixture(autouse=True, scope="session")
def _taxa_real_semeada():
    assert config.get_taxa_real()["ntnb"] == 0.07
    assert config.get_taxa_real()["inflacao"]["valor"] == 0.055
    yield


# ── Pasta de dados ─────────────────────────────────────────────────────────────
# F2A-20: o índice oficial e o classificador leem `SENTINELA_DADOS`. A suíte a aponta
# para uma pasta temporária vazia, para nunca ler o índice da máquina.
os.environ["SENTINELA_DADOS"] = tempfile.mkdtemp(prefix="sentinela_dados_")

# ── Guarda de rede ─────────────────────────────────────────────────────────────
# Qualquer connect de socket (exceto AF_UNIX) vira falha. Como o código de produção
# engole exceções genéricas, a tentativa também é registrada e derruba o teste
# (fixture `_sem_rede`) e a sessão (pytest_sessionfinish).
_TENTATIVAS_DE_REDE: list[str] = []
_connect_original = socket.socket.connect


def _connect_bloqueado(self, address):
    if self.family == getattr(socket, "AF_UNIX", None):
        return _connect_original(self, address)
    _TENTATIVAS_DE_REDE.append(repr(address))
    raise OSError(f"Rede bloqueada pela suíte: connect{address!r}")


socket.socket.connect = _connect_bloqueado


@pytest.fixture(autouse=True)
def _sem_rede():
    antes = len(_TENTATIVAS_DE_REDE)
    yield
    novas = _TENTATIVAS_DE_REDE[antes:]
    assert not novas, f"Teste tentou acessar a rede: {novas}"


# ── Guarda do banco real (BUG-4-44, F4-C33) ───────────────────────────────────
# O `DatabaseManager` sem caminho abre o banco do diretório corrente, e `unico.caminho_padrao`
# aplica as migrações pendentes. Abrir os bancos da raiz do repositório (os de
# `backup.PADRAO`) vira falha, registrada como a tentativa de rede: derruba o teste e a sessão.
_RAIZ_DO_REPOSITORIO = Path(__file__).resolve().parent.parent
_BANCOS_REAIS = frozenset(
    _RAIZ_DO_REPOSITORIO / nome
    for nome in ("sentinela_v6.db", "sentinela.db", "sentinela_store.db")
)
_ABERTURAS_DO_BANCO_REAL: list[str] = []


def _recusa_banco_real(alvo):
    if not isinstance(alvo, (str, bytes, os.PathLike)):
        return
    texto = os.fsdecode(alvo)
    if texto.startswith("file:"):
        texto = texto[len("file:") :].split("?", 1)[0].split("#", 1)[0]
        if texto.startswith("//"):  # autoridade: vazia ou localhost
            texto = "/" + texto[2:].partition("/")[2]
        texto = unquote(texto)
    if not texto or texto == ":memory:":
        return
    try:
        caminho = Path(texto).resolve()
    except (OSError, ValueError):
        return
    if caminho in _BANCOS_REAIS:
        _ABERTURAS_DO_BANCO_REAL.append(texto)
        raise PermissionError(f"banco real bloqueado pela suíte: {texto}")


def _vigia_banco_real(evento, argumentos):
    if evento == "sqlite3.connect" and argumentos:
        _recusa_banco_real(argumentos[0])


sys.addaudithook(_vigia_banco_real)


@pytest.fixture(autouse=True)
def _modulo_principal_restaurado():
    """O `AppTest` deixa o `app.py` como `__main__`, e um processo `spawn` o reexecutaria."""
    principal = sys.modules["__main__"]
    yield
    sys.modules["__main__"] = principal

# O `ATTACH DATABASE` não gera evento de auditoria: a conexão padrão da suíte confere o comando.
_ATTACH = re.compile(
    r"""(?:\s|;|--[^\n]*(?:\n|$)|/\*.*?\*/)*ATTACH\b\s*(?:DATABASE\b)?[\s(]*"""
    r"""(\?\d*|[:@$]\w+|'(?:[^']|'')*'|"[^"]*")""",
    re.IGNORECASE | re.DOTALL,
)


def _recusa_attach(sql, parametros=()):
    if not isinstance(sql, str) or (achado := _ATTACH.match(sql)) is None:
        return
    alvo = achado[1]
    if alvo[0] in ":@$":
        _recusa_banco_real(parametros.get(alvo[1:]) if isinstance(parametros, dict) else None)
    elif alvo.startswith("?"):
        _recusa_banco_real(parametros[0] if parametros else None)
    else:
        _recusa_banco_real(alvo[1:-1].replace("''", "'"))


class _CursorVigiado(sqlite3.Cursor):
    def execute(self, sql, parametros=(), /):
        _recusa_attach(sql, parametros)
        return super().execute(sql, parametros)

    def executescript(self, sql, /):
        for comando in sql.split(";"):
            _recusa_attach(comando)
        return super().executescript(sql)


class _ConexaoVigiada(sqlite3.Connection):
    def cursor(self, factory=_CursorVigiado):
        return super().cursor(factory)

    def execute(self, sql, parametros=(), /):
        _recusa_attach(sql, parametros)
        return super().execute(sql, parametros)

    def executescript(self, sql, /):
        for comando in sql.split(";"):
            _recusa_attach(comando)
        return super().executescript(sql)


if not hasattr(sqlite3, "_connect_sem_guarda"):  # o conftest pode ser importado de novo
    sqlite3._connect_sem_guarda = sqlite3.connect

    def _conectar_vigiado(*args, **kwargs):
        if len(args) < 6:  # `factory` é o sexto argumento posicional
            kwargs.setdefault("factory", _ConexaoVigiada)
        return sqlite3._connect_sem_guarda(*args, **kwargs)

    sqlite3.connect = _conectar_vigiado
    sqlite3.Connection = _ConexaoVigiada  # a classe que a suíte vê é a que ela recebe


@pytest.fixture(autouse=True)
def _sem_banco_real(request):
    antes = len(_ABERTURAS_DO_BANCO_REAL)
    yield
    novas = _ABERTURAS_DO_BANCO_REAL[antes:]
    if "test_bug_4_44_suite_abre_o_banco_real" in request.node.nodeid:
        del _ABERTURAS_DO_BANCO_REAL[antes:]  # a regressão abre de propósito
        return
    assert not novas, f"Teste abriu o banco real do repositório: {novas}"


@pytest.fixture(autouse=True, scope="session")
def _selic_semeada():
    assert config._selic_cache_value == float(SELIC_SEMENTE_PCT) / 100
    assert config.MACRO.selic == float(SELIC_SEMENTE_PCT) / 100
    yield


def pytest_sessionfinish(session, exitstatus):
    if (_TENTATIVAS_DE_REDE or _ABERTURAS_DO_BANCO_REAL) and session.exitstatus == 0:
        session.exitstatus = 1


def pytest_configure(config):
    """Redirect tmp_path base on Windows when the default dir is inaccessible.

    pytest stores temporary files under ``%TEMP%/pytest-of-<user>``.  On
    Windows this directory sometimes ends up with broken NTFS permissions
    (e.g. owned by SYSTEM after an elevated process), causing every test
    that uses the ``tmp_path`` fixture to fail with ``PermissionError``.

    This hook detects the problem and sets ``basetemp`` to a fallback
    directory that the current user can write to.
    """
    if config.option.basetemp is not None:
        return  # user already specified --basetemp, respect it

    if os.name != "nt":
        return  # only needed on Windows

    default_base = Path(tempfile.gettempdir()) / f"pytest-of-{os.getlogin()}"
    if default_base.exists():
        try:
            # Quick writability probe
            probe = default_base / ".sentinela_probe"
            probe.touch()
            probe.unlink()
            return  # directory is fine, nothing to do
        except PermissionError:
            pass  # fall through to workaround

    # Fallback: use a sibling directory we can create ourselves
    fallback = Path(tempfile.gettempdir()) / "sentinela_pytest"
    fallback.mkdir(parents=True, exist_ok=True)
    config.option.basetemp = str(fallback)


@pytest.fixture(autouse=True)
def _macro_fii_cenario_temporal(monkeypatch):
    """Mantém a injeção dos cenários antigos na nova fábrica, sem rede em testes.

    É semente de cenário, não histórico observado. Testes temporais de integração
    sobrescrevem a fábrica com MacroContext e provedor SGS reais.
    """
    import fii_engine

    def contexto(*, as_of):
        return config.MacroContext(selic=fii_engine.get_selic_atual(), as_of=as_of)

    monkeypatch.setattr(fii_engine, "MacroContext", contexto)
