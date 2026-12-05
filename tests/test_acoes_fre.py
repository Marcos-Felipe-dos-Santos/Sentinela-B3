"""F4-D12a: ações do FRE conferidas pela DRE (ficha F4-D01c, aprovada em 03/12/2026).

Casos do aceite da ficha no nível da função: espécie única, classes convergentes, classe sem
LPA, classes divergentes, Unidade contradita, entrega em D, versão sem prova, quantidade ou LPA
inválidos, intervalo e perímetro divergentes e unit. Números sintéticos; o exemplo independente
da ficha (lucro de R$ 4 milhões, f = 2.000.000 em Unidade, LPA de R$ 2) é o caso base.
"""

import math
from datetime import date

import pytest

from sentinela.data import acoes_fre as fre
from sentinela.data.acoes_cvm import Abstencao

CNPJ = "11.111.111/0001-11"
INICIO, FIM = "2015-01-01", "2015-12-31"
D = date(2017, 6, 1)
ARQUIVO = {"fonte": "fre_cia_aberta_2016.zip", "sha256": "1" * 64}


# F4-D12c: a proveniência completa do lado do FRE (coleta e SHA-256 do arquivo)
FONTE_FRE = (
    "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/fre_cia_aberta_2016.zip"
)
COLETA_FRE = "2026-11-16T17:51:58+00:00"
SHA_FRE = "f" * 64


def _linha(**muda):
    linha = {
        "CNPJ_Companhia": CNPJ,
        "Data_Referencia": "2016-01-01",
        "Versao": "3",
        "ID_Documento": "700",
        "Data_Inicio_Exercicio_Social": INICIO,
        "Data_Fim_Exercicio_Social": FIM,
        "Codigo_Conta": "f",
        "Valor": "2000000.00000000",
        "Informacao_Financeira": "Consolidado",
        "Escala_Moeda": "Unidade",
        "_arquivo": ARQUIVO,
        "_fonte": FONTE_FRE,
        "_coleta": COLETA_FRE,
        "_sha256": SHA_FRE,
    }
    return linha | muda


def _entrega(**muda):
    entrega = {
        "CNPJ_CIA": CNPJ,
        "DT_REFER": "2016-01-01",
        "VERSAO": "3",
        "ID_DOC": "700",
        "DT_RECEB": "2016-05-30",
        "LINK_DOC": "http://rad/700",
    }
    return entrega | muda


def _ligar(linhas=None, entregas=None, *, lucro=4_000_000.0, lpa=None, eh_unit=False,
           dia=D, ano=2015, inicio=INICIO, fim=FIM):  # fmt: skip
    return fre.acoes_do_fre(
        ano,
        linhas=[_linha()] if linhas is None else linhas,
        entregas=[_entrega()] if entregas is None else entregas,
        cnpj=CNPJ,
        inicio=inicio,
        fim=fim,
        dia=dia,
        lucro_controladores=lucro,
        lpa_por_classe={"ON": [2.0]} if lpa is None else lpa,
        eh_unit=eh_unit,
        proveniencia_dfp={"fonte": "DFP 2015"},
    )


def test_especie_unica_confirma_a_escala_declarada_do_exemplo_da_ficha():
    ligada = _ligar()

    assert ligada["acoes"] == 2_000_000.0
    assert ligada["origem"] == fre.ORIGEM
    assert ligada["conferencia"] == {
        "escala": "UNIDADE",
        "classes": {"ON": {"lpa_basico": 2.0, "razao": pytest.approx(1.0)}},
    }
    assert ligada["fre"] | {"arquivo": None} == {
        "valor": "2000000.00000000",
        "escala": "Unidade",
        "cnpj": CNPJ,
        "inicio": INICIO,
        "fim": FIM,
        "referencia": "2016-01-01",
        "versao": "3",
        "documento": "700",
        "entrega": "2016-05-30",
        "link": "http://rad/700",
        "perimetro": "Consolidado",
        "arquivo": None,
        "fonte": FONTE_FRE,
        "coleta": COLETA_FRE,
        "hash_sha256": SHA_FRE,
        # índice sem a proveniência da carga (o leitor do banco a traz; e2e no test_ligacao_fre)
        "entrega_arquivo": None,
        "entrega_fonte": None,
        "entrega_coleta": None,
        "entrega_sha256": None,
    }
    assert ligada["fre"]["arquivo"] == ARQUIVO
    assert ligada["dfp"] == {"fonte": "DFP 2015"}


