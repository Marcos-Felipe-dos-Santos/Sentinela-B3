"""Coleta de proventos separada do fechamento (F4-P06, BUG-4-99).

A B3 não responde ao cadastro às 08h, e a fila rotativa só avançava no fechamento. Aqui roda
só a fila, com o orçamento, o corte de três timeouts e os checkpoints de
`proventos_semanais.Fila`: sem análise, sem digest e sem linha em `fechamentos`. O corte
ponto-no-tempo não muda: a análise de D só usa coleta anterior a D.

A trava `<banco>.proventos.lock` separa a coleta do fechamento: com um fechamento ou outra
coleta em curso, esta sai sem tocar no banco; o fechamento que encontra uma coleta espera.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime
from typing import Any

from sentinela.services.fechamento import Fonte, dia_local

SAIDA_OK = 0
SAIDA_FALHA = 2
SAIDA_EM_CURSO = 3


def em_curso(agora: datetime) -> tuple[int, dict[str, Any]]:
    """Fechamento ou outra coleta com a trava: nada é consultado nem gravado."""
    return SAIDA_EM_CURSO, {
        "dia": dia_local(agora).isoformat(),
        "estado": "em_curso",
        "motivo": "fechamento ou outra coleta de proventos em andamento",
        "inicio": agora.isoformat(),
    }


def falhou(agora: datetime, motivo: str, fim: datetime) -> tuple[int, dict[str, Any]]:
    """Coleta que não pôde rodar: universo vazio, banco ou índice ilegível."""
    return SAIDA_FALHA, {
        "dia": dia_local(agora).isoformat(),
        "estado": "falhou",
        "motivo": motivo,
        "inicio": agora.isoformat(),
        "fim": fim.isoformat(),
    }


def executar(
    fontes: Iterable[Fonte],
    *,
    agora: datetime,
    relogio_fim: Callable[[], datetime],
) -> tuple[int, dict[str, Any]]:
    """Roda a watchlist e depois o universo da fila; devolve o código de saída e o resumo.

    Falha de alguns emissores não reprova a coleta. Sem nenhuma resposta definitiva nova
    (confirmação ou rejeição, D5), nem da watchlist nem do universo (a B3 fora do ar, por
    exemplo), o estado é `sem_confirmacao` e a saída é 2. A resposta de um emissor da watchlist
    fora do universo também conta, sem entrar no denominador da cobertura (BUG-4-107).
    """
    por_nome = {fonte.nome: fonte for fonte in fontes}
    watchlist, universo = (
        por_nome["proventos_watchlist"],
        por_nome["proventos_universo"],
    )
    dia = dia_local(agora)
    medir, medir_rejeitados = universo.cobertura_emissores, universo.rejeitados_emissores
    assert medir is not None
    assert medir_rejeitados is not None
    registro: dict[str, Any] = {"dia": dia.isoformat(), "inicio": agora.isoformat()}
    _, total, ultima_anterior = medir(dia)
    _, rejeicao_anterior = medir_rejeitados(dia)
    da_watchlist = watchlist.ultimas_respostas or (lambda: (None, None))
    watchlist_anterior = da_watchlist()
    if total == 0:
        return falhou(agora, "universo de emissores vazio", relogio_fim())
    if watchlist.vence(dia):
        try:
            watchlist.coletar()
        except RuntimeError as erro:  # a fila reúne nele as falhas por emissor
            registro["falha_watchlist"] = str(erro)
    resumo = universo.coletar()
    confirmados, total, ultima = medir(dia)
    rejeitados, ultima_rejeicao = medir_rejeitados(dia)
    sem_confirmacao = (ultima, ultima_rejeicao, da_watchlist()) == (
        ultima_anterior, rejeicao_anterior, watchlist_anterior,
    )  # fmt: skip
    registro |= resumo
    registro |= {
        "estado": "sem_confirmacao" if sem_confirmacao else "concluida",
        "confirmados_recentes": confirmados,
        "rejeitados_recentes": rejeitados,
        "emissores": total,
        "cobertura_pct": 100 * (confirmados + rejeitados) / total,
        "ultima_confirmacao": ultima,
        "ultima_rejeicao": ultima_rejeicao,
        "fim": relogio_fim().isoformat(),
    }
    return SAIDA_FALHA if sem_confirmacao else SAIDA_OK, registro
