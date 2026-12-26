# Ficha do backtest ponto-no-tempo (F3-F1)

**Status:** aprovada pelo Marcos em 13/11/2026 pela decisão 41, cuja condição foi cumprida na segunda auditoria FICHA Codex: “pode seguir”, FB-01 e FB-02 conferem, sem nova contestação de método (`docs/loop/auditorias/ficha-backtest-codex-2.md`, base29d14c9). As decisões 41/42 estão incorporadas: a42 corrige a expressão para cumprir retorno total bruto reinvestido na data ex, sem mudança de método. Autor metodológico: claude-code; transcrição das decisões: codex. A ficha detalha o pacote §6 (`docs/decisoes/decisoes-fase3.md`) e as decisões6/7/17 de09/11, com os números deD21. A aprovação não declara resolvidas as limitações do§11.


### Proposta da Fase 4 — identidade do emissor

A [ficha comum de identidade dos proventos](../decisoes/identidade-proventos-4.md)
define a prova pela B3 e pelo código CVM do ativo na data para o cálculo do retorno total histórico.
A proposta F4-D01b aguarda auditoria FICHA e aprovação escrita. Cada exceção
passa a valer apenas quando o item correspondente for entregue.

## 1. O que o backtest é e o que não é

- **É** uma descrição educacional do passado, **por lente** (Graham, Bazin, Lynch, Gordon, Bancos e FII), de como os ativos com maior e menor distância entre o valor da lente e o preço se comportaram depois. Não existe score nem classificação agregada.
- **Não é** estratégia, carteira, indicação de ativo, ranking de compra ou previsão. Os quintis descrevem o passado. Nenhuma tela, relatório ou texto pode apresentá-los como sugestão, alocação ou "melhores ativos".
- **Sem otimização sobre o resultado:** as lentes entram como aprovadas, com as versões vigentes, e nenhum parâmetro de lente é ajustado pelo backtest.

## 2. Dados e modo

- **Histórico estrito** (D17, adendo de 09/11, decisão 40): em cada data D, só o que foi publicado antes do dia de D (`DT_RECEB`, `Data_Entrega`, pregão, aprovação dos proventos) chega à lente, pelo `AnalysisService.analisar(ticker, as_of=D)` do F3-3d com o motor histórico. É o histórico que alimenta o **backtest principal**.
- **Modo exploratório**, se for rodado, sai em relatório separado e rotulado ("possível reapresentação posterior não observável"). Nunca se mistura ao estrito: nem na mesma série, nem no mesmo quintil, nem no mesmo gráfico.
- **Período:**
  - **Ações e units:** de D0 = último pregão do primeiro mês completo depois da primeira entrega do FCA com código de negociação (primeiro semestre de 2018, DD-60) até o último mês completo antes da execução. **Decisão 41 do Marcos (13/11/2026): ações desde 2018.** Substitui o início em 2016 da decisão 4 porque o FCA aberto anterior não permite ligar oficialmente emissor→ticker (F3-P07, DD-60). É limitação de cobertura do histórico, não ausência de emissores nem exclusão pelo desempenho futuro; não se presume a ligação anterior. As alternativas (b) e (c) do estudo não foram implementadas.
  - **FII:** de D0 = 13 meses depois do início do Informe aberto (decisão 4, primeiro ano do Informe mais 13 meses), ou seja, o fim de fevereiro de 2017.
- **Datas de rebalanceamento:** o último pregão de cada mês, pelo calendário guardado em `precos` (DD-36).

## 3. Universo e elegibilidade em cada D

1. Universo ponto-no-tempo em D (`universo.universo_backtest`, F3-5): ações, units e FIIs listados em D, incluindo os que depois foram deslistados, com o filtro de liquidez da própria data. A liquidez segue a regra vigente: nos 63 pregões, presença de pelo menos 80% e volume mediano diário de pelo menos R$ 500 mil para ações e units, ou R$ 100 mil para FII.
2. Para cada lente, entram só os ativos em que a lente devolve **valor** em D, com a distância ao preço da apresentação 1.0: `distância = 100 × (valor / preço − 1)`.
3. **Abstenções:** o ativo em que a lente se abstém fica fora dos quintis daquela lente e daquela data. O relatório conta as abstenções por motivo em cada D. Abstenção nunca vira distância zero.
4. **Preço da lente:** o fechamento bruto do último pregão antes do dia de D (D−1 em pregões), o mesmo que a lente usou; o corte informacional permanece inalterado. **Preço de entrada do retorno:** o fechamento de D, o mesmo instante inicial dos benchmarks (§§5–6), conforme a decisão 42. O preço da lente não é o denominador do retorno futuro.

