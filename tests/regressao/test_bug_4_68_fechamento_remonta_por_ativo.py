"""BUG-4-68 (F4-3): o fechamento remonta os ZIPs da CVM de novo a cada ativo.

No fechamento manual de 08/12/2026, no banco real, a análise offline levou cerca de 3 min
por ativo em média. Com 755 ativos no universo, seriam de 30 a 40 h, fora da janela das
06h00 às 09h00 e do limite da tarefa agendada. Um perfil da análise de um só ativo (`outputs/F4-3/`) mostrou 409
dos 440 s em `remontagem.zip_cia_em`: nove ZIPs anuais do mercado inteiro (DFP e ITR) remontados
do banco em D. O backtest divide essas remontagens entre as análises do mesmo dia
(`historico.remontagens_compartilhadas`, F3-8e), mas o comando `fechamento` da CLI (F4-2)
não abre esse bloco: cada ativo recebe uma memória vazia e remonta tudo de novo.

Pela CLI, com banco vazio e sem coleta: as análises de um mesmo fechamento precisam ver a
mesma memória de remontagens.
"""

import pytest

from sentinela import cli
from sentinela.services import historico
from sentinela.services.analyze_asset import AnalysisService


@pytest.mark.xfail(
    strict=True,
    reason="BUG-4-68: o fechamento não divide as remontagens entre os ativos; item da fila "
    "que corrige a definir pelo Marcos (cli.py fora do F4-3)",
)
def test_bug_4_68_analises_do_fechamento_dividem_as_remontagens(tmp_path, monkeypatch):
    memorias = []
    original = AnalysisService.analisar

    def analisar(self, ticker, as_of=None, **kwargs):
        memorias.append(historico._memoria(None))
        return original(self, ticker, as_of, **kwargs)

    monkeypatch.setattr(AnalysisService, "analisar", analisar)
    vigiados = tmp_path / "watchlist.txt"
    vigiados.write_text("TSTE3\nTSTF3\n", encoding="utf-8")
    cli.main(
        ["fechamento", "--sem-coleta", "--banco", str(tmp_path / "banco.db"),
         "--saida", str(tmp_path / "saida"), "--watchlist", str(vigiados),
         "--as-of", "2026-12-01T07:00:00-03:00"]
    )  # fmt: skip
    assert len(memorias) == 2
    assert memorias[0] is memorias[1]