def test_escala_mil_declarada_e_conferida():
    ligada = _ligar([_linha(Valor="2000", Escala_Moeda="Mil")])

    assert ligada["acoes"] == 2_000_000.0
    assert ligada["conferencia"]["escala"] == "MIL"


def test_unidade_contradita_pelo_lpa_abstem():
    """Exemplo da ficha: f = 2.000 em Unidade dá razões 1.000 e 1; a inferência aponta milhar."""
    ligada = _ligar([_linha(Valor="2000")])

    assert ligada["acoes"] is None
    assert ligada["motivo"] == fre.MOTIVO_CONTRADITA.format(classe="ON")
    assert ligada["etapa"] == "conferência"
    assert (
        ligada["fre"]["documento"] == "700"
    )  # a etapa e o documento ficam registrados


def test_classes_convergentes_ligam_com_a_razao_de_cada_uma():
    ligada = _ligar(lpa={"ON": [1.9], "PN": [2.1]})

    assert ligada["acoes"] == 2_000_000.0
    assert set(ligada["conferencia"]["classes"]) == {"ON", "PN"}


@pytest.mark.parametrize(
    ("lpa", "classe"),
    [
        ({"ON": [2.0], "PN": Abstencao("LPA divulgado inválido para a espécie")}, "PN"),
        ({"ON": [2.0], "PN": []}, "PN"),
        ({"ON": [2.0], "PN": [2.0, 2.2]}, "PN"),  # linhas conflitantes
        ({"ON": [math.nan]}, "ON"),
        ({"ON": [0.0]}, "ON"),
        ({"ON": [True]}, "ON"),
        ({"ON": 2.0}, "ON"),
    ],
    ids=["abstida", "vazia", "conflitante", "nan", "zero", "booleano", "sem-lista"],
)
def test_classe_sem_lpa_valido_e_unico_abstem(lpa, classe):
    ligada = _ligar(lpa=lpa)

    assert ligada["acoes"] is None
    assert ligada["motivo"] == fre.MOTIVO_CLASSE.format(classe=classe)


def test_classes_divergentes_abstem_sem_escolher_a_que_convem():
    """A ON confirma a Unidade; a PN, com LPA mil vezes menor, aponta milhar."""
    ligada = _ligar(lpa={"ON": [2.0], "PN": [0.002]})

    assert ligada["acoes"] is None
    assert ligada["motivo"] == fre.MOTIVO_CONTRADITA.format(classe="PN")


def test_razao_fora_da_faixa_abstem():
    ligada = _ligar(lpa={"ON": [50.0]})  # r = 0,04 em unidade e 0,00004 em milhar

    assert ligada["motivo"] == fre.MOTIVO_ESCALA.format(classe="ON")


def test_lpa_de_sinal_oposto_ao_lucro_abstem():
    ligada = _ligar(lpa={"ON": [-2.0]})

    assert ligada["motivo"] == fre.MOTIVO_ESCALA.format(classe="ON")


def test_prejuizo_com_lpa_negativo_liga():
    ligada = _ligar(lucro=-4_000_000.0, lpa={"ON": [-2.0]})

    assert ligada["acoes"] == 2_000_000.0


def test_sem_lpa_na_dre_abstem():
    assert _ligar(lpa={})["motivo"] == fre.MOTIVO_SEM_LPA


@pytest.mark.parametrize("lucro", [None, 0.0, math.inf, math.nan, True, "4000000"])
def test_lucro_invalido_abstem(lucro):
    assert _ligar(lucro=lucro)["motivo"] == fre.MOTIVO_LUCRO