## 4. Quintis

- Para cada lente e cada D, os elegíveis são ordenados pela distância, da maior para a menor. **Q1** reúne as maiores distâncias, com o preço mais abaixo do valor da lente; **Q5**, as menores.
- **Cortes:** com n elegíveis, o ativo de posição i (1 a n) vai para o quintil `ceil(5 × i / n)`. Os quintis ficam com tamanhos que diferem em no máximo 1.
- **Empates de distância:** a ordem entre empatados é pelo código de negociação, em ordem alfabética, para ser reprodutível. Se um empate atravessa um corte, o relatório informa quantos empates atravessaram.
- **Poucos ativos:** com **menos de 25 elegíveis** (5 por quintil), a lente não forma quintis naquela data. O relatório mostra só a contagem, a mediana do retorno dos elegíveis e o motivo "menos de 25 ativos elegíveis".
- Os pesos dentro do quintil são **iguais**. Não há ponderação por valor de mercado nem por liquidez.

## 5. Retorno total (decisão 6)

- **Bruto, antes de impostos.** Os proventos em dinheiro (dividendos e JCP brutos, da tabela `proventos`, F3-7a) são **reinvestidos no próprio ativo na data ex**, ao fechamento da data ex na série ajustada só por eventos em ações (F3-4c). Essa série não desconta proventos, o que evita a contagem dupla. Preço e provento por ação devem estar na **mesma base acionária** (decisão 42, FB-01). Para cada data ex, `F(ex)` é exatamente o produto dos fatores dos eventos em ações **posteriores à data ex e até o fim da série**, usado por `serie_ajustada.ajustar` no preço daquela data. Então `provento_ajustado = provento_bruto / F(ex)` e `fração comprada = provento_ajustado / fechamento_ajustado(ex)`. A quantidade na base ajustada é multiplicada por `1 + fração comprada` a cada reinvestimento. Sem evento posterior, `F(ex) = 1`. **Evento com a mesma data ex do provento (F4B-08, 26/12/2026, a ratificar pelo Marcos):** o provento é devido por ação da data com, antes do evento, então o divisor do provento inclui também o fator desse evento: `provento_ajustado = provento_bruto / (F(ex) × fator do evento na mesma ex)`. O fechamento da data ex segue com `F(ex)`, porque já está na base nova. Não dividir provento bruto por preço de outra base. É equivalente acompanhar quantidades com preços brutos e eventos, desde que os testes mostrem igualdade.
- **Preço:** a série ajustada por eventos em ações do F3-4c (desdobramentos, grupamentos e bonificações, com os fatores oficiais da B3). O retorno de preço vem dela, e o múltiplo usa o bruto (armadilha 11).
- **Entrada e fronteiras (decisão 42, FB-02):** o retorno começa no **fechamento de D**, e termina em T = último pregão do mês de D mais h, para h de 12, 24 ou 36 meses. Só entram os proventos com data ex em **(D, T]**: a data ex em D fica fora (a entrada no fechamento já é ex); a data ex em T entra. O fechamento anterior a D serve à lente, não à entrada do retorno. Para o ativo negociado até T, `retorno_total = (fechamento_ajustado(T) / fechamento_ajustado(D)) × produto(1 + provento_ajustado / fechamento_ajustado(ex)) − 1`, sobre essas datas ex, com todos os termos na mesma base e com a mesma série do F3-4c. Os preços e proventos posteriores a D medem apenas o retorno realizado; não alimentam a lente, a elegibilidade nem os quintis em D.
- **Deslistagem:** o ativo vale o último preço negociado, com os reinvestimentos dos proventos cuja data ex esteja em `(D, min(último pregão negociado, T)]`, nas mesmas bases acima. Daquele fechamento até T, o valor rende CDI, mantendo a entrada no fechamento de D. Provento com data ex em D não entra; no último pregão negociado dentro do horizonte entra. Como **contexto descritivo**, sem mudar a regra, o relatório separa as deslistadas pelo motivo (OPA, falência ou recuperação judicial, cancelamento voluntário), quando o motivo estiver no cadastro da CVM.
- **Suspensão sem deslistagem:** o ativo fica com o último preço até voltar a negociar. O relatório conta esses casos. A entrada segue no fechamento de D e os proventos seguem a fronteira `(D, T]`; a suspensão não desloca a entrada nem inclui provento com data ex em D.
- **Retorno do quintil:** a média simples dos retornos totais dos ativos do quintil, com pesos iguais na data D.

