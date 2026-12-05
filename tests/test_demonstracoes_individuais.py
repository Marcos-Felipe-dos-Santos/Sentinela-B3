"""F4-D14: demonstrações individuais quando a companhia não tem controladas (decisão 55).

Ficha por ação, proposta F4-D01d, e regra D5 da ficha de bancos, aprovadas pelo Marcos em
03/12/2026. Sem BPP consolidado entregue na DFP, o BPP e a DRE individuais do mesmo documento
valem para o modelo e para as contas quando o BPA individual prova a ausência de controladas;
falta de evidência abstém como antes.

DFPs no leiaute oficial da CVM, gravadas por `carga_cvm` e lidas pelo `CVMProviderEm`. As contas
de PL, lucro e controladas repetem os valores da ficha (BRAP3, DFP 2024; ABCB4, DFP 2025); o
CD_CVM, o comparativo do banco, a DVA e as demais linhas são sintéticos, não são dados do mercado.
"""

import sqlite3
import zipfile
from contextlib import closing
from datetime import UTC, date, datetime

import pytest

from sentinela.data import contas_cvm, individuais
from sentinela.data.pit import carga_cvm, leitura
from sentinela.data.pit.remontagem import _cabecalho, _csv, _grupo
from sentinela.data.store import migracoes
from sentinela.services import historico

COLETA = "2026-12-05T12:00:00+00:00"
EMPRESA = {
    "cnpj": "03.847.461/0001-92", "cd": "90001", "nome": "HOLDING SEM CONTROLADAS",
    "ano": 2024, "receb": "2025-03-25",
}  # fmt: skip
BANCO = {
    "cnpj": "28.195.667/0001-06", "cd": "90002", "nome": "BANCO SEM CONTROLADAS",
    "ano": 2025, "receb": "2026-02-06",
}  # fmt: skip
PL_EMPRESA, LUCRO_EMPRESA = 8_483_367_000.0, 1_192_208_000.0
PL_BANCO, LUCRO_BANCO = 6_758_948_000.0, 1_002_000_000.0


def _linhas_empresa(
    controladas="0", controladas_abertura="0", consolidado=False, lucro="1192208",
    pl_abertura="7834019",
):  # fmt: skip
    ano = EMPRESA["ano"]
    fim, abertura = f"{ano}-12-31", f"{ano - 1}-12-31"
    linhas = [
        ("BPA_ind", "ÚLTIMO", "", fim, "1", "Ativo Total", "9000000"),
        ("BPA_ind", "ÚLTIMO", "", fim, "1.02.02.01.01", "Participações em Coligadas", "500"),
        ("BPA_ind", "PENÚLTIMO", "", abertura, "1", "Ativo Total", "8000000"),
        ("BPP_ind", "ÚLTIMO", "", fim, "2", "Passivo Total", "9000000"),
        ("BPP_ind", "ÚLTIMO", "", fim, "2.03", "Patrimônio Líquido", "8483367"),
        ("BPP_ind", "PENÚLTIMO", "", abertura, "2.03", "Patrimônio Líquido", pl_abertura),
        ("DRE_ind", "ÚLTIMO", f"{ano}-01-01", fim, "3.11", "Lucro/Prejuízo do Período",
         lucro),
        ("DRE_ind", "ÚLTIMO", f"{ano}-01-01", fim, "3.05",
         "Resultado Antes do Resultado Financeiro e dos Tributos", "1100000"),
        ("DVA_ind", "ÚLTIMO", f"{ano}-01-01", fim, "7.04.01",
         "Depreciação, Amortização e Exaustão", "-25000"),
        ("DRE_ind", "ÚLTIMO", f"{ano}-01-01", fim, "3.99.01.01", "ON", "3.00000"),
        ("DRE_ind", "PENÚLTIMO", f"{ano - 1}-01-01", abertura, "3.11",
         "Lucro/Prejuízo do Período", "1896619"),
        ("DVA_ind", "ÚLTIMO", f"{ano}-01-01", fim, "7.08.04.01",
         "Juros sobre o Capital Próprio", "100000"),
        ("DVA_ind", "ÚLTIMO", f"{ano}-01-01", fim, "7.08.04.02", "Dividendos", "200000"),
    ]  # fmt: skip
    if controladas is not None:
        linhas.append(
            ("BPA_ind", "ÚLTIMO", "", fim, "1.02.02.01.02", "Participações em Controladas",
             controladas)
        )  # fmt: skip
    if controladas_abertura is not None:
        linhas.append(
            ("BPA_ind", "PENÚLTIMO", "", abertura, "1.02.02.01.02",
             "Participações em Controladas", controladas_abertura)
        )  # fmt: skip
    if consolidado:  # BPP consolidado entregue, sem números
        linhas.append(
            ("BPP_con", "ÚLTIMO", "", fim, "2.03", "Patrimônio Líquido Consolidado", "")
        )
    return linhas