@pytest.mark.parametrize("valor", ["", "abc", "0", "-5", "NaN", "Infinity"])
def test_quantidade_invalida_abstem(valor):
    ligada = _ligar([_linha(Valor=valor)])

    assert ligada["motivo"] == fre.MOTIVO_QUANTIDADE


@pytest.mark.parametrize("escala", ["", "Milhão", "Unidades"])
def test_unidade_sem_interpretacao_documentada_abstem(escala):
    assert _ligar([_linha(Escala_Moeda=escala)])["motivo"] == fre.MOTIVO_UNIDADE


def test_unit_abstem_porque_o_total_nao_decompoe_a_unit():
    ligada = _ligar(eh_unit=True)

    assert ligada["acoes"] is None
    assert ligada["motivo"] == fre.MOTIVO_UNIT


def test_entrega_no_dia_de_d_abstem_e_na_vespera_liga():
    no_dia = _ligar(entregas=[_entrega(DT_RECEB="2017-06-01")])
    vespera = _ligar(entregas=[_entrega(DT_RECEB="2017-05-31")])

    assert no_dia["motivo"] == fre.MOTIVO_ENTREGA
    assert no_dia["etapa"] == "seleção"
    assert vespera["acoes"] == 2_000_000.0


@pytest.mark.parametrize(
    "entregas",
    [
        [],
        [_entrega(ID_DOC="701")],
        [_entrega(CNPJ_CIA="22.222.222/0001-22")],
        [_entrega(DT_REFER="2017-01-01")],
        [_entrega(VERSAO="2")],
        [_entrega(DT_RECEB="sem data")],
        [
            _entrega(),
            _entrega(DT_RECEB="2016-06-30"),
        ],  # duas entregas para a mesma versão
    ],
    ids=["sem-indice", "id", "cnpj", "referencia", "versao", "data", "ambigua"],
)
def test_versao_sem_prova_no_indice_abstem(entregas):
    assert _ligar(entregas=entregas)["motivo"] == fre.MOTIVO_VERSAO


def test_referencia_mais_nova_entregue_antes_de_d_prevalece():
    """O exercício de 2015 está no FRE de 2016 e no de 2017; vale o mais novo entregue antes de D."""
    linhas = [
        _linha(),
        _linha(Data_Referencia="2017-01-01", ID_Documento="800", Valor="2100000"),
    ]
    entregas = [
        _entrega(),
        _entrega(DT_REFER="2017-01-01", ID_DOC="800", DT_RECEB="2017-05-31"),
    ]

    assert _ligar(linhas, entregas)["acoes"] == 2_100_000.0
    assert _ligar(linhas, entregas, dia=date(2017, 5, 31))["acoes"] == 2_000_000.0


def test_referencia_mais_nova_sem_prova_nao_derruba_a_anterior_provada():
    linhas = [_linha(), _linha(Data_Referencia="2017-01-01", ID_Documento="800")]

    assert _ligar(linhas)["fre"]["referencia"] == "2016-01-01"


@pytest.mark.parametrize(
    ("perimetro", "motivo"),
    [
        ("Individual", fre.MOTIVO_PERIMETRO),
        ("", fre.MOTIVO_PERIMETRO),  # campo vazio não prova perímetro
        ("consolidado", fre.MOTIVO_PERIMETRO),
    ],
)
def test_perimetro_nao_consolidado_abstem(perimetro, motivo):
    assert _ligar([_linha(Informacao_Financeira=perimetro)])["motivo"] == motivo


def test_individual_ao_lado_do_consolidado_nao_atrapalha():
    linhas = [_linha(), _linha(Informacao_Financeira="Individual", Valor="1")]

    assert _ligar(linhas)["acoes"] == 2_000_000.0


@pytest.mark.parametrize(
    "outra",
    [{"Valor": "2100000"}, {"Escala_Moeda": "Mil"}],
    ids=["valor", "escala"],
)
def test_linhas_consolidadas_conflitantes_abstem(outra):
    assert _ligar([_linha(), _linha(**outra)])["motivo"] == fre.MOTIVO_CONFLITO


