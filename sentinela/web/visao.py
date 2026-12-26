"""O que cada tela mostra, montado a partir da leitura (Fase 7).

Traduz códigos gravados para texto, ordena por gravidade e troca toda ausência pelo motivo. Não
calcula valor de lente, média nem classificação: os números são os gravados.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from datetime import date, datetime
from typing import Any

from sentinela.api import leitura

SEMANA = ("seg.", "ter.", "qua.", "qui.", "sex.", "sáb.", "dom.")
ESTADOS = {
    "iniciado": "em andamento",
    "concluido": "concluído",
    "concluido_com_falhas": "concluído com falhas",
    "falhou": "falhou",
    "nao_executado": "não executado",
    "interrompido": "interrompido",
}
SITUACOES = {
    leitura.COM_VALOR: "Com valor",
    leitura.SO_ABSTENCOES: "Só abstenções",
    leitura.SEM_LENTES: "Sem lentes",
    leitura.FALHA: "Falha",
    leitura.NAO_ANALISADO: "Não analisado",
}
# Só as situações que a lista de um dia pode ter.
FILTROS = {k: v for k, v in SITUACOES.items() if k != leitura.NAO_ANALISADO}
EVENTOS = {
    "E1_passou_a_abster": "passou a se abster",
    "E2_voltou_a_calcular": "voltou a calcular",
    "E3_motivo_mudou": "mudou o motivo da abstenção",
    "E5_bazin_atinge": "passou a atingir o critério de 6%",
    "E5_bazin_deixa_de_atingir": "deixou de atingir o critério de 6%",
    "E6_concentracao_acima": "passou do limite",
    "E6_concentracao_normal": "voltou ao limite",
    "versao_nova": "mudou de versão",
}
TIPOS = {
    "fonte": "Fonte de dados",
    "divergencia": "Resultado divergente",
    "falha_de_execucao": "Falha na análise",
    "dia_perdido": "Dia sem fechamento",
    "dias_sem_fechamento": "Dias sem fechamento",
    "backup": "Backup",
    "execucao": "Erro do fechamento",
    "interrompido": "Fechamento interrompido",
    "saida_ilegivel": "Arquivo de saída",
    "janela": "Horário",
    "sem_coleta": "Sem coleta",
    "retroativo": "Retroativo",
}
SAUDE = {
    "falha": "falha",
    "atrasada": "atrasada",
    "ok": "em dia",
    "nao_venceu": "não vencia neste dia",
}
REGIMES = {
    "REAL": "taxa real",
    "NOMINAL": "taxa nominal",
    "SEM_TAXA": "sem taxa de desconto",
}
DIMENSOES = {"ativo": "Ativo", "classe": "Classe", "setor": "Setor", "grupo": "Grupo"}
NAO_INFORMADO = "não informado"


# --- Formatos --------------------------------------------------------------------------------


def _finito(valor: object) -> bool:
    return (
        isinstance(valor, (int, float))
        and not isinstance(valor, bool)
        and math.isfinite(valor)
    )


def numero(valor: object, casas: int = 2) -> str:
    """Número em pt-BR; o que não for número finito sai como «não informado», nunca zero."""
    if not _finito(valor):
        return NAO_INFORMADO
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".").replace("-", "−")


def reais(valor: object) -> str:
    return f"R$ {numero(valor)}" if _finito(valor) else NAO_INFORMADO


def pontos_pct(valor: object) -> str:
    """Percentual já em pontos, com o sinal explícito (distância ao preço)."""
    if not _finito(valor):
        return NAO_INFORMADO
    return f"{'+' if round(valor, 1) > 0 else ''}{numero(valor, 1)}%"


def razao_pct(valor: object) -> str:
    """Razão gravada (0,15) mostrada em percentual (15,0%)."""
    return f"{numero(100 * valor, 1)}%" if _finito(valor) else NAO_INFORMADO


def data(texto: object) -> str:
    """`2026-12-11` como `11/12/2026`; fora do formato, o texto como veio."""
    try:
        return date.fromisoformat(str(texto)).strftime("%d/%m/%Y")
    except ValueError:
        return NAO_INFORMADO if texto is None else str(texto)


def dia_por_extenso(texto: str) -> str:
    return f"{SEMANA[date.fromisoformat(texto).weekday()]} {data(texto)}"


def idade(dias: int) -> str:
    if dias == 0:
        return "hoje"
    if dias == 1:
        return "há 1 dia"
    return f"há {dias} dias"


FORMATOS = {
    "numero": numero,
    "reais": reais,
    "pontos_pct": pontos_pct,
    "razao_pct": razao_pct,
    "data": data,
    "dia_por_extenso": dia_por_extenso,
}


# --- Faixa do fechamento ---------------------------------------------------------------------


def faixa(dia: str, estado: str, situacao: Mapping) -> dict[str, Any]:
    """Dia mostrado, estado e idade, com o aviso quando ele não é o fechamento de hoje."""
    hoje = date.fromisoformat(situacao["hoje"])
    recente = situacao["mais_recente"] or {"dia": dia, "estado": estado}
    avisos = []
    if estado not in leitura.ESTADOS_TERMINADOS:
        avisos.append(
            f"Este fechamento não terminou ({ESTADOS.get(estado, estado)}). "
            "O que aparece aqui pode estar incompleto."
        )
    if recente["dia"] > dia:
        avisos.append(
            f"Há um fechamento mais recente, de {data(recente['dia'])} "
            f"({ESTADOS.get(recente['estado'], recente['estado'])}). "
            f"Esta página mostra o de {data(dia)}."
        )
    elif recente["dia"] < situacao["hoje"]:
        avisos.append(f"Ainda não há fechamento de hoje. Os dados são de {data(dia)}.")
    return {
        "dia": dia,
        "estado": ESTADOS.get(estado, estado),
        "com_problema": estado != "concluido",
        "idade": idade((hoje - date.fromisoformat(dia)).days),
        "avisos": avisos,
    }


# --- Resumo do dia ---------------------------------------------------------------------------


def _detalhe_do_evento(evento: Mapping) -> str:
    partes = []
    if evento.get("motivo"):
        partes.append(str(evento["motivo"]))
    if evento.get("motivo_anterior"):
        partes.append(f"antes: {evento['motivo_anterior']}")
    if evento.get("dy_bruto_12m") is not None:
        partes.append(
            f"proventos de 12 meses em {razao_pct(evento['dy_bruto_12m'])} do preço"
        )
    if evento.get("versao_anterior"):
        partes.append(f"de {evento['versao_anterior']} para {evento.get('versao')}")
    if evento.get("primeiro_dia"):
        partes.append(f"desde {data(evento['primeiro_dia'])}")
    return "; ".join(partes)


def _mudancas(eventos: object) -> list[dict]:
    return [
        {
            "ticker": e.get("ticker"),
            "lente": e.get("lente"),
            "texto": EVENTOS.get(e.get("tipo"), str(e.get("tipo"))),
            "detalhe": _detalhe_do_evento(e),
        }
        for e in eventos or []
    ]


def _problemas(digest: Mapping) -> list[dict]:
    """Bloqueios primeiro, depois incidentes, do mais antigo para o mais novo."""
    incidentes = digest.get("incidentes") or []
    motivos = {i.get("motivo") for i in incidentes}
    soltos = [
        {"nivel": "bloqueio", "tipo": "Bloqueio", "origem": None, "motivo": b,
         "idade": None, "ocorrencias": None}
        for b in digest.get("bloqueios") or []
        if b not in motivos
    ]  # fmt: skip
    abertos = [
        {
            "nivel": i.get("nivel"),
            "tipo": TIPOS.get(i.get("tipo"), str(i.get("tipo"))),
            # a falha na análise tem sempre a mesma origem, já dita no tipo
            "origem": None if i.get("tipo") == "falha_de_execucao" else i.get("origem"),
            "motivo": i.get("motivo"),
            "idade": i.get("idade_dias"),
            "ocorrencias": i.get("contagem"),
        }
        for i in incidentes
    ]
    abertos.sort(key=lambda i: (i["nivel"] != "bloqueio", -(i["idade"] or 0)))
    return soltos + abertos


def _saude(digest: Mapping) -> list[dict]:
    ordem = list(SAUDE)
    fontes = [
        {
            "nome": nome,
            "estado": SAUDE.get(r.get("estado"), str(r.get("estado"))),
            "codigo": r.get("estado"),
            "coberta": r.get("ultima_data_coberta"),
            "esperada": r.get("esperada"),
            "atraso": r.get("atraso"),
            "tolerancia": r.get("tolerancia"),
            "motivo": r.get("motivo"),
        }
        for nome, r in (digest.get("saude") or {}).items()
    ]
    fontes.sort(
        key=lambda f: (
            ordem.index(f["codigo"]) if f["codigo"] in SAUDE else -1,
            f["nome"],
        )
    )
    return fontes


def _risco(digest: Mapping) -> dict[str, Any]:
    risco = digest.get("risco") or {}
    motivo = risco.get("motivo")
    if not risco or (motivo is None and risco.get("alertas") is None):
        motivo = "quadro de concentração não gravado neste digest"
    linhas = [
        {
            "dimensao": DIMENSOES.get(a.get("dimensao"), str(a.get("dimensao"))),
            "categoria": a.get("categoria"),
            "peso": a.get("peso"),
            "limite": a.get("limite"),
        }
        for a in risco.get("alertas") or []
    ]
    return {
        "motivo": motivo,
        "data_preco": risco.get("data_preco"),
        "alertas": linhas,
        "mudancas": [
            f"{DIMENSOES.get(e.get('dimensao'), e.get('dimensao'))} {e.get('categoria')} "
            f"{EVENTOS.get(e.get('tipo'), e.get('tipo'))} ({razao_pct(e.get('peso'))})"
            for e in risco.get("eventos") or []
        ],
        "fora": [
            f"{f.get('ticker')}: {f.get('motivo')}"
            for f in risco.get("fora_do_escopo") or []
        ],
    }


def _contagens(contagens: Mapping | None) -> dict[str, Any] | None:
    ativos = (contagens or {}).get("ativos")
    if not isinstance(ativos, Mapping):
        return None
    lentes = [
        {
            "lente": nome,
            "calculadas": c.get("calculadas"),
            "abstidas": sum((c.get("abstidas") or {}).values()),
            "falhas": c.get("falhas"),
            "motivos": sorted(
                (c.get("abstidas") or {}).items(), key=lambda par: (-par[1], par[0])
            ),
        }
        for nome, c in sorted((contagens.get("por_lente") or {}).items())
    ]
    return {
        "analisados": ativos.get("analisados"),
        "com_valor": ativos.get("com_lente_calculada"),
        "so_abstencoes": ativos.get("so_abstencoes"),
        "falhas": ativos.get("falhas"),
        "lentes": lentes,
    }


def resumo(fechamento: Mapping) -> dict[str, Any]:
    """A tela do dia; sem digest, cada parte dele vira o mesmo motivo."""
    digest = fechamento["digest"]
    contagens = _contagens(fechamento["contagens"])
    visao = {
        "motivo_digest": fechamento["motivo_digest"],
        "aviso_digest": fechamento["aviso_digest"],
        "contagens": contagens,
        "motivo_contagens": None
        if contagens
        else fechamento["motivo_contagens"] or leitura.MOTIVO_SEM_CONTAGENS,
    }
    if digest is None:
        return visao | {
            "sem_pregao": False, "acompanhados": [], "universo": [], "problemas": [],
            "saude": [], "avisos": [], "risco": None,
        }  # fmt: skip
    transicoes = digest.get("transicoes") or {}
    return visao | {
        "sem_pregao": digest.get("pregao_desde_o_ultimo_fechamento") is False,
        "acompanhados": _mudancas(transicoes.get("watchlist")),
        "universo": _mudancas(transicoes.get("universo")),
        "problemas": _problemas(digest),
        "saude": _saude(digest),
        "avisos": [
            {
                "tipo": TIPOS.get(a.get("tipo"), str(a.get("tipo"))),
                "motivo": a.get("motivo"),
                "origem": a.get("origem"),
            }
            for a in digest.get("avisos") or []
            if a.get("tipo") != "fonte"  # a fonte já aparece na tabela de saúde
        ],
        "risco": _risco(digest),
    }


# --- Ativo -----------------------------------------------------------------------------------


def _origem_do_preco(proveniencia: Mapping) -> str:
    origem = str(proveniencia.get("fonte_preco") or "fonte não registrada")
    if proveniencia.get("data_preco"):
        return f"{origem}, pregão de {data(proveniencia['data_preco'])}"
    return f"{origem}; {proveniencia.get('motivo_data_preco') or 'data não registrada'}"


def _preco(lentes: list[Mapping]) -> dict[str, Any]:
    """O preço que as lentes calculadas gravaram; sem nenhuma, o motivo."""
    if not lentes:
        return {"valor": None, "origem": None, "motivo": "sem lente gravada neste dia"}
    precos = [
        x["resultado"]["preco"]
        for x in lentes
        if x["resultado"] and _finito(x["resultado"].get("preco"))
    ]
    return {
        "valor": precos[0] if precos else None,
        "origem": _origem_do_preco(lentes[0]["proveniencia"]),
        "motivo": None
        if precos
        else "o fechamento só grava o preço junto de uma lente calculada",
    }


def registro(bruto: Mapping) -> dict[str, Any]:
    """Uma lente num dia: os números gravados ou o motivo da abstenção."""
    resultado = bruto["resultado"] or {}
    abstencao = bruto["abstencao"]
    if abstencao is None and not _finito(resultado.get("valor")):
        abstencao = "registro sem valor numérico"
    dy = resultado.get("dy_bruto_12m")
    criterio = resultado.get("criterio_6pct")
    return {
        "dia": bruto["dia"],
        "lente": bruto["lente"],
        "versao": bruto["versao"],
        "recalculo": bruto["tipo"] == "recalculo",
        "abstencao": abstencao,
        "valor": resultado.get("valor"),
        "distancia": resultado.get("distancia_ao_preco_pct"),
        "regime": REGIMES.get(resultado.get("regime"), resultado.get("regime")),
        "tipo_valor": resultado.get("tipo_valor"),
        "criterio": criterio
        and f"{criterio} (proventos de 12 meses em {razao_pct(dy)} do preço)",
        "premissas": resultado.get("premissas") or [],
        "janela": json.dumps(
            resultado["janela"], ensure_ascii=False, indent=2, sort_keys=True
        )
        if resultado.get("janela")
        else None,
        "hash": bruto["hash_resultado"],
        "execucao": bruto["execucao_id"],
    }


def ativo(bruto: Mapping) -> dict[str, Any]:
    lentes = [
        registro(x) | {"recalculos": [registro(r) for r in x["recalculos"]]}
        for x in bruto["lentes"]
    ]
    return {
        "ticker": bruto["ticker"],
        "situacao": SITUACOES[bruto["situacao"]],
        "motivo": bruto["motivo"],
        "divergente": bruto["divergente"],
        "avisos": bruto["avisos"],
        "motivo_avisos": bruto["motivo_avisos"],
        "preco": _preco(bruto["lentes"]),
        "lentes": lentes,
    }


def analise(bruta: Mapping) -> dict[str, Any]:
    """A análise pedida na hora, no mesmo formato das lentes gravadas."""
    instante = datetime.fromisoformat(bruta["instante"])
    lentes = [
        registro(
            {
                "dia": instante.date().isoformat(),
                "lente": nome,
                "versao": lente.get("versao"),
                "tipo": "original",
                "abstencao": lente.get("abstencao"),
                "resultado": lente,
                "hash_resultado": None,
                "execucao_id": None,
            }
        )
        | {"recalculos": []}
        for nome, lente in sorted(bruta["lentes"].items())
    ]
    preco = bruta["preco"] if _finito(bruta["preco"]) else None
    return {
        "ticker": bruta["ticker"],
        "quando": instante.strftime("%d/%m/%Y às %H:%M"),
        "motivo": bruta["motivo"],
        "avisos": bruta["avisos"],
        "lentes": lentes,
        "preco": {
            "valor": preco,
            "origem": None if preco is None else _origem_do_preco(bruta),
            "motivo": None if preco is not None else "nenhuma fonte devolveu cotação",
        },
    }


def historico(bruto: Mapping) -> dict[str, Any]:
    return {
        "lente": bruto["lente"],
        "total": bruto["total"],
        "registros": [registro(r) for r in bruto["registros"]],
    }


def lista(ativos: list[dict]) -> list[dict]:
    """Uma linha por ativo; a contagem de lentes não é nota nem ordena a lista."""
    return [
        {
            "ticker": a["ticker"],
            "situacao": SITUACOES[a["situacao"]],
            "motivo": a["motivo"],
            "com_valor": [x["lente"] for x in a["lentes"] if x["abstencao"] is None],
            "abstidas": [x["lente"] for x in a["lentes"] if x["abstencao"] is not None],
        }
        for a in ativos
    ]
