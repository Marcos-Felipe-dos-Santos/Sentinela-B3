"""BUG-4-50 (auditoria Codex 8, F4-D12a; decisão (a) do Marcos de 04/12/2026): FRE sem ID ou versão.

A junta da linha `f` do FRE com o índice de entregas comparava o `ID_Documento` e a `Versao` da
linha com o `ID_DOC` e o `VERSAO` do índice como texto: com o campo ausente dos dois lados, o
vazio casava com o vazio e a seleção devolvia a linha como entregue, com `documento=''` ou
`versao=''`. A ficha F4-D01c (item 2) exige a prova positiva dos identificadores da versão.
Regra: ID do documento ou versão ausente abstém na seleção, inclusive quando as duas fontes
omitem o mesmo campo. A referência ausente abstém pela mesma razão (o vazio casava com o vazio;
política §1.3, a conferência mais forte que a fonte permite).
"""

import pytest
from test_acoes_fre import _entrega, _ligar, _linha

from sentinela.data import acoes_fre as fre


@pytest.mark.parametrize(
    ("linha", "indice"),
    [
        ({"ID_Documento": ""}, {"ID_DOC": ""}),
        ({"Versao": ""}, {"VERSAO": ""}),
        ({"ID_Documento": None}, {"ID_DOC": None}),
        ({"Versao": "  "}, {"VERSAO": "  "}),
        ({"ID_Documento": "", "Versao": ""}, {"ID_DOC": "", "VERSAO": ""}),
        ({"Data_Referencia": ""}, {"DT_REFER": ""}),
    ],
    ids=[
        "id-vazio",
        "versao-vazia",
        "id-nulo",
        "versao-espacos",
        "os-dois",
        "referencia",
    ],
)
def test_id_ou_versao_ausentes_nas_duas_fontes_abstem(linha, indice):
    ligada = _ligar([_linha(**linha)], [_entrega(**indice)])

    assert ligada["acoes"] is None
    assert (ligada["motivo"], ligada["etapa"]) == (fre.MOTIVO_VERSAO, "seleção")
    assert "fre" not in ligada


@pytest.mark.parametrize(
    ("linha", "indice"),
    [({"ID_Documento": ""}, {}), ({}, {"VERSAO": ""})],
    ids=["so-na-linha", "so-no-indice"],
)
def test_id_ou_versao_ausente_de_um_lado_abstem(linha, indice):
    assert (
        _ligar([_linha(**linha)], [_entrega(**indice)])["motivo"] == fre.MOTIVO_VERSAO
    )


def test_id_e_versao_presentes_ligam():
    assert _ligar()["acoes"] == 2_000_000.0
