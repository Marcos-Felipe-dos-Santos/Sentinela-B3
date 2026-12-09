"""BUG-4-74 (C1): seção presente com cabeçalho inválido impede recuo no Informe Mensal."""

import pytest

from tests.regressao.test_bug_3_49_informe_fii_sem_recuo import (
    test_secao_vigente_ilegivel_nao_recua_ao_ano_anterior as verificar_secao,
)


@pytest.mark.parametrize("parte", ["complemento", "geral"])
@pytest.mark.parametrize("consumidor", ["vpa", "dy"])
def test_informe_abstem_com_cabecalho_incompativel(tmp_path, parte, consumidor):
    verificar_secao(tmp_path, parte, b"Titulo;Descricao\noutro;leiaute\n", consumidor)
