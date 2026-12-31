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
MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")  # fmt: skip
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
    "lacuna": "Lacuna nos dados",
    "banco": "Banco de dados",
    "universo_vazio": "Nenhum ativo para analisar",
    "plausibilidade": "Resultado fora do comum",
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
ALCANCE_MINIMO = 20.0  # % em cada lado da régua: diferença pequena parece pequena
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


def _moeda(texto: object) -> str | None:
    """`2025-12-31` como `em reais de dez/2025`; resultado antigo não tem a data e fica sem ela."""
    if not texto:
        return None
    try:
        dia = date.fromisoformat(str(texto))
    except ValueError:
        return f"em reais de {texto}"
    return f"em reais de {MESES[dia.month - 1]}/{dia.year}"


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
            "barra": {
                "peso": round(100 * min(max(a["peso"], 0), 1), 2),
                "limite": round(100 * min(max(a["limite"], 0), 1), 2),
            }
            if _finito(a.get("peso")) and _finito(a.get("limite"))
            else None,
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


def _barra(calculadas: object, abstidas: int, falhas: object) -> dict | None:
    """Fim de cada trecho da barra, em porcentagem; o resto dela são as abstenções."""
    feitas = calculadas if _finito(calculadas) else 0
    falhou = falhas if _finito(falhas) else 0
    total = feitas + abstidas + falhou
    if not total:
        return None
    return {
        "calculada": round(100 * feitas / total, 2),
        "falhou": round(100 * (feitas + falhou) / total, 2),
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
    for lente in lentes:
        lente["barra"] = _barra(lente["calculadas"], lente["abstidas"], lente["falhas"])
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
        "moeda": _moeda(resultado.get("moeda_base")) if abstencao is None else None,
        "distancia": resultado.get("distancia_ao_preco_pct"),
        "preco": resultado.get("preco"),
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


def _com_regua(lentes: list[dict]) -> list[dict]:
    """Posição de cada valor numa régua de 0 a 100 com o preço em 50, na mesma escala."""
    distancias = [
        x["distancia"]
        for x in lentes
        if x["abstencao"] is None and _finito(x["distancia"])
    ]
    alcance = max(ALCANCE_MINIMO, *(abs(d) for d in distancias), 0)
    return [
        x
        | {
            "regua": round(50 + 45 * x["distancia"] / alcance, 2)
            if x["abstencao"] is None and _finito(x["distancia"])
            else None
        }
        for x in lentes
    ]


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
        "lentes": _com_regua(lentes),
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
        "lentes": _com_regua(lentes),
        "preco": {
            "valor": preco,
            "origem": None if preco is None else _origem_do_preco(bruta),
            "motivo": None if preco is not None else "nenhuma fonte devolveu cotação",
        },
    }


def _grafico(registros: list[dict]) -> dict[str, Any] | None:
    """Linhas do valor da lente e do preço, do dia mais antigo ao mais novo.

    Só as execuções originais entram. Um dia sem valor interrompe a linha, em vez de ligá-la.
    """
    dias = sorted(
        (r for r in registros if not r["recalculo"]),
        key=lambda registro: registro["dia"],
    )
    series = {
        campo: [
            r[campo] if r["abstencao"] is None and _finito(r[campo]) else None
            for r in dias
        ]
        for campo in ("valor", "preco")
    }
    numeros = [n for serie in series.values() for n in serie if n is not None]
    if sum(n is not None for n in series["valor"]) < 2:
        return None
    menor, maior = min(numeros), max(numeros)
    altura = (maior - menor) or 1

    def linha(serie: list) -> str:
        partes, solto = [], True
        for i, n in enumerate(serie):
            if n is None:
                solto = True
                continue
            x = 100 * i / (len(serie) - 1)
            y = 95 - 90 * (n - menor) / altura
            # "h0" faz o dia isolado aparecer como ponto
            partes.append(f"{'M' if solto else 'L'}{x:.2f} {y:.2f}{'h0' * solto}")
            solto = False
        return "".join(partes)

    return {
        "valor": linha(series["valor"]),
        "preco": linha(series["preco"]),
        "minimo": menor,
        "maximo": maior,
        "primeiro": dias[0]["dia"],
        "ultimo": dias[-1]["dia"],
    }


