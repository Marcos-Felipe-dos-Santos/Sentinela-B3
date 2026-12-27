"""BUG-4B-09: de janeiro até a entrega da DFP, a companhia de exercício civil ficava sem CVM.

O seletor só recuava um exercício. Em 04/01/2027, o de 2026 ainda não tem DFP, e todas as lentes
de empresas e bancos se abstinham (DD-101). Decisão do Marcos de 27/12/2026: vale a DFP de 2025
até a de 2026 ser entregue, com aviso, no prazo de 15 meses que Gordon e Bancos já usam.

DFPs sintéticas: 2025 entregue em 10/03/2026 e 2026 entregue em 20/03/2027.
"""

import zipfile
from datetime import UTC, date, datetime

import pytest

import market_engine
from cvm_provider import CVMProvider
from sentinela.data.janelas_fundamentais import entradas
from tests.regressao.test_bug_4_23_dfp_ano_anterior_fora_do_corte import _dfp
from tests.test_cvm_series import CD_CVM, CNPJ
from tests.test_janelas_fundamentais import dados_exemplo
from tests.test_market_engine import _engine

LUCRO_2025, LUCRO_2026 = 100, 900  # escala MIL
ENTREGA_2026 = f"{CNPJ};2026-12-31;1;{CD_CVM};DFP;2027-03-20\n"
SEM_DFP = "exercício anterior"


def _ausente(ano):
    erro = OSError(f"DFP {ano} ausente no teste")
    erro.response = type("R", (), {"status_code": 404})()
    return erro


def _provedor(
    tmp_path, monkeypatch, *, indice_2026=ENTREGA_2026, lucros_2026=(LUCRO_2026,), sem=()
) -> CVMProvider:
    linhas_2026 = [("2026-12-31", "1", "2026-01-01", v) for v in lucros_2026]
    arquivos = {
        2025: _dfp(
            tmp_path / "dfp_2025.zip",
            2025,
            [("2025-12-31", "1", "2025-01-01", LUCRO_2025)],
            f"{CNPJ};2025-12-31;1;{CD_CVM};DFP;2026-03-10\n",
        ),
        2026: _dfp(tmp_path / "dfp_2026.zip", 2026, linhas_2026, indice_2026),
    }
    provedor = CVMProvider(cache_dir=str(tmp_path / "cache"))

    def baixar(ano):
        if ano in sem or ano not in arquivos:
            raise _ausente(ano)
        return arquivos[ano]

    def sem_itr(ano):
        raise OSError("ITR fora do teste")

    monkeypatch.setattr(provedor, "baixar_dfp", baixar)
    monkeypatch.setattr(provedor, "baixar_itr", sem_itr)
    return provedor


def _as_of(dia: date) -> datetime:
    return datetime(dia.year, dia.month, dia.day, 15, tzinfo=UTC)


@pytest.mark.parametrize(
    ("dia", "esperado"),
    [
        (date(2026, 12, 31), 2025),
        (date(2027, 1, 1), 2025),
        (date(2027, 3, 20), 2025),  # entregue no próprio dia: ainda não
        (date(2027, 3, 21), 2026),
        (date(2027, 6, 1), 2026),
    ],
)
def test_vale_a_ultima_dfp_entregue(tmp_path, monkeypatch, dia, esperado):
    provedor = _provedor(tmp_path, monkeypatch)

    assert provedor.documento_anual_mais_recente(CD_CVM, dia) == (
        esperado, "1", f"{esperado}-12-31",
    )  # fmt: skip
    assert provedor.exercicio_anual_mais_recente(CD_CVM, dia) == esperado
    recorte = provedor.recorte_em(_as_of(dia))
    assert recorte.exercicio_anual_mais_recente(CD_CVM, dia) == esperado


@pytest.mark.parametrize(
    ("dia", "vale"), [(date(2027, 3, 31), True), (date(2027, 4, 1), False)]
)
def test_companhia_que_nao_entrega_no_prazo_volta_a_abster(tmp_path, monkeypatch, dia, vale):
    provedor = _provedor(tmp_path, monkeypatch, indice_2026="", lucros_2026=())

    if vale:
        assert provedor.documento_anual_mais_recente(CD_CVM, dia)[0] == 2025
        assert provedor.exercicio_anual_mais_recente(CD_CVM, dia) == 2025
    else:
        with pytest.raises(ValueError, match=SEM_DFP):
            provedor.documento_anual_mais_recente(CD_CVM, dia)
        assert provedor.exercicio_anual_mais_recente(CD_CVM, dia) == 2026