## 6. Benchmarks (decisão 7)

- **Ibovespa:** a série histórica oficial da B3 (`benchmarks`, série `IBOV`, F3-7a), no fechamento do último pregão do mês. É índice de retorno total, coerente com o JCP bruto.
- **CDI:** a série SGS 12, capitalizada dia a dia na convenção do Fator DI (DD-55): as taxas do fechamento anterior, inclusive, ao fechamento do mês, exclusive. Mês sem a taxa de algum pregão fica sem fator, com motivo (`b3_indices.mensal`).
- Os dois ficam alinhados no último pregão do mês (DD-36). Em cada D e horizonte, o relatório mostra o retorno do Ibovespa e do CDI **do fechamento de D ao fechamento de T**, exatamente os instantes inicial e final do retorno do quintil (decisão 42). O fechamento anterior a D é preço informacional da lente, não início do benchmark.

## 7. O que o relatório mostra

Por lente, horizonte e modo (estrito; exploratório à parte, se rodado), mostra:
- **por quintil:**
  - a mediana, o primeiro e o terceiro quartis e a média do retorno total entre as datas D;
  - a fração de datas em que o quintil superou o Ibovespa e a fração em que superou o CDI. O denominador são as datas com o quintil formado e o benchmark com fator no horizonte; as datas sem fator do CDI saem, e o relatório diz quantas;
- **número de ativos:** por quintil e por data (mínimo, mediana e máximo) e quantas datas formaram quintis;
- **dispersão:** o intervalo interquartil do retorno dentro de cada quintil, na mediana das datas;
- **efeito das deslistadas:** o retorno com e sem os ativos deslistados no horizonte, e a contagem por motivo;
- **abstenções por motivo** e cobertura da lente: a fração do universo elegível com valor;
- a diferença Q1 − Q5, **como descrição**, nunca como "retorno de estratégia".

Nenhum título, legenda ou rótulo do relatório chama um quintil de "melhores ativos", "oportunidade", "carteira" ou equivalente. Os quintis são nomeados só pela posição (Q1 a Q5) e pela regra de ordenação.

Nenhum número sai sem a contagem de observações ao lado.

## 8. Janela final e observações incompletas

- Uma observação (lente, ativo, D) só entra no horizonte h se D mais h meses for anterior ou igual ao último pregão guardado. Sem isso, a observação fica fora **daquele** horizonte e entra nos outros que couberem.
- O relatório informa, por horizonte, a última data D com horizonte completo.

## 9. Calibração e banda neutra (decisão 17)

- O backtest descreve, não calibra.
- A banda neutra (F3-8d) usa só a **primeira metade** das datas D, com a segunda como validação fora da amostra.
- A fronteira é a data D do meio da série de datas em que a lente formou quintis. Com n datas, ela é a de posição `ceil(n / 2)`, e a primeira metade vai até ela, inclusive.
- Fica fora da calibração toda observação cujo horizonte (12, 24 ou 36 meses, **cada um separadamente**) termine depois da fronteira.
- O resultado é só **proposta** para o Marcos.

## 10. Casos de teste independentes (D28)

O F3-8a escreve os testes antes do código, com números calculados à mão, sem chamar o código do backtest:

1. **Quintis:** 25 ativos com distâncias distintas vão para 5 quintis de 5. 27 ativos ficam com tamanhos 5/5/6/5/6 pela fórmula `ceil(5 × i / n)`. Um empate no corte entre Q1 e Q2 é resolvido pelo código.
2. **Menos de 25 elegíveis:** sem quintis, com o motivo.
3. **Retorno total com JCP:** preço 10, JCP bruto 0,50 com data ex no mês 3 e preço ajustado de 9,80 na data ex. O reinvestimento compra 0,05102 de ação, e o retorno de 12 meses com o preço final de 11 é calculado à mão.
4. **Desdobramento 1:2 no horizonte:** o retorno pela série ajustada é igual ao do bruto corrigido pelo fator.
5. **Deslistagem no mês 7:** o último preço, depois o CDI dos meses 7 a 12 pela convenção do Fator DI, calculado à mão.
6. **CDI com um pregão sem taxa:** o mês fica sem fator e a observação sai do horizonte, com motivo.
7. **Janela final:** uma observação com 12 meses completos e 24 incompletos entra só em 12.
8. **Estrito e exploratório:** a mesma data, com uma reapresentação posterior, dá quintis diferentes nos dois modos, e o relatório os separa.
9. **Fronteira da calibração:** uma observação de 24 meses que termina depois da fronteira fica fora, e a de 12 meses da mesma data fica dentro.

