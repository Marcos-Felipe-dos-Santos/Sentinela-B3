# Risco descritivo da carteira · ficha F4-7a

**Estado** · Aprovada pelo Marcos em 07/12/2026, com os ajustes de escopo incorporados nesta versão. A auditoria FICHA do Claude chat conferiu a matemática, conforme comunicado pelo Marcos.

## 1. Escopo e universo

Retratar exposições da carteira no fechamento D, em reais, com a mesma identidade e o mesmo corte da análise. A primeira versão cobre posições compradas em ações, units e FIIs. Outros instrumentos, caixa, dívidas e posições vendidas ficam fora do cálculo com escopo informado. A saída local exibe métricas descritivas, cobertura e motivos por campo. O digest só recebe alertas de concentração demonstrados e motivos de indisponibilidade. Sem pontuação única, otimização ou indicação operacional por ativo.

Fixar posições, quantidades, preços elegíveis, documentos, séries e referencial em D. Usar o último pregão encerrado disponível no corte e indicar sua data. Se faltar cotação compatível nesse pregão para uma posição elegível, não publicar concentração sobre denominador parcial. Validar quantidades e preços positivos e finitos e agregar lotes da mesma identidade antes de calcular. Resíduos de classificação permanecem em categoria explícita com peso e motivo.

## 2. Concentração

Valor da posição `V_i = quantidade_i × preço_i`, peso `w_i = V_i / ΣV_j`. Somar pesos por ativo, classe, setor e grupo. A unidade de ativo é o instrumento identificado no corte, sem somar a mesma unit aos seus componentes. Usar classe e setor oficiais no corte; manter «setor não demonstrado» onde o índice não der vínculo. Na Fase 4, o agrupamento econômico vai até o emissor comprovado pelo mesmo CNPJ. ON, PN e units do mesmo emissor entram juntas, com cada posição contabilizada uma única vez e sem somar a unit aos componentes que a representam. Para FIIs, usar o CNPJ do fundo. Preservar evidência da identidade no corte. Vínculos além do emissor aparecem como «grupo não demonstrado». O agrupamento por controlador comum pelo FRE fica para a Fase 5.

| Dimensão | Limiar aprovado |
|---|---:|
| Ativo | 15% |
| Classe | 70% |
| Setor | 35% |
| Grupo econômico | 25% |

Gerar alerta quando o peso demonstrado ultrapassar o limite. Igualdade fica sem alerta. Os números são limiares operacionais de leitura aprovados para o piloto e não constituem limites legais, alvos ou regra de alocação. Sem denominador completo, abster o quadro. Sem classificação completa, informar peso indeterminado e alertar apenas quando o peso já provado de uma categoria, no denominador completo, supera o limite.

## 3. Retornos, volatilidade, drawdown e correlação

Janela de 756 pregões encerrados no corte, com 504 retornos diários válidos no mínimo para volatilidade e correlação. Publicar N, datas e proporção dos pregões cobertos. Ações e units usam retorno total nominal em reais, com eventos e fechamento compatíveis no corte. Para FII, até o F4-H14 na Fase 5, volatilidade, drawdown e correlação usam variação dos preços de fechamento em base de cotas comparável, com o rótulo «retorno de preço, sem proventos». Um retorno ausente permanece ausente.

- Volatilidade anualizada: desvio amostral dos retornos diários (`ddof=1`) vezes `sqrt(252)`. Só entram retornos entre pregões adjacentes comprovados.
- Drawdown máximo: formar a trajetória encadeada em sequência contínua e calcular `min_t (W_t/max_{s≤t} W_s − 1)`, com riqueza inicial 1. Exigir janela contínua de pelo menos 504 retornos e indicar o intervalo efetivo; lacuna interna na janela escolhida gera abstenção.
- Correlação de Pearson por par e contra benchmark sobre interseção de datas válidas, sem preencher lacunas; min. 504 pares e variância positiva das duas séries. Expor janela e N de cada célula. Células indisponíveis ficam sem número.
- Carteira: simulação descritiva da composição atual, com pesos de D constantes e `r_p,t = Σw_i r_i,t`, somente em sessões onde todas as posições estejam cobertas. Rotular como série hipotética da composição em D. Quando incluir FII, exibir também «retorno de preço, sem proventos» e explicitar que esse rótulo descreve o tratamento dos FIIs, pois ações e units mantêm o retorno total. Não equivale ao retorno realizado da carteira, que exigiria posições, transações e fluxos datados. Sem posições comprovadas ou série simultânea suficiente, abster sem renormalizar pesos.