def _linhas_banco(controladas="0", controladas_abertura="0", dva=True):
    ano = BANCO["ano"]
    fim, abertura = f"{ano}-12-31", f"{ano - 1}-12-31"
    linhas = [
        ("BPA_ind", "ÚLTIMO", "", fim, "1", "Ativo Total", "90000000"),
        ("BPA_ind", "ÚLTIMO", "", fim, "1.03.01.02", "Participações em Controladas",
         controladas),
        ("BPA_ind", "ÚLTIMO", "", fim, "1.05.03", "Participações em Controladas", "0"),
        ("BPA_ind", "PENÚLTIMO", "", abertura, "1.05.03", "Participações em Controladas",
         controladas_abertura),
        ("BPP_ind", "ÚLTIMO", "", fim, "2.03", "Provisões", "123456"),
        ("BPP_ind", "ÚLTIMO", "", fim, "2.07", "Patrimônio Líquido", "6758948"),
        ("BPP_ind", "PENÚLTIMO", "", abertura, "2.03", "Provisões", "100000"),
        ("BPP_ind", "PENÚLTIMO", "", abertura, "2.07", "Patrimônio Líquido", "6000000"),
        ("DRE_ind", "ÚLTIMO", f"{ano}-01-01", fim, "3.11",
         "Lucro ou Prejuízo Líquido do Período", "1002000"),
    ]  # fmt: skip
    if dva:
        linhas.append(
            (
                "DVA_ind",
                "ÚLTIMO",
                f"{ano}-01-01",
                fim,
                "7.09.04.02",
                "Dividendos",
                "501000",
            )
        )
    return linhas


def _dfp(caminho, companhia, linhas, *, receb=None):
    ano = companhia["ano"]
    comum = {
        "CNPJ_CIA": companhia["cnpj"], "DT_REFER": f"{ano}-12-31", "VERSAO": "1",
        "DENOM_CIA": companhia["nome"], "CD_CVM": companhia["cd"],
    }  # fmt: skip
    indice = [
        "CNPJ_CIA", "DT_REFER", "VERSAO", "DENOM_CIA", "CD_CVM", "CATEG_DOC", "ID_DOC",
        "DT_RECEB", "LINK_DOC",
    ]  # fmt: skip
    entrega = comum | {
        "CATEG_DOC": "DFP", "ID_DOC": "1" + companhia["cd"],
        "DT_RECEB": receb or companhia["receb"], "LINK_DOC": "",
    }  # fmt: skip
    por_demonstracao: dict[str, list[dict]] = {}
    for dem, ordem, inicio, fim, conta, descricao, valor in linhas:
        por_demonstracao.setdefault(dem, []).append(
            comum | {
                "GRUPO_DFP": _grupo(dem), "MOEDA": "REAL", "ESCALA_MOEDA": "MIL",
                "ORDEM_EXERC": ordem, "DT_INI_EXERC": inicio, "DT_FIM_EXERC": fim,
                "CD_CONTA": conta, "DS_CONTA": descricao, "VL_CONTA": valor,
                "ST_CONTA_FIXA": "S",
            }
        )  # fmt: skip
    with zipfile.ZipFile(caminho, "w") as zf:
        zf.writestr(f"dfp_cia_aberta_{ano}.csv", _csv(indice, [entrega]))
        for dem, membros in por_demonstracao.items():
            zf.writestr(
                f"dfp_cia_aberta_{dem}_{ano}.csv", _csv(_cabecalho(dem), membros)
            )
    return caminho


def _provedor(conn, tmp_path, companhia, linhas, d, **dfp):
    migracoes.aplicar(conn)
    arquivo = _dfp(tmp_path / f"dfp_{companhia['ano']}.zip", companhia, linhas, **dfp)
    carga_cvm.carregar(conn, arquivo, tipo="DFP", fonte="cvm", coleta=COLETA)
    return historico.CVMProviderEm(conn, d, tmp_path / "pit", leitura.ESTRITO)


