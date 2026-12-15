"""Checkpoint semanal, por código CVM, para a coleta de proventos da B3."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from sqlite3 import Connection
from time import monotonic
from typing import Any

from requests.exceptions import ReadTimeout

from sentinela.data.proventos_b3 import especie_do_isin
from sentinela.data.providers import b3_proventos as b3

# A pausa vigente de 2 s consome cerca de 10 min para 300 chamadas.
# Mais páginas ou respostas lentas deixam trabalho persistido para o dia seguinte.
LIMITE_REQUISICOES = 300
LIMITE_SEGUNDOS = 900
# Três cadastros consecutivos toleram duas falhas isoladas e limitam a espera
# de leitura nessa sequência a cerca de 90 s dos 900 s do ciclo.
LIMITE_TIMEOUTS_CADASTRO = 3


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
        relacao = b3.coletar(codigo, self.inicio, obter, relogio=self.relogio)
        return replace(relacao, coleta=relacao.obtida_em or relacao.coleta)

    def _gravar(self, codigo: int, relacao: b3.Relacao) -> None:
        b3.gravar_eventos(self.conn, relacao, codigo)
        b3.gravar_proventos(self.conn, relacao, codigo)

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
        raise ValueError(relacao.identidade or "código CVM divergente no GetDetail")
