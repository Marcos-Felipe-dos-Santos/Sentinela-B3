# F4B-01 · Tabela de referência das empresas

Só leitura: nada aqui corrige o sistema. Consulta em 26/12/2026, código em `37050b1`.

**Estado: 20 empresas com ações, LPA e VPA; eventos conferidos em 7; proventos de 12 meses só da ABEV3.**
O aceite do item pede proventos e eventos de todas, então o F4B-01 continua aberto. A B3 recusa a nuvem (403): a
relação oficial de proventos e o COTAHIST precisam sair do PC do Marcos, depois do piloto.

## Fontes e limite da prova

- CVM, dados abertos: DFP 2025 (`dfp_cia_aberta_2025.zip`, SHA-256 `fd3336caa10657aa00ec32508ca1c87e662aef297f4c68c442abb1337d188a8c`)
  e ITR 2026 (`itr_cia_aberta_2026.zip`, SHA-256 `51af3fffef3e7027409a9278733bf7c53085cc48f07cfed6650ad23bd0147cab`).
- **A CVM é a mesma fonte do sistema.** A coluna dela prova que a leitura está certa, não que a companhia declarou certo.
  Prova externa de verdade só existe nas linhas das seções «Eventos» e «Proventos».
- Os números externos foram lidos em páginas de notícia por um leitor que resume o texto. Antes de virar caso de teste,
  conferir no aviso da companhia.
- «Sistema» é a função `derivar_por_acao` sobre o mesmo ZIP, sem banco, preço, COTAHIST nem yfinance. Não é o resultado
  gravado no banco do piloto.

## Ações, LPA e VPA, DFP de 31/12/2025

Ações emitidas menos tesouraria, como declaradas. «mil» indica quantidade em milhares. LPA divulgado e PL dos controladores
da DFP; LPA e VPA do sistema por ação, ou por unit na TAEE11.

| Ativo | Ações na DFP | Ações no ITR de 30/09/2026 | LPA divulgado | LPA recalculado | VPA do sistema | Situação |
|---|---:|---:|---:|---:|---:|---|
| CBAV3 | 651.073 | 651.073 | 185,91 | 185,91 | 6.592,02 | **errado mil vezes**, ver D1 |
| SBSP3 | 700.219.438 | 3.506.717.977 | 12,37 | 12,08 | 60,55 | base antiga, ver D2 |
| ITSA4 | 11.211.347 mil | 11.207.350 mil | 1,47714 | 1,4706 | 7,92 | confere |
| PETR4 | 12.888.732.761 | igual | 8,54 | 8,5446 | 32,26 | confere |
| ABEV3 | 15.616.526 mil | 15.416.487 mil | 0,99269 | 0,9928 | 5,63 | confere |
| ITUB4 | 11.026.524 mil | 11.022.026 mil | 4,05 | 4,0681 | 18,55 | confere |
| BBAS3 | 5.708.463.641 | 5.709.020.778 | 2,40 (conta 3.99) | 2,3996 | 33,15 | confere |
| TAEE11 | 1.033.497 mil | igual | 1,52866 por ação | 4,586 por unit | 22,09 | confere (3 ações por unit) |
| KLBN11 | 6.135.427.665 | 6.116.676.833 | 0,2286 por ação | abstém | abstém sem o yfinance | ver D4 |
| WEGE3 | 4.195.695.973 | 4.195.829.691 | 1,51971 | 1,5197 | 4,15 | confere |
| VALE3 | 4.268.779 mil | 4.072.366 mil | 3,24 | 3,2361 | 43,17 | confere |
| EGIE3 | 1.142.298.836 | 1.416.381.520 | 2,26109 | 2,2611 | 11,17 | confere na DFP, ver D3 |
| VIVT3 | 3.195.606.352 | igual | não informado | abstém | abstém | ver D4 |
| SIMH3 | 853.595.516 | 583.759.291 | 0,0931 | 0,0462 | 5,29 | bases misturadas, ver D2 |
| CYRE3 | 366.311 mil | 429.164 mil | 4,57004 | 5,4783 | 27,92 | bases misturadas, ver D2 |
| VITT3 | 146.758.582 | 155.835.836 | 0,44317 | 0,4533 | 4,39 | base antiga, ver D2 |
| MDIA3 | 335.383.253 | 335.583.494 | 1,94636 | 1,9674 | 24,56 | confere |
| LREN3 | 982.199 mil | 945.452 mil | 1,4422 | 1,4840 | 10,65 | confere (3%, média de ações) |
| CGRA4 | 23.543.718 | 25.450.075 | ON 4.032; PN 4.061 | abstém | abstém | ver D1 |
| PDTC3 | 79.469.626 | igual | 0,0876 | abstém | abstém | ver D1 |

## Eventos conferidos fora da CVM

