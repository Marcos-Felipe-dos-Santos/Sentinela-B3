"""Fila de proventos da B3 e suporte aos checkpoints semanais anteriores à D1."""

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from functools import cached_property
from pathlib import Path
from sqlite3 import Connection
from time import monotonic
from typing import Any
from zoneinfo import ZoneInfo

from requests.exceptions import ReadTimeout

from sentinela.data.proventos_b3 import especie_do_isin
from sentinela.data.providers import b3_proventos as b3

# A pausa vigente de 2 s consome cerca de 10 min para 300 chamadas.
# Mais páginas ou respostas lentas deixam trabalho persistido para o dia seguinte.
FUSO = ZoneInfo("America/Sao_Paulo")
DIAS_CONFIRMACAO = 14
LIMITE_REQUISICOES = 300
LIMITE_SEGUNDOS = 900
# Três cadastros consecutivos toleram duas falhas isoladas e limitam a espera
# de leitura nessa sequência a cerca de 90 s dos 900 s do ciclo.
LIMITE_TIMEOUTS_CADASTRO = 3
# D6 de 17/12/2026 (noite): aviso quando mais de 80% das respostas definitivas de uma rodada
# forem rejeições. Cada `Fila.coletar` é uma rodada, gravada ao lado do banco; a saúde olha as
# rodadas das últimas 24 h. O cálculo da cobertura (D5) não muda.
LIMITE_REJEICAO_RODADA = 0.8
JANELA_RODADAS = timedelta(hours=24)
SUFIXO_RODADAS = ".proventos.rodadas"


