# Risco descritivo da carteira · minuta F4-7a

**Estado** · Proposta para auditoria FICHA e decisão do Marcos. Janelas, fontes, modelos e limiares abaixo são escolhas propostas. A ativação do código depende de aprovação escrita.

## 1. Escopo e universo

Retratar exposições da carteira no fechamento D, em reais, com a mesma identidade e o mesmo corte da análise. A primeira versão cobre posições compradas em ações, units e FIIs. Outros instrumentos, caixa, dívidas e posições vendidas ficam fora do cálculo com escopo informado. A saída local exibe métricas descritivas, cobertura e motivos por campo. O digest só recebe alertas de concentração demonstrados e motivos de indisponibilidade. Sem pontuação única, otimização ou indicação operacional por ativo.

Fixar posições, quantidades, preços elegíveis, documentos, séries e referencial em D. Usar o último pregão encerrado disponível no corte e indicar sua data. Se faltar cotação compatível nesse pregão para uma posição elegível, não publicar concentração sobre denominador parcial. Validar quantidades e preços positivos e finitos e agregar lotes da mesma identidade antes de calcular. Resíduos de classificação permanecem em categoria explícita com peso e motivo.

## 2. Concentração

Valor da posição `V_i = quantidade_i × preço_i`, peso `w_i = V_i / ΣV_j`. Somar pesos por ativo, classe, setor e grupo. A unidade de ativo é o instrumento identificado no corte, sem somar a mesma unit aos seus componentes. Usar classe e setor oficiais no corte; manter «setor não demonstrado» onde o índice não der vínculo. Para companhias e units, agrupar instrumentos pelo controlador comum identificado por documento CVM/FRE disponível em D. Exigir prova da identidade e do vínculo, guardar CNPJ ou código CVM, versão e entrega. Companhias com dispersão demonstrada ficam no grupo da própria companhia. Para FIIs, usar a identidade jurídica do fundo; gestor ou administrador em comum não prova grupo. Exibir «grupo não demonstrado» com cobertura e sem alerta de grupo quando não houver prova do vínculo. [Dados abertos do FRE](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fre)

| Dimensão | Limiar proposto |
|---|---:|
| Ativo | 15% |
| Classe | 70% |
| Setor | 35% |
| Grupo econômico | 25% |

Gerar alerta quando o peso demonstrado ultrapassar o limite. Igualdade fica sem alerta. Os números são limiares operacionais de leitura propostos para o piloto e não constituem limites legais, alvos ou regra de alocação. Sem denominador completo, abster o quadro. Sem classificação completa, informar peso indeterminado e alertar apenas quando o peso já provado de uma categoria, no denominador completo, supera o limite.

## 3. Retornos, volatilidade, drawdown e correlação

Proposta de janela de 756 pregões encerrados no corte, com 504 retornos diários válidos no mínimo para volatilidade e correlação. Publicar N, datas e proporção dos pregões cobertos. Usar retorno total nominal em reais, reconstruído com eventos e fechamento compatíveis no corte. Retorno ausente permanece ausente; nunca pode virar zero. A ausência de série de retorno total do FII, inclusive por proventos ainda sem prova, gera abstenção nessa métrica. Uma série só de preço pode ser exibida separadamente como contexto, sem ser misturada à de retorno total.

- Volatilidade anualizada: desvio amostral dos retornos diários (`ddof=1`) vezes `sqrt(252)`. Só entram retornos entre pregões adjacentes comprovados.
- Drawdown máximo: formar a trajetória encadeada em sequência contínua e calcular `min_t (W_t/max_{s≤t} W_s − 1)`, com riqueza inicial 1. Exigir janela contínua de pelo menos 504 retornos e indicar o intervalo efetivo; lacuna interna na janela escolhida gera abstenção.
- Correlação de Pearson por par e contra benchmark sobre interseção de datas válidas, sem preencher lacunas; min. 504 pares e variância positiva das duas séries. Expor janela e N de cada célula. Células indisponíveis ficam sem número.
- Carteira: simulação descritiva da composição atual, com pesos de D constantes e `r_p,t = Σw_i r_i,t`, somente em sessões onde todas as posições estejam cobertas. Rotular como série hipotética da composição em D. Não equivale ao retorno realizado da carteira, que exigiria posições, transações e fluxos datados. Sem posições comprovadas ou série simultânea suficiente, abster sem renormalizar pesos.

Benchmarks propostos: Ibovespa para ações/units, IFIX para FIIs. Recuperar séries oficiais disponíveis até D, preservar frequência e metodologia de retorno total. Para a carteira mista, manter as duas comparações separadas, sem índice agregado. [Ibovespa, B3](https://www.b3.com.br/pt_br/market-data-e-indices/indices/indices-amplos/ibovespa-b3.htm) · [Metodologia do IFIX, B3](https://www.b3.com.br/pt_br/market-data-e-indices/indices/indices-de-segmentos-e-setoriais/indice-de-fundos-de-investimentos-imobiliarios-ifix.htm)

## 4. Sensibilidade observada a juros

Proposta: regressão semanal com intercepto entre retorno total do ativo ou carteira de pesos fixos e a variação da taxa real NTN-B da cesta oficial usada no projeto, descontando o efeito do benchmark aplicável com uma segunda variável explicativa. Usar o fechamento do último pregão B3 de cada semana que já tenha ocorrido até D, com taxa observada nesse pregão e cesta comparável entre pontos. Para a carteira mista, usar ambos os benchmarks como controles. Sem dados sincronizados, variância positiva da taxa e posto completo do modelo, abster. Usar até 156 semanas, mínimo de 104 pares válidos, sem pares atravessando lacunas. Exibir coeficiente como variação de retorno em pontos percentuais associada a +1 pp de taxa real, com N e `R²`. É associação histórica descritiva, com risco de confundimento e mudança de regime. Sem uso do coeficiente em valuation ou no limiar de concentração.

## 5. Exemplos e critérios de aceite

Exemplo sintético de concentração: três posições com valores de mercado 40, 35 e 25 somam 100. Se as duas primeiras têm o mesmo controlador, o grupo vale 75% e ultrapassa o limiar proposto de 25%. Se uma cotação faltar, o quadro abstém. Se o terceiro grupo for desconhecido, os 25% ficam em grupo indeterminado e o grupo comprovado continua em 75%. Exatamente 25% fica sem alerta.

Oráculos pequenos, fora do mínimo operacional: retornos diários `+10%, −10%, 0%` têm desvio amostral de 10% e volatilidade anualizada de aproximadamente 158,75%. A riqueza sai de 1 para 1,10 e termina em 0,99, com drawdown máximo de −10%. Na regressão de teste, usar exemplos com variação de taxa e benchmark independentes e resposta gerada com coeficientes conhecidos; exigir abstenção para regressão singular. Regressões pelo serviço para pregão faltante, provento sem prova, controladora comum, unit sem dupla contagem, limite exato, frequência incompatível e evento posterior a D. Registrar versões, fontes, D, janela, cobertura e motivos; somente valores sintéticos em testes e documentação.

## 6. Decisão do Marcos

Ratificar universo e denominador, identidade e grupos, índices e fonte de retornos, janelas e mínimos, definição de abstenção e modelo de juros. Aprovar ou substituir os quatro limites e o operador de disparo. Se as fontes oficiais forem insuficientes para uma métrica, registrar o limite e manter a abstenção com motivo. Autorizar integração ao digest só depois do parecer FICHA e aprovação escrita.
