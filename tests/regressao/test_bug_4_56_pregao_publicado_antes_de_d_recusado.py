"""BUG-4-56: o corte por geração recusa o pregão publicado antes de D.

Decisão do Marcos de 05/12/2026 (noite), que substitui o corte por geração de 03/12/2026: a
linha de um pregão anterior a D vale mesmo vinda de arquivo anual do COTAHIST gerado em D ou
depois, porque o fechamento é publicado pela B3 no próprio dia (decisão 40). O hash do arquivo
entra na proveniência. Corrige: F4-D02e.

Pelo produtor real (Informe oficial, COTAHIST no leiaute B3 carregado no banco único e
`MotorHistorico`): o COTAHIST de 2024 gerado em D é a única fonte dos pregões de janeiro.
"""

from datetime import date

import pytest
from test_fii_continuidade_historica import D, _avaliar, _dias_uteis

from sentinela.data import rendimento_fii


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="BUG-4-56: o corte por geração recusa o pregão publicado antes de D (F4-D02e)",
)
@pytest.mark.parametrize("geracao", [D, date(2024, 1, 31)], ids=["em-D", "depois-de-D"])
def test_arquivo_gerado_em_d_ou_depois_prova_os_pregoes_anteriores(tmp_path, geracao):
    medida, dados = _avaliar(tmp_path, geracao_2024=geracao)
    assert not isinstance(medida, rendimento_fii.Abstencao), medida
    cobertura = medida["continuidade_historica"]["cobertura"]
    assert (cobertura["ancora"], cobertura["fim"]) == ("2023-12-29", "2024-01-19")
    assert cobertura["pregoes"] == len(_dias_uteis(date(2024, 1, 1), date(2024, 1, 19)))
    ((hash_carga, data_geracao),) = [
        (h, g) for h, g in cobertura["cargas"].items() if g == geracao.isoformat()
    ]
    assert len(hash_carga) == 64 and hash_carga in cobertura["fonte"]
    assert dados["data_preco"] == "2024-01-19"