def _exercicio(provedor, companhia, d, modelo="empresa"):
    """Como a cascata no corte: o documento comprovado e o exercício dele."""
    ano, versao, dt_refer = provedor.documento_anual_mais_recente(
        int(companhia["cd"]), d.date()
    )
    extra = {"versao_final": versao, "dt_refer_final": dt_refer}
    extra |= {} if modelo == "empresa" else {"modelo": modelo}
    return provedor.calcular_indicadores(
        int(companhia["cd"]), anos=1, ano_final=ano, **extra
    )[ano]


D_EMPRESA = datetime(2025, 6, 2, 15, tzinfo=UTC)
D_BANCO = datetime(2026, 6, 1, 15, tzinfo=UTC)


# --- prova pura -------------------------------------------------------------------------------


def _bpa(*linhas):
    return [{"CD_CONTA": c, "DS_CONTA": d, "VL_CONTA": v} for c, d, v in linhas]


CONTROLADAS = "Participações em Controladas"


@pytest.mark.parametrize(
    ("modelo", "linhas", "esperado"),
    [
        ("empresa", [("1.02.02.01.02", CONTROLADAS, 0.0)], ("1.02.02.01.02",)),
        (
            "empresa",
            [("1.02.02.01.02", CONTROLADAS, 0.0), ("1.02.02.01.01", "Coligadas", 9.0)],
            ("1.02.02.01.02",),
        ),
        (
            "banco",
            [("1.03.01.02", CONTROLADAS, 0.0), ("1.05.03", CONTROLADAS, 0)],
            ("1.03.01.02", "1.05.03"),
        ),
        ("banco", [("1.05.03", CONTROLADAS, "0")], ("1.05.03",)),
        (
            "empresa",
            [("1.02.02.01.02", CONTROLADAS, 5.0)],
            individuais.MOTIVO_CONTROLADAS,
        ),
        (
            "empresa",
            [("1.02.02.01.02", CONTROLADAS, -1.0)],
            individuais.MOTIVO_CONTROLADAS,
        ),
        (
            "empresa",
            [("1.02.02.01.02", CONTROLADAS, float("nan"))],
            individuais.MOTIVO_CONTROLADAS,
        ),
        (
            "empresa",
            [("1.02.02.01.02", CONTROLADAS, "")],
            individuais.MOTIVO_CONTROLADAS,
        ),
        (
            "empresa",
            [("1.02.02.01.02", CONTROLADAS, 0.0), ("1.02.02.01.02", CONTROLADAS, 3.0)],
            individuais.MOTIVO_CONTROLADAS,
        ),
        (
            "banco",
            [("1.03.01.02", CONTROLADAS, 0.0), ("1.05.03", CONTROLADAS, 7.0)],
            individuais.MOTIVO_CONTROLADAS,
        ),
        (
            "empresa",
            [("1.02.02.01.01", "Coligadas", 0.0)],
            individuais.MOTIVO_SEM_PROVA,
        ),
        (
            "empresa",
            [("1.02.02.01.02", "Outra Conta", 0.0)],
            individuais.MOTIVO_SEM_PROVA,
        ),
        (
            "empresa",
            [
                ("1.02.02.01.02", CONTROLADAS, 0.0),
                ("1.02.02.01.02", "Outra Conta", 5.0),
            ],
            individuais.MOTIVO_CONTROLADAS,
        ),
        ("banco", [("1.02.02.01.02", CONTROLADAS, 0.0)], individuais.MOTIVO_SEM_PROVA),
        (
            "seguradora",
            [("1.02.02.01.02", CONTROLADAS, 0.0)],
            individuais.MOTIVO_SEM_PROVA,
        ),
        ("empresa", [], individuais.MOTIVO_SEM_PROVA),
    ],
)
def test_prova_de_ausencia_de_controladas(modelo, linhas, esperado):
    resultado = individuais.sem_controladas(_bpa(*linhas), modelo, contas_cvm.tabela())

    if isinstance(esperado, str):
        assert resultado == esperado
    else:
        assert resultado == individuais.Prova(
            modelo, tuple(f"{c} participacoes em controladas = 0" for c in esperado)
        )


