# Reauditoria independente do ensaio de 10/12/2026

Registro do parecer do Antigravity conforme comunicado pelo Marcos, com conferência
documental e reexecução dirigida pelo Codex. A passagem disponível, de 09/12,
termina em `1d87e41` e antecede as duas correções. O texto integral do parecer
e a lista original dos 15 casos do Antigravity não acompanharam o pedido.

| Achado | Intervalo reauditado | Aprovação funcional do Antigravity |
| --- | --- | --- |
| BUG-4-87 | `1d87e41..be860c7` | DFP, ITR, FCA, FRE e Informe Mensal medem saúde pela última coleta confirmada e preservam a data de cobertura. Falha e etapa pulada pelo checkpoint não renovam a coleta. |
| BUG-4-88 | `be860c7..bd597c9` | A saúde dos proventos do universo segue a coleta semanal. Uma consulta bem-sucedida sem anúncio novo renova a coleta. Uma segunda perdida ou com falha continua visível. |

## Resultados por origem

- **Antigravity, conforme comunicado.** Ambos os intervalos aprovados
  funcionalmente e 15 testes direcionados bem-sucedidos.
- **Codex, verificado.** Diffs conferidos nos dois intervalos. Na cópia isolada
  correspondente a `bd597c9`, passaram os quatro casos de BUG-4-86, os sete de
  BUG-4-87 e os quatro de BUG-4-88, totalizando 15. A composição desse recorte
  é a da reexecução Codex.
- **Mutação original do executor, verificada nos artefatos.** 169 mortos e 16
  sobreviventes em 185 mutantes de `coletar_e_medir`. Os dois mutantes
  selecionados em `fontes_padrao` morreram. A
  [evidência vinculada ao SHA](ensaio-2026-12-10-mutacao.md) documenta a
  correspondência e o escopo.
- **Suíte ampla do executor.** O log local `saude-suite.txt` registra 6476
  aprovados, 1 pulado, 1 xfail e 1 aviso. A suíte ampla não foi repetida
  nesta conferência documental.

## Ressalvas e alcance

A causa operacional de 07/12/2026 continua indeterminada. Os testes dirigidos
demonstram a semântica da saúde das fontes. A origem da ocorrência operacional
continua uma investigação separada.

A triagem dos 16 mutantes sobreviventes segue aberta. Os dois mutantes
selecionados em `fontes_padrao` cobrem a ativação da medição por coleta nos
proventos do universo e nas fontes CVM. A mutação de toda a configuração de
fontes fica fora desse recorte.

A íntegra do parecer fica pendente para conferência de eventuais ressalvas
adicionais. As pendências conhecidas estão registradas individualmente em
[pendencias.md](../pendencias.md).

**Veredito registrado.** Aprovação funcional dos dois intervalos, com ressalvas
em aberto. O checkpoint do bloco 2 e o início do piloto permanecem pendentes.