10. **Provento e desdobramento combinados (FB-01, decisão 42):** entrada bruta 10; provento bruto 1 e fechamento bruto 10 na ex; desdobramento 1:2 posterior; final bruto 5. Quantidades: `1 × (1 + 1/10) × 2 = 2,2`; valor final 11, retorno **10%**. Base ajustada: preços de entrada e ex iguais a 5, `F(ex)=2`, provento ajustado 0,50; `(5/5) × (1 + 0,50/5) − 1 = 10%`. As duas contas devem coincidir; usar 1/5 daria o erro de 20% da primeira auditoria.
11. **Provento e grupamento posterior à ex:** mesmos 10 de entrada, provento 1 e fechamento 10 na ex; grupamento de 2 ações em 1 (`F=1/2`); final bruto 20. Quantidades: `1 × (1 + 1/10) × 1/2 = 0,55`; valor final 11, retorno **10%**. Base ajustada: entrada e ex iguais a 20, provento ajustado `1/(1/2)=2`; `(20/20) × (1 + 2/20) − 1 = 10%`. Igualdade obrigatória entre as duas contas.
12. **Fronteiras da entrada e dos proventos (FB-02):** fechamento anterior a D igual a 8 (referência da lente); entrada e benchmark começam no fechamento de D igual a 10. Provento com data ex em D igual a 2 fica fora. Em T, fechamento 12 e provento com data ex em T igual a 1: reinvestimento final compra `1/12` e o valor final é 13; retorno total **30%**, não o retorno desde o preço 8. Sem eventos em ações nesse caso. Benchmark de nível 10 em D e 12 em T retorna **20%** no mesmo intervalo. Conferir também as fronteiras na deslistagem e na suspensão, sem mudar suas regras do §5.
13. **Provento e desdobramento na mesma data ex (F4B-08):** entrada bruta 100; provento bruto 10 e desdobramento 1:2 com a mesma ex; fechamento da ex e final brutos de 45. Quantidades: `2 + 10/45`; valor final `(2 + 10/45) × 45 = 100`, retorno **0%**. Base ajustada: entrada 50, ex 45, provento ajustado `10/2 = 5`; `(45/50) × (1 + 5/45) − 1 = 0%`. Usar 10/45 daria 10%.

## 11. O que ainda impede números (registrado em `docs/loop/pendencias.md`)

Antes do F3-8b dar números, precisam estar ligados no histórico:
- o DY, para FII e Lynch;
- a montagem do Bazin pelo preço do COTAHIST;
- o IPCA de fim de exercício pelo `series_macro`, para Graham e Lynch;
- a taxa real com as séries carregadas, para Gordon e Bancos.

O backtest roda com as lentes que tiverem valor e informa a cobertura de cada uma. Uma lente sem valor em nenhuma data aparece como "sem observações", com os motivos.

## 12. Escopo na Fase 3 (decisão do Marcos de 15/11/2026)

- A varredura completa (106 datas de fim de mês desde 2018 × cerca de 315 elegíveis) custa cerca de 130 h mesmo com a remontagem da CVM reaproveitada por dia (F3-8e). Na Fase 3 o backtest roda por **amostra declarada**: datas e ativos escolhidos por regra escrita antes da execução, sem olhar retorno nem lente.
- O gate da fase é o backtest **operacional**, com a cobertura medida por lente e por ano e a abstenção com motivo. Números de quintis e da banda só existem onde a amostra tiver datas com quintis.
- Limitação registrada: a amostra não substitui a varredura; o resultado vale só para as datas e ativos declarados.

## 13. Limitações declaradas depois do bloco 1 da Fase 4 (F4-D16)

Fechado em 06/12/2026 com o que está em `docs/loop/pendencias.md`, nas decisões do Marcos marcadas para o F4-D16 e nos números da sonda final do F4-D15 (`outputs/f4-sonda/`; seção do F4-D15 em `docs/loop/diario.md`).

### 13.1 Dados sem fonte histórica