@dataclass
class Ciclo:
    conn: Connection
    segunda: str
    universo: Sequence[int]
    origem: str
    inicio: datetime
    obter: Callable[[str], tuple[Any, dict]]
    limite_requisicoes: int = LIMITE_REQUISICOES
    limite_segundos: int = LIMITE_SEGUNDOS
    relogio: Callable[[], datetime] = lambda: datetime.now(UTC)
    _compartilhadas: dict[int, b3.Relacao] = field(default_factory=dict, init=False)

    def concluido(self) -> str | None:
        linha = self.conn.execute(
            "SELECT concluido FROM proventos_ciclos WHERE segunda = ?", (self.segunda,)
        ).fetchone()
        return linha[0] if linha else None

    def emissores(self) -> Sequence[int]:
        codigos = self.conn.execute(
            "SELECT cd_cvm FROM proventos_ciclo_emissores WHERE segunda = ? ORDER BY cd_cvm",
            (self.segunda,),
        ).fetchall()
        return [codigo for (codigo,) in codigos] if codigos else self.universo

    def ultima_conclusao(self) -> tuple[str, date] | None:
        linha = self.conn.execute(
            "SELECT concluido, segunda FROM proventos_ciclos "
            "WHERE segunda <= ? AND concluido IS NOT NULL "
            "ORDER BY segunda DESC LIMIT 1", (self.segunda,),
        ).fetchone()
        return (linha[0], date.fromisoformat(linha[1])) if linha else None

    def _coletar(
        self, codigo: int, obter: Callable[[str], tuple[Any, dict]]
    ) -> b3.Relacao:
        return _coletar_relacao(codigo, self.inicio, obter, self.relogio)

    def _gravar(self, codigo: int, relacao: b3.Relacao) -> None:
        _gravar_relacao(self.conn, codigo, relacao)

    def watchlist(self, codigos: Sequence[int]) -> dict:
        falhas = {}
        for codigo in codigos:
            if codigo in self._compartilhadas:
                continue
            try:
                relacao = self._coletar(codigo, self.obter)
                with self.conn:
                    self.conn.execute("BEGIN")
                    self._gravar(codigo, relacao)
            except Exception as erro:  # noqa: BLE001 - saúde por fonte e emissor
                falhas[str(codigo)] = f"{type(erro).__name__}: {erro}"
        if falhas:
            raise RuntimeError(f"{len(falhas)} de {len(codigos)} emissores: {falhas}")
        return {"emissores": len(codigos)}

    def coletar(self) -> dict:
        with self.conn:
            novo = self.conn.execute(
                "INSERT OR IGNORE INTO proventos_ciclos (segunda, origem, iniciado) VALUES (?, ?, ?)",
                (self.segunda, self.origem, self.inicio.isoformat()),
            ).rowcount
            if novo:
                if not self.universo:
                    raise ValueError("universo de emissores vazio")
                self.conn.executemany(
                    "INSERT INTO proventos_ciclo_emissores (segunda, cd_cvm) VALUES (?, ?)",
                    [(self.segunda, c) for c in sorted(set(self.universo))],
                )
        pendentes = self.conn.execute(
            "SELECT cd_cvm FROM proventos_ciclo_emissores WHERE segunda = ? AND coleta IS NULL "
            "ORDER BY tentativas, cd_cvm", (self.segunda,),
        ).fetchall()
        requisicoes = 0
        timeouts = 0
        prazo = monotonic() + self.limite_segundos

        def obter(url: str) -> tuple[Any, dict]:
            nonlocal requisicoes, timeouts
            if requisicoes >= self.limite_requisicoes or monotonic() >= prazo:
                raise TimeoutError("orçamento semanal de proventos esgotado")
            requisicoes += 1
            if "/GetDetail/" not in url:
                return self.obter(url)
            try:
                resposta = self.obter(url)
            except ReadTimeout:
                timeouts += 1
                raise
            except Exception:
                timeouts = 0
                raise
            timeouts = 0
            return resposta

        falhas = {}
        for (codigo,) in pendentes:
            if requisicoes >= self.limite_requisicoes or monotonic() >= prazo:
                break
            with self.conn:
                self.conn.execute(
                    "UPDATE proventos_ciclo_emissores SET tentativas = tentativas + 1 "
                    "WHERE segunda = ? AND cd_cvm = ?", (self.segunda, codigo),
                )
            try:
                relacao = self._coletar(codigo, obter)
                _validar(relacao)
                with self.conn:
                    alteradas = self.conn.execute(
                        "UPDATE proventos_ciclo_emissores SET emissor = ?, coleta = ? "
                        "WHERE segunda = ? AND cd_cvm = ? AND coleta IS NULL",
                        (relacao.emissor, relacao.coleta, self.segunda, codigo),
                    ).rowcount
                    if alteradas:
                        self._gravar(codigo, relacao)
                if alteradas:
                    self._compartilhadas[codigo] = relacao
            except Exception as erro:  # noqa: BLE001 - os demais emissores podem prosseguir
                falhas[str(codigo)] = f"{type(erro).__name__}: {erro}"
                if timeouts >= LIMITE_TIMEOUTS_CADASTRO:
                    break
        with self.conn:
            total, completos = self.conn.execute(
                "SELECT COUNT(*), COUNT(coleta) FROM proventos_ciclo_emissores WHERE segunda = ?",
                (self.segunda,),
            ).fetchone()
            if total and completos == total:
                self.conn.execute(
                    "UPDATE proventos_ciclos SET concluido = ? WHERE segunda = ? AND concluido IS NULL",
                    (self.relogio().isoformat(), self.segunda),
                )
            else:
                raise RuntimeError(
                    f"ciclo {self.segunda}: {completos}/{total} emissores completos, "
                    f"{requisicoes} requisições; falhas: {falhas}"
                )
        return {"emissores": completos, "requisicoes": requisicoes, "ciclo": self.segunda}