def test_linha_consolidada_repetida_igual_liga():
    assert _ligar([_linha(), _linha()])["acoes"] == 2_000_000.0


@pytest.mark.parametrize(
    ("muda", "motivo"),
    [
        ({"Data_Inicio_Exercicio_Social": "2015-04-01"}, fre.MOTIVO_INTERVALO),
        ({"Data_Fim_Exercicio_Social": "2015-11-30"}, fre.MOTIVO_INTERVALO),
        ({"Data_Fim_Exercicio_Social": "2014-12-31"}, fre.MOTIVO_AUSENTE),
        ({"CNPJ_Companhia": "22.222.222/0001-22"}, fre.MOTIVO_AUSENTE),
        ({"Codigo_Conta": "h"}, fre.MOTIVO_AUSENTE),
    ],
    ids=["inicio", "fim", "outro-ano", "outro-cnpj", "outra-conta"],
)
def test_intervalo_ou_identidade_divergente_abstem(muda, motivo):
    ligada = _ligar([_linha(**muda)])

    assert ligada["acoes"] is None
    assert ligada["motivo"] == motivo
    assert ligada["etapa"] == "seleção"


@pytest.mark.parametrize(("inicio", "fim"), [(None, FIM), (INICIO, None), ("x", FIM)])
def test_exercicio_da_dfp_sem_datas_abstem(inicio, fim):
    assert _ligar(inicio=inicio, fim=fim)["motivo"] in {
        fre.MOTIVO_AUSENTE,
        fre.MOTIVO_INTERVALO,
    }


def test_sem_cnpj_abstem():
    ligada = fre.acoes_do_fre(
        2015, linhas=[_linha()], entregas=[_entrega()], cnpj=None, inicio=INICIO, fim=FIM,
        dia=D, lucro_controladores=4e6, lpa_por_classe={"ON": [2.0]}, eh_unit=False,
        proveniencia_dfp=None,
    )  # fmt: skip

    assert ligada["motivo"] == fre.MOTIVO_AUSENTE


@pytest.mark.parametrize("ano", [2009, 2020])
def test_fora_de_2010_a_2019_nao_se_aplica(ano):
    assert _ligar(ano=ano) is None


@pytest.mark.parametrize("ano", [2010, 2019])
def test_bordas_de_2010_e_2019_se_aplicam(ano):
    assert _ligar(ano=ano)["acoes"] == 2_000_000.0


def test_quantidade_de_uma_acao_e_valida():
    ligada = _ligar([_linha(Valor="1")], lucro=2.0, lpa={"ON": [2.0]})

    assert ligada["acoes"] == 1.0


@pytest.mark.parametrize(("inicio", "fim"), [(None, FIM), (INICIO, None)])
def test_exercicio_sem_data_abstem_antes_da_selecao(inicio, fim):
    ligada = _ligar(inicio=inicio, fim=fim)

    assert (ligada["motivo"], ligada["etapa"]) == (fre.MOTIVO_AUSENTE, "seleção")
    assert "fre" not in ligada


@pytest.mark.parametrize(
    "outra",
    [{"ID_Documento": "701"}, {"Versao": "4"}],
    ids=["documento", "versao"],
)
def test_duas_versoes_provadas_na_mesma_referencia_conflitam(outra):
    linhas = [_linha(), _linha(**outra)]
    entregas = [
        _entrega(),
        _entrega(
            ID_DOC=outra.get("ID_Documento", "700"), VERSAO=outra.get("Versao", "3")
        ),
    ]

    assert _ligar(linhas, entregas)["motivo"] == fre.MOTIVO_CONFLITO


def test_valor_igual_escrito_de_outro_jeito_nao_conflita():
    linhas = [_linha(), _linha(Valor="2000000")]

    assert _ligar(linhas)["acoes"] == 2_000_000.0