@pytest.mark.parametrize("com_codigo", [True, False], ids=["com_cd_cvm", "sem_cd_cvm"])
def test_dfp_entregue_sem_numeros_nao_recua(tmp_path, monkeypatch, com_codigo):
    """F4-H01: o documento existe; os números de 2025 não o substituem."""
    indice = f"{CNPJ};2026-12-31;1;{CD_CVM if com_codigo else ''};DFP;2027-02-20\n"
    provedor = _provedor(tmp_path, monkeypatch, indice_2026=indice, lucros_2026=())
    dia = date(2027, 3, 1)

    with pytest.raises(ValueError, match=SEM_DFP):
        provedor.documento_anual_mais_recente(CD_CVM, dia)
    assert provedor.exercicio_anual_mais_recente(CD_CVM, dia) == 2026


def test_arquivo_sem_indice_de_entregas_nao_prova_a_falta(tmp_path, monkeypatch):
    provedor = _provedor(tmp_path, monkeypatch)
    sem_indice = tmp_path / "sem_indice.zip"
    with zipfile.ZipFile(tmp_path / "dfp_2026.zip") as zi, zipfile.ZipFile(sem_indice, "w") as zo:
        for nome in zi.namelist():
            if nome != "dfp_cia_aberta_2026.csv":
                zo.writestr(nome, zi.read(nome))
    baixar = provedor.baixar_dfp
    monkeypatch.setattr(
        provedor, "baixar_dfp", lambda ano: sem_indice if ano == 2026 else baixar(ano)
    )

    assert provedor.exercicio_anual_mais_recente(CD_CVM, date(2027, 1, 4)) == 2026
    with pytest.raises(OSError, match="índice de entregas"):
        provedor.documento_anual_mais_recente(CD_CVM, date(2027, 1, 4))


def test_falha_de_rede_na_dfp_anterior_nao_vira_recuo(tmp_path, monkeypatch):
    provedor = _provedor(tmp_path, monkeypatch)
    baixar = provedor.baixar_dfp

    def com_falha(ano):
        if ano == 2026:
            raise OSError("tempo esgotado")
        return baixar(ano)

    monkeypatch.setattr(provedor, "baixar_dfp", com_falha)

    for seletor in (provedor.documento_anual_mais_recente, provedor.exercicio_anual_mais_recente):
        with pytest.raises(OSError, match="tempo esgotado"):
            seletor(CD_CVM, date(2027, 1, 4))


def test_sem_a_dfp_antiga_continua_a_abstencao(tmp_path, monkeypatch):
    provedor = _provedor(tmp_path, monkeypatch, sem=(2025,))

    with pytest.raises(ValueError, match=SEM_DFP):
        provedor.documento_anual_mais_recente(CD_CVM, date(2027, 1, 4))


@pytest.mark.parametrize("passada", [False, True], ids=["hoje", "data_passada"])
@pytest.mark.parametrize(
    ("dia", "exercicio", "lucro"),
    [(date(2027, 1, 4), 2025, LUCRO_2025), (date(2027, 3, 21), 2026, LUCRO_2026)],
)
def test_cascata_le_a_dfp_da_espera_com_aviso(
    tmp_path, monkeypatch, passada, dia, exercicio, lucro
):
    monkeypatch.setattr(market_engine, "_hoje_sp", lambda: date(2027, 6, 1) if passada else dia)
    engine = _engine(monkeypatch, info={}, cvm=_provedor(tmp_path, monkeypatch))
    dados = {"cd_cvm": CD_CVM, "preco_atual": 10.0}

    engine._buscar_cvm("TSTA3", dados, as_of=_as_of(dia))

    assert dados["lucro_liquido"] == pytest.approx(lucro * 1_000)
    assert max(e["exercicio"] for e in dados["serie_cvm"]["exercicios"]) == exercicio
    aviso = "demonstração anual de 2025 em uso: a de 2026 ainda não foi entregue à CVM"
    assert (aviso in dados.get("riscos_dados", [])) is (exercicio == 2025)


@pytest.mark.parametrize(("ano", "avisa"), [(2026, False), (2027, True)])
def test_aviso_vai_ao_resultado_de_graham_e_lynch(ano, avisa):
    r = entradas(dados_exemplo(), datetime(ano, 12 if ano == 2026 else 1, 28, 15, tzinfo=UTC))
    for lente in ("graham", "lynch"):
        assert "abstencao" not in r[lente]
        assert any("2025 em uso" in a for a in r[lente]["avisos"]) is avisa