def historico(bruto: Mapping) -> dict[str, Any]:
    registros = [registro(r) for r in bruto["registros"]]
    return {
        "grafico": _grafico(registros),
        "lente": bruto["lente"],
        "total": bruto["total"],
        "registros": registros,
    }


def lista(ativos: list[dict]) -> list[dict]:
    """Uma linha por ativo; a contagem de lentes não é nota nem ordena a lista."""
    return [
        {
            "ticker": a["ticker"],
            "codigo": a["situacao"],
            "situacao": SITUACOES[a["situacao"]],
            "motivo": a["motivo"],
            "com_valor": [x["lente"] for x in a["lentes"] if x["abstencao"] is None],
            "abstidas": [x["lente"] for x in a["lentes"] if x["abstencao"] is not None],
        }
        for a in ativos
    ]


# --- Carteira --------------------------------------------------------------------------------


def _positivo(valor: object) -> bool:
    return _finito(valor) and valor > 0


def carteira(bruta: Mapping) -> dict[str, Any]:
    """Posições com valor, variação e peso; um preço que falta tira o total e os pesos."""
    linhas = []
    for p in bruta["posicoes"]:
        qtd, medio, preco = (
            v if _positivo(v) else None
            for v in (p["quantidade"], p["preco_medio"], p["preco"])
        )
        linhas.append(
            p
            | {
                "preco": preco,
                "custo": qtd * medio if qtd and medio else None,
                "valor": qtd * preco if qtd and preco else None,
                "variacao": 100 * (preco / medio - 1) if preco and medio else None,
            }
        )

    def total(campo: str) -> float | None:
        valores = [x[campo] for x in linhas]
        return math.fsum(valores) if valores and None not in valores else None

    valor, custo = total("valor"), total("custo")
    for linha in linhas:
        peso = linha["valor"] / valor if valor else None
        linha |= {"peso": peso, "largura": peso and round(100 * peso, 2)}
    return {
        "pregao": bruta["pregao"],
        "linhas": linhas,
        "sem_preco": [x["ticker"] for x in linhas if x["preco"] is None]
        if bruta["pregao"]
        else [],
        "valor": valor,
        "custo": custo,
        "variacao": 100 * (valor / custo - 1) if valor and custo else None,
    }


def concentracao(fechamento: Mapping) -> dict[str, Any]:
    """O quadro do digest do dia; sem digest, o motivo."""
    if fechamento["digest"] is None:
        return {"motivo": fechamento["motivo_digest"]}
    return _risco(fechamento["digest"])


# --- Risco da carteira -----------------------------------------------------------------------


def _pontos_percentuais(valor: object) -> str:
    return numero(valor, 1) + " p.p."


# campo do relatório, nome na tela, chave do valor e formato
METRICAS = (
    ("volatilidade", "Volatilidade anual", "valor", razao_pct),
    ("drawdown", "Maior queda", "valor", razao_pct),
    ("correlacao_ibovespa", "Correlação com o Ibovespa", "valor", numero),
    ("sensibilidade_juros", "Juros reais, +1 p.p.", "coeficiente_pp", _pontos_percentuais),
)  # fmt: skip


def _detalhe_da_metrica(campo: str, metrica: Mapping) -> str:
    if campo == "sensibilidade_juros":
        return f"R² {numero(metrica['r2'])}, {metrica['n']} semanas"
    return f"{metrica['n']} pregões"