def _validar(relacao: b3.Relacao) -> None:
    """Falha (`ValueError`) ou `RejeicaoDefinitiva`; sem exceção, a relação é confirmada.

    O desvio de leiaute do provedor vem primeiro, sempre: uma linha malformada na resposta
    recusa a relação mesmo com um par válido comprovando a identidade (BUG-4-104).
    """
    if relacao.leiaute is not None:
        raise ValueError(relacao.leiaute)
    if (
        not relacao.paginacao_completa or type(relacao.total) is not int
        or relacao.total != len(relacao.registros)
    ):
        raise ValueError("paginação de proventos incompleta")
    vazio_comprovado = (
        relacao.total == 0 and not relacao.dinheiro_complemento
        and any(especie_do_isin(isin) for isin in relacao.isins)
    )
    if not relacao.codigo_confere or (relacao.identidade is not None and not vazio_comprovado):
        raise b3.RejeicaoDefinitiva(relacao.identidade or "código CVM divergente no GetDetail")


def _coletar_relacao(
    codigo: int,
    inicio: datetime,
    obter: Callable[[str], tuple[Any, dict]],
    relogio: Callable[[], datetime],
) -> b3.Relacao:
    relacao = b3.coletar(codigo, inicio, obter, relogio=relogio)
    return replace(relacao, coleta=relacao.obtida_em or relacao.coleta)


def _gravar_relacao(conn: Connection, codigo: int, relacao: b3.Relacao) -> None:
    b3.gravar_eventos(conn, relacao, codigo)
    b3.gravar_proventos(conn, relacao, codigo)


def rejeicao_em_massa(confirmados: int, rejeitados: int) -> bool:
    """Mais de 80% das respostas definitivas da rodada são rejeições (D6)."""
    respostas = confirmados + rejeitados
    return respostas > 0 and rejeitados / respostas > LIMITE_REJEICAO_RODADA


def aviso_da_rodada(rodada: dict) -> str:
    respostas = rodada["confirmados"] + rodada["rejeitados"]
    return (
        f"rodada de {rodada['inicio']} com {rodada['rejeitados']} de {respostas} respostas "
        "definitivas rejeitadas (mais de 80%)"
    )


def _motivo(erro: Exception) -> str:
    return f"{type(erro).__name__}: {erro}"


def _janela(dia: date) -> tuple[str, str]:
    """Os 14 dias até `dia`, inclusive: [início, fim) na meia-noite de São Paulo."""
    inicio = datetime.combine(dia - timedelta(days=DIAS_CONFIRMACAO), time.min, FUSO)
    fim = datetime.combine(dia + timedelta(days=1), time.min, FUSO)
    return inicio.isoformat(), fim.isoformat()


@dataclass
class Orcamento:
    limite: int
    prazo: float
    transporte: Callable[[str], tuple[Any, dict]]
    requisicoes: int = 0
    timeouts: int = 0

    def esgotado(self) -> bool:
        return self.requisicoes >= self.limite or monotonic() >= self.prazo

    def encerrado(self) -> bool:
        return self.timeouts >= LIMITE_TIMEOUTS_CADASTRO or self.esgotado()

    def obter(self, url: str) -> tuple[Any, dict]:
        if self.esgotado():
            raise TimeoutError("orçamento de proventos esgotado")
        self.requisicoes += 1
        if "/GetDetail/" not in url:
            return self.transporte(url)
        try:
            resposta = self.transporte(url)
        except ReadTimeout:
            self.timeouts += 1
            raise
        except Exception:
            self.timeouts = 0
            raise
        self.timeouts = 0
        return resposta


