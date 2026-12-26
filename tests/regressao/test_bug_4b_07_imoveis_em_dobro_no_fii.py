"""O total de imóveis do Informe e os subitens dele entravam os dois na classificação (F4B-24).

Um fundo com 40% em imóveis virava tijolo: 80 em 140. No Informe de 2026 (CVM), o total é igual
à soma dos subitens em todas as linhas com imóveis.
"""

import pytest

from sentinela.data import fii_elegibilidade as fe


def _tipo(**valores):
    colunas = (*fe.TIJOLO, *fe.PAPEL, *fe.FUNDO_DE_FUNDOS)
    return fe.tipo_pela_composicao({c: "0" for c in colunas} | valores)


@pytest.mark.parametrize(
    ("valores", "tipo"),
    [
        ({"FII": 60}, "fundo de fundos"),
        ({"CRI_CRA": 60}, "papel"),
        ({"CRI_CRA": 30}, "tijolo"),
    ],
)
def test_imoveis_contam_uma_vez(valores, tipo):
    imoveis = {
        "Direitos_Bens_Imoveis": 40,
        "Terrenos": 10,
        "Imoveis_Renda_Acabados": 30,
    }
    assert _tipo(**imoveis, **valores) == tipo


def test_so_o_total_ou_so_os_subitens_dao_o_mesmo():
    assert _tipo(Direitos_Bens_Imoveis=60, CRI=50) == "tijolo"
    assert _tipo(Terrenos=20, Outros_Direitos_Reais=40, CRI=50) == "tijolo"


def test_participacoes_continuam_somando_com_o_total():
    # Ações e cotas de sociedades não são subitens do total de imóveis.
    assert _tipo(
        Direitos_Bens_Imoveis=30, Terrenos=30, Cotas_Sociedades_Atividades_FII=30, CRI=50
    ) == "tijolo"  # fmt: skip


def test_total_que_nao_fecha_com_os_subitens_abstem():
    assert _tipo(Direitos_Bens_Imoveis=100, Terrenos=99, CRI=50) == "tijolo"
    r = _tipo(Direitos_Bens_Imoveis=100, Terrenos=98.9, CRI=50)
    assert isinstance(r, fe.Abstencao) and "difere da soma" in r.motivo
