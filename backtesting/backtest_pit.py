"""Backtest PIT educacional por lente (ficha aprovada, decisões41/42).

A aritmética de retorno é separada da obtenção dos insumos. Preços e proventos
posteriores à análise medem o resultado realizado; não entram na ordenação em D.
O caminho legado continua separado e indisponível, conforme a decisão11.
"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, datetime, time, timedelta
from numbers import Real
from pathlib import Path
from statistics import median
from typing import Any
from zoneinfo import ZoneInfo

from sentinela.data import proventos_b3
from sentinela.data.pit.serie_ajustada import (
    MOTIVO_OUTRA_ESPECIE,
    ajustar,
    evento_emite_mesmo_papel,
)
from sentinela.data.proventos_b3 import ESPECIE_UNIT, NATUREZAS, especie_do_isin

AVISO_EXPLORATORIO = "possível reapresentação posterior não observável"
# F4-D04 (ficha F4-D01b, D3): componente ausente abstém; o evento só na componente não some.
MOTIVO_UNIT_SEM_COMPONENTES = "provento da unit sem todas as componentes na relação"
MOTIVO_EVENTO_DE_COMPONENTE = "evento em ações de componente da unit sem reconciliação"
# BUG-4-46 (decisão do Marcos de 04/12/2026): evento da mesma espécie sob outro ISIN da companhia
# (raiz ligada, F4-D11) sem vínculo oficial com o ISIN do ticker na data ex.
MOTIVO_EVENTO_SOB_OUTRO_ISIN = (
    "evento em ações sob outro ISIN da mesma espécie sem vínculo oficial com o ISIN do ticker"
)
MOTIVO_UNIT_AMBIGUA = "provento da unit com mais de uma linha da mesma componente"
MOTIVO_CODIGO_CVM_SEM_VINCULO = (
    "código CVM do ativo sem vínculo do ticker no FCA até o último pregão do horizonte"
)
HORIZONTES = (12, 24, 36)


def _finito(valor: object) -> bool:
    try:
        return (
            isinstance(valor, Real)
            and not isinstance(valor, bool)
            and math.isfinite(valor)
        )
    except OverflowError:
        return False


METODO_SEM_LENTE = "analise"  # o registro da análise sem lente no banco


def formar_quintis(observacoes: Sequence[Mapping[str, Any]]) -> dict:
    """Ordenação aprovada: distância decrescente, código crescente, ceil(5i/n)."""
    validas, abstencoes = [], Counter()
    vistos = set()
    for obs in observacoes:
        ticker = obs["ticker"]
        if ticker in vistos:
            raise ValueError(f"ativo repetido no mesmo grupo: {ticker}")
        vistos.add(ticker)
        distancia = obs.get("distancia_ao_preco_pct")
        if obs.get("abstencao") or not _finito(distancia):
            abstencoes[obs.get("abstencao") or "distância ao preço indisponível"] += 1
        else:
            validas.append(obs)
    validas.sort(key=lambda o: (-o["distancia_ao_preco_pct"], o["ticker"]))
    n = len(validas)
    retornos = [o["retorno_total"] for o in validas if _finito(o.get("retorno_total"))]
    saida = {
        "quintis": {},
        "elegiveis": n,
        "abstencoes": dict(abstencoes),
        "mediana_retorno": median(retornos) if retornos else None,
        "motivo": "menos de 25 ativos elegíveis" if n < 25 else None,
        "empates_nos_cortes": 0,
    }
    if n < 25:
        return saida
    grupos = {q: [] for q in range(1, 6)}
    anterior = None
    for i, obs in enumerate(validas, 1):
        q = math.ceil(5 * i / n)
        grupos[q].append(obs["ticker"])
        if anterior is not None:
            q_anterior, distancia_anterior = anterior
            if q != q_anterior and obs["distancia_ao_preco_pct"] == distancia_anterior:
                saida["empates_nos_cortes"] += 1
        anterior = q, obs["distancia_ao_preco_pct"]
    saida["quintis"] = grupos
    return saida


def quintis_por_modo(observacoes: Sequence[Mapping[str, Any]]) -> dict:
    """Uma lente/data por chamada; estrito e exploratório nunca formam um grupo comum."""
    grupos = defaultdict(list)
    for obs in observacoes:
        modo = obs["modo"]
        if modo not in ("estrito", "exploratorio"):
            raise ValueError(f"modo histórico desconhecido: {modo}")
        grupos[modo].append(obs)
    return {
        modo: {
            **formar_quintis(grupo),
            "aviso": AVISO_EXPLORATORIO if modo == "exploratorio" else None,
        }
        for modo, grupo in sorted(grupos.items())
    }


def selecionar_horizonte(
    observacoes: Sequence[Mapping[str, Any]], horizonte: int, *, limite: date
) -> dict:
    """O mesmo corte por fim atende janela final e fronteira de calibração."""
    if horizonte not in HORIZONTES:
        raise ValueError("horizonte deve ser 12, 24 ou 36 meses")
    candidatas = [o for o in observacoes if o["horizonte"] == horizonte]
    completas = [dict(o) for o in candidatas if o["fim"] <= limite]
    return {"observacoes": completas, "incompletas": len(candidatas) - len(completas)}


def fronteira_calibracao(datas: Sequence[date]) -> date | None:
    """Só recebe datas em que a lente formou quintis; fronteira ceil(n/2), inclusiva."""
    ordenadas = sorted(set(datas))
    return ordenadas[math.ceil(len(ordenadas) / 2) - 1] if ordenadas else None


def _abstencao(motivo: str) -> dict:
    return {
        "retorno": None,
        "abstencao": motivo,
        "suspensao": False,
        "deslistada": False,
    }


def _preco_mantido(
    precos: Sequence[tuple[date, float]], alvo: date, eventos: Sequence[Mapping]
) -> tuple[float | None, str | None]:
    """Conserva o último preço na base posterior aos eventos, sem criar riqueza."""
    anteriores = [(dia, valor) for dia, valor in precos if dia < alvo]
    if not anteriores:
        return None, f"sem preço para manter em {alvo}"
    dia, bruto = anteriores[-1]
    registro = ajustar([(dia, bruto), (alvo, bruto)], eventos)[0]
    valor = registro.get("ajustado")
    if not _finito(valor) or valor <= 0:
        return None, registro.get("motivo") or "preço mantido não representável"
    return valor, None


def retorno_total(
    precos: Mapping[date, float],
    proventos: Sequence[Mapping[str, Any]] = (),
    eventos: Sequence[Mapping[str, Any]] = (),
    *,
    inicio: date,
    fim: date,
    deslistagem: date | None = None,
    suspensao_confirmada: bool = False,
    cdi: Mapping[date, float] | None = None,
    pregoes: Sequence[date] | None = None,
) -> dict:
    """Retorno bruto entre fechamentos, caixa reinvestido em (D,T] na mesma base.

    Insumos de mercado já identificados: proventos por ação da data ex; eventos
    reconciliados do papel. CDI em % ao dia (SGS12), fator DI em [L,T).
    Sem preço inicial ou dado necessário, abstenção; nunca cotação padrão favorável.
    Calendário explícito demonstra a cobertura para preço mantido e CDI faltante.
    """
    if inicio > fim:
        return _abstencao("intervalo de retorno invertido")
    if inicio not in precos:
        return _abstencao("fechamento de entrada indisponível")
    if deslistagem is not None and deslistagem > fim:
        deslistagem = None
    limite = min(deslistagem, fim) if deslistagem is not None else fim
    if limite < inicio:
        return _abstencao("último pregão negociado anterior à entrada")
    dentro = sorted((dia, p) for dia, p in precos.items() if inicio <= dia <= limite)
    if any(not _finito(p) or p <= 0 for _, p in dentro):
        return _abstencao("preço não positivo ou não finito no intervalo")
    if deslistagem is not None:
        # A data formal pode não ter negócio; caixa começa no último fechamento.
        limite = dentro[-1][0]
    suspensao = deslistagem is None and fim not in precos
    if suspensao:
        if not suspensao_confirmada:
            return _abstencao("estado terminal sem prova de suspensão ou deslistagem")
        if pregoes is None or fim not in pregoes:
            return _abstencao("cobertura do pregão final indisponível")
        mantido, motivo = _preco_mantido(dentro, fim, eventos)
        if motivo:
            return _abstencao(motivo)
        dentro.append((fim, mantido))
    serie = ajustar(dentro, eventos)
    for o in serie:
        if not _finito(o.get("ajustado")) or o["ajustado"] <= 0:
            return _abstencao(
                o.get("motivo") or "preço ajustado não representável no intervalo"
            )
    por_dia = {date.fromisoformat(o["data"]): o for o in serie}
    reinvestimento = 1.0
    caixas = defaultdict(list)
    for prov in proventos:
        ex = prov["data_ex"]
        if not inicio < ex <= limite:
            continue
        valor = prov.get("valor")
        if not _finito(valor) or valor < 0:
            return _abstencao("provento bruto inválido no intervalo")
        caixas[ex].append(valor)
    # Todos os direitos da mesma ex pertencem à quantidade anterior ao fechamento.
    for ex, parcelas in sorted(caixas.items()):
        valor = sum(parcelas)
        if not _finito(valor):
            return _abstencao("soma dos proventos não representável")
        if ex not in por_dia:
            if pregoes is None or ex not in pregoes:
                return _abstencao(f"fechamento da data ex indisponível: {ex}")
            bruto, motivo = _preco_mantido(dentro, ex, eventos)
            if motivo:
                return _abstencao(motivo)
            ajustada_ex = ajustar(sorted([*dentro, (ex, bruto)]), eventos)
            registro_ex = next(o for o in ajustada_ex if o["data"] == ex.isoformat())
            if registro_ex.get("ajustado") is None:
                return _abstencao(registro_ex["motivo"])
        else:
            registro_ex = por_dia[ex]
        # O provento é por ação da data com: o evento da mesma ex entra na base (F4B-08).
        vespera = ex - timedelta(days=1)
        base = ajustar(
            sorted({inicio: 1.0, vespera: 1.0, dentro[-1][0]: 1.0}.items()), eventos
        )
        fator_com = next(
            o["fator"] for o in base if o["data"] == vespera.isoformat()
        )
        ajustado = valor / fator_com
        reinvestimento *= 1 + ajustado / registro_ex["ajustado"]
    fator_caixa = 1.0
    if deslistagem is not None and limite < fim:
        if pregoes is None or limite not in pregoes or fim not in pregoes:
            return _abstencao("calendário do CDI indisponível no horizonte")
        taxas = cdi or {}
        for dia in sorted({p for p in pregoes if limite <= p < fim}):
            if dia not in taxas:
                return _abstencao(f"CDI indisponível no pregão {dia}")
        # A SGS12 também remunera dias bancários sem pregão na B3 (Fator DI).
        for dia, taxa in sorted(taxas.items()):
            if not limite <= dia < fim:
                continue
            if not _finito(taxa) or taxa <= -100:
                return _abstencao(f"CDI indisponível no dia {dia}")
            fator_caixa *= 1 + taxa / 100
    retorno = (
        serie[-1]["ajustado"] / serie[0]["ajustado"] * reinvestimento * fator_caixa - 1
    )
    if not math.isfinite(retorno):
        return _abstencao("retorno não finito")
    return {
        "retorno": retorno,
        "abstencao": None,
        "suspensao": suspensao,
        "deslistada": deslistagem is not None,
    }


class BacktestPIT:
    """Orquestra dados históricos, lentes, retornos e relatório sem usar o legado."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        cadastro,
        *,
        hoje: date,
        cache_dir: str | Path,
    ) -> None:
        self.conn = conn
        self.cadastro = cadastro
        self.hoje = hoje
        self.cache_dir = Path(cache_dir)
        self._fca_tickers: dict[date, dict[tuple[str, str], tuple[str, dict]]] = {}
        self._motivos_cancelamento = None
        self._codigos_fca: dict[tuple[str, str, date], set[str]] = {}
        self._fca_cnpjs: dict[date, dict[str, list[tuple[str, str]]]] = {}
        self._fca_referencias: dict[date, dict] = {}
        self._fca_ultimas_versoes: dict[date, dict] = {}

    def executar(
        self,
        datas: Sequence[date],
        *,
        horizontes: Sequence[int] = HORIZONTES,
        modo: str = "estrito",
    ) -> dict:
        """As análises do mesmo D dividem a remontagem da CVM (F3-8e); o banco não muda nelas."""
        from sentinela.services import historico

        with historico.remontagens_compartilhadas():
            return self._executar(datas, horizontes=horizontes, modo=modo)

    def _executar(
        self,
        datas: Sequence[date],
        *,
        horizontes: Sequence[int],
        modo: str,
    ) -> dict:
        from config import MACRO
        from fii_engine import FIIEngine
        from sentinela.data.pit import leitura
        from sentinela.data.providers import b3_indices, b3_proventos
        from sentinela.data.referencia import universo
        from sentinela.data.store import resultados
        from sentinela.services import historico
        from sentinela.services.analyze_asset import AnalysisService
        from technical_engine import TechnicalEngine
        from valuation_engine import ValuationEngine

        if modo not in leitura.MODOS:
            raise ValueError(f"modo histórico desconhecido: {modo!r}")
        if not datas or any(
            not isinstance(d, date) or isinstance(d, datetime) for d in datas
        ):
            raise ValueError("datas deve conter datas locais de análise")
        if any(h not in HORIZONTES for h in horizontes):
            raise ValueError("horizontes deve conter 12, 24 ou 36 meses")

        fuso = ZoneInfo("America/Sao_Paulo")
        fontes, observacoes, incompletas = [], [], Counter()
        sem_lentes = []  # análise sem lente: por data e motivo, fora das lentes (BUG-3-56)
        classes_por_lente = defaultdict(set)  # a quem cada lente se aplica (BUG-3-62)
        datas_pregao = [
            date.fromisoformat(linha[0])
            for linha in self.conn.execute(
                "SELECT DISTINCT data FROM precos WHERE tipo_mercado = ? ORDER BY data",
                ("010",),
            )
        ]
        benchmarks = {
            serie: b3_indices.benchmarks_ate(self.conn, serie, date.max)
            for serie in ("IBOV", "CDI")
        }
        for dia in sorted(set(datas)):
            if dia >= self.hoje:
                raise ValueError("data de análise precisa ser anterior a hoje")
            if dia not in datas_pregao:
                raise ValueError(f"D precisa ser pregão carregado: {dia}")
            as_of = datetime.combine(dia, time.max, tzinfo=fuso)
            elegibilidade = universo.universo_backtest(
                self.conn,
                dia,
                self.cadastro,
                presenca_min=MACRO.LIQUIDEZ_PRESENCA_MIN,
                volume_acoes_min=MACRO.LIQUIDEZ_VOLUME_ACOES_MIN,
                volume_fii_min=MACRO.LIQUIDEZ_VOLUME_FII_MIN,
            )
            ativos = elegibilidade["elegiveis"]
            fontes.append({"D": dia.isoformat(), "universo": elegibilidade})
            servico = AnalysisService(
                None,
                ValuationEngine(),
                FIIEngine(),
                TechnicalEngine(),
                hoje=self.hoje,
                conexao_resultados=self.conn,
                motor_historico=lambda instante: historico.MotorHistorico(
                    self.conn,
                    instante,
                    self.cache_dir / instante.astimezone(fuso).date().isoformat(),
                    self.cadastro,
                    modo=modo,
                ),
            )
            for ativo in ativos:
                ticker = ativo["ticker"]
                resultado = servico.analisar(ticker, as_of, use_ai=False)
                registros = resultados.buscar(self.conn, ticker, as_of=as_of)
                atuais = [
                    r for r in registros if r.execucao_id == resultado.execucao_id
                ]
                # o serviço grava a análise sem lente como `metodo="analise"`, com o motivo
                # (`AnalysisService._gravar_resultados`): não é lente (BUG-3-56)
                sem_lente = [r for r in atuais if r.metodo == METODO_SEM_LENTE]
                lentes = {
                    registro.metodo: (
                        registro.resultado
                        if registro.resultado is not None
                        else {
                            "versao": registro.versao,
                            "abstencao": registro.motivo_abstencao,
                        }
                    )
                    for registro in atuais
                    if registro.metodo != METODO_SEM_LENTE
                }
                dados_analise = dict(resultado.raw)
                dados_analise.pop("historico", None)
                dados_analise.pop("fontes", None)
                dados_analise = self._sem_proveniencia_instavel(dados_analise)
                hashes_fontes_pit = self._hashes_fontes_pit(
                    resultado.raw.get("cnpj"), dia
                )
                fontes.append(
                    {
                        "tipo": "analise_por_as_of",
                        "ticker": ticker,
                        "D": dia.isoformat(),
                        "dados": dados_analise,
                        "hashes_fontes_pit": hashes_fontes_pit,
                        "hashes_resultado_lente": sorted(
                            (
                                r.metodo,
                                r.versao,
                                self._hash(self._sem_proveniencia_instavel(r.resultado))
                                if r.resultado is not None
                                else self._hash({"abstencao": r.motivo_abstencao}),
                            )
                            for r in atuais
                        ),
                    }
                )
                preco_lente = resultado.raw.get("preco_atual")
                if not lentes:
                    motivo = next(
                        (r.motivo_abstencao for r in sem_lente if r.motivo_abstencao),
                        resultado.error or "análise sem lentes",
                    )
                    sem_lentes.append(
                        {
                            "ticker": ticker,
                            "D": dia.isoformat(),
                            "classe": ativo.get("classe"),
                            "motivo": motivo,
                            # horizontes completos em D: a cobertura da lente os conta
                            "horizontes": [
                                h
                                for h in horizontes
                                if self._fim_horizonte(dia, h, datas_pregao)[0]
                                is not None
                            ],
                        }
                    )
                    continue
                for nome in lentes:
                    classes_por_lente[nome].add(ativo.get("classe"))
                for horizonte in horizontes:
                    fim, motivo_fim = self._fim_horizonte(dia, horizonte, datas_pregao)
                    if fim is None:
                        incompletas[horizonte] += len(lentes)
                        continue
                    retorno, entrada, retorno_ibov, retorno_cdi, evidencias = (
                        self._retornos(
                            ticker,
                            ativo.get("cnpj"),
                            dia,
                            fim,
                            datas_pregao,
                            benchmarks,
                            b3_proventos,
                        )
                    )
                    fontes.append(evidencias)
                    for nome, lente in sorted(lentes.items()):
                        valor = lente.get("valor")
                        abstencao = lente.get("abstencao")
                        distancia = lente.get("distancia_ao_preco_pct")
                        if abstencao is None and (not _finito(valor) or valor <= 0):
                            abstencao = "lente sem valor finito e positivo"
                        abstencao_retorno = retorno.get("abstencao")
                        observacoes.append(
                            {
                                "ticker": ticker,
                                "lente": nome,
                                "versao": lente.get("versao"),
                                "D": dia.isoformat(),
                                "fim": fim.isoformat(),
                                "horizonte": horizonte,
                                "modo": modo,
                                "preco_lente": preco_lente,
                                "preco_entrada": entrada,
                                "valor": valor if not abstencao else None,
                                "distancia_ao_preco_pct": distancia
                                if not abstencao
                                else None,
                                "abstencao": abstencao or motivo_fim,
                                "retorno_total": retorno.get("retorno"),
                                "abstencao_retorno": abstencao_retorno,
                                "retorno_ibov": retorno_ibov,
                                "retorno_cdi": retorno_cdi,
                                "suspensao": retorno.get("suspensao", False),
                                "deslistada": retorno.get("deslistada", False),
                                "motivo_deslistagem": evidencias["estado_terminal"].get(
                                    "motivo_deslistagem"
                                ),
                            }
                        )

        grupos = self._grupos(observacoes)
        resumo = self._resumir(
            observacoes, grupos, incompletas, sem_lentes, classes_por_lente
        )
        por_data = defaultdict(Counter)
        for item in sem_lentes:
            por_data[item["D"]][item["motivo"]] += 1
        resumo["abstencoes_antes_das_lentes"] = {
            dia: dict(motivos) for dia, motivos in sorted(por_data.items())
        }
        hash_insumos = self._hash(fontes)
        sem_hash = {
            "observacoes": observacoes,
            "sem_lentes": sem_lentes,
            "grupos": grupos,
            "resumo": resumo,
        }
        hash_resultado = self._hash(sem_hash)
        return {
            "hash_insumos": hash_insumos,
            "hash_resultado": hash_resultado,
            "observacoes": observacoes,
            "sem_lentes": sem_lentes,
            "grupos": grupos,
            "resumo": resumo,
        }

    @staticmethod
    def _fim_horizonte(dia: date, horizonte: int, datas: Sequence[date]):
        indice = dia.year * 12 + dia.month - 1 + horizonte
        ano, mes = divmod(indice, 12)
        mes += 1
        candidatos = [d for d in datas if d.year == ano and d.month == mes]
        if not candidatos:
            return None, "horizonte sem pregão final carregado"
        # Ficha §8: o mês só fecha com pregão observado depois dele (pendência F3-7a).
        if not any((d.year, d.month) > (ano, mes) for d in datas):
            return None, "horizonte sem mês final fechado"
        return max(candidatos), None

    def _retornos(
        self,
        ticker,
        cnpj,
        inicio,
        fim,
        datas,
        benchmarks,
        b3_proventos,
    ):
        linhas = self.conn.execute(
            "SELECT data, fechamento_centavos, fator_cotacao FROM precos "
            "WHERE codigo_negociacao = ? AND tipo_mercado = ? AND data >= ? AND data <= ? "
            "ORDER BY data",
            (ticker, "010", inicio.isoformat(), fim.isoformat()),
        ).fetchall()
        precos = {
            date.fromisoformat(d): fechamento / 100 / fator
            for d, fechamento, fator in linhas
        }
        ativo_linha = self.conn.execute(
            "SELECT isin FROM precos WHERE codigo_negociacao = ? AND tipo_mercado = ? "
            "AND data < ? ORDER BY data DESC LIMIT 1",
            (ticker, "010", inicio.isoformat()),
        ).fetchone()
        isin = ativo_linha[0] if ativo_linha else None
        if not precos or inicio not in precos:
            retorno = _abstencao("fechamento de entrada indisponível")
            # Sem entrada não há horizonte a classificar; a deslistagem fica sem efeito.
            estado = {
                "deslistagem": None,
                "suspensao_confirmada": False,
                "motivo_deslistagem": None,
            }
            evidencia = {"ticker": ticker, "precos": linhas, "estado_terminal": estado}
            return retorno, None, None, None, evidencia
        estado = self._estado_terminal(cnpj, ticker, fim, fim in precos)
        encerrada = estado["deslistagem"] is not None and estado["deslistagem"] <= fim
        fim_ativo = (
            max((d for d in precos if d <= estado["deslistagem"]), default=inicio)
            if encerrada
            else fim
        )
        # Data com no último negócio (ou em T) só pode ter data ex depois dele, fora do
        # horizonte (D, T] da ficha (BUG-3-54).
        corte_com = fim_ativo

        emissor = ticker[:4]
        especie_esperada = (
            especie_do_isin(isin) if isinstance(isin, str) and len(isin) == 12 else None
        )
        # F4-D04 (ficha F4-D01b, D3): a unit soma os proventos das ações componentes da
        # composição documentada no FCA até T, cada uma uma vez (a linha UNT é outra
        # representação da mesma distribuição e não entra na soma).
        composicao, fca_composicao = (
            self._composicao_unit(cnpj, ticker, fim)
            if especie_esperada == ESPECIE_UNIT
            else (None, None)
        )
        codigo_cvm = self._codigo_cvm(cnpj, ticker, inicio, fim_ativo)
        relacao = (
            {"abstencao": MOTIVO_CODIGO_CVM_SEM_VINCULO}
            if codigo_cvm is None
            else b3_proventos.proventos_ate(
                self.conn,
                emissor,
                date.fromordinal(fim.toordinal() + 1),
                por_publicacao=True,
                ticker=ticker,  # decisão 43: o ISIN do ticker no pregão na identidade
                cd_cvm=codigo_cvm,
                acoes_por_unit=composicao,
                cnpj=cnpj,  # decisão 54: coleta sob a raiz nova pelo código CVM e pelo CNPJ
            )
        )
        proventos = []
        motivo = relacao.get("abstencao")
        componentes = (
            proventos_b3._componentes(None, True, composicao)
            if especie_esperada == ESPECIE_UNIT
            else {especie_esperada: 1}
        )
        if motivo is None and isinstance(componentes, proventos_b3.Abstencao):
            motivo = componentes.motivo
        if motivo is None:
            # Sem registros nem ISIN não há provento a associar; os eventos
            # continuam exigindo sua própria prova abaixo (BUG-3-33).
            if especie_esperada is None and (isin is not None or relacao["proventos"]):
                motivo = "espécie do ticker não mapeada para proventos brutos"
            else:
                unidades, presentes = set(), defaultdict(list)
                for item in relacao["proventos"]:
                    quantidade = componentes.get(item.get("especie"))
                    if quantidade is None:
                        if item.get("especie") == ESPECIE_UNIT == especie_esperada:
                            unidades.add((item.get("data_ex"), item.get("natureza")))
                        continue
                    try:
                        valor = float(
                            item["valor_bruto"].replace(".", "").replace(",", ".")
                        )
                        cotado = float(
                            item["cotado_por"].replace(".", "").replace(",", ".")
                        )
                        ex = date.fromisoformat(item["data_ex"])
                    except (AttributeError, KeyError, TypeError, ValueError):
                        motivo = "provento sem valor, unidade ou data ex demonstrados"
                        break
                    # BUG-4-37: lote e valor finitos (lote infinito zeraria a parcela)
                    if not (math.isfinite(cotado) and math.isfinite(valor)) or (
                        cotado <= 0 or valor < 0
                    ):
                        motivo = "provento bruto ou unidade inválidos"
                        break
                    if inicio < ex <= fim_ativo:
                        if item.get("natureza") not in NATUREZAS:
                            motivo = "natureza de provento não prevista na ficha"
                            break
                        proventos.append(
                            {"data_ex": ex, "valor": quantidade * valor / cotado}
                        )
                        presentes[(item["data_ex"], item["natureza"])].append(
                            item["especie"]
                        )
                if motivo is None and especie_esperada == ESPECIE_UNIT:
                    # BUG-4-32 (ficha F4-D01b, D3): cada distribuição da unit no horizonte
                    # (data ex e natureza), com linha UNT ou só com componentes, entra só com
                    # todas as componentes elegíveis em T e uma linha por componente.
                    grupos = [presentes[g] for g in presentes] + [
                        presentes[(ex, natureza)]
                        for ex, natureza in unidades
                        if inicio < date.fromisoformat(ex) <= fim_ativo
                    ]
                    if any(len(set(g)) < len(g) for g in grupos):
                        motivo = MOTIVO_UNIT_AMBIGUA
                    elif any(set(g) != set(componentes) for g in grupos):
                        motivo = MOTIVO_UNIT_SEM_COMPONENTES
                for item in relacao.get("sem_prova", []):
                    especie_declarada = str(item.get("especie") or "").strip()
                    if especie_esperada is not None and especie_declarada not in (
                        "",
                        especie_esperada,
                        *componentes,
                    ):
                        continue
                    data_com = item.get("data_com")
                    try:
                        data_com = date.fromisoformat(data_com) if data_com else None
                    except ValueError:
                        data_com = None
                    if data_com is None or inicio <= data_com < corte_com:
                        motivo = "relação de proventos contém registros sem prova no horizonte"
                        break
        if motivo:
            retorno = _abstencao(motivo)
        else:
            eventos_lidos = b3_proventos.eventos_ate(
                self.conn,
                emissor,
                date.fromordinal(fim.toordinal() + 1),
                cd_cvm=codigo_cvm,
                cnpj=cnpj,  # decisão 54: os eventos da mesma raiz ligada da relação
            )
            eventos, motivo_evento = [], None

            def da_componente(evento: dict) -> bool:
                """Evento no ISIN de uma componente da unit, da mesma raiz (F4-D04), declarado
                pelo emissor do ativo (BUG-4-35: o código CVM da coleta do evento; BUG-4-41:
                entre os códigos que declararam o mesmo evento)."""
                isin_evento = str(evento.get("isin") or "").strip()
                return (
                    especie_esperada == ESPECIE_UNIT
                    and isin_evento[2:6] == isin[2:6]
                    and especie_do_isin(isin_evento) in componentes
                    and str(codigo_cvm).lstrip("0")
                    in evento.get("cd_cvms", [evento.get("cd_cvm")])
                )

            def sob_outro_isin(evento: dict) -> bool:
                """Mesma espécie do ticker sob outro ISIN (BUG-4-46, decisão do Marcos de
                04/12/2026): sem vínculo oficial entre os ISINs, não é descartado em silêncio."""
                outro = str(evento.get("isin") or "").strip()
                especie = especie_do_isin(outro) if len(outro) == 12 else None
                # BUG-4-49 (decisão (c) do Marcos de 04/12/2026; auditoria Codex 9): o evento
                # só é de outro emissor com a exclusividade demonstrada: declarantes presentes,
                # todos legíveis e nenhum da companhia; ausente, vazio ou indeterminado abstém
                brutos = (
                    evento["cd_cvms"] if "cd_cvms" in evento else [evento.get("cd_cvm")]
                )
                declarantes = (
                    ["" if c is None else str(c).strip().lstrip("0") for c in brutos]
                    if isinstance(brutos, (list, tuple))
                    else [""]  # lista malformada: não demonstra exclusividade
                )
                so_de_outro = (
                    codigo_cvm is not None
                    and bool(declarantes)
                    and all(declarantes)
                    and not evento.get("declarante_indeterminado")
                    and str(codigo_cvm).strip().lstrip("0") not in declarantes
                )
                return (
                    isin is not None
                    and outro != isin
                    and especie is not None
                    and especie == especie_do_isin(isin)
                    and not so_de_outro
                )

            for evento in eventos_lidos["sem_prova"]:
                isin_declarado = str(evento.get("isin") or "").strip()
                if (
                    isin is not None
                    and isin_declarado not in ("", isin)
                    and not da_componente(evento)
                    and not sob_outro_isin(evento)
                ):
                    continue
                try:
                    data_com = date.fromisoformat(evento["data_com"])
                except (KeyError, TypeError, ValueError):
                    data_com = None
                if data_com is None or inicio <= data_com < corte_com:
                    motivo_evento = "evento em ações sem prova no horizonte"
                    break
            for evento in eventos_lidos["eventos"]:
                ex = evento.get("data_ex")
                if ex is None:
                    isin_declarado = str(evento.get("isin") or "").strip()
                    if (
                        isin is not None
                        and isin_declarado not in ("", isin)
                        and not da_componente(evento)
                        and not sob_outro_isin(evento)
                    ):
                        continue
                    try:
                        data_com = date.fromisoformat(evento["data_com"])
                    except (KeyError, TypeError, ValueError):
                        data_com = None
                    if data_com is not None and inicio <= data_com < corte_com:
                        motivo_evento = (
                            evento.get("motivo_data_ex")
                            or "evento em ações sem data ex demonstrada no horizonte"
                        )
                        break
                    continue
                data_ex = date.fromisoformat(ex)
                if not inicio < data_ex <= fim_ativo:
                    continue
                if isin is None:
                    # sem o ISIN do ticker, o evento do emissor pode ser do papel
                    motivo_evento = (
                        "ISIN do ticker não demonstrado para associar eventos em ações"
                    )
                    break
                if evento.get("isin") != isin:
                    if da_componente(evento):
                        motivo_evento = MOTIVO_EVENTO_DE_COMPONENTE
                        break
                    if sob_outro_isin(evento):
                        # a mesma espécie sob outro ISIN não é descartada em silêncio
                        motivo_evento = MOTIVO_EVENTO_SOB_OUTRO_ISIN
                        break
                    if evento.get("isin") is None:
                        motivo_evento = (
                            "evento em ações sem ISIN para associar ao ticker"
                        )
                    continue
                if evento.get("fator") is None or evento.get("motivo_sem_fator"):
                    motivo_evento = (
                        evento.get("motivo_sem_fator") or "fator do evento ausente"
                    )
                    break
                if not evento_emite_mesmo_papel(evento, isin):
                    motivo_evento = MOTIVO_OUTRA_ESPECIE
                    break
                eventos.append(
                    {
                        "data_com": date.fromisoformat(evento["data_com"]),
                        "data_ex": data_ex,
                        "fator": evento["fator"],
                    }
                )
            if motivo_evento:
                retorno = _abstencao(motivo_evento)
            else:
                taxas = {
                    date.fromisoformat(item["data"]): item["valor"]
                    for item in benchmarks["CDI"]
                    if inicio <= date.fromisoformat(item["data"]) < fim
                }
                retorno = retorno_total(
                    precos,
                    proventos,
                    eventos,
                    inicio=inicio,
                    fim=fim,
                    deslistagem=estado["deslistagem"],
                    suspensao_confirmada=estado["suspensao_confirmada"],
                    cdi=taxas,
                    pregoes=datas,
                )
        serie_ibov = {r["data"]: r["valor"] for r in benchmarks["IBOV"]}
        retorno_ibov = (
            serie_ibov[fim.isoformat()] / serie_ibov[inicio.isoformat()] - 1
            if inicio.isoformat() in serie_ibov and fim.isoformat() in serie_ibov
            else None
        )
        taxas = [
            r["valor"]
            for r in benchmarks["CDI"]
            if inicio.isoformat() <= r["data"] < fim.isoformat()
        ]
        dias = [
            r["data"]
            for r in benchmarks["CDI"]
            if inicio.isoformat() <= r["data"] < fim.isoformat()
        ]
        preg_b3 = {d.isoformat() for d in datas if inicio <= d < fim}
        retorno_cdi = None
        if preg_b3.issubset(set(dias)) and len(dias) == len(set(dias)):
            retorno_cdi = math.prod(1 + taxa / 100 for taxa in taxas) - 1
        evidencia = {
            "ticker": ticker,
            "precos": linhas,
            "proventos": relacao,
            "eventos": eventos_lidos if motivo is None else [],
            "ibov": [
                r
                for r in benchmarks["IBOV"]
                if r["data"] in (inicio.isoformat(), fim.isoformat())
            ],
            "cdi": [
                r
                for r in benchmarks["CDI"]
                if inicio.isoformat() <= r["data"] < fim.isoformat()
            ],
            "isin": isin,
            "codigo_cvm": codigo_cvm,
            "fca_composicao": fca_composicao,
            "motivo": motivo,
            "estado_terminal": estado,
        }
        return retorno, precos.get(inicio), retorno_ibov, retorno_cdi, evidencia

    def _linha_fca(self, cnpj, ticker, fim):
        """(referência, linha `valor_mobiliario`) do FCA mais recente entregue até T."""
        from sentinela.data.referencia import universo

        if fim not in self._fca_tickers:
            # O leitor usa corte exclusivo; inclui as entregas do próprio dia T.
            corte = date.fromordinal(fim.toordinal() + 1).isoformat()
            referencias = universo._fca_por_referencia(self.conn, corte)
            por_ticker: dict[tuple[str, str], tuple[str, dict]] = {}
            for (cnpj_linha, referencia), linhas in referencias.items():
                for linha in linhas or ():
                    codigo = (linha.get("Codigo_Negociacao") or "").strip().upper()
                    if not codigo:
                        continue
                    chave = (cnpj_linha, codigo)
                    anterior = por_ticker.get(chave)
                    if anterior is None or referencia > anterior[0]:
                        por_ticker[chave] = (referencia, linha)
            self._fca_tickers[fim] = por_ticker
        return self._fca_tickers[fim].get((cnpj, ticker.upper()))

    def _composicao_unit(self, cnpj, ticker, fim):
        """BUG-4-34 e BUG-4-40 (ficha F4-D01b, D3): composição da unit pelo FCA vigente em T.

        Vale a última versão entregue até T (inclusive) da referência mais nova do CNPJ. Se essa
        versão está sem valores mobiliários guardados (mesmo com uma versão anterior guardada),
        se a referência omite o ticker ou se o traz com composições diferentes, `(None, None)`:
        sem recuar para uma versão ou referência superada (decisão do Marcos de 03/12/2026).
        Devolve a composição e o FCA usado (CNPJ, referência, versão e entrega), que vai para a
        evidência do retorno.
        """
        from sentinela.data.referencia import montagem, universo

        if not cnpj:
            return None, None
        if fim not in self._fca_referencias:
            corte = date.fromordinal(fim.toordinal() + 1).isoformat()
            self._fca_referencias[fim] = universo._fca_por_referencia(self.conn, corte)
            self._fca_ultimas_versoes[fim] = self._ultimas_versoes_fca(corte)
        do_cnpj = sorted(
            (referencia, linhas)
            for (cnpj_linha, referencia), linhas in self._fca_referencias[fim].items()
            if cnpj_linha == cnpj
        )
        if not do_cnpj:
            return None, None
        referencia, todas = do_cnpj[-1]
        linhas = [
            linha
            for linha in todas or ()
            if (linha.get("Codigo_Negociacao") or "").strip().upper() == ticker.upper()
        ]
        if not linhas:
            return None, None
        if (
            len({(linha.get("Composicao_BDR_Unit") or "").strip() for linha in linhas})
            != 1
        ):
            return None, None
        versao = int(linhas[0].get("Versao"))
        if versao != self._fca_ultimas_versoes[fim].get((cnpj, referencia)):
            return None, None
        entrega = self.conn.execute(
            "SELECT dt_receb FROM fca_entregas WHERE cnpj = ? AND dt_refer = ? "
            "AND versao = ?",
            (cnpj, referencia, versao),
        ).fetchone()
        fca = {
            "cnpj": cnpj,
            "referencia": referencia,
            "versao": versao,
            "entrega": entrega[0] if entrega else None,
        }
        return (
            montagem.parsear_acoes_por_unit(linhas[0].get("Composicao_BDR_Unit")),
            fca,
        )

    def _ultimas_versoes_fca(self, corte):
        """(CNPJ, referência) → maior versão do FCA entregue antes do corte, com a DD-58."""
        from sentinela.data.referencia import universo

        em_duvida = universo._fca_entregue_depois(self.conn, corte)
        ultimas: dict[tuple[str, str], int] = {}
        for cnpj, referencia, versao in self.conn.execute(
            "SELECT cnpj, dt_refer, versao FROM fca_entregas WHERE dt_receb < ?",
            (corte,),
        ):
            if (cnpj, referencia, versao) not in em_duvida:
                ultimas[(cnpj, referencia)] = max(
                    versao, ultimas.get((cnpj, referencia), versao)
                )
        return ultimas

    def _codigo_cvm(self, cnpj, ticker, inicio, fim_ativo):
        """BUG-4-33 (ficha F4-D01b): código CVM do ativo pelo FCA no último pregão até T.

        O vínculo ticker → CNPJ é a referência mais nova do FCA que traz o ticker para o CNPJ,
        entregue até o último pregão do ativo no horizonte (`fim_ativo`: T, ou o último negócio
        da deslistada); o código é o declarado nessa entrega (`fca_entregas`). O mesmo vínculo
        antes de D precisa dar o mesmo código. Sem vínculo, com código diferente na entrada, com
        versões da referência em conflito ou com o ticker numa referência igual ou mais nova de
        outro CNPJ (raiz reutilizada), `None`: o retorno abstém, sem ler os proventos.
        """
        if not cnpj:
            return None
        codigos = {
            self._codigo_no_fca(cnpj, ticker, dia)
            for dia in (fim_ativo, date.fromordinal(inicio.toordinal() - 1))
        }
        return int(codigos.pop()) if len(codigos) == 1 and None not in codigos else None

    def _codigo_no_fca(self, cnpj, ticker, dia):
        """Código CVM da entrega do FCA que liga o ticker ao CNPJ até o dia, ou `None`."""
        registro = self._linha_fca(cnpj, ticker, dia)
        if registro is None:
            return None
        referencia = registro[0]
        if dia not in self._fca_cnpjs:
            por_codigo: dict[str, list[tuple[str, str]]] = defaultdict(list)
            for (outro, codigo), (ref, _) in self._fca_tickers[dia].items():
                por_codigo[codigo].append((outro, ref))
            self._fca_cnpjs[dia] = por_codigo
        if any(
            outro != cnpj and ref >= referencia
            for outro, ref in self._fca_cnpjs[dia].get(ticker.upper(), ())
        ):
            return None
        chave = (cnpj, referencia, dia)
        if chave not in self._codigos_fca:
            corte = date.fromordinal(dia.toordinal() + 1).isoformat()
            self._codigos_fca[chave] = {
                str(codigo or "").strip().lstrip("0")
                for (codigo,) in self.conn.execute(
                    "SELECT cd_cvm FROM fca_entregas WHERE cnpj = ? AND dt_refer = ? "
                    "AND dt_receb < ?",
                    (cnpj, referencia, corte),
                )
            }
        codigos = self._codigos_fca[chave]
        codigo = next(iter(codigos)) if len(codigos) == 1 else ""
        return codigo if codigo.isdigit() else None

    def _estado_terminal(self, cnpj, ticker, fim, preco_final_disponivel):
        if not cnpj:
            return {
                "deslistagem": None,
                "suspensao_confirmada": False,
                "motivo_deslistagem": None,
            }
        registro = self._linha_fca(cnpj, ticker, fim)
        if registro is None:
            return {
                "deslistagem": None,
                "suspensao_confirmada": False,
                "motivo_deslistagem": None,
            }
        _, linha = registro
        fim_negociacao = linha.get("Data_Fim_Negociacao") or ""
        try:
            data_fim = date.fromisoformat(fim_negociacao) if fim_negociacao else None
        except ValueError:
            data_fim = None
        if fim_negociacao and data_fim is None:
            return {
                "deslistagem": None,
                "suspensao_confirmada": False,
                "motivo_deslistagem": None,
            }
        if data_fim is not None and data_fim <= fim:
            return {
                "deslistagem": data_fim,
                "suspensao_confirmada": False,
                "motivo_deslistagem": self._motivo_cancelamento(cnpj),
            }
        # FCA e ausência de negócio em T não comprovam suspensão. Sem fonte
        # explícita desse estado, o cálculo exige preço final ou se abstém.
        return {
            "deslistagem": None,
            "motivo_deslistagem": None,
            "suspensao_confirmada": False,
        }

    def _motivo_cancelamento(self, cnpj):
        if self._motivos_cancelamento is None:
            self._motivos_cancelamento = {}
            colunas = set(getattr(self.cadastro, "columns", ()))
            if {"CNPJ_CIA", "MOTIVO_CANCEL"} <= colunas:
                for linha in self.cadastro.to_dict("records"):
                    chave = "".join(
                        caractere
                        for caractere in str(linha.get("CNPJ_CIA") or "")
                        if caractere.isdigit()
                    )
                    motivo = str(linha.get("MOTIVO_CANCEL") or "").strip()
                    if chave and motivo:
                        self._motivos_cancelamento[chave] = motivo
        chave = "".join(caractere for caractere in str(cnpj) if caractere.isdigit())
        return self._motivos_cancelamento.get(chave)

    @staticmethod
    def _grupos(observacoes):
        blocos = defaultdict(list)
        for obs in observacoes:
            blocos[(obs["lente"], obs["D"], obs["fim"], obs["horizonte"])].append(obs)
        resultado = []
        for (lente, dia, fim, horizonte), itens in sorted(blocos.items()):
            # as abstenções entram para a contagem por motivo em cada D (ficha §3.3,
            # BUG-3-56); só as válidas formam os quintis (`formar_quintis`)
            modos = quintis_por_modo(itens)
            for modo, grupo in modos.items():
                por_ticker = {o["ticker"]: o for o in itens if o["modo"] == modo}
                retornos_quintis = {}
                for quintil, tickers in grupo["quintis"].items():
                    ativos = [por_ticker[t] for t in tickers]
                    retornos = [
                        o["retorno_total"]
                        for o in ativos
                        if _finito(o.get("retorno_total"))
                    ]
                    retornos_sem_deslistadas = [
                        o["retorno_total"]
                        for o in ativos
                        if not o.get("deslistada") and _finito(o.get("retorno_total"))
                    ]
                    retornos_quintis[f"Q{quintil}"] = {
                        "retorno_medio": sum(retornos) / len(retornos)
                        if retornos
                        else None,
                        "retorno_medio_sem_deslistadas": (
                            sum(retornos_sem_deslistadas)
                            / len(retornos_sem_deslistadas)
                            if retornos_sem_deslistadas
                            else None
                        ),
                        "n_retorno_sem_deslistadas": len(retornos_sem_deslistadas),
                        "n_retorno": len(retornos),
                        "n_sem_retorno": len(ativos) - len(retornos),
                        "retornos_ativos": retornos,
                        "retorno_ibov": next(
                            (
                                o["retorno_ibov"]
                                for o in ativos
                                if _finito(o.get("retorno_ibov"))
                            ),
                            None,
                        ),
                        "retorno_cdi": next(
                            (
                                o["retorno_cdi"]
                                for o in ativos
                                if _finito(o.get("retorno_cdi"))
                            ),
                            None,
                        ),
                        "n_deslistadas": sum(bool(o.get("deslistada")) for o in ativos),
                        "n_suspensas": sum(bool(o.get("suspensao")) for o in ativos),
                    }
                resultado.append(
                    {
                        "lente": lente,
                        "D": dia,
                        "fim": fim,
                        "horizonte": horizonte,
                        "modo": modo,
                        **grupo,
                        "retornos_quintis": retornos_quintis,
                    }
                )
        return resultado

    @staticmethod
    def _resumir(
        observacoes, grupos, incompletas, sem_lentes=(), classes_por_lente=None
    ):
        """Resumo por lente, horizonte e modo (ficha §7).

        BUG-3-62 (decisão 51): o universo elegível de cada lente soma às observações os ativos
        elegíveis que falharam antes das lentes (`sem_lentes`) da classe a que a lente se
        aplica, nas datas com o horizonte completo; os motivos deles ficam à parte.
        """
        classes_por_lente = classes_por_lente or {}
        resumo = {"horizontes_incompletos": dict(incompletas), "lentes": []}
        chaves = sorted({(o["lente"], o["horizonte"], o["modo"]) for o in observacoes})
        for lente, horizonte, modo in chaves:
            itens = [
                o
                for o in observacoes
                if (o["lente"], o["horizonte"], o["modo"]) == (lente, horizonte, modo)
            ]
            grupos_lente = [
                g
                for g in grupos
                if (g["lente"], g["horizonte"], g["modo"]) == (lente, horizonte, modo)
            ]
            antes_das_lentes = [
                s
                for s in sem_lentes
                if s.get("classe") in classes_por_lente.get(lente, ())
                and horizonte in s.get("horizontes", ())
            ]
            com_valor = sum(o["abstencao"] is None for o in itens)
            universo = len(itens) + len(antes_das_lentes)
            abstencoes = Counter(o["abstencao"] for o in itens if o["abstencao"])
            abstencoes_retorno = Counter(
                o["abstencao_retorno"] for o in itens if o["abstencao_retorno"]
            )
            quintis = {}
            for numero in range(1, 6):
                nome = f"Q{numero}"
                por_data = [
                    (g, g["retornos_quintis"].get(nome))
                    for g in grupos_lente
                    if nome in g["retornos_quintis"]
                ]
                retornos = [
                    dados["retorno_medio"]
                    for _, dados in por_data
                    if dados and _finito(dados.get("retorno_medio"))
                ]
                retornos_sem_deslistadas = [
                    dados["retorno_medio_sem_deslistadas"]
                    for _, dados in por_data
                    if dados and _finito(dados.get("retorno_medio_sem_deslistadas"))
                ]
                retornos_intra = [
                    _iqr(dados["retornos_ativos"])
                    for _, dados in por_data
                    if dados and len(dados["retornos_ativos"]) > 1
                ]
                comparacoes = {
                    "ibov": [
                        (dados["retorno_medio"], dados["retorno_ibov"])
                        for _, dados in por_data
                        if dados
                        and _finito(dados.get("retorno_medio"))
                        and _finito(dados.get("retorno_ibov"))
                    ],
                    "cdi": [
                        (dados["retorno_medio"], dados["retorno_cdi"])
                        for _, dados in por_data
                        if dados
                        and _finito(dados.get("retorno_medio"))
                        and _finito(dados.get("retorno_cdi"))
                    ],
                }
                tamanhos = [len(g["quintis"].get(numero, [])) for g, _ in por_data]
                quintis[nome] = {
                    "mediana_retorno": median(retornos) if retornos else None,
                    "mediana_retorno_sem_deslistadas": (
                        median(retornos_sem_deslistadas)
                        if retornos_sem_deslistadas
                        else None
                    ),
                    "primeiro_quartil_retorno_sem_deslistadas": _quartil(
                        retornos_sem_deslistadas, 0.25
                    ),
                    "terceiro_quartil_retorno_sem_deslistadas": _quartil(
                        retornos_sem_deslistadas, 0.75
                    ),
                    "media_retorno_sem_deslistadas": (
                        sum(retornos_sem_deslistadas) / len(retornos_sem_deslistadas)
                        if retornos_sem_deslistadas
                        else None
                    ),
                    "n_datas_com_retorno_sem_deslistadas": len(
                        retornos_sem_deslistadas
                    ),
                    "primeiro_quartil_retorno": _quartil(retornos, 0.25),
                    "terceiro_quartil_retorno": _quartil(retornos, 0.75),
                    "media_retorno": sum(retornos) / len(retornos)
                    if retornos
                    else None,
                    "n_datas_com_retorno": len(retornos),
                    "n_datas_sem_ibov": sum(
                        dados
                        and _finito(dados.get("retorno_medio"))
                        and not _finito(dados.get("retorno_ibov"))
                        for _, dados in por_data
                    ),
                    "n_datas_sem_cdi": sum(
                        dados
                        and _finito(dados.get("retorno_medio"))
                        and not _finito(dados.get("retorno_cdi"))
                        for _, dados in por_data
                    ),
                    "fracao_supera_ibov": _fracao_supera(comparacoes["ibov"]),
                    "fracao_supera_cdi": _fracao_supera(comparacoes["cdi"]),
                    "n_datas_com_ibov": len(comparacoes["ibov"]),
                    "n_datas_com_cdi": len(comparacoes["cdi"]),
                    "n_ativos_por_data": {
                        "minimo": min(tamanhos) if tamanhos else None,
                        "mediana": median(tamanhos) if tamanhos else None,
                        "maximo": max(tamanhos) if tamanhos else None,
                    },
                    "dispersao_iqr_mediana": median(retornos_intra)
                    if retornos_intra
                    else None,
                    "n_deslistadas": sum(
                        dados["n_deslistadas"] for _, dados in por_data if dados
                    ),
                    "n_suspensas": sum(
                        dados["n_suspensas"] for _, dados in por_data if dados
                    ),
                }
            formados = [g for g in grupos_lente if g["quintis"]]
            q1 = {
                g["D"]: g["retornos_quintis"].get("Q1", {}).get("retorno_medio")
                for g in formados
            }
            q5 = {
                g["D"]: g["retornos_quintis"].get("Q5", {}).get("retorno_medio")
                for g in formados
            }
            diferencas = [
                q1[d] - q5[d]
                for d in q1.keys() & q5.keys()
                if _finito(q1[d]) and _finito(q5[d])
            ]
            motivos_deslistagem = Counter(
                o.get("motivo_deslistagem") or "motivo não informado"
                for o in itens
                if o.get("deslistada")
            )
            resumo["lentes"].append(
                {
                    "lente": lente,
                    "horizonte": horizonte,
                    "modo": modo,
                    "universo_elegivel": universo,
                    "com_valor": com_valor,
                    "cobertura": com_valor / universo if universo else None,
                    "abstencoes": dict(abstencoes),
                    "sem_lentes": len(antes_das_lentes),
                    "abstencoes_antes_das_lentes": dict(
                        Counter(s["motivo"] for s in antes_das_lentes)
                    ),
                    "abstencoes_retorno": dict(abstencoes_retorno),
                    "contagem_motivo_deslistagem": dict(motivos_deslistagem),
                    "datas_com_quintis": len(formados),
                    "ultima_data_D_horizonte_completo": max(
                        (o["D"] for o in itens), default=None
                    ),
                    "quintis": quintis,
                    "q1_menos_q5": {
                        "mediana": median(diferencas) if diferencas else None,
                        "n_datas": len(diferencas),
                    },
                }
            )
        return resumo

    @staticmethod
    def _hash(valor):
        texto = json.dumps(
            _normalizar_hash(valor),
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
        )
        return hashlib.sha256(texto.encode("utf-8")).hexdigest()

    def _hashes_fontes_pit(self, cnpj, dia):
        if not cnpj:
            return {"abstencao": "CNPJ não demonstrado na análise"}
        texto = dia.isoformat()
        consultas = {
            "demonstracoes": (
                (
                    "SELECT DISTINCT d.hash_sha256 FROM demonstracoes d "
                    "JOIN entregas e ON e.cnpj = d.cnpj AND e.documento = d.documento "
                    "AND e.dt_refer = d.dt_refer AND e.versao = d.versao "
                    "WHERE d.cnpj = ? AND e.dt_receb < ? AND d.dt_fim_exerc < ? "
                    "ORDER BY d.hash_sha256"
                ),
                (cnpj, texto, texto),
            ),
            "composicao": (
                (
                    "SELECT DISTINCT c.hash_sha256 FROM composicao_capital c "
                    "JOIN entregas e ON e.cnpj = c.cnpj AND e.documento = c.documento "
                    "AND e.dt_refer = c.dt_refer AND e.versao = c.versao "
                    "WHERE c.cnpj = ? AND e.dt_receb < ? AND c.dt_refer < ? "
                    "ORDER BY c.hash_sha256"
                ),
                (cnpj, texto, texto),
            ),
            "fca": (
                (
                    "SELECT DISTINCT l.hash_sha256 FROM fca_linhas l "
                    "JOIN fca_entregas e ON e.cnpj = l.cnpj AND e.dt_refer = l.dt_refer "
                    "AND e.versao = CAST(l.versao AS INTEGER) "
                    "WHERE l.cnpj = ? AND e.dt_receb < ? AND l.dt_refer < ? "
                    "ORDER BY l.hash_sha256"
                ),
                (cnpj, texto, texto),
            ),
            "informe_fii": (
                (
                    "SELECT DISTINCT hash_sha256 FROM fii_informe_linhas "
                    "WHERE cnpj = ? AND data_entrega < ? AND dt_refer < ? "
                    "ORDER BY hash_sha256"
                ),
                (cnpj, texto, texto),
            ),
            "series_macro": (
                (
                    "SELECT DISTINCT hash_sha256 FROM series_macro "
                    "WHERE data < ? AND (divulgacao IS NULL OR divulgacao = '' "
                    "OR divulgacao < ?) ORDER BY hash_sha256"
                ),
                (texto, texto),
            ),
        }
        return {
            nome: [linha[0] for linha in self.conn.execute(sql, parametros)]
            for nome, (sql, parametros) in consultas.items()
        }

    @classmethod
    def _sem_proveniencia_instavel(cls, valor):
        if isinstance(valor, Mapping):
            return {
                str(chave): cls._sem_proveniencia_instavel(item)
                for chave, item in valor.items()
                if str(chave).lower()
                not in {
                    "fontes",
                    "proveniencia",
                    "coleta",
                    "data_coleta",
                    "hash_sha256",
                }
            }
        if isinstance(valor, (list, tuple)):
            return [cls._sem_proveniencia_instavel(item) for item in valor]
        return valor


