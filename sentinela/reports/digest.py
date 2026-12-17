"""Digest local do fechamento e histerese por lente (F4-2; ficha `fechamento.md`, §5 e §6).

Decisão do Marcos de 07/12/2026, opção (b) mais o E5: na Fase 4 entram E1 (lente passou a
abster), E2 (voltou a calcular), E3 (motivo de abstenção mudou), E5 (critério do Bazin, com
0,25 pp) e E6 (concentração da carteira, saída 1 pp abaixo do limite); o E4 fica para a Fase 5.
E1 a E3 exigem 2 fechamentos seguidos. O estado de alerta é derivado dos resultados gravados,
nunca os altera, e o identificador do evento é (ticker, lente, versão, tipo, D da transição):
recalcular o mesmo D não duplica evento. Versão nova reinicia o estado, com um evento único.
Sem relógio: o mesmo D gera o mesmo arquivo.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from itertools import groupby
from pathlib import Path
from typing import Any

from sentinela.data.store import resultados
from sentinela.services import risco as risco_carteira

PERSISTENCIA = 2
BAZIN = "Bazin"
# critério de 6% com banda de 0,25 pp (b_entrada = b_saida), em literais para os limites exatos
BAZIN_ENTRADA = 0.0625
BAZIN_SAIDA = 0.0575
CONCENTRACAO_SAIDA = 0.01

E1 = "E1_passou_a_abster"
E2 = "E2_voltou_a_calcular"
E3 = "E3_motivo_mudou"
E5_ENTRA = "E5_bazin_atinge"
E5_SAI = "E5_bazin_deixa_de_atingir"
E6_ENTRA = "E6_concentracao_acima"
E6_SAI = "E6_concentracao_normal"
VERSAO_NOVA = "versao_nova"


RISCO_NAO_AVALIADO = "risco da carteira não avaliado neste fechamento"


@dataclass(frozen=True)
class Observacao:
    """Uma lente de um ativo num fechamento: calcula (motivo `None`) ou abstém com motivo."""

    dia: str
    versao: str
    motivo: str | None
    dy: float | None = None
    interrompe_pendencia: bool = False


def _evento(tipo: str, obs: Observacao, **extra: Any) -> dict:
    return {"tipo": tipo, "dia": obs.dia, "versao": obs.versao, **extra}


def eventos_de_lente(
    observacoes: Sequence[Observacao], *, bazin: bool = False
) -> tuple[list[dict], dict]:
    """Eventos E1, E2, E3 (e E5, no Bazin) e o estado final de uma lente de um ativo.

    A primeira observação de cada versão só fixa o estado, sem evento. Dentro do estado
    `calcula`, 2 abstenções seguidas emitem E1 no segundo dia, com o primeiro dia abstido;
    dentro de `abstem`, 2 cálculos seguidos emitem E2, e 2 abstenções seguidas com o mesmo
    motivo novo emitem E3. No Bazin, o alerta entra com DY bruto ≥ 6,25% e sai com DY < 5,75%,
    sem persistência; a lente abstida suspende o alerta, e a volta reavalia pela regra.
    """
    eventos: list[dict] = []
    estado: dict[str, Any] = {}
    pendente: tuple | None = None
    alerta: bool | None = None
    for obs in observacoes:
        if obs.interrompe_pendencia:
            pendente = None
        if estado.get("versao") != obs.versao:
            if estado:
                eventos.append(
                    _evento(VERSAO_NOVA, obs, versao_anterior=estado["versao"])
                )
            estado = {"versao": obs.versao, "motivo": obs.motivo}
            pendente = None
            alerta = _alerta_bazin(None, obs) if bazin else None
            continue
        if obs.motivo is None and estado["motivo"] is None:
            pendente = None
        elif obs.motivo is not None and estado["motivo"] is None:
            if pendente is not None and pendente[0] == E1:
                eventos.append(
                    _evento(E1, obs, motivo=obs.motivo, primeiro_dia=pendente[1])
                )
                estado["motivo"], pendente = obs.motivo, None
            else:
                pendente = (E1, obs.dia)
        elif obs.motivo is None:
            if pendente is not None and pendente[0] == E2:
                eventos.append(
                    _evento(
                        E2,
                        obs,
                        motivo_anterior=estado["motivo"],
                        primeiro_dia=pendente[1],
                    )
                )
                estado["motivo"], pendente = None, None
            else:
                pendente = (E2, obs.dia)
        elif obs.motivo != estado["motivo"]:
            if pendente is not None and pendente[0] == E3 and pendente[2] == obs.motivo:
                eventos.append(
                    _evento(E3, obs, motivo_anterior=estado["motivo"], motivo=obs.motivo,
                            primeiro_dia=pendente[1])
                )  # fmt: skip
                estado["motivo"], pendente = obs.motivo, None
            else:
                pendente = (E3, obs.dia, obs.motivo)
        else:
            pendente = None
        if bazin:
            novo = _alerta_bazin(alerta, obs)
            if alerta is not True and novo is True:
                eventos.append(_evento(E5_ENTRA, obs, dy_bruto_12m=obs.dy))
            elif alerta is True and novo is False:
                eventos.append(_evento(E5_SAI, obs, dy_bruto_12m=obs.dy))
            alerta = novo
    final = {"versao": estado.get("versao"), "motivo": estado.get("motivo")}
    if bazin:
        final["alerta_bazin"] = alerta
    return eventos, final


def _alerta_bazin(alerta: bool | None, obs: Observacao) -> bool | None:
    """E5: entra com DY ≥ 6,25%, sai com DY < 5,75%; entre os dois, mantém; abstida, suspende."""
    if obs.motivo is not None or obs.dy is None:
        return None
    if obs.dy >= BAZIN_ENTRADA:
        return True
    if obs.dy < BAZIN_SAIDA:
        return False
    return alerta


def eventos_de_concentracao(
    pesos: Sequence[tuple[str, float | None]], limite: float
) -> tuple[list[dict], bool | None]:
    """E6 (ficha §6.2): entra com peso estritamente acima do limite, sai com peso ≤ limite − 1 pp.

    O primeiro peso só fixa o estado; peso ausente (risco abstido) suspende o alerta, e a volta
    reavalia pela regra. A carteira entra pela `secao_de_risco` (F4-7).
    """
    eventos: list[dict] = []
    alerta: bool | None = None
    inicial = True
    saida = round(limite - CONCENTRACAO_SAIDA, 12)  # 0,15 − 0,01 sem o resíduo binário
    for dia, peso in pesos:
        if peso is None:
            alerta = None
            continue
        if peso > limite:
            novo = True
        elif peso <= saida:
            novo = False
        else:
            novo = alerta
        if not inicial and alerta is not True and novo is True:
            eventos.append(
                {"tipo": E6_ENTRA, "dia": dia, "peso": peso, "limite": limite}
            )
        elif alerta is True and novo is False:
            eventos.append({"tipo": E6_SAI, "dia": dia, "peso": peso, "limite": limite})
        alerta, inicial = novo, False
    return eventos, alerta


def _quadros_ate(pasta: Path, dia: date) -> list[tuple[str, Mapping]]:
    """Os quadros de concentração gravados até D, em ordem de dia (`<pasta>/<dia>.json`)."""
    quadros = []
    for arquivo in sorted(pasta.glob("????-??-??.json")):
        try:
            dia_do_arquivo = date.fromisoformat(arquivo.stem)
        except ValueError:
            continue
        if dia_do_arquivo <= dia:
            quadros.append(
                (arquivo.stem, json.loads(arquivo.read_text(encoding="utf-8")))
            )
    return quadros


def secao_de_risco(
    quadro: Mapping, dia: date, pasta: Path, *, retroativo: bool = False
) -> dict:
    """Grava o quadro de concentração de D e devolve a seção de risco do digest (ficha §5).

    Só entram alertas de concentração demonstrados e o motivo de indisponibilidade. O E6 de cada
    (dimensão, categoria) sai do histórico dos quadros gravados até D: quadro abstido suspende o
    alerta; categoria ausente num quadro válido pesa zero; categoria «não demonstrada» não alerta.
    A reexecução retroativa só mostra a abstenção da carteira em D.
    """
    if retroativo:
        return {
            "motivo": risco_carteira.MOTIVO_RETROATIVO,
            "data_preco": None,
            "alertas": [],
            "eventos": [],
            "fora_do_escopo": [],
        }
    pasta.mkdir(parents=True, exist_ok=True)
    texto = dia.isoformat()
    (pasta / f"{texto}.json").write_text(
        json.dumps(quadro, ensure_ascii=False, sort_keys=True, indent=1) + "\n",
        encoding="utf-8",
    )
    quadros = _quadros_ate(pasta, dia)
    chaves = sorted(
        {
            (dimensao, categoria)
            for _, q in quadros
            if not q.get("motivo")
            for dimensao, pesos in q["pesos"].items()
            for categoria in pesos
        }
    )
    eventos = []
    for dimensao, categoria in chaves:
        if categoria in risco_carteira.INDETERMINADAS:  # nunca alertam (ficha F4-7a, §2)
            continue
        pesos = [
            (d, None if q.get("motivo") else q["pesos"][dimensao].get(categoria, 0.0))
            for d, q in quadros
        ]
        limite = next(q["limites"][dimensao] for _, q in quadros if not q.get("motivo"))
        do_par, _ = eventos_de_concentracao(pesos, limite)
        eventos += [
            {"dimensao": dimensao, "categoria": categoria, **e}
            for e in do_par
            if e["dia"] == texto
        ]
    return {
        "motivo": quadro.get("motivo"),
        "data_preco": quadro.get("data_preco"),
        "alertas": list(quadro.get("alertas") or []),
        "eventos": eventos,
        "fora_do_escopo": list(quadro.get("fora_do_escopo") or []),
    }


def _observacao(
    registro: resultados.Registro, *, interrompe_pendencia: bool = False
) -> Observacao:
    dy = (registro.resultado or {}).get("dy_bruto_12m")
    return Observacao(
        dia=registro.as_of,
        versao=registro.versao,
        motivo=registro.motivo_abstencao,
        dy=dy if isinstance(dy, (int, float)) else None,
        interrompe_pendencia=interrompe_pendencia,
    )


def transicoes(
    registros: Iterable[resultados.Registro], dia: date, *,
    fechamentos: Mapping[str, bool] | None = None,
) -> tuple[list[dict], dict]:
    """Eventos de D e o estado atual por (ticker, lente), dos resultados dos fechamentos."""
    eventos_de_d: list[dict] = []
    estados: dict[str, dict] = {}
    texto = dia.isoformat()
    posicao = {data: i for i, data in enumerate(sorted(fechamentos or {}))}
    if fechamentos is not None:
        registros = (r for r in registros if fechamentos.get(r.as_of, False))

    def chave(registro: resultados.Registro) -> tuple[str, str]:
        return registro.ticker, registro.metodo

    for (ticker, metodo), grupo in groupby(sorted(registros, key=chave), key=chave):
        observacoes = []
        anterior = None
        for registro in sorted(grupo, key=lambda r: (r.as_of, r.id)):
            atual = posicao.get(registro.as_of)
            lacuna = anterior is not None and atual is not None and atual > anterior + 1
            observacoes.append(_observacao(registro, interrompe_pendencia=lacuna))
            anterior = atual
        eventos, final = eventos_de_lente(observacoes, bazin=metodo == BAZIN)
        eventos_de_d += [
            {"ticker": ticker, "lente": metodo, **e}
            for e in eventos
            if e["dia"] == texto
        ]
        if observacoes[-1].dia == texto:
            estados.setdefault(ticker, {})[metodo] = final
    return eventos_de_d, estados


# --- Montagem e gravação ---------------------------------------------------------------------


def montar(
    *,
    dia: date,
    estado: Mapping,
    bloqueios: Sequence[str],
    incidentes: Sequence[Mapping],
    avisos: Sequence[Mapping],
    saude: Mapping,
    eventos: Sequence[Mapping],
    estados: Mapping,
    watchlist: Iterable[str],
    contagens: Mapping,
    pregao: bool,
    risco: Mapping | None = None,
) -> dict:
    """O conteúdo do digest de D (ficha §5), na ordem das seções; sem relógio."""
    vigia = {t.upper() for t in watchlist}
    texto = dia.isoformat()
    return {
        "dia": texto,
        "estado": dict(estado),
        "pregao_desde_o_ultimo_fechamento": pregao,
        "bloqueios": list(bloqueios),
        "incidentes": [
            {**i, "idade_dias": (dia - date.fromisoformat(i["primeiro_dia"])).days}
            for i in sorted(
                incidentes, key=lambda i: (i["primeiro_dia"], i["tipo"], i["origem"])
            )
        ],
        "avisos": sorted(
            (dict(a) for a in avisos), key=lambda a: (a["tipo"], a["origem"])
        ),
        "saude": {nome: dict(saude[nome]) for nome in sorted(saude)},
        "transicoes": {
            "watchlist": [e for e in eventos if e["ticker"] in vigia],
            "universo": [e for e in eventos if e["ticker"] not in vigia],
        },
        "risco": dict(risco) if risco is not None else {"motivo": RISCO_NAO_AVALIADO},
        "contagens": dict(contagens),
        "estados_atuais": {t: estados[t] for t in sorted(estados)},
    }


def _linha_evento(e: Mapping) -> str:
    extra = ", ".join(
        f"{k}: {e[k]}" for k in sorted(e) if k not in ("ticker", "lente", "tipo", "dia")
    )
    return f"- {e['ticker']} · {e['lente']} · {e['tipo']} ({extra})"


def _linhas_de_risco(risco: Mapping) -> list[str]:
    if risco.get("motivo"):
        return [f"- indisponível: {risco['motivo']}"]
    linhas = [f"- cotações do pregão de {risco['data_preco']}"]
    linhas += [
        f"- ALERTA: {a['dimensao']} · {a['categoria']} · {a['peso']:.2%} "
        f"(limite {a['limite']:.0%})"
        for a in risco["alertas"]
    ] or ["- nenhuma concentração acima do limite"]
    linhas += [
        f"- {e['tipo']}: {e['dimensao']} · {e['categoria']} · {e['peso']:.2%}"
        for e in risco["eventos"]
    ]
    linhas += [
        f"- fora do escopo: {f['ticker']} ({f['motivo']})"
        for f in risco["fora_do_escopo"]
    ]
    return linhas


def _divisao_dos_emissores(registro: Mapping) -> str:
    """Confirmados e rejeitados separados, na fonte que mede os dois (D5 de 17/12/2026)."""
    resumo = registro.get("resumo") or {}
    if "rejeitados_recentes" not in resumo:
        return ""
    return (
        f" · confirmados {resumo['confirmados_recentes']} · "
        f"rejeitados {resumo['rejeitados_recentes']} · emissores {resumo['emissores']}"
    )


def markdown(conteudo: Mapping) -> str:
    """O digest em Markdown: bloqueios e incidentes, saúde, transições, risco e contagens."""
    linhas = [f"# Fechamento de {conteudo['dia']}", ""]
    estado = conteudo["estado"]
    linhas.append(
        f"Estado: {estado.get('estado')} · janela: {estado.get('janela')} · "
        f"retroativo: {'sim' if estado.get('retroativo') else 'não'}"
    )
    if not conteudo["pregao_desde_o_ultimo_fechamento"]:
        linhas.append("Sem pregão desde o último fechamento.")
    linhas += ["", "## Bloqueios e incidentes", ""]
    linhas += [f"- BLOQUEIO: {b}" for b in conteudo["bloqueios"]]
    linhas += [
        f"- {i['nivel']}: {i['tipo']} · {i['origem']} · {i['motivo']} "
        f"(desde {i['primeiro_dia']}, {i['idade_dias']} dias, {i['contagem']} ocorrências)"
        for i in conteudo["incidentes"]
    ]
    if not conteudo["bloqueios"] and not conteudo["incidentes"]:
        linhas.append("- nenhum")
    linhas += ["", "## Saúde das fontes", ""]
    for nome, r in conteudo["saude"].items():
        linhas.append(
            f"- {nome}: {r['estado']} · coberta até {r['ultima_data_coberta']} · "
            f"esperada {r['esperada']} · atraso {r['atraso']} (tolerância {r['tolerancia']})"
            + _divisao_dos_emissores(r)
        )
    linhas += [
        f"- aviso: {a['tipo']} · {a['origem']} · {a['motivo']}"
        for a in conteudo["avisos"]
    ]
    for grupo in ("watchlist", "universo"):
        linhas += ["", f"## Transições de lente · {grupo}", ""]
        eventos = conteudo["transicoes"][grupo]
        linhas += [_linha_evento(e) for e in eventos] or ["- nenhuma"]
    linhas += ["", "## Risco da carteira", ""] + _linhas_de_risco(conteudo["risco"])
    linhas += ["", "## Contagens", "", "```json"]
    linhas.append(
        json.dumps(conteudo["contagens"], ensure_ascii=False, sort_keys=True, indent=1)
    )
    linhas += ["```", ""]
    return "\n".join(linhas)


def gravar(conteudo: Mapping, pasta: Path) -> tuple[Path, Path]:
    """`<pasta>/<D>.md` e `<pasta>/<D>.json`; gerar de novo para o mesmo D dá o mesmo arquivo."""
    pasta.mkdir(parents=True, exist_ok=True)
    md = pasta / f"{conteudo['dia']}.md"
    js = pasta / f"{conteudo['dia']}.json"
    md.write_text(markdown(conteudo), encoding="utf-8")
    js.write_text(
        json.dumps(conteudo, ensure_ascii=False, sort_keys=True, indent=1) + "\n",
        encoding="utf-8",
    )
    return md, js