- **L6-C, companhias deslistadas.** Para as 36 companhias deslistadas na CVM (`SIT` cancelada ou suspensa, tabela L6 de `docs/decisoes/levantamento-dados-f4.md`), não há fonte oficial estruturada que traga o provento com data ex e valor em reais. A CVM só tem totais anuais na DFP e no FRE, ou PDFs no IPE; o COTAHIST marca `ED`/`EJ` na data ex, mas sem o valor. O retorno total dessas observações fica sem número. Nas datas em que ainda negociavam, a falta da coleta da B3 também leva à abstenção de Bazin, do DY de perfil de Lynch e da reconciliação por fator da B3 de Graham e Lynch quando ela é necessária. A ausência dessas lentes para deslistadas introduz viés de sobrevivência. No levantamento, eram 7, 7 e 6 observações com valor de lente sem retorno em 12, 24 e 36 meses. Na sonda final do F4-D15 são 11, 10 e 9, porque mais lentes passaram a ter valor; todas, menos uma, abstêm o retorno por «sem coleta da relação de proventos do emissor».
- **L7, IF.data.** Não há calendário oficial de publicação do BCB. Basileia e inadimplência ficam desligadas no histórico, só com aviso em `riscos_dados` (`historico.RISCO_IFDATA`), e não bloqueiam a lente `Bancos` (levantamento, L7).
- **C4, GetDetail sem ISIN.** A resposta veio com `otherCodes: []` para oito companhias (BRFS3, BRML3, CIEL3, IGTA3, KRSA3, NEOE3, STBP3 e ZAMP3). Sem resposta histórica arquivada com ISIN, a identidade segue sem prova e o ganho foi zero (decisão do Marcos de 03/12/2026).
- **C3, units.** A soma das componentes na análise de hoje e a conferência da soma contra a linha UNT no retorno ficam para o bloco 2.
- **L6-B, companhias ativas sem relação de proventos na B3.** A coleta do F4-D17 (04/12/2026) não trouxe relação para AESB3, CESP6, ENBR3, JBSS3 e OIBR3: o cadastro veio vazio em quatro e o complemento veio vazio na CESP6. O ganho da coleta foi zero.

### 13.2 FII no histórico (ficha FII 1.4)

- **Corte do COTAHIST pela data do pregão** (decisão do Marcos de 05/12/2026, noite). A linha de um pregão anterior a D vale mesmo vinda de um arquivo anual gerado depois de D, porque a B3 publica o fechamento no próprio dia. O hash do arquivo que trouxe a linha entra na proveniência. Limite: o arquivo anual pode trazer correções feitas depois do pregão.
- **Emissões e eventos de cota.** No histórico não há fonte de eventos de cota de FII disponível no corte. A continuidade é só numérica: banda de VP de ±25%, k_PL = 0,5 para emissão e variação de cotas abaixo de 1e-6 tratada como cotas constantes. Uma bonificação com PL crescente pode passar como emissão. É o limite conhecido da ficha. O F4-D15 o mediu com os eventos de cota da B3 capturados depois do corte, usados só para medir, associando o evento ao fundo pelo CNPJ e à competência pelo mês da data. A fonte cobre 83 de 1.312 fundos, com 432 continuidades aceitas com `q ≥ 1e-6` nesses fundos. Dos 21 eventos em cotas (13 desdobramentos, 3 grupamentos, 4 resgates totais e 1 bonificação), 13 têm par no Informe, e nenhum desdobramento, grupamento ou bonificação real foi aceito: 11 abstêm, e os 2 aceitos são artefatos (o mês seguinte a um desdobramento e um evento no ISIN do recibo de subscrição). A cobertura pequena da fonte não permite afirmar que o limite nunca atua.
- **Tolerância de pregões e banda de preço.** A tolerância continua zero pregões sem negociação. Na sonda final em 12 meses, nas oito datas, o primeiro motivo registrado foi lacuna de pregão em zero observações e salto de preço fora de ±25% em zero. A ordem das guardas pode ocultar casos com outros motivos anteriores. A medição do efeito da tolerância fica para o bloco 2.
- **Proveniência do calendário.** Quando duas cargas do mesmo ano provam pregões, o campo `fonte` do calendário cita só a mais nova; os dois hashes chegam à proveniência por `cargas` (F4-D02e).
- **P/VP da análise de hoje** (decisão do Marcos de 06/12/2026 sobre o F4-A07c, opção b). A regra do aceite 2 da ficha FII 1.4 (competência e idade do VP visíveis; abstenção do P/VP com VP inválido, ausente, com mais de três meses civis ou base indeterminada) vale só no caminho histórico. Na análise de hoje, o P/VP ainda pode vir de fonte sem VP datado; a aplicação a ela fica para o bloco 2, com predicado do golden.