| Ativo | Evento | Conferência com a CVM | Fonte |
|---|---|---|---|
| SBSP3 | desdobramento 1:5, ex 29/04/2026 | 3.524.534.026 ações emitidas no ITR; a notícia dá 3.524.534.025 | [Visno](https://visnoinvest.com.br/news/12825/sabesp-sbsp3-aprova-desdobramento-de-acoes-na-razao-de-1-5) |
| ITSA4 | bonificação de 2%, posição de 18/12/2025 | 11.213.687 mil, igual | [Itaúsa, relatório de 2025](https://api.mziq.com/mzfilemanager/v2/d/afd9200b-9b01-4d1c-bdd9-9b2c1e9b3b4d/617fc6ff-ee6c-c8ff-7290-afae3e396676?origin=2) |
| SIMH3 | grupamento 2:1, ex 18/02/2026: 873.040.533 → 436.520.266 | DFP ainda com 873.040.533; o ITR tem mais que 436 milhões, com aumento de capital a conferir | [Money Times](https://www.moneytimes.com.br/simpar-simh3-aprova-grupamento-de-2-por-1-acoes-passam-a-ser-negociadas-ajustadas-nesta-quarta-18-igdl/) |
| CYRE3 | 0,18958333333 CYRE4 por CYRE3, ex 02/01/2026 | 366.311 mil × 0,1896 = 69.446 mil, igual ao aumento no ITR; a notícia fala em 72,8 milhões | [Seu Dinheiro](https://www.seudinheiro.com/2026/empresas/cyrela-cyre3-aprova-aumento-de-capital-de-r-25-bilhoes-e-criacao-de-acoes-preferenciais-para-bonificar-acionistas-julw/) |
| VITT3 | bonificação de 10%, ex 10/04/2026, 14.731.402 ações | DFP × 1,1 = 162.045.420; o ITR tem 157.589.984, diferença a conferir | [Visno](https://visnoinvest.com.br/news/11207/vittia-vitt3-aprova-aumento-de-capital-e-bonificacao-de-10-em-acoes-capital-vai-de-r-4809-mi-a-r-6324-mi) |
| EGIE3 | **oferta** de 274.082.684 ações a R$ 30,50, negociação em 16/07/2026 | 1.142.298.836 + 274.082.684 = 1.416.381.520, igual | [Visno](https://visnoinvest.com.br/news/14223/engie-brasil-egie3-capta-r-84-bi-em-oferta-de-acoes) |
| CGRA4 | bonificação 1 para 6, ex 23/12/2025, total 23.957.319 | igual ao emitido na DFP | [Visno](https://visnoinvest.com.br/news/11007/grazziotion-cgra3-cgra4-aprova-aumento-de-capital-com-bonificacao-de-r-107-mi-1-acao-para-cada-6) |

Nas outras 13 não foi pesquisado evento; quantidade parecida no ITR não prova que não houve.

## Proventos de 12 meses

ABEV3, bruto por ação: JCP 0,0449 (data com 22/06), JCP 0,0713 (21/09), dividendo 0,1881 e JCP 0,2270 (17/12/2026); soma 0,5313
([Dados de Mercado](https://www.dadosdemercado.com.br/acoes/abev3/dividendos)). O
[SpaceMoney](https://www.spacemoney.com.br/investimentos/acoes/proventos/dividendos/ambev-abev3-dividendos-e-jcp-data-com-2026-12-17)
põe as quatro parcelas em 17/12: a soma é a mesma, as datas não. Decide o aviso da companhia ou a relação da B3.
Falta nas outras 19.

## Divergências, sem corrigir

- **D1 · LPA fora de reais por ação (F4B-04).** A CBAV3 publica LPA por lote de mil e ações em milhares. As duas trocas se
  anulam na inferência da escala e o sistema aceita 651 mil ações. O certo é cerca de 651 milhões, com LPA de R$ 0,186
  e VPA de R$ 6,59. A CGRA4 também publica LPA por mil, mas com ações em unidades: o sistema se abstém. A PDTC3 é outro caso: LPA × ações
  dá cerca de R$ 7 milhões, e o lucro está como R$ 6.961 em «UNIDADE», o que indica escala monetária declarada errada.
  Também se abstém. O conserto do F4B-04 não deve tratar as três do mesmo jeito.
- **D2 · Evento depois do exercício (F4B-03).** SBSP3 e VITT3 têm LPA e ações na base antiga. Em SIMH3 e CYRE3 o LPA divulgado
  parece **já ajustado** pelo evento, enquanto as ações da DFP estão na base antiga: a razão recalculado ÷ divulgado é
  0,497 (grupamento 2:1) e 1,199 (bonificação de 18,96%). Se o F4B-03 aplicar o fator aos dois campos, o LPA delas será
  ajustado duas vezes. É preciso decidir a base de cada campo em separado.
- **D3 · Aumento por oferta não é desdobramento.** O salto de 24% da EGIE3 veio de dinheiro novo. Não há fator oficial a
  aplicar, e comparar só quantidades de ações a confundiria com bonificação.
- **D4 · Abstenções que a fonte explica.** VIVT3 tem LPA zerado em todas as linhas da DFP. KLBN11 tem lucro dos controladores
  zerado, com PL de não controladores de R$ 6.515 milhões; o VPA depende da confirmação pelo yfinance.