def test_pares_individuais_nao_valem_no_consolidado():
    """O consolidado continua só com os pares das DFs consolidadas (golden igual)."""
    linhas = [
        {"CD_CONTA": "2.03", "DS_CONTA": "Patrimônio Líquido", "VL_CONTA": 1.0},
        {"CD_CONTA": "3.11", "DS_CONTA": "Lucro/Prejuízo do Período", "VL_CONTA": 2.0},
    ]
    consolidado = contas_cvm.tabela_do_perimetro(individual=False)
    individual = contas_cvm.tabela_do_perimetro(individual=True)

    assert individual == contas_cvm.tabela()
    assert set(consolidado) < set(individual)
    for campo in ("pl_total", "lucro_liquido"):
        leitura_con = contas_cvm.ler_conta(linhas, campo, "empresa", consolidado)
        assert leitura_con.motivo == contas_cvm.MOTIVO_SEM_CORRESPONDENCIA
    assert contas_cvm.ler_conta(linhas, "pl_total", "empresa", individual).valor == 1.0
    assert (
        contas_cvm.ler_conta(linhas, "lucro_liquido", "empresa", individual).valor
        == 2.0
    )


# --- e2e pelo produtor histórico --------------------------------------------------------------


def test_e2e_holding_sem_controladas_le_o_individual(tmp_path):
    """[e2e] ZIP oficial → `carga_cvm` → banco → `CVMProviderEm` → cascata (BRAP3 da ficha)."""
    with closing(sqlite3.connect(":memory:")) as conn:
        provedor = _provedor(conn, tmp_path, EMPRESA, _linhas_empresa(), D_EMPRESA)
        ind = _exercicio(provedor, EMPRESA, D_EMPRESA)
        modelo = provedor.modelo_do_documento(int(EMPRESA["cd"]), ind)
        serie = provedor.indicadores_da_serie(
            int(EMPRESA["cd"]), 2024, versao_final="1", dt_refer_final="2024-12-31"
        )[2024]
        gordon = provedor.gordon_do_documento(int(EMPRESA["cd"]), ind, D_EMPRESA)

    assert (ind["cvm_dt_refer"], ind["cvm_versao"]) == ("2024-12-31", "1")
    assert ind["patrimonio_liquido"] == PL_EMPRESA
    assert ind["lucro_liquido"] == LUCRO_EMPRESA
    assert ind["pl_controladores"] == PL_EMPRESA
    assert ind["lucro_controladores"] == LUCRO_EMPRESA
    assert ind["reservas_controladores"] == {}
    assert ind["roe"] is not None
    assert ind["lpa_divulgado_por_especie"] == {"ON": 3.0}
    assert ind["ativo_total"] == 9_000_000_000.0
    assert ind["ebitda"] == 1_125_000_000.0  # EBIT e D&A da DVA individual
    assert modelo == "empresa"
    prova = ind["individual"]
    assert prova == {
        "perimetro": individuais.PROVENIENCIA,
        "modelo": "empresa",
        "controladas": ["1.02.02.01.02 participacoes em controladas = 0"],
        "pares": {
            "pl": "2.03 patrimonio liquido",
            "lucro": "3.11 lucro/prejuizo do periodo",
        },
    }
    assert ind["proveniencia"]["perimetro"] == individuais.PROVENIENCIA
    assert ind["proveniencia"]["data_entrega"] == "2025-03-25"
    assert serie["perimetro"].endswith(f"/empresa/{individuais.PROVENIENCIA}")
    evidencia = serie["evidencia_comparabilidade"]
    assert evidencia.startswith(
        "mesmo CNPJ 03847461000192, modelo empresa demonstrado no BPP; lucro e PL do "
        "próprio emissor, sem controladas no BPA individual; documento "
    )
    assert evidencia.endswith(
        ", referência 2024-12-31, versão 1; contiguidade exigida na janela"
    )
    assert serie["pl_inicial_controladores"] == 7_834_019_000.0
    assert serie["pl_inicial_proveniencia"]["demonstrativo"] == "BPP_ind PENÚLTIMO"
    assert (serie["dividendos"], serie["jcp"]) == (200_000_000.0, 100_000_000.0)
    assert gordon["modelo"] == "empresa"
    assert gordon["lucro_controladores"] == LUCRO_EMPRESA
    assert gordon["pl_inicial_controladores"] == 7_834_019_000.0
    assert gordon["proventos_controladores"] == 300_000_000.0


