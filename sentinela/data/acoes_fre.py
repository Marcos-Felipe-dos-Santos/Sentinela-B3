"""Ações do FRE conferidas pela DRE (ficha F4-D01c, decisão 45; aprovada em 03/12/2026).

Para exercício de 2010 a 2019 sem Composição do Capital na DFP, a conta `f` (Número de Ações,
Ex-Tesouraria) do item 3.1 do Formulário de Referência dá o total de ações ex-tesouraria, se:
- a linha é do mesmo CNPJ e do mesmo exercício social (início e fim) da DFP;
- o `ID_Documento` da seção junta ao `ID_DOC` do índice do FRE com CNPJ, referência e versão,
  e essa versão foi entregue (`DT_RECEB`) antes do dia de D;
- o perímetro é o consolidado, o da DRE consolidada; campo vazio não prova perímetro;
- a escala declarada (`Unidade` = 1, `Mil` = 1000) é a que o LPA básico de toda classe
  documentada no FCA ou na DRE confirma, com `0,1 ≤ r ≤ 10`.

Funções puras: o provedor entrega as linhas dos CSVs (com o arquivo de origem em `_arquivo`) e
o lucro e o LPA da DFP. O total confere só a magnitude: não dá a proporção ON/PN nem a unit.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from datetime import date
from decimal import Decimal, InvalidOperation

from sentinela.data.acoes_cvm import Abstencao, inferir_escala
from sentinela.domain.units import Escala

PRIMEIRO_EXERCICIO, ULTIMO_EXERCICIO = 2010, 2019
CONTA = "f"
PERIMETRO = "Consolidado"
PERIMETRO_INDIVIDUAL = "Individual"  # BUG-4-54: o da DRE individual (F4-D14)
ESCALAS = {"UNIDADE": Escala.UNIDADE, "MIL": Escala.MIL}
ORIGEM = "ações do FRE (outro documento do lucro), conferidas pelo LPA"

MOTIVO_AUSENTE = "conta f do FRE ausente para o exercício social da DFP"
MOTIVO_INTERVALO = "exercício social da conta f do FRE diverge do da DFP"
MOTIVO_VERSAO = "versão do FRE sem prova no índice de entregas"
MOTIVO_ENTREGA = "FRE do exercício entregue no dia da análise ou depois"
MOTIVO_PERIMETRO = "perímetro da conta f do FRE não demonstrado como consolidado"
MOTIVO_PERIMETRO_INDIVIDUAL = (
    "perímetro da conta f do FRE não demonstrado como individual, o da DRE"
)
MOTIVO_CONFLITO = "linhas da conta f do FRE conflitantes"
MOTIVO_QUANTIDADE = "quantidade da conta f do FRE ausente, não finita ou não positiva"
MOTIVO_UNIDADE = "unidade documental da conta f do FRE sem interpretação documentada"
MOTIVO_UNIT = "o total do FRE não decompõe a unit"
MOTIVO_LUCRO = "lucro dos controladores ausente, não finito ou zero para conferir o FRE"
MOTIVO_SEM_LPA = "sem LPA básico da DRE para conferir o FRE"
MOTIVO_CLASSE = "classe {classe} sem LPA básico válido e único para conferir o FRE"
MOTIVO_ESCALA = "escala da conta f do FRE não conferida pelo LPA da classe {classe}"
MOTIVO_CONTRADITA = "escala declarada no FRE contradita pelo LPA da classe {classe}"


def _data(texto: object) -> date | None:
    try:
        return date.fromisoformat(str(texto).strip())
    except ValueError:
        return None


def _texto(linha: Mapping, coluna: str) -> str:
    return str(linha.get(coluna) or "").strip()


# Proveniência da carga do índice (arquivo, fonte, coleta e SHA-256), quando o leitor a traz.
_PROVENIENCIA_ENTREGA = ("_arquivo", "_fonte", "_coleta", "_sha256")


def _entrega(linha: Mapping, entregas: Iterable[Mapping], cnpj: str) -> dict | None:
    """A entrega do índice que prova a versão da linha (ID, CNPJ, referência e versão).

    BUG-4-50: identificador ausente não prova nada, nem quando o índice omite o mesmo campo.
    """
    if not all(
        _texto(linha, coluna)
        for coluna in ("ID_Documento", "Versao", "Data_Referencia")
    ):
        return None
    provas = {
        (
            _texto(e, "DT_RECEB"),
            _texto(e, "LINK_DOC"),
            *(e.get(chave) for chave in _PROVENIENCIA_ENTREGA),
        )
        for e in entregas
        if _texto(e, "ID_DOC") == _texto(linha, "ID_Documento")
        and _texto(e, "CNPJ_CIA") == cnpj
        and _texto(e, "DT_REFER") == _texto(linha, "Data_Referencia")
        and _texto(e, "VERSAO") == _texto(linha, "Versao")
    }
    if len(provas) != 1:
        return None
    ((recebido, link, *origem),) = provas
    dia = _data(recebido)
    if dia is None:
        return None
    return {"dt_receb": dia, "link": link} | {
        f"entrega_{chave[1:]}": valor
        for chave, valor in zip(_PROVENIENCIA_ENTREGA, origem, strict=True)
    }


def selecionar(
    linhas: Iterable[Mapping],
    entregas: Iterable[Mapping],
    *,
    cnpj: str,
    inicio: str,
    fim: str,
    dia: date,
    perimetro: str = PERIMETRO,
) -> dict | Abstencao:
    """A conta `f` do FRE mais recente entregue antes de `dia` para o exercício da DFP.

    Itens 1 e 2 da ficha. `dia` é o dia de D, sempre exigido (também na análise do dia): só
    vale a versão com `DT_RECEB` anterior a ele. Entre os FREs que trazem o exercício, vale a
    referência mais nova entregue antes de D; nela, só o perímetro da DRE (`perimetro`: o
    consolidado, ou o individual na exceção do F4-D14, BUG-4-54), com valor (comparado como
    número), escala, versão e documento únicos.
    """
    linhas, entregas = list(linhas), list(entregas)
    candidatas = [
        linha
        for linha in linhas
        if _texto(linha, "CNPJ_Companhia") == cnpj
        and _texto(linha, "Codigo_Conta") == CONTA
        and _data(_texto(linha, "Data_Inicio_Exercicio_Social")) == _data(inicio)
        and _data(_texto(linha, "Data_Fim_Exercicio_Social")) == _data(fim)
        and _data(inicio) is not None
        and _data(fim) is not None
    ]
    if not candidatas:
        mesmo_ano = any(
            _texto(linha, "CNPJ_Companhia") == cnpj
            and _texto(linha, "Codigo_Conta") == CONTA
            and _texto(linha, "Data_Fim_Exercicio_Social")[:4] == str(fim)[:4]
            for linha in linhas
        )
        return Abstencao(MOTIVO_INTERVALO if mesmo_ano else MOTIVO_AUSENTE)
    provadas = [
        (linha, entrega)
        for linha in candidatas
        if (entrega := _entrega(linha, entregas, cnpj)) is not None
    ]
    if not provadas:
        return Abstencao(MOTIVO_VERSAO)
    disponiveis = [
        (linha, entrega) for linha, entrega in provadas if entrega["dt_receb"] < dia
    ]
    if not disponiveis:
        return Abstencao(MOTIVO_ENTREGA)
    referencia = max(_texto(linha, "Data_Referencia") for linha, _ in disponiveis)
    do_documento = [
        (linha, entrega)
        for linha, entrega in disponiveis
        if _texto(linha, "Data_Referencia") == referencia
    ]
    consolidadas = [
        (linha, entrega)
        for linha, entrega in do_documento
        if _texto(linha, "Informacao_Financeira") == perimetro
    ]
    if not consolidadas:
        return Abstencao(
            MOTIVO_PERIMETRO if perimetro == PERIMETRO else MOTIVO_PERIMETRO_INDIVIDUAL
        )
    valores = {
        (_quantidade(_texto(linha, "Valor")) or _texto(linha, "Valor"),
         _texto(linha, "Escala_Moeda").upper(),
         _texto(linha, "Versao"), _texto(linha, "ID_Documento"))
        for linha, _ in consolidadas
    }  # fmt: skip
    if len(valores) != 1:
        return Abstencao(MOTIVO_CONFLITO)
    linha, entrega = consolidadas[0]
    return {
        "valor": _texto(linha, "Valor"),
        "escala": _texto(linha, "Escala_Moeda"),
        "cnpj": cnpj,
        "inicio": inicio,
        "fim": fim,
        "referencia": referencia,
        "versao": _texto(linha, "Versao"),
        "documento": _texto(linha, "ID_Documento"),
        "entrega": entrega["dt_receb"].isoformat(),
        "link": entrega["link"],
        "perimetro": perimetro,
        "arquivo": linha.get("_arquivo"),
        "fonte": linha.get("_fonte"),
        "coleta": linha.get("_coleta"),
        "hash_sha256": linha.get("_sha256"),
    } | {
        chave: valor for chave, valor in entrega.items() if chave.startswith("entrega_")
    }


def _quantidade(valor: str) -> float | None:
    try:
        numero = Decimal(valor)
    except InvalidOperation:
        return None
    if not numero.is_finite() or numero <= 0:
        return None
    quantidade = float(numero)
    # BUG-4-51: o float e o produto pela maior escala precisam ser representáveis e positivos
    if not 0 < quantidade < math.inf or not math.isfinite(
        quantidade * Escala.MIL.fator
    ):
        return None
    return quantidade


def _finito_nao_nulo(valor: object) -> bool:
    return (
        isinstance(valor, (int, float))
        and not isinstance(valor, bool)
        and math.isfinite(valor)
        and valor != 0
    )


def conferir(
    selecionada: Mapping,
    *,
    lucro_controladores: object,
    lpa_por_classe: Mapping,
    eh_unit: bool,
    classes_documentadas: Iterable[str] = (),
) -> dict | Abstencao:
    """Itens 3 a 5 da ficha: quantidade, escala declarada e conferência pelo LPA básico.

    `lpa_por_classe` é o `lpa_basico_por_classe` da DRE do mesmo exercício (lista de valores
    ou `Abstencao` por classe). Toda classe documentada precisa de um LPA válido e único e da
    mesma escala, igual à declarada. `classes_documentadas` inclui as classes do FCA mesmo
    quando a DRE omite a linha ou traz zero (sem LPA informado).
    """
    if eh_unit:
        return Abstencao(MOTIVO_UNIT)
    quantidade = _quantidade(str(selecionada.get("valor") or ""))
    if quantidade is None:
        return Abstencao(MOTIVO_QUANTIDADE)
    declarada = ESCALAS.get(str(selecionada.get("escala") or "").strip().upper())
    if declarada is None:
        return Abstencao(MOTIVO_UNIDADE)
    if not _finito_nao_nulo(lucro_controladores):
        return Abstencao(MOTIVO_LUCRO)
    classes = set(lpa_por_classe).union(classes_documentadas)
    if not classes:
        return Abstencao(MOTIVO_SEM_LPA)
    razoes = {}
    for classe in sorted(classes):
        valores = lpa_por_classe.get(classe)
        if (
            isinstance(valores, Abstencao)
            or not isinstance(valores, (list, tuple))
            or len(set(valores)) != 1
            or not _finito_nao_nulo(valores[0])
        ):
            return Abstencao(MOTIVO_CLASSE.format(classe=classe))
        try:
            inferida = inferir_escala(lucro_controladores, quantidade, valores[0])
        except (
            ValueError,
            ZeroDivisionError,
            OverflowError,
        ):  # BUG-4-51: razão não representável
            inferida = None
        if inferida is None:
            return Abstencao(MOTIVO_ESCALA.format(classe=classe))
        escala, razao = inferida
        if escala is not declarada:
            return Abstencao(MOTIVO_CONTRADITA.format(classe=classe))
        razoes[classe] = {"lpa_basico": valores[0], "razao": razao}
    return {
        "acoes": quantidade * declarada.fator,
        "escala": declarada.name,
        "razoes": razoes,
    }


def acoes_do_fre(
    ano: int,
    *,
    linhas: Iterable[Mapping],
    entregas: Iterable[Mapping],
    cnpj: str | None,
    inicio: str | None,
    fim: str | None,
    dia: date,
    lucro_controladores: object,
    lpa_por_classe: Mapping,
    eh_unit: bool,
    proveniencia_dfp: Mapping | None,
    perimetro: str = PERIMETRO,
    classes_documentadas: Iterable[str] = (),
) -> dict | None:
    """A ligação inteira, com a proveniência dos dois documentos (item 6 da ficha).

    `None` fora de 2010 a 2019. Senão, `acoes` (total ex-tesouraria já escalado) ou `None`
    com o `motivo` e a `etapa` que impediram a ligação.
    """
    if not PRIMEIRO_EXERCICIO <= ano <= ULTIMO_EXERCICIO:
        return None
    registro: dict = {"acoes": None, "origem": ORIGEM, "dfp": proveniencia_dfp}
    if not cnpj or not inicio or not fim:
        return registro | {"motivo": MOTIVO_AUSENTE, "etapa": "seleção"}
    selecionada = selecionar(
        linhas,
        entregas,
        cnpj=cnpj,
        inicio=inicio,
        fim=fim,
        dia=dia,
        perimetro=perimetro,
    )
    if isinstance(selecionada, Abstencao):
        return registro | {"motivo": selecionada.motivo, "etapa": "seleção"}
    registro["fre"] = selecionada
    conferida = conferir(
        selecionada,
        lucro_controladores=lucro_controladores,
        lpa_por_classe=lpa_por_classe,
        eh_unit=eh_unit,
        classes_documentadas=classes_documentadas,
    )
    if isinstance(conferida, Abstencao):
        return registro | {"motivo": conferida.motivo, "etapa": "conferência"}
    return registro | {
        "acoes": conferida["acoes"],
        "conferencia": {"escala": conferida["escala"], "classes": conferida["razoes"]},
    }
