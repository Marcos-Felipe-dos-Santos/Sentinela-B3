"""BUG-4-70 (revisão 2 do F4-3): a janela do código ainda termina às 09h00.

Pela decisão do Marcos de 08/12/2026, a janela do fechamento passou a ser das 06h00 às 10h00, e
a §3 da ficha foi atualizada no commit `2e73907`. Mas `fechamento.JANELA` e `dentro_da_janela`
continuaram com 09h00 como fim. Uma execução iniciada entre 09h00 e 10h00 sai marcada
`janela = fora`, com aviso «fora da janela de 06h00 a 09h00», embora a ficha a considere dentro.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from sentinela.services import fechamento

FUSO = ZoneInfo("America/Sao_Paulo")


@pytest.mark.xfail(strict=True, reason="BUG-4-70: corrigido pelo F4-3d")
def test_bug_4_70_execucao_as_09h30_esta_dentro_da_janela():
    assert fechamento.dentro_da_janela(datetime(2026, 12, 9, 9, 30, tzinfo=FUSO))