Usar Ibovespa para ações e units pela fonte oficial já usada no projeto, em `sentinela/data/providers/b3_indices.py`. Para FIIs, usar IFIX somente se houver série oficial já integrada e disponível no corte. Sem essa série, a comparação com benchmark para FIIs abstém por falta de série oficial integrada, sem usar índice substituto ou abrir coleta nova. A correlação entre ativos continua sujeita às guardas próprias. Na carteira mista, manter as comparações separadas, sem índice agregado. Quando houver comparação de FII com IFIX, explicitar a diferença entre o retorno de preço do fundo e o retorno total do índice. [Ibovespa, B3](https://www.b3.com.br/pt_br/market-data-e-indices/indices/indices-amplos/ibovespa-b3.htm) · [IFIX, B3](https://www.b3.com.br/pt_br/market-data-e-indices/indices/indices-de-segmentos-e-setoriais/indice-de-fundos-de-investimentos-imobiliarios-ifix.htm)

## 4. Sensibilidade observada a juros

Regressão semanal com intercepto entre o retorno do ativo ou da carteira de pesos fixos, conforme a série definida na seção 3, e a variação da taxa real NTN-B da cesta oficial usada no projeto, descontando o efeito do benchmark aplicável com uma segunda variável explicativa. Usar o fechamento do último pregão B3 de cada semana que já tenha ocorrido até D, com taxa observada nesse pregão e cesta comparável entre pontos. Para a carteira mista, usar ambos os benchmarks como controles. Se faltar um benchmark exigido pelo modelo, abster a sensibilidade com motivo e preservar as métricas que independem dele. Sem dados sincronizados, variância positiva da taxa e posto completo do modelo, abster. Usar até 156 semanas, mínimo de 104 pares válidos, sem pares atravessando lacunas. Exibir coeficiente como variação de retorno em pontos percentuais associada a +1 pp de taxa real, com N e `R²`. É associação histórica descritiva, com risco de confundimento e mudança de regime. Sem uso do coeficiente em valuation ou no limiar de concentração.

## 5. Exemplos e critérios de aceite

Exemplo sintético de concentração: três posições com valores de mercado 40, 35 e 25 somam 100. Se as duas primeiras são do mesmo emissor, o grupo vale 75% e ultrapassa o limiar aprovado de 25%. Se uma cotação faltar, o quadro abstém. Se o terceiro grupo for desconhecido, os 25% ficam em grupo indeterminado e o grupo comprovado continua em 75%. Exatamente 25% fica sem alerta.

Oráculos pequenos, fora do mínimo operacional: retornos diários `+10%, −10%, 0%` têm desvio amostral de 10% e volatilidade anualizada de aproximadamente 158,75%. A riqueza sai de 1 para 1,10 e termina em 0,99, com drawdown máximo de −10%. Na regressão de teste, usar exemplos com variação de taxa e benchmark independentes e resposta gerada com coeficientes conhecidos; exigir abstenção para regressão singular. Regressões pelo serviço para pregão faltante, provento sem prova para ações e units, FII com retorno de preço e rótulo explícito, IFIX não integrado, CNPJ comum, controlador comum com CNPJs distintos, unit sem dupla contagem, limite exato, frequência incompatível e evento posterior a D. Registrar versões, fontes, D, janela, cobertura e motivos; somente valores sintéticos em testes e documentação.

## 6. Aprovação do Marcos · 07/12/2026

Aprovação escrita dos limites e do disparo estritamente acima, dos ajustes de retorno, emissor e benchmarks desta ficha, e das janelas, mínimos, modelo de juros e regras de abstenção. A integração ao digest segue a ordem de dependência do F4-7.