def _metricas(quadro: Mapping) -> list[dict[str, Any]]:
    """As quatro medidas de um ativo ou da carteira: número pronto ou motivo."""
    medidas = []
    for campo, nome, chave, formato in METRICAS:
        metrica = quadro[campo]
        motivo = metrica["motivo"]
        if motivo is None and not _finito(metrica[chave]):
            motivo = "número fora do formato esperado"
        medidas.append(
            {
                "nome": nome,
                "motivo": motivo,
                "valor": None if motivo else formato(metrica[chave]),
                "detalhe": None if motivo else _detalhe_da_metrica(campo, metrica),
            }
        )
    return medidas


def _motivos(ativos: list[dict]) -> list[dict[str, str]]:
    """Cada motivo uma vez, com os ativos e as medidas que ele deixou sem valor."""
    por_motivo: dict[str, dict[str, list[str]]] = {}
    for ativo_ in ativos:
        for medida in ativo_["medidas"]:
            if medida["motivo"]:
                casos = por_motivo.setdefault(medida["motivo"], {})
                casos.setdefault(ativo_["ticker"], []).append(medida["nome"])
    return [
        {
            "motivo": motivo,
            "casos": "; ".join(
                f"{t} ({', '.join(nomes)})" for t, nomes in casos.items()
            ),
        }
        for motivo, casos in por_motivo.items()
    ]


def _matriz(correlacoes: Mapping, tickers: list[str]) -> dict[str, Any] | None:
    """A matriz dos ativos com ao menos um par calculado; os demais ficam listados fora."""
    pares = {
        frozenset(par.split("|")): c
        for par, c in correlacoes.items()
        if c["motivo"] is None and _finito(c["valor"])
    }
    if not correlacoes:
        return None
    dentro = [t for t in tickers if any(t in par for par in pares)]

    def celula(a: str, b: str) -> dict[str, Any]:
        par = pares.get(frozenset((a, b)))
        if a == b or par is None:
            return {"valor": None, "mesmo": a == b, "tom": None}
        # O tom acompanha só a força da relação, de 0 a 4; o sinal está no número.
        tom = min(4, int(5 * abs(par["valor"])))
        return {"valor": par["valor"], "mesmo": False, "tom": tom}

    contagens = [c["n"] for c in pares.values()]
    return {
        "tickers": dentro,
        "linhas": [
            {"ticker": a, "celulas": [celula(a, b) for b in dentro]} for a in dentro
        ],
        "fora": [t for t in tickers if t not in dentro],
        "minimo": min(contagens, default=None),
        "maximo": max(contagens, default=None),
    }


def risco(lido: Mapping, atuais: list[str]) -> dict[str, Any]:
    """O relatório de risco gravado; `atuais` são os tickers da carteira de agora."""
    if lido["motivo"]:
        return {"dia": lido["dia"], "motivo": lido["motivo"]}
    relatorio = lido["relatorio"]
    try:
        carteira_ = relatorio["carteira"]
        if carteira_.get("motivo"):
            return {"dia": lido["dia"], "motivo": carteira_["motivo"]}
        ativos = [
            {"ticker": t, "medidas": _metricas(quadro)}
            for t, quadro in relatorio["ativos"].items()
        ]
        fora = relatorio["concentracao"]["fora_do_escopo"]
        calculados = {a["ticker"] for a in ativos} | {f["ticker"] for f in fora}
        return {
            "dia": lido["dia"],
            "motivo": None,
            "janela": relatorio["janela"],
            "carteira": _metricas(carteira_),
            "ativos": ativos,
            "motivos": _motivos(ativos),
            "matriz": _matriz(relatorio["correlacoes"], [a["ticker"] for a in ativos]),
            "fora": [f"{f['ticker']}: {f['motivo']}" for f in fora],
            "entraram": sorted(set(atuais) - calculados),
            "sairam": sorted(calculados - set(atuais)),
        }
    except (KeyError, TypeError, ValueError, AttributeError):
        return {"dia": lido["dia"], "motivo": "relatório fora do formato esperado"}
