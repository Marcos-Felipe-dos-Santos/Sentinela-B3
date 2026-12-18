# Proposta de baixa de incidentes antigos (F4-P08)

**Estado: aplicada em 17/12/2026, com a autorização do Marcos (grupos A e B, 54 incidentes).** O
texto abaixo é o da proposta, anterior à aplicação. A baixa é do Marcos (ficha `docs/metodologia/fechamento.md`,
seção de incidentes: ele marca `resolvido`). Quando a proposta foi escrita (commit `c9b3a84`),
`outputs/fechamento/incidentes.jsonl` estava intacto, com 80 incidentes abertos na leitura de
17/12/2026. A baixa autorizada foi aplicada depois, no mesmo dia, nesse arquivo: 54 incidentes
`resolvido`, cada um com a justificativa do grupo, e 26 abertos (diário, F4-P09).

## Como foi conferido

Para cada divergência aberta, todos os pares de resultados gravados pelo fechamento para a
mesma chave (ticker, lente, versão, D) em `resultados_analise` foram comparados campo a campo.
O critério de baixa é o pedido em 17/12/2026: só `hash_sha256` e `data_coleta` dos documentos,
dentro de `janela`, podem diferir, em todos os dias em que o incidente ocorreu. O banco foi
aberto só para leitura.

## Grupos

| Grupo | Incidentes | Evidência | Proposta |
|---|---|---|---|
| A · bloqueio `sem_estado_final` de 14/12 | 1 | A linha de 14/12 está `concluido_com_falhas`, com fim em 16/12 às 02h04, pela recuperação retroativa. O estado descrito pelo bloqueio não existe mais | baixar |
| B · divergências só de 14/12 | 53 | Mudaram apenas o hash e a data de coleta dos ZIPs da CVM, baixados de novo entre as execuções de 14/12. Valor, preço, premissas e motivo iguais | baixar |
| C · divergências de 08/12 e 14/12 | 4 | ABEV3 (Graham e Gordon), AGRO3 e ALLD3 (Graham). Em 14/12, só hash e data de coleta. Em 08/12 mudaram também `preco`, `data_preco` (de 30/11 para 07/12) e a distância ao preço | manter: fora do critério |
| D · divergências só de 08/12 | 15 | 13 abstenções por liquidez, em que mudou o texto do motivo (a janela de pregões andou), e 2 Bazin (ABEV3 e ALLD3), em que mudaram preço, DY e janela | manter: fora do critério |
| E · fontes sem ocorrência recente | 6 | DFP, ITR, FCA, FRE e Informe de FII ocorreram só em 10/12 e estão `ok` em 17/12. O CDI ocorreu até 13/12 e está com atraso tolerado | não pedido; decisão à parte |
| F · `proventos_universo` | 1 | Ocorreu em 17/12, com 79 de 339 emissores confirmados | manter: ativo |

Os grupos C e D têm causa comum provável: as execuções de 08/12 rodaram antes e depois da carga
do COTAHIST até 07/12. Isso explica a mudança de preço e de janela, mas não é o critério
pedido, e a baixa deles exige uma decisão própria.

## Efeito da baixa

- O digest deixa de repetir 54 linhas (A e B). Nenhum resultado, estado de fechamento ou
  contagem do gate muda.
- Uma nova ocorrência abre outro incidente. A causa do grupo B continua: baixar de novo o ZIP
  muda o hash e a data de coleta dentro do resultado comparado, e reexecutar um dia volta a
  gerar divergências do mesmo tipo.

A lista nominal dos 54 fica fora do git, em `outputs/proposta-baixa-2026-12-17.json`.
