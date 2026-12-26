"""Contrato de resposta da API (Fase 7): campo ausente vem nulo, com o motivo ao lado."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel


class Execucao(BaseModel):
    dia: str
    estado: str


class Situacao(BaseModel):
    hoje: str
    ultimo_terminado: str | None
    idade_dias: int | None
    mais_recente: Execucao | None


class Dia(BaseModel):
    dia: str
    estado: str
    terminado: bool
    as_of: str | None
    inicio: str | None
    fim: str | None
    janela: str | None
    retroativo: bool
    versao_codigo: str | None


class DiaListado(Dia):
    ativos: dict[str, Any] | None
    motivo_ativos: str | None


class Fechamentos(BaseModel):
    situacao: Situacao
    fechamentos: list[DiaListado]


class Fechamento(Dia):
    situacao: Situacao
    contagens: dict[str, Any] | None
    motivo_contagens: str | None
    digest: dict[str, Any] | None
    motivo_digest: str | None
    aviso_digest: str | None


class LenteResumida(BaseModel):
    lente: str
    versao: str
    abstencao: str | None


SituacaoDoAtivo = Literal[
    "com_valor", "so_abstencoes", "sem_lentes", "falha", "nao_analisado"
]


class AtivoListado(BaseModel):
    ticker: str
    situacao: SituacaoDoAtivo
    motivo: str | None
    lentes: list[LenteResumida]


class Ativos(BaseModel):
    dia: str
    estado: str
    total: int
    ativos: list[AtivoListado]


class Registro(BaseModel):
    id: int
    dia: str
    lente: str
    versao: str
    tipo: Literal["original", "recalculo"]
    abstencao: str | None
    resultado: dict[str, Any] | None
    hash_resultado: str
    execucao_id: str
    proveniencia: dict[str, Any]


class Lente(Registro):
    recalculos: list[Registro]


class Ativo(BaseModel):
    ticker: str
    dia: str
    estado: str
    situacao: SituacaoDoAtivo
    motivo: str | None
    divergente: bool
    avisos: list[str] | None
    motivo_avisos: str | None
    lentes: list[Lente]


class Historico(BaseModel):
    ticker: str
    lente: str | None
    total: int
    registros: list[Registro]
