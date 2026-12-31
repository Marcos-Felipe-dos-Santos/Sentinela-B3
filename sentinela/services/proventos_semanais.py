"""Fila de proventos da B3 (D1). O ciclo semanal anterior saiu do escopo em 18/12/2026."""

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from functools import cached_property
from pathlib import Path
from sqlite3 import Connection
from time import monotonic, perf_counter
from typing import Any
from zoneinfo import ZoneInfo

from requests.exceptions import HTTPError, ReadTimeout

from sentinela.data.proventos_b3 import conferir_emissor, especie_do_isin
from sentinela.data.providers import b3_proventos as b3

# A pausa vigente de 2 s consome cerca de 10 min para 300 chamadas.
# Mais páginas ou respostas lentas deixam trabalho persistido para o dia seguinte.
FUSO = ZoneInfo("America/Sao_Paulo")
DIAS_CONFIRMACAO = b3.DIAS_DA_COLETA
LIMITE_REQUISICOES = 300
LIMITE_SEGUNDOS = 900
# D11 de 18/12/2026: as coletas separadas (14h00 e 20h00) têm 1500 s; o fechamento, 900 s.
LIMITE_SEGUNDOS_COLETA = 1500
# D10 de 18/12/2026: três timeouts de leitura consecutivos do mesmo endpoint encerram a rodada;
# toleram duas falhas isoladas e limitam a espera numa sequência lenta.
LIMITE_TIMEOUTS_ENDPOINT = 3
# D6 de 17/12/2026 (noite): aviso quando mais de 80% das respostas definitivas de uma rodada
# forem rejeições. Cada `Fila.coletar` é uma rodada, gravada ao lado do banco; a saúde olha as
# rodadas das últimas 24 h. O cálculo da cobertura (D5) não muda.
LIMITE_REJEICAO_RODADA = 0.8
JANELA_RODADAS = timedelta(hours=24)
# D13 de 18/12/2026: esta rejeição só é definitiva com o complemento completo.
MOTIVO_COMPLEMENTO_VAZIO = "complemento sem proventos para conferir"
SUFIXO_RODADAS = ".proventos.rodadas"


def _aceita_pela_analise(relacao: b3.Relacao, acoes_por_unit: object = None) -> bool:
    """A identidade passa pelas exceções que a análise já aplica (F4B-07).

    Com o código CVM conferido: complemento completo e vazio (F4-D09) e espécie sem ISIN da
    companhia, que nenhum ticker analisável usa (F4-D06). O corte é o dia da coleta: o provento
    ainda fora da relação, anunciado ou com data com nesse dia ou depois, não decide (F4-D10).
    Com a composição documentada da unit, o provento dela confere pela soma (F4-D04). O motivo da regra de base continua
    gravado na coleta, e a análise refaz a conferência com o ISIN de cada ticker.
    """
    especies = {especie_do_isin(isin) for isin in relacao.isins} - {None}
    return bool(especies) and conferir_emissor(
        relacao.registros,
        relacao.dinheiro_complemento,
        relacao.isins,
        corte=datetime.fromisoformat(relacao.coleta).astimezone(FUSO).date(),
        acoes_por_unit=acoes_por_unit,
        especies_exigidas=especies,
        complemento_vazio_aceito=relacao.complemento_completo,
    ) is None


def _validar(relacao: b3.Relacao, acoes_por_unit: object = None) -> None:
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
    if (
        relacao.codigo_confere
        and not vazio_comprovado
        and (relacao.identidade or "").endswith(MOTIVO_COMPLEMENTO_VAZIO)
        and not relacao.complemento_completo
    ):
        raise ValueError("complemento da B3 incompleto: vazio sem a identificação do emissor")
    if not relacao.codigo_confere or (
        relacao.identidade is not None
        and not vazio_comprovado
        and not _aceita_pela_analise(relacao, acoes_por_unit)
    ):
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


def _resultado(erro: Exception) -> str:
    """Resultado de uma requisição que falhou (D12): timeout, HTTP, leiaute ou conexão."""
    if isinstance(erro, ReadTimeout):
        return "timeout"
    if isinstance(erro, HTTPError):
        return "http"
    if isinstance(erro, ValueError | TypeError):
        return "leiaute"
    return "conexao"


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
    # Timeouts de leitura consecutivos por endpoint (D10); outra resposta zera só o dele.
    timeouts: dict[str, int] = field(default_factory=dict)
    # D12: uma entrada por requisição, com o emissor em curso.
    emissor: int | None = None
    registro: list[dict] = field(default_factory=list)

    def esgotado(self) -> bool:
        return self.requisicoes >= self.limite or monotonic() >= self.prazo

    def encerrado(self) -> bool:
        return (
            any(n >= LIMITE_TIMEOUTS_ENDPOINT for n in self.timeouts.values())
            or self.esgotado()
        )

    def obter(self, url: str) -> tuple[Any, dict]:
        if self.esgotado():
            raise TimeoutError("orçamento de proventos esgotado")
        self.requisicoes += 1
        metodo = b3.endpoint(url)
        inicio = perf_counter()
        try:
            resposta = self.transporte(url)
        except ReadTimeout as erro:
            self._anotar(metodo, inicio, _resultado(erro))
            self.timeouts[metodo] = self.timeouts.get(metodo, 0) + 1
            raise
        except Exception as erro:
            self._anotar(metodo, inicio, _resultado(erro))
            self.timeouts[metodo] = 0
            raise
        self._anotar(metodo, inicio, "sucesso")
        self.timeouts[metodo] = 0
        return resposta

    def _anotar(self, metodo: str, inicio: float, resultado: str) -> None:
        """A duração (relógio próprio, fora do prazo) inclui a pausa do transporte."""
        self.registro.append(
            {
                "endpoint": metodo,
                "emissor": self.emissor,
                "duracao_s": round(perf_counter() - inicio, 3),
                "resultado": resultado,
            }
        )

    def recusar_leiaute(self, emissor: int) -> None:
        """A recusa de leiaute da coleta marca a última requisição do emissor (D12)."""
        ultima = self.registro[-1] if self.registro else {}
        if ultima.get("emissor") == emissor and ultima["resultado"] == "sucesso":
            ultima["resultado"] = "leiaute"


@dataclass
class Fila:
    conn: Connection
    universo: Sequence[int]
    inicio: datetime
    obter: Callable[[str], tuple[Any, dict]]
    limite_requisicoes: int = LIMITE_REQUISICOES
    limite_segundos: int = LIMITE_SEGUNDOS
    relogio: Callable[[], datetime] = lambda: datetime.now(UTC)
    # Composição da unit do emissor, do índice oficial, por código CVM (F4-D04).
    acoes_por_unit: Mapping[int, dict] = field(default_factory=dict)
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
            _validar(relacao, self.acoes_por_unit.get(codigo))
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

    def _tentar_no_orcamento(self, codigo: int) -> Exception | None:
        self.orcamento.emissor = codigo
        erro = self._tentar(codigo, self.orcamento.obter)
        if isinstance(erro, ValueError | TypeError) and not isinstance(
            erro, b3.RejeicaoDefinitiva
        ):
            self.orcamento.recusar_leiaute(codigo)
        return erro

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
            erro = self._tentar_no_orcamento(codigo)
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
            erro = self._tentar_no_orcamento(codigo)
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
            "requisicoes": orcamento.registro,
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
                # Só o que a D6 usa; o registro por requisição (D12) fica no arquivo.
                rodadas.append(
                    {"inicio": rodada["inicio"], "confirmados": contagens[0],
                     "rejeitados": contagens[1]}
                )  # fmt: skip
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
