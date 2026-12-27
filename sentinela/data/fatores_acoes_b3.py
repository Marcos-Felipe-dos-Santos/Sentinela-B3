"""Fatores documentados da B3 para as bases anuais de Graham/Lynch 2.1.

Manual Câmara B3, pp.176–177: quantidade ajustada = quantidade × F;
bonificação/desdobramento F=1+B, grupamento F=1/RL:
https://www.b3.com.br/data/files/B1/F0/C1/10/76B3D8103152D4C8AC094EA8/MPO%20da%20Camara%20B3.pdf
O JSON CompanyCall não tem dicionário público de `factor` identificado. As conversões
são demonstradas também por eventos oficiais, não inferidas dos preços:
- Cemig, aviso29/04/2024,30,00000002726% de novas ações da mesma espécie:
https://ri.cemig.com.br/docs/Aviso-aos-Acionistas-cemig-2024-04-29-BCtpjgMp.pdf
- Cosan, AGOE30/04/2021,pp.7–8:1→4, corresponde ao campo300:
https://api.mziq.com/mzfilemanager/v2/d/6aa68515-2422-4cc4-bafa-8870ccdfedb0/04bcf9ef-0740-4296-1b61-38541f627539?origin=1
- Cemig,DFP2007,p.101:500→1, corresponde ao campo0,002 (já multiplicativo):
https://ri.cemig.com.br/docs/cemig-2007-12-31-qNw7f9TR.pdf

Outros rótulos e distribuição em espécie distinta não têm conversão presumida.
Não coleta fontes, não lê relógio e não transforma falta de evento em fator1.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from itertools import pairwise

from sentinela.data import proventos_b3 as pb


def _mapa(valor: object, nome: str) -> Mapping:
    if not isinstance(valor, Mapping):
        raise TypeError(f"{nome} ausente ou inválido")
    return valor


def _positivo(valor: object) -> float:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise TypeError("quantidade de ações do documento inválida")
    if not math.isfinite(valor) or valor <= 0:
        raise ValueError("quantidade de ações do documento não positiva ou não finita")
    return float(valor)


def _coleta(valor: object, instante: datetime, por_publicacao: bool = False) -> str:
    """Coleta com fuso e até o as_of; numa data passada (decisão 40), a coleta dos documentos
    da CVM não é critério (a entrega de cada um é conferida nas janelas)."""
    coleta = datetime.fromisoformat(str(valor))
    if coleta.tzinfo is None or coleta.utcoffset() is None:
        raise ValueError("coleta sem fuso ou posterior ao as_of")
    if not por_publicacao and coleta > instante:
        raise ValueError("coleta sem fuso ou posterior ao as_of")
    return str(valor)


def _fator(evento: Mapping) -> float:
    rotulo = evento.get("label")
    if rotulo not in ("DESDOBRAMENTO", "BONIFICACAO", "GRUPAMENTO"):
        raise ValueError(f"evento em ações não demonstrado: {rotulo}")
    numero = pb._numero(evento.get("factor"), "fator oficial B3")
    if isinstance(numero, pb.Abstencao):
        raise TypeError(numero.motivo)
    fator = numero if rotulo == "GRUPAMENTO" else 1 + numero / 100
    if not math.isfinite(fator) or fator <= 0:
        raise ValueError("fator oficial B3 não positivo ou não finito")
    return fator


class SemEventoOficial(ValueError):
    """Nenhum evento do emissor na espécie do ticker dentro do intervalo."""


MOTIVO_SEM_ISINS_DO_EMISSOR = (
    "ISINs do emissor não demonstrados para os eventos em ações"
)


def _isins_do_emissor(relacao: Mapping) -> frozenset[str]:
    """Os ISINs do próprio emissor que acompanham a relação (decisão 51, BUG-3-60)."""
    isins = relacao.get("isins_emissor")
    if (
        not isinstance(isins, (list, tuple))
        or not isins
        or not all(isinstance(i, str) for i in isins)
    ):
        raise ValueError(MOTIVO_SEM_ISINS_DO_EMISSOR)
    return frozenset(isins)


def _fator_do_par(
    eventos: Sequence,
    componentes: Mapping,
    inicio: date,
    fim: date,
    dia: date,
    isins: frozenset[str],
) -> tuple[float, list[dict]]:
    fatores = {classe: 1.0 for classe in componentes}
    encontrados = set()
    vistos = set()
    evidencia = []
    for bruto in eventos:
        evento = _mapa(bruto, "evento em ações")
        isin = evento.get("isinCode")
        if isinstance(isin, str) and isin not in isins and pb.isin_legivel(isin):
            continue
        data_com = pb.ler_data(evento.get("lastDatePrior"))
        if data_com is None:
            raise ValueError("data com do evento em ações inválida")
        if data_com < inicio or data_com > fim:
            continue
        emitido = evento.get("assetIssued")
        if not isinstance(isin, str) or not isinstance(emitido, str):
            raise TypeError("espécie do evento em ações não demonstrada")
        if isin not in isins and not pb.isin_legivel(isin):
            # BUG-4-22: ISIN ilegível fora do emissor não prova a espécie nem outro emissor; o do
            # emissor tem a identidade provada pela pertença ao conjunto (decisão de 25/11/2026).
            raise ValueError("espécie do evento em ações não demonstrada")
        classe = pb.ESPECIE_DO_ISIN.get(isin[6:11])
        if classe is None:
            raise ValueError("espécie do evento em ações não demonstrada")
        classe_emitida = pb.ESPECIE_DO_ISIN.get(emitido[6:11])
        if (
            classe not in componentes
            and classe_emitida is not None
            and classe_emitida not in componentes
        ):
            continue
        if isin not in isins:
            # Mantém o descarte legado quando a série reconhece a espécie do código.
            # Códigos sem espécie e sem ISIN demonstrado já abstêm acima (C3-03b).
            continue
        if data_com in (inicio, fim):
            raise ValueError(
                "data com coincide com encerramento; data ex não demonstrada"
            )
        if emitido != isin or classe not in componentes:
            raise ValueError("evento em espécie distinta sem reconciliação demonstrada")
        aprovacao = pb.ler_data(evento.get("approvedOn"))
        if aprovacao is None or aprovacao >= dia or data_com >= dia:
            raise ValueError("aprovação ou data com do evento não elegível até o as_of")
        chave = tuple(
            evento.get(c)
            for c in (
                "label",
                "factor",
                "isinCode",
                "assetIssued",
                "lastDatePrior",
                "approvedOn",
            )
        )
        if chave in vistos:
            continue
        vistos.add(chave)
        fator = _fator(evento)
        fatores[classe] *= fator
        encontrados.add(classe)
        evidencia.append(dict(evento))
    if not encontrados:
        raise SemEventoOficial(
            "base incompatível sem evento oficial B3 no par documental"
        )
    if encontrados != set(componentes):
        raise ValueError("componente da unit sem evento oficial B3 no par documental")
    if len(set(fatores.values())) != 1:
        raise ValueError("componentes da unit com fatores distintos")
    fator = next(iter(fatores.values()))
    if not math.isfinite(fator) or fator <= 0:
        raise ValueError("fator oficial acumulado não positivo ou não finito")
    return fator, evidencia


def relacao_de_eventos(dados: Mapping) -> object:
    """A relação da B3 ou, se ela se abstém, os eventos em ações que o banco já conhece.

    A coleta velha não serve ao Bazin, mas um desdobramento já gravado continua valendo
    (`dados["eventos_acoes_b3"]`, revisão de 27/12/2026).
    """
    relacao = dados.get("proventos_b3")
    if isinstance(relacao, Mapping) and not relacao.get("abstencao"):
        return relacao
    conhecidos = dados.get("eventos_acoes_b3")
    return conhecidos if isinstance(conhecidos, Mapping) else relacao


def relacao_por_publicacao(dados: Mapping) -> bool:
    """A relação B3 é o bloco montado do banco numa data passada: as duas marcas (decisão 40)."""
    relacao = relacao_de_eventos(dados)
    return (
        dados.get("disponibilidade_por_publicacao") is True
        and isinstance(relacao, Mapping)
        and relacao.get("aprovacao_antes_de_d") is True
    )


def _relacao_de_fatores(
    dados: Mapping, instante: datetime
) -> tuple[Sequence, Mapping, frozenset[str], object, object, str]:
    """Eventos, componentes, ISINs, fonte, proveniência e coleta da relação da B3."""
    relacao = _mapa(relacao_de_eventos(dados), "relação de eventos B3")
    if relacao.get("abstencao"):
        raise ValueError(str(relacao["abstencao"]))
    proveniencia = _mapa(relacao.get("proveniencia"), "proveniência B3")
    fonte = proveniencia.get("fonte")
    if not fonte:
        raise ValueError("fonte B3 não demonstrada")
    # decisão 40 (BUG-3-53): o bloco do banco (`relacao_ate`) numa data passada vale
    # pela publicação; cada evento usado é conferido por aprovação e data com antes de
    # D (`_fator_do_par`). A relação corrente mantém a guarda de coleta (DD-65).
    coleta = _coleta(relacao.get("coleta"), instante, relacao_por_publicacao(dados))
    eventos = relacao.get("eventos_acoes")
    if not isinstance(eventos, (list, tuple)):
        raise TypeError("lista de eventos em ações ausente ou inválida")
    isins = _isins_do_emissor(relacao)
    componentes = pb._componentes(
        dados.get("especie"),
        dados.get("classe_ativo") == "UNIT",
        dados.get("acoes_por_unit"),
    )
    if isinstance(componentes, pb.Abstencao):
        raise TypeError(componentes.motivo)
    return eventos, componentes, isins, fonte, proveniencia, coleta


def _fator_do_par_compativel(
    b3: tuple, razao: float, inicio: date, fim: date, dia: date
) -> tuple[float, list, str | None]:
    """Fator de um par já em (0,9;1,1), que nunca abstém: sem prova, fica 1 com o motivo.

    A bonificação pequena não aparece na razão, mas se acumula ano a ano (ITSA4).
    """
    eventos, componentes, isins = b3[:3]
    try:
        fator, usados = _fator_do_par(eventos, componentes, inicio, fim, dia, isins)
        if any(
            pb.ler_data(e["lastDatePrior"]) >= fim - FOLGA_DO_ENCERRAMENTO for e in usados
        ):
            raise ValueError(MOTIVO_ENCERRAMENTO)
        if not 0.9 < razao / fator < 1.1:
            raise ValueError("razão residual da base incompatível após fator oficial B3")
    except SemEventoOficial:
        return 1.0, [], None
    except (ValueError, KeyError, TypeError, OverflowError) as erro:
        return 1.0, [], str(erro)
    return fator, usados, None


def fatores_da_relacao(dados: Mapping, registros: Sequence, instante: datetime) -> dict:
    """Fatores acumulados até a base final ou abstenção com causa e sem fonte nova.

    O evento oficial vale em qualquer tamanho (decisão de 27/12/2026), mas só o par fora de
    (0,9;1,1) abstém sem ele. `crescimento_sem_fator` é o aumento de ações da janela que
    nenhum evento explica. Quantidades recebidas já estão em unidades pela escala do próprio
    documento. A razão residual, após o fator oficial,
    também deve pertencer ao intervalo. COM no encerramento é ambíguo e não vira EX.
    """
    try:
        if instante.tzinfo is None or instante.utcoffset() is None:
            raise ValueError("as_of exige fuso horário")
        if not isinstance(registros, (list, tuple)) or len(registros) < 2:
            raise ValueError("pares documentais anuais ausentes")
        documentos = sorted(registros, key=lambda r: _mapa(r, "documento")["exercicio"])
        quantidades = [_positivo(r.get("acoes")) for r in documentos]
        fins = [date.fromisoformat(r["fim"]) for r in documentos]
        if any(b <= a for a, b in pairwise(fins)):
            raise ValueError("encerramentos documentais não crescentes")
        razoes = [b / a for a, b in pairwise(quantidades)]
        incompativeis = any(not 0.9 < r < 1.1 for r in razoes)
        b3 = None
        try:
            b3 = _relacao_de_fatores(dados, instante)
        except (ValueError, KeyError, TypeError):
            # sem a relação, só o par fora de (0,9;1,1) abstém
            if incompativeis:
                raise
        if incompativeis:
            fonte, proveniencia, coleta = b3[3:]
        else:
            fontes = [
                _mapa(r.get("proveniencia"), "proveniência documental")
                for r in documentos
            ]
            if any(not p.get("fonte") for p in fontes):
                raise ValueError("fonte documental não demonstrada")
            # DD-65: o ramo documental cai na decisão 40; o da relação B3 corrente (acima)
            # mantém a guarda, o bloco do banco numa data passada não (BUG-3-53)
            por_publicacao = dados.get("disponibilidade_por_publicacao") is True
            coletas = [
                _coleta(p.get("data_coleta"), instante, por_publicacao) for p in fontes
            ]
            coleta = max(coletas, key=datetime.fromisoformat)
            fonte, proveniencia = "Composição do Capital de cada documento", fontes
        evidencias, fatores_pares = [], []
        dia = instante.astimezone(pb.FUSO).date()
        for i, razao in enumerate(razoes):
            par, motivo = (fins[i], fins[i + 1]), None
            if not 0.9 < razao < 1.1:
                eventos, componentes, isins = b3[:3]
                fator, usados = _fator_do_par(eventos, componentes, *par, dia, isins)
            elif b3 is None:
                fator, usados = 1.0, []
            else:
                fator, usados, motivo = _fator_do_par_compativel(b3, razao, *par, dia)
            residual = razao / fator
            if not 0.9 < residual < 1.1:
                raise ValueError(
                    "razão residual da base incompatível após fator oficial B3"
                )
            fatores_pares.append(fator)
            evidencias.append(
                {
                    "anterior": documentos[i]["exercicio"],
                    "posterior": documentos[i + 1]["exercicio"],
                    "razao": razao,
                    "fator": fator,
                    "razao_residual": residual,
                    "eventos": usados,
                    **({"motivo": motivo} if motivo else {}),
                }
            )
        if not incompativeis and any(f != 1 for f in fatores_pares):
            fonte, proveniencia, coleta = b3[3:]
        acumulados = [math.prod(fatores_pares[i:]) for i in range(len(documentos))]
        if any(not math.isfinite(f) or f <= 0 for f in acumulados):
            raise ValueError("fator acumulado não positivo ou não finito")
        return {
            "fonte": fonte,
            "coleta": coleta,
            "proveniencia": proveniencia,
            "inicio": documentos[0]["inicio"],
            "fim": documentos[-1]["fim"],
            "fatores": {
                str(r["exercicio"]): f
                for r, f in zip(documentos, acumulados, strict=True)
            },
            "evidencias": evidencias,
            "crescimento_sem_fator": math.prod(razoes) / math.prod(fatores_pares),
        }
    except (ValueError, KeyError, TypeError, OverflowError, ZeroDivisionError) as erro:
        return {"abstencao": str(erro)}


# 31/12 nunca tem pregão, e o fim de semana antes dele alonga a folga: um evento com data com
# nesses dias pode só valer no ano seguinte (CYRE3, data com 30/12/2025, ex 02/01/2026).
FOLGA_DO_ENCERRAMENTO = timedelta(days=4)
MOTIVO_ENCERRAMENTO = (
    "evento em ações junto do encerramento do exercício: não se demonstra se as ações do "
    "documento já o incluem"
)
MOTIVO_BASE_DO_PRECO = (
    "ações do documento mais recente fora de (0,9; 1,1) da base do exercício final, sem fator "
    "oficial B3 que explique"
)
MOTIVO_BASE_NAO_CONFERIDA = (
    "ações do documento mais recente não puderam ser comparadas com as do exercício final"
)
MOTIVO_BASE_DO_LPA = (
    "base do LPA do exercício {exercicio} não demonstrada: nem antes nem depois do evento"
)


def _eventos_ate_o_preco(
    dados: Mapping, fim: date, dia: date, instante: datetime
) -> tuple[list, Mapping, frozenset[str], str | None]:
    """Eventos com data com depois da folga do encerramento e antes do pregão do preço.

    Quem compra na data com ainda recebe o evento: o preço só muda de base no pregão seguinte.
    O último item é o motivo de a relação não cobrir o período até o preço; com ele, os eventos
    são os que o banco já conhece, se houver. Relação ruim levanta.
    """
    relacao = relacao_de_eventos(dados)
    if not isinstance(relacao, Mapping):
        return [], {}, frozenset(), "relação de eventos B3 ausente"
    if relacao.get("abstencao"):
        return [], {}, frozenset(), str(relacao["abstencao"])
    vigente = dados.get("proventos_b3")
    motivo = None
    if relacao is not vigente:
        motivo = str((vigente or {}).get("abstencao") or "relação de eventos B3 ausente")
    _coleta(relacao.get("coleta"), instante, relacao_por_publicacao(dados))
    eventos = relacao.get("eventos_acoes")
    if not isinstance(eventos, (list, tuple)):
        raise TypeError("lista de eventos em ações ausente ou inválida")
    data_preco = dados.get("data_preco")
    preco_em = date.fromisoformat(str(data_preco)) if data_preco else dia
    escolhidos = []
    for bruto in eventos:
        data_com = pb.ler_data(_mapa(bruto, "evento em ações").get("lastDatePrior"))
        if data_com is None or fim - FOLGA_DO_ENCERRAMENTO <= data_com < preco_em:
            escolhidos.append(bruto)
    if not escolhidos:
        return [], {}, frozenset(), motivo
    componentes = pb._componentes(
        dados.get("especie"),
        dados.get("classe_ativo") == "UNIT",
        dados.get("acoes_por_unit"),
    )
    if isinstance(componentes, pb.Abstencao):
        raise TypeError(componentes.motivo)
    return escolhidos, componentes, _isins_do_emissor(relacao), motivo


def _fator_dos(
    eventos: list, componentes: Mapping, isins: frozenset[str], inicio: date, dia: date
) -> tuple[float, list]:
    if not eventos:
        return 1.0, []
    try:
        return _fator_do_par(eventos, componentes, inicio, dia, dia, isins)
    except SemEventoOficial:
        return 1.0, []


def fator_depois_do_documento(dados: Mapping, referencia: date, instante: datetime) -> float:
    """Fator dos eventos conhecidos entre um documento da CVM e o preço; sem evento, 1."""
    dia = instante.astimezone(pb.FUSO).date()
    eventos, componentes, isins, _ = _eventos_ate_o_preco(dados, referencia, dia, instante)
    inicio = referencia - 2 * FOLGA_DO_ENCERRAMENTO
    return _fator_dos(eventos, componentes, isins, inicio, dia)[0]


def fator_ate_o_preco(dados: Mapping, final: Mapping, instante: datetime) -> dict:
    """Fator oficial entre a base do exercício final e a do preço (F4B-03).

    `fator` divide LPA e VPA; `conferido` diz se a relação da B3 foi lida. As ações do
    documento mais recente conferem o fator dos eventos até a data dele: divergência sem
    explicação, ou quantidade que não pôde ser comparada, levanta `ValueError`. Sem a relação e
    sem divergência, vale o fator dos eventos já conhecidos, com o motivo.
    """
    dia = instante.astimezone(pb.FUSO).date()
    fim = date.fromisoformat(final["fim"])
    eventos, componentes, isins, motivo = _eventos_ate_o_preco(dados, fim, dia, instante)
    inicio = fim - 2 * FOLGA_DO_ENCERRAMENTO
    fator, usados = _fator_dos(eventos, componentes, isins, inicio, dia)
    if any(pb.ler_data(e["lastDatePrior"]) <= fim for e in usados):
        raise ValueError(MOTIVO_ENCERRAMENTO)

    recente = dados.get("acoes_do_documento_recente")
    if isinstance(recente, Mapping) and not recente.get("razao"):
        raise ValueError(MOTIVO_BASE_NAO_CONFERIDA)
    recente = recente or dados.get("base_acionaria_gordon")
    razao = recente.get("razao") if isinstance(recente, Mapping) else None
    referencia = (
        (recente.get("proveniencia") or {}).get("periodo_referencia") if razao else None
    )
    if razao and referencia:
        ate = date.fromisoformat(referencia)
        do_documento, _ = _fator_dos(
            [e for e in usados if pb.ler_data(e["lastDatePrior"]) <= ate],
            componentes, isins, inicio, dia,
        )  # fmt: skip
        if not 0.9 < razao / do_documento < 1.1:
            raise ValueError(MOTIVO_BASE_DO_PRECO)
    return {
        "fator": fator,
        "conferido": motivo is None,
        "eventos": usados,
        **({"motivo": motivo} if motivo else {}),
    }


def fator_do_lpa(exercicio: Mapping, fator: float, acoes_por_papel: float) -> float:
    """Quanto do `fator` do evento seguinte falta aplicar ao LPA do exercício (F4B-03).

    A companhia pode publicar o LPA já na base nova e deixar as ações na antiga (SIMH3 e CYRE3
    em 2025; o CPC 41 manda ajustar pelo evento anterior à autorização do balanço). O lucro ÷
    ações do próprio documento diz em qual base o LPA está: perto de 1, falta o fator inteiro;
    perto do fator, não falta nada. Sem lucro para conferir, falta o fator inteiro.
    """
    lucro, lpa = exercicio.get("lucro_controladores"), exercicio.get("lpa")
    acoes = exercicio.get("acoes")
    if fator == 1 or not all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v
        for v in (lucro, lpa, acoes)
    ):
        return fator
    razao = lucro / acoes * acoes_por_papel / lpa
    if razao <= 0:
        return fator
    base = min((1.0, fator), key=lambda f: abs(math.log(razao / f)))
    if not 0.9 < razao / base < 1.1:
        raise ValueError(MOTIVO_BASE_DO_LPA.format(exercicio=exercicio.get("exercicio")))
    return fator / base