@dataclass
class Fila:
    conn: Connection
    universo: Sequence[int]
    inicio: datetime
    obter: Callable[[str], tuple[Any, dict]]
    limite_requisicoes: int = LIMITE_REQUISICOES
    limite_segundos: int = LIMITE_SEGUNDOS
    relogio: Callable[[], datetime] = lambda: datetime.now(UTC)
    _priorizados: set[int] = field(default_factory=set, init=False)

    def _pendentes(self) -> list[int]:
        return [
            codigo
            for (codigo,) in self.conn.execute(
                "SELECT u.value FROM json_each(?) u LEFT JOIN proventos_fila f ON f.cd_cvm = u.value "
                "ORDER BY f.coleta IS NOT NULL OR f.rejeitado_em IS NOT NULL, "
                "COALESCE(MAX(julianday(f.coleta), julianday(f.ultima_tentativa)), "
                "julianday(f.coleta), julianday(f.ultima_tentativa)), "
                "COALESCE(f.tentativas, 0), u.value",
                (json.dumps(sorted(set(self.universo))),),
            )
            if codigo not in self._priorizados
        ]

    def _tentar(
        self, codigo: int, obter: Callable[[str], tuple[Any, dict]]
    ) -> Exception | None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO proventos_fila (cd_cvm, tentativas, ultima_tentativa) VALUES (?, 1, ?) "
                "ON CONFLICT (cd_cvm) DO UPDATE SET tentativas = tentativas + 1, "
                "ultima_tentativa = excluded.ultima_tentativa",
                (codigo, self.relogio().isoformat()),
            )
        try:
            relacao = _coletar_relacao(codigo, self.inicio, obter, self.relogio)
            _validar(relacao)
        except b3.RejeicaoDefinitiva as erro:
            with self.conn:
                self.conn.execute(
                    "UPDATE proventos_fila SET rejeicao = ?, rejeitado_em = ? WHERE cd_cvm = ?",
                    (_motivo(erro), self.relogio().isoformat(), codigo),
                )
            return erro
        except Exception as erro:  # noqa: BLE001 - o erro do emissor fica no resumo da fonte
            return erro
        with self.conn:
            self.conn.execute(
                "UPDATE proventos_fila SET emissor = ?, coleta = ?, rejeicao = NULL, "
                "rejeitado_em = NULL WHERE cd_cvm = ? "
                "AND (coleta IS NULL OR julianday(coleta) <= julianday(?))",
                (relacao.emissor, relacao.coleta, codigo, relacao.coleta),
            )
            _gravar_relacao(self.conn, codigo, relacao)
        return None

    @cached_property
    def orcamento(self) -> Orcamento:
        return Orcamento(
            self.limite_requisicoes, monotonic() + self.limite_segundos, self.obter
        )

    def watchlist(self, codigos: Sequence[int]) -> dict:
        falhas = {}
        for codigo in codigos:
            if self.orcamento.encerrado():
                falhas[str(codigo)] = "limite da coleta de proventos atingido"
                continue
            erro = self._tentar(codigo, self.orcamento.obter)
            self._priorizados.add(codigo)
            if erro is not None:
                falhas[str(codigo)] = _motivo(erro)
        if falhas:
            raise RuntimeError(f"{len(falhas)} de {len(codigos)} emissores: {falhas}")
        return {"emissores": len(codigos)}

    def coletar(self) -> dict:
        orcamento = self.orcamento
        falhas = {}
        rejeitados = {}
        confirmados = 0
        for codigo in self._pendentes():
            if orcamento.encerrado():
                break
            erro = self._tentar(codigo, orcamento.obter)
            if erro is None:
                confirmados += 1
            elif isinstance(erro, b3.RejeicaoDefinitiva):
                rejeitados[str(codigo)] = _motivo(erro)
            else:
                falhas[str(codigo)] = _motivo(erro)
        resumo = {
            "confirmados_na_fila": confirmados,
            "requisicoes": orcamento.requisicoes,
            "rejeitados": rejeitados,
            "falhas": falhas,
        }
        rodada = {
            "inicio": self.inicio.isoformat(),
            "confirmados": confirmados,
            "rejeitados": len(rejeitados),
        }
        if rejeicao_em_massa(confirmados, len(rejeitados)):
            resumo["aviso"] = aviso_da_rodada(rodada)
        try:
            self._registrar_rodada(rodada)
        except OSError as erro:  # a coleta vale; só a saúde perde a rodada
            resumo["falha_registro_rodada"] = _motivo(erro)
        return resumo

    def _arquivo_de_rodadas(self) -> Path | None:
        """`<banco>.proventos.rodadas`, ao lado do banco; `None` para o banco em memória."""
        arquivo = self.conn.execute("PRAGMA database_list").fetchone()[2]
        return Path(arquivo + SUFIXO_RODADAS) if arquivo else None

    def _registrar_rodada(self, rodada: dict) -> None:
        arquivo = self._arquivo_de_rodadas()
        if arquivo is not None:
            with arquivo.open("a", encoding="utf-8") as saida:
                saida.write(json.dumps(rodada, ensure_ascii=False) + "\n")

    def rodadas_rejeitadas(self) -> list[dict]:
        """Rodadas das últimas 24 h até o início desta com rejeição em massa (D6).

        O arquivo é auxiliar e não derruba a saúde: sem leitura, nenhuma rodada; linha ilegível
        ou fora do formato (data sem fuso, contagem que não é inteiro não negativo) é ignorada.
        """
        arquivo = self._arquivo_de_rodadas()
        try:
            texto = arquivo.read_bytes().decode("utf-8", errors="replace") if arquivo else ""
        except OSError:
            return []
        rodadas = []
        for linha in texto.splitlines():
            try:
                rodada = json.loads(linha)
                inicio = datetime.fromisoformat(rodada["inicio"])
                contagens = (rodada["confirmados"], rodada["rejeitados"])
                if inicio.tzinfo is None or any(
                    type(n) is not int or n < 0 for n in contagens
                ):
                    continue
            except (ValueError, TypeError, KeyError, RecursionError):
                continue
            if rejeicao_em_massa(*contagens) and (
                self.inicio - JANELA_RODADAS < inicio <= self.inicio
            ):
                rodadas.append(rodada)
        return rodadas

    def cobertura(self, dia: date) -> tuple[int, int, str | None]:
        """Mede confirmações dos emissores atuais no calendário de São Paulo."""
        inicio, fim = _janela(dia)
        total, confirmados, ultima = self.conn.execute(
            "SELECT count(*), count(f.coleta) FILTER (WHERE julianday(f.coleta) >= julianday(?)), "
            "max(strftime('%Y-%m-%dT%H:%M:%fZ', f.coleta)) "
            "FROM json_each(?) u LEFT JOIN proventos_fila f "
            "ON f.cd_cvm = u.value AND julianday(f.coleta) < julianday(?)",
            (
                inicio,
                json.dumps(sorted(set(self.universo))),
                fim,
            ),
        ).fetchone()
        return confirmados, total, ultima

    def ultimas_respostas(self, codigos: Sequence[int]) -> tuple[str | None, str | None]:
        """Instantes da última confirmação e da última rejeição gravadas para `codigos`.

        Sem janela nem universo: só para saber se uma coleta trouxe resposta definitiva nova
        de um emissor fora do universo, como os da watchlist (BUG-4-107).
        """
        return self.conn.execute(
            "SELECT max(strftime('%Y-%m-%dT%H:%M:%fZ', f.coleta)), "
            "max(strftime('%Y-%m-%dT%H:%M:%fZ', f.rejeitado_em)) "
            "FROM json_each(?) u JOIN proventos_fila f ON f.cd_cvm = u.value",
            (json.dumps(sorted(set(codigos))),),
        ).fetchone()

    def rejeitados(self, dia: date) -> tuple[int, str | None]:
        """Emissores atuais com rejeição definitiva e sem confirmação na janela (D5).

        Devolve também o instante da última rejeição, com ou sem confirmação na janela.
        """
        inicio, fim = _janela(dia)
        return self.conn.execute(
            "SELECT count(*) FILTER (WHERE julianday(f.rejeitado_em) >= julianday(:inicio) "
            "AND NOT COALESCE(julianday(f.coleta) >= julianday(:inicio) "
            "AND julianday(f.coleta) < julianday(:fim), 0)), "
            "max(strftime('%Y-%m-%dT%H:%M:%fZ', f.rejeitado_em)) "
            "FROM json_each(:universo) u JOIN proventos_fila f "
            "ON f.cd_cvm = u.value AND julianday(f.rejeitado_em) < julianday(:fim)",
            {
                "inicio": inicio,
                "fim": fim,
                "universo": json.dumps(sorted(set(self.universo))),
            },
        ).fetchone()