def _quartil(valores: Sequence[float], fracao: float) -> float | None:
    ordenados = sorted(valores)
    if not ordenados:
        return None
    posicao = (len(ordenados) - 1) * fracao
    baixo = math.floor(posicao)
    alto = math.ceil(posicao)
    return ordenados[baixo] + (ordenados[alto] - ordenados[baixo]) * (posicao - baixo)


def _iqr(valores: Sequence[float]) -> float:
    return _quartil(valores, 0.75) - _quartil(valores, 0.25)


def _fracao_supera(pares: Sequence[tuple[float, float]]) -> float | None:
    if not pares:
        return None
    return sum(a > b for a, b in pares) / len(pares)


def _normalizar_hash(valor):
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()
    if isinstance(valor, Mapping):
        return {
            str(chave): _normalizar_hash(item)
            for chave, item in valor.items()
            if str(chave).lower() not in {"coleta", "data_coleta"}
        }
    if isinstance(valor, (list, tuple)):
        return [_normalizar_hash(item) for item in valor]
    if isinstance(valor, float) and not math.isfinite(valor):
        return {"numero_nao_finito": "nan" if math.isnan(valor) else str(valor)}
    if isinstance(valor, (str, int, float, bool)) or valor is None:
        return valor
    escalar = getattr(valor, "item", None)
    if callable(escalar):
        return _normalizar_hash(escalar())
    return str(valor)