### 13.3 Ações: base acionária, perímetro e identidade

- **FRE histórico (F4-D12c).** A ligação do FRE ficou pela leitura (i): 370 de 553 companhias com DRE consolidada (66,9%). Contando todas as companhias com alguma DRE, a cobertura é 370 de 969 (38,2%). As 416 só com DRE individual ficaram de fora antes do F4-D14. Na sonda final, depois do F4-D14, a população total tem 546 de 985 companhias com exercício ligado (55,4%), sendo 479 com consolidado e 67 só individuais. No recorte sem Composição do Capital, a ligação cobre 365 de 525 companhias com DRE consolidada (69,5%) e 544 de 967 com alguma DRE (56,3%). Os denominadores mudaram em relação aos 553/969 do F4-D12c, e a causa não foi investigada. A cobertura é contada por companhia com algum exercício ligado, o que é diferente de janelas completas aptas à lente, que também exigem prova de base acionária.
- **Razão FRE × DRE.** A conferência aceita razão em [0,1; 10]. Um FRE posterior que reapresente a conta já ajustada por desdobramento de 2:1 a 10:1 passaria, e o VPA sairia errado por um fator inteiro (armadilha 11). Na sonda final, 565 de 3.837 classes ligadas ficam fora de 1 ± 0,1, em 234 companhias; 23 classes de 14 companhias estão perto de 10 ou de 0,1, o padrão de um fator inteiro de escala. Não houve correção nova: elas seguem como limitação.
- **Exceção individual (F4-D14, DD-106).**
  - A continuidade no exercício é provada pelos dois saldos zerados de participação em controladas na mesma DFP, no fechamento e na abertura. Esses saldos não excluem um controle que comece e termine dentro do exercício. Nesse caso, a ausência do consolidado seria defeito de entrega (CPC 36), e não ausência de controle.
  - Sem o BPA comparativo, a abertura continua abstendo. A segunda fonte (BPA da DFP anterior, do mesmo CNPJ e na data exata) não foi ligada. Na sonda final, 25 companhias-exercício individuais abstêm a abertura (17 incompatíveis e 8 não demonstradas), e a segunda fonte cobriria só 1 das 8.
  - O TTM continua só consolidado.
  - A janela de cinco exercícios pode juntar anos consolidados e individuais da mesma companhia, com perímetros distintos e o mesmo aviso de reorganização.
  - A evidência da abertura (o par do BPA e a data do saldo) não volta na proveniência. O registro fica para a junta D16.
- **Raiz ligada (F4-D11).** Com a raiz ligada pelo código CVM, o Bazin e os fatores contábeis de Graham e Lynch aplicam eventos em ações declarados sob o ISIN da raiz nova. O retorno total se abstém ao encontrar no horizonte um evento em ações da espécie analisada sob outro ISIN, conforme a prova de identidade e declaração. A série ajustada fica sem essa ligação.
- **Evento em raiz reciclada** (regra do Marcos de 04/12/2026: um novo achado da família vira limitação, sem nova rodada de correção):
  - `da_componente` não lê `declarante_indeterminado`;
  - um código CVM declarante ilegível e não vazio passa na conferência dos declarantes e pode provar uma exclusividade alheia.

### 13.4 Datas de publicação

- **IPCA antes da agenda do IBGE (F4-D13).** Para os meses anteriores à agenda, a publicação usada é a data da evidência (11/01/2017), não a data efetiva de publicação do mês. A prova é a primeira linha da agenda estruturada do IBGE (`https://servicodados.ibge.gov.br/api/v3/calendario/9256`, gravada em `series_macro` como `ipca_divulgacao`): a referência 12/2016 foi divulgada em 11/01/2017, logo todo mês anterior já estava publicado nessa data (DD-39). A regra só vale para D a partir de 12/01/2017; as oito datas da sonda estão nesse intervalo. Essa prova foi aplicada ao IPCA de Graham. `ipca_da_janela`, usado por Gordon e Bancos, ainda abstém quando o exercício alcança meses anteriores a 12/2016.

### 13.5 Itens do bloco 1 parados

- **F4-A07c:** concluído em `9cf62a5` pela opção (b) do Marcos de 06/12/2026, no caminho histórico, com o golden igual. A limitação da análise de hoje está em 13.2.
- Nenhum item do bloco ficou `[!]` até o fechamento desta seção; o item que ficar `[!]` pelo prazo de 10/12/2026 entra aqui.
