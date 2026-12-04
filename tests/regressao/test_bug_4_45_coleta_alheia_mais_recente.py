"""BUG-4-45 (F4-C34; revisão do F4-C25; ficha F4-D01b, C8): coleta alheia mais recente.

`b3_proventos.proventos_ate` toma a coleta mais recente da raiz de quatro letras e só depois
confere o código CVM. Quando outro emissor com a mesma raiz (raiz reciclada, outro código CVM)
foi coletado depois do ativo, a coleta válida do ativo é ignorada e a leitura abstém por
"código CVM da coleta ... diverge do ativo". O alheio muda o resultado, contra a ficha F4-D01b
(o emissor alheio com a mesma raiz "não muda a identidade nem o resultado").

Regra esperada (ficha F4-D01b, C8): com o código CVM do ativo informado, a leitura usa a coleta
mais recente desse código; a coleta alheia, mais nova ou não, não muda a identidade nem os
valores. Nos quatro cenários do F4-C25 (C5, C6, C1 e C7), com a coleta alheia depois da do
ativo, o resultado é o mesmo da ordem inversa. Pelos produtores reais (`coletar`,
`gravar_proventos`, COTAHIST e `proventos_ate`).
"""

import pytest
from regressao.test_bug_4_30_complemento_com_data_futura import _jcp
from regressao.test_bug_4_30_complemento_com_data_futura import _ler as _ler_c7
from test_identidade_c5_preferenciais_historicas import (
    DEPOIS,
    ON,
    PNB,
    _gravar_alheia,
    _ler,
    conn,  # noqa: F401
)

PN = "BRTAEEACNPR6"
MOTIVO = "BUG-4-45 · a coleta alheia mais recente bloqueia a do ativo · corrige: F4-C34"


def _proventos(lidos):
    assert "abstencao" not in lidos, lidos
    return [(p["especie"], p["data_com"], p["valor_bruto"]) for p in lidos["proventos"]]


@pytest.mark.xfail(strict=True, reason=MOTIVO)
def test_c5_especie_analisada(conn, tmp_path):  # noqa: F811
    _gravar_alheia(conn, DEPOIS)
    _, lidos = _ler(conn, tmp_path, (PNB,), "PNB", PNB, ["PNA", "PND", "ON"])
    assert _proventos(lidos) == [("PNB", "2026-08-14", "0,50")]


@pytest.mark.xfail(strict=True, reason=MOTIVO)
def test_c6_on_fechada(conn, tmp_path):  # noqa: F811
    _gravar_alheia(conn, DEPOIS)
    _, lidos = _ler(conn, tmp_path, (PN,), "PN", PN, ["ON"])
    assert _proventos(lidos) == [("PN", "2026-08-14", "0,50")]


@pytest.mark.xfail(strict=True, reason=MOTIVO)
def test_c1_complemento_vazio(conn, tmp_path):  # noqa: F811
    _gravar_alheia(conn, DEPOIS)
    _, lidos = _ler(conn, tmp_path, (ON,), "ON", ON, [], complemento=[])
    assert _proventos(lidos) == [("ON", "2026-08-14", "0,50")]


@pytest.mark.xfail(strict=True, reason=MOTIVO)
def test_c7_data_com_futura(conn, tmp_path):  # noqa: F811
    _gravar_alheia(conn, DEPOIS)
    _, lidos = _ler_c7(conn, tmp_path, [_jcp("03/11/2026", "15/06/2026")])
    assert _proventos(lidos) == [("ON", "2026-03-02", "0,02")]
