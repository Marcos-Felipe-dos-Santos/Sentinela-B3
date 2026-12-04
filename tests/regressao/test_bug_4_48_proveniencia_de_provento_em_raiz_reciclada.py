"""BUG-4-48 (auditoria Codex 7, ressalva do F4-C34): proveniência do provento em raiz reciclada.

A linha de provento é gravada uma vez por raiz (`proventos`, chave `(emissor, linha_sha256)`),
com a fonte e o hash da página da primeira coleta que a viu. Quando outro emissor da mesma raiz
(raiz reciclada, outro código CVM) grava antes um JSON idêntico, a leitura escolhe a coleta
certa do ativo (F4-C34), mas a fonte e o hash do provento vêm da página do outro emissor.
Regra esperada (decisão do Marcos de 04/12/2026, (5)): a fonte, o hash e o código CVM da
declaração pertencem à coleta escolhida, nas duas ordens de gravação. Este teste grava o alheio
antes (a ordem em que o hash sai errado); a ordem inversa, em que hoje só falta o código CVM,
entra com a correção, no bloco 2 (F4-C38), que exige guardar fonte e hash por vista (migração
com backup verificado).
"""

import pytest
from regressao.test_bug_4_27_unit_cdam_identidade_e_retorno import _obter
from test_identidade_c5_preferenciais_historicas import (
    ALHEIO,
    APROVACAO,
    CD_CVM,
    DEPOIS,
    ISIN_ALHEIO,
    PNB,
    _ler,
    _registro,
    conn,  # noqa: F401
)

from sentinela.data.providers import b3_proventos

HASH_ALHEIO = "a" * 64


def _gravar_alheia(conn):  # noqa: F811
    """Coleta do outro código CVM da raiz com a mesma linha, numa página de hash próprio."""
    registro = _registro("PNB", "14/08/2026", "0,50")
    complemento = [{"label": "DIVIDENDO", "lastDatePrior": "14/08/2026",
                    "approvedOn": APROVACAO, "rate": "0,50", "isinCode": ISIN_ALHEIO}]  # fmt: skip
    obter = _obter([registro], complemento, isins=(ISIN_ALHEIO,))

    def obter_alheio(endereco):
        corpo, pagina = obter(endereco)
        return corpo, {**pagina, "sha256": HASH_ALHEIO}

    relacao = b3_proventos.coletar(ALHEIO, DEPOIS, obter_alheio, relogio=lambda: DEPOIS)
    b3_proventos.gravar_proventos(conn, relacao, ALHEIO)


@pytest.mark.xfail(
    strict=True,
    reason="BUG-4-48 · proveniência da linha alheia em raiz reciclada · corrige: bloco 2",
)
def test_fonte_hash_e_codigo_do_provento_sao_da_coleta_escolhida(conn, tmp_path):  # noqa: F811
    _gravar_alheia(conn)

    relacao, lidos = _ler(conn, tmp_path, (PNB,), "PNB", PNB, ["PNA"])

    paginas = {(f["url"], f["sha256"]) for f in relacao.fontes}
    assert lidos["proventos"], lidos
    for provento in lidos["proventos"]:
        assert provento["hash_sha256"] != HASH_ALHEIO, provento
        assert (provento["fonte"], provento["hash_sha256"]) in paginas, provento
        assert provento.get("cd_cvm") == str(CD_CVM), provento