def test_e2e_banco_sem_controladas_rota_de_banco_e_pl_na_2_07(tmp_path):
    """ABCB4 da ficha: a 2.03 (Provisões) não é PL; com abertura provada, o Gordon do banco lê."""
    with closing(sqlite3.connect(":memory:")) as conn:
        provedor = _provedor(conn, tmp_path, BANCO, _linhas_banco(), D_BANCO)
        ind = _exercicio(provedor, BANCO, D_BANCO, modelo="banco")
        modelo = provedor.modelo_do_documento(int(BANCO["cd"]), ind)
        gordon = provedor.gordon_do_documento(int(BANCO["cd"]), ind, D_BANCO)

    assert modelo == "banco"
    assert ind["patrimonio_liquido"] == PL_BANCO
    assert ind["pl_controladores"] == PL_BANCO
    assert ind["lucro_controladores"] == LUCRO_BANCO
    assert ind["individual"]["modelo"] == "banco"
    assert ind["individual"]["controladas"] == [
        "1.03.01.02 participacoes em controladas = 0",
        "1.05.03 participacoes em controladas = 0",
    ]
    assert gordon["modelo"] == "banco"
    assert gordon["pl_inicial_controladores"] == 6_000_000_000.0
    assert gordon["lucro_controladores"] == LUCRO_BANCO
    assert gordon["proventos_controladores"] == 501_000_000.0


@pytest.mark.parametrize(
    ("abertura", "motivo"),
    [
        ("10", individuais.MOTIVO_ABERTURA_INCOMPATIVEL),
        (None, individuais.MOTIVO_ABERTURA_NAO_DEMONSTRADA),
    ],
    ids=["controlada-na-abertura", "abertura-sem-prova"],
)
def test_e2e_banco_sem_prova_na_abertura_abstem_o_gordon(tmp_path, abertura, motivo):
    linhas = [
        linha
        for linha in _linhas_banco(controladas_abertura=abertura or "0")
        if abertura is not None or linha[1] != "PENÚLTIMO" or linha[0] != "BPA_ind"
    ]
    with closing(sqlite3.connect(":memory:")) as conn:
        provedor = _provedor(conn, tmp_path, BANCO, linhas, D_BANCO)
        ind = _exercicio(provedor, BANCO, D_BANCO, modelo="banco")
        modelo = provedor.modelo_do_documento(int(BANCO["cd"]), ind)
        gordon = provedor.gordon_do_documento(int(BANCO["cd"]), ind, D_BANCO)
        serie = provedor.indicadores_da_serie(
            int(BANCO["cd"]),
            2025,
            "banco",
            versao_final="1",
            dt_refer_final="2025-12-31",
        )[2025]

    assert modelo == "banco"  # o roteamento é do documento de fechamento
    assert ind["pl_controladores"] == PL_BANCO
    assert (ind["roe"], ind["roe_motivo"]) == (None, motivo)  # D5: ROE exige a abertura
    assert gordon == {"abstencao": motivo}
    assert serie["pl_inicial_controladores"] is None
    assert serie["pl_inicial_motivo"] == motivo


def test_e2e_banco_sem_dva_abstem_o_gordon_mesmo_com_a_abertura(tmp_path):
    with closing(sqlite3.connect(":memory:")) as conn:
        provedor = _provedor(conn, tmp_path, BANCO, _linhas_banco(dva=False), D_BANCO)
        ind = _exercicio(provedor, BANCO, D_BANCO, modelo="banco")
        gordon = provedor.gordon_do_documento(int(BANCO["cd"]), ind, D_BANCO)
        serie = provedor.indicadores_da_serie(
            int(BANCO["cd"]),
            2025,
            "banco",
            versao_final="1",
            dt_refer_final="2025-12-31",
        )[2025]

    assert gordon == {"abstencao": "DFP anual sem DRE, BPP ou DVA individual"}
    assert serie["pl_inicial_controladores"] == 6_000_000_000.0
    assert (serie["dividendos"], serie["jcp"]) == (None, None)
    assert serie["proventos_motivos"] == {
        "dividendos": "DVA indisponível no documento",
        "jcp": "DVA indisponível no documento",
    }


@pytest.mark.parametrize(
    ("linhas", "motivo"),
    [
        (_linhas_empresa(controladas="1500"), individuais.MOTIVO_CONTROLADAS),
        (_linhas_empresa(controladas=None), individuais.MOTIVO_SEM_PROVA),
        (_linhas_empresa(controladas=""), individuais.MOTIVO_CONTROLADAS),
        (
            [
                (d, o, "2024-02-01" if c == "3.11" and o == "ÚLTIMO" else i, f, c, n, v)
                for d, o, i, f, c, n, v in _linhas_empresa()
            ],
            individuais.MOTIVO_EXERCICIO,
        ),
        (
            [
                *_linhas_empresa(),
                (
                    "BPP_ind",
                    "ÚLTIMO",
                    "",
                    "2024-12-31",
                    "2.07",
                    "Patrimônio Líquido",
                    "1",
                ),
            ],
            individuais.MOTIVO_MODELO,
        ),
    ],
    ids=[
        "com-controladas",
        "conta-ausente",
        "valor-invalido",
        "dre-fora-do-exercicio",
        "pl-de-empresa-e-de-banco",
    ],
)
def test_e2e_sem_prova_abstem_como_antes(tmp_path, linhas, motivo):
    with closing(sqlite3.connect(":memory:")) as conn:
        provedor = _provedor(conn, tmp_path, EMPRESA, linhas, D_EMPRESA)
        ind = _exercicio(provedor, EMPRESA, D_EMPRESA)
        modelo = provedor.modelo_do_documento(int(EMPRESA["cd"]), ind)
        gordon = provedor.gordon_do_documento(int(EMPRESA["cd"]), ind, D_EMPRESA)

    for campo in (
        "patrimonio_liquido", "lucro_liquido", "pl_controladores", "lucro_controladores",
        "roe", "ativo_total", "lpa_divulgado",
    ):  # fmt: skip
        assert ind[campo] is None, campo
    assert "individual" not in ind
    assert ind["individual_motivo"] == motivo
    assert (ind["cvm_dt_refer"], ind["cvm_versao"]) == (None, None)
    assert ind["proveniencia"]["data_entrega"] is None  # nenhum documento usado
    assert modelo is None
    assert "abstencao" in gordon


def test_e2e_consolidado_entregue_sem_numeros_nao_usa_o_individual(tmp_path):
    """GA2b: o BPP consolidado entregue sem números não equivale a falta de entrega."""
    with closing(sqlite3.connect(":memory:")) as conn:
        provedor = _provedor(
            conn, tmp_path, EMPRESA, _linhas_empresa(consolidado=True), D_EMPRESA
        )
        ind = provedor.calcular_indicadores(int(EMPRESA["cd"]), anos=1, ano_final=2024)[
            2024
        ]

    assert ind["patrimonio_liquido"] is None
    assert ind["pl_controladores"] is None
    assert "individual" not in ind and "individual_motivo" not in ind
    assert (
        ind["cvm_dt_refer"] == "2024-12-31"
    )  # o documento consolidado ficou selecionado


def test_e2e_entrega_em_d_nao_seleciona_o_individual(tmp_path):
    with closing(sqlite3.connect(":memory:")) as conn:
        provedor = _provedor(
            conn, tmp_path, EMPRESA, _linhas_empresa(), D_EMPRESA, receb="2025-06-02"
        )
        with pytest.raises(ValueError, match="sem versão entregue antes do corte"):
            provedor.documento_anual_mais_recente(int(EMPRESA["cd"]), date(2025, 6, 2))


def test_selecao_do_documento_individual_antes_da_entrega_e_no_dia_seguinte(tmp_path):
    with closing(sqlite3.connect(":memory:")) as conn:
        provedor = _provedor(conn, tmp_path, EMPRESA, _linhas_empresa(), D_EMPRESA)
        selecionado = provedor.documento_anual_mais_recente(
            int(EMPRESA["cd"]), date(2025, 3, 26)
        )

    assert selecionado == (2024, "1", "2024-12-31")


def test_e2e_lucro_e_pl_do_emissor_ausentes_abstem_com_o_motivo(tmp_path):
    """Com a prova do perímetro, a falta do lucro (ou PL de abertura inválido) abstém o campo."""
    linhas = _linhas_empresa(lucro=None, pl_abertura="")
    linhas = [linha for linha in linhas if linha[-1] is not None]
    with closing(sqlite3.connect(":memory:")) as conn:
        provedor = _provedor(conn, tmp_path, EMPRESA, linhas, D_EMPRESA)
        ind = _exercicio(provedor, EMPRESA, D_EMPRESA)
        serie = provedor.indicadores_da_serie(
            int(EMPRESA["cd"]), 2024, versao_final="1", dt_refer_final="2024-12-31"
        )[2024]

    assert ind["individual"]["pares"]["lucro"] is None
    assert ind["pl_controladores"] == PL_EMPRESA
    assert ind["lucro_controladores"] is None
    assert ind["roe_motivo"] == f"lucro individual: {contas_cvm.MOTIVO_LINHA_AUSENTE}"
    assert serie["pl_inicial_controladores"] is None
    assert (
        serie["pl_inicial_motivo"]
        == f"PL individual: {contas_cvm.MOTIVO_VALOR_INVALIDO}"
    )
