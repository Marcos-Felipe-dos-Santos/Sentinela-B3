# Diário da Fase 4B adiantada em paralelo ao piloto

Fila proposta de 24/12/2026, ainda sem ativar. O Marcos escolheu em 26/12/2026 («Interface nova e 4B») começar
agora, em branch separado, sem PR e sem merge. Este arquivo fica fora da fila e do diário da Fase 4 para não
criar conflito na junção. Base: código do piloto, `56b1cfa` e depois `35d8f8a`.
**Executor:** claude-code (Opus 5.6), na nuvem. Sem revisão independente até agora e sem mutação.

### F4B-08 — provento e desdobramento na mesma data ex (BUG-4B-01)
- **Status:** sucesso.
- **O que foi feito:** o provento é devido por ação da data com; o divisor passou a incluir o evento da mesma ex.
- **Para o Marcos revisar:** a ficha do backtest (§5 e exemplo 13) definia o divisor só com eventos posteriores à ex.
  Aprovada pelo Marcos em 26/12/2026.

### F4B-09 — falha de leitura conta como falha (BUG-4B-02)
- **Status:** sucesso parcial.
- **O que foi feito:** erro do sistema nos ZIPs remontados da CVM ou no banco vira falha do ativo; universo vazio abre
  incidente, mesmo com watchlist. Documento ausente continua abstenção.
- **Teste existente alterado:** `test_comando_de_fechamento_no_banco_vazio` esperava `concluido` com banco vazio, o
  contrário do aceite deste item; agora espera `concluido_com_falhas`.
- **Fora do alcance:** erro de leitura no calendário anual de proventos (`market_engine`, contexto da lente de qualidade)
  segue como abstenção; cadastro da CVM ausente (`data/fontes/cad_cia_aberta.csv`) segue como cadastro vazio.

### F4B-16 — avisos na tela e carteira sem cotação (BUG-4B-03 e BUG-4B-04)
- **Status:** sucesso parcial.
- **O que foi feito:** os avisos dos motores aparecem no Terminal; posição sem cotação sai marcada e fora do total, sem
  −100%; remover ticker ausente não diz que removeu.
- **Teste existente alterado:** o hash `RENDER_ANTERIOR` de `tests/test_app_analysis_service.py`, que congela o texto da
  tela, como nas mudanças de tela anteriores.
- **Falta do F4-19:** guarda do banco real nos testes (URI e ATTACH) e fronteira int64.

### F4B-04 — LPA publicado por lote de mil ações (BUG-4B-05)
- **Status:** sucesso parcial.
- **O que foi feito:** a escala inferida é conferida por fonte de fora do documento. No fechamento, pelo COTAHIST do banco: um
  pregão não negocia mais ações do que a companhia emitiu. Na análise corrente, pelo yfinance, na faixa da 7.7. Contradita, LPA,
  VPA, P/L e P/VP da CVM e os valores por ação da série se abstêm. O LPA cerca de 1.000 vezes o lucro por ação do
  documento também se abstém: na DFP de 2025 são quatro companhias, 4537 (CGRA4), 18414 (PDTC3), 26948 e 26328.
- **Diferença do aceite:** a fila pede que a falta de confirmação abstenha. O fechamento não tem o yfinance; se a falta
  abstivesse, todas as empresas perderiam o VPA. Aqui só a contradição abstém. Papel pouco negociado pode continuar sem
  conferência.
- **Confirmação completa, proposta:** o FRE da CVM traz a quantidade em unidades (CBAV3: 651.072.697). Comparado com a
  DFP de 2025, confere em 319 companhias e difere mais de 10 vezes em 14; seis diferem perto de 1.000
  vezes (CBAV3, códigos 7595, 16438, 17868, 21520 e 27197). As outras oito não foram investigadas. Exige gravar mais uma tabela do FRE, com migração: só depois do piloto, com backup.
- **Aprovado pelo Marcos em 26/12/2026:** a 7.1 da ficha por ação diz que escala indeterminada não derruba o LPA divulgado. A regra nova abre
  exceção para a razão de mil vezes. A PDTC3 perde um LPA que parece certo (0,0876), porque o erro dela parece estar no lucro.
- **Testes existentes alterados:** quatro casos de `tests/test_market_engine_acoes_cvm.py` usavam 400 ações no yfinance contra
  milhões na CVM; a quantidade do yfinance passou a acompanhar a do caso.

### F4B-03 — Graham e Lynch na base de ações do preço (BUG-4B-06)
- **Status:** sucesso parcial, sem medir no banco real.
- **O que foi feito:** o fator oficial da B3 entre o exercício final e o pregão do preço ajusta LPA e VPA. As ações do documento mais
  recente conferem: divergência fora de (0,9; 1,1) sem fator que a explique abstém. O LPA publicado já na base nova não
  é ajustado de novo; a prova é o lucro ÷ ações do próprio documento.
- **Casos, pela regra e pelos dados já conferidos:** SBSP3 e VITT3 calculam na base nova. CYRE3 e CYRE4 se abstêm: bonificação em outra
  espécie. SIMH3 se abstém enquanto o aumento de capital de 2026 não tiver explicação. EGIE3 passa a se abster: a
  oferta de ações aumentou a base em 24%, sem fator.
- **Escolha conservadora:** evento com data com até quatro dias antes do encerramento, ou nele, abstém: não se demonstra se as
  ações da DFP já o incluem.
- **Sem a relação da B3:** o valor sai como antes, com o motivo em `riscos_dados`.
- **Não corrigido:** o P/L e o P/VP da CVM (`_por_acao_cvm`) ainda usam a base da DFP com o preço de hoje.

### F4B-24 — imóveis de FII contados uma vez (BUG-4B-07)
- **Status:** sucesso.
- **O que foi feito:** a classificação usa o total de imóveis ou os subitens, nunca os dois. Total e subitens que diferem mais de
  1% abstêm.
- **Prova:** Informe Mensal de 2026 da CVM (SHA-256 `6889119068d1aad456fa695670df54b037e479802cf36a604fb1f8c4c7652dbb`): nas 8.360 linhas com imóveis, o total é igual à
  soma dos subitens. No último mês de 1.476 fundos, 16 mudam: 6 de tijolo para fundo de fundos, 3 de tijolo para papel, 3 de
  tijolo para sem maioria, 3 de sem maioria para papel e 1 de sem maioria para fundo de fundos.
- **Teste existente alterado:** um caso de `tests/test_fii_elegibilidade.py` somava total e terrenos; esperava tijolo e agora espera papel.
- **Fica para depois:** o spread vigente foi calibrado com a classificação antiga (F4B-26).

### F4B-06 — provento velho no Bazin e no perfil (BUG-4B-08)
- **Status:** sucesso, sem medir no banco real.
- **O que foi feito:** a relação de proventos abstém quando a B3 recusou o emissor depois da coleta, ou quando a coleta tem mais de 14
  dias na data da análise. Os 14 dias são o ciclo de confirmação que a fila já usava. Vale para o Bazin, o perfil e os eventos do F4B-03.
- **Risco a medir:** atraso no ciclo da fila passa a tirar o Bazin de quem não foi reconfirmado. Recusa que o F4B-07 vai
  deixar de contar ainda conta aqui.
- **Teste existente alterado:** `tests/test_fator_declaracoes_por_codigo_cvm.py` lia em março de 2027 uma coleta de 2026; a leitura passou
  para o dia seguinte à coleta.

### F4B-17 — vocabulário da análise técnica e IA de nuvem
- **Status:** sucesso. «Sobrevendido (Oportunidade)» e «Sobrecomprado (Alto Risco)» perderam o complemento.
- **IA de nuvem:** Groq e Gemini desligados até a Fase 8, aprovado pelo Marcos em 26/12/2026. `ai_core.IA_DE_NUVEM = False` ignora as
  chaves do ambiente; o Ollama local segue. Sem ele, a tela diz que a nuvem está desligada. Para religar, trocar a constante.
- **Testes existentes alterados:** os dois arquivos de contrato dos provedores ligam a constante, para o contrato seguir testado.
- **Para a junção:** o `README.md` ainda cita Groq e Gemini como opção.

### Regra de janeiro — última DFP entregue até a seguinte sair (BUG-4B-09)
- **Status:** sucesso. Decisão do Marcos de 27/12/2026: manter a DD-101 durante o piloto e mudá-la depois. Fora da fila proposta.
- **O que foi feito:** sem DFP do exercício anterior entregue, o seletor usa a de dois anos antes, com aviso em `riscos_dados`. Vale na análise de
  hoje e na data passada. O limite é de 15 meses do encerramento, o mesmo de Gordon e Bancos: 31/03 para o exercício civil.
- **Continua se abstendo:** DFP entregue sem números legíveis (F4-H01), arquivo sem índice de entregas, falha de rede e companhia que
  passa de 31/03 sem entregar.
- **Prova com os arquivos da CVM de 27/12/2026:** SBSP3, PETR4, ABEV3, ITUB4, BBAS3 e WEGE3 têm em 04/01/2027 os mesmos LPA, VPA, modelo,
  série, janela do Gordon e TTM de 30/12/2026, pelos dois caminhos. Só entraram dados da CVM; as lentes completas dependem do banco real.
- **Efeito no backtest:** as datas de janeiro a março passam a ter valor; o resultado anterior não é comparável.

### Revisão independente de 27/12/2026 — base de ações (BUG-4B-10 e BUG-4B-11)
- **Origem:** revisão do commit `bc89dfe`, pedida pelo Marcos. Quatro achados.
- **1, alto, corrigido:** a relação de proventos velha apagava um desdobramento já gravado, e Graham e Lynch voltavam à base antiga. Os eventos
  conhecidos do banco continuam valendo, com aviso no resultado. As ações da DFP e do último documento passaram a ser comparadas também quando o
  Gordon se abstém ou a escala do ITR é indeterminada. Sem comparação possível, as duas lentes se abstêm.
- **Prova:** DFP de 2025 contra o último ITR de 337 companhias listadas: a comparação antiga faltava em 119 só pela escala, e a nova faz 335.
  Em 43 as ações mudaram mais de 10%; Graham e Lynch se abstêm nelas, salvo evento oficial que explique.
- **2, alto, corrigido:** Gordon e Bancos se abstêm quando há evento oficial depois do último documento e antes do preço, fora de (0,9; 1,1).
  Limite: na análise corrente, a B3 não é consultada para banco (contrato de teste existente); a guarda de Bancos vale no fechamento.
- **3, médio, para a junção:** Graham, Lynch, Gordon e Bancos mudam de resultado e precisam de versão nova. A versão está no golden dos motores; mudar
  exige regravá-lo, com autorização. Feito em 27/12/2026, depois das decisões de método.
- **Segunda revisão (`904d080`):** achados altos conferidos. Dois ajustes baixos feitos depois: a tolerância de 10% de Gordon e Bancos vale para a
  soma dos dois trechos, e o aviso da DFP não entregue vai também ao resultado de Graham e Lynch.
- **4, a medir:** validade de 14 dias sem folga. Com o item 1, o atraso passa a tirar só o Bazin.

### Três decisões de método, aprovadas pelo Marcos em 27/12/2026 (BUG-4B-12 a BUG-4B-14)
- **Payout do Gordon:** com o teto do PIB, payout projetado = 1 − g nominal ÷ ROE; observado abaixo de 20% abstém. Ficha Gordon 1.2.
- **Ano-base de 2025:** só aviso, com a mediana de 2021 a 2024; o valor não muda.
- **Bonificações de até 10%:** fator oficial em qualquer tamanho; sem ele e com a base mais de 10% maior, o Lynch se abstém e o Graham avisa.
- **Conferido com DFPs reais, sem a relação da B3:** AXIA3 e SLCE3 recebem o aviso de 2025; ITSA3 (27%) e UNIP3 (18%) saem do Lynch; WEGE3 e
  B3SA3 não mudam.
- **Golden dos motores regravado com autorização do Marcos (cartão de 27/12/2026)**, junto com as versões Graham, Lynch e Gordon 2.2.0 e Bancos 1.2.0.
  Predicado: mesmas 2.303 entradas; nas linhas de FII nada muda; nas de ações, mudam as quatro versões, a premissa do Gordon e, em 257
  casos, o resultado do Gordon e os textos que o citam. São 241 valores iguais a `antigo × payout projetado ÷ payout` e 16 abstenções abaixo
  de 20%.
- **Efeito no banco real:** sem medir até o fim do piloto.

### Terceira revisão independente (`904d080..bdbbffd`), 27/12/2026
- Nenhum achado alto ou médio; golden conferido campo a campo e junção com a interface sem conflito. Dois achados baixos, abertos:
  1. Evento de até 10% aprovado antes da entrega do documento aciona a comparação do lucro ÷ ações com o LPA; se ela diverge mais de 10%, Graham
     e Lynch se abstêm, e sem o evento calculariam. Só perde valor. Medir no banco real antes de mudar.
  2. O alerta de teto do Gordon vai só para `riscos`, que o fechamento não grava, e a `janela` não traz o payout projetado. A correção muda a
     `janela`, que está no golden: exige nova autorização para regravar. Fazer na junção.

### F4B-07 — a fila aceita o que a análise aceita (BUG-4B-15), 31/12/2026
- **Causa:** a fila só aplicava a regra de base da identidade e rejeitava, sem gravar, o complemento completo e vazio e a relação com espécie
  histórica sem ISIN. A análise aceita os dois (F4-D09 e F4-D06), mas não tinha o que ler.
- **Correção:** com o código CVM e o ISIN conferidos, a fila confirma e grava. O motivo da regra de base continua na coleta, e a análise refaz
  a conferência por ticker.
- **Teste existente alterado:** três casos do BUG-4-113 (complemento completo e vazio) esperavam rejeição e agora esperam confirmação. Os casos
  de complemento degradado não mudaram.
- **Estimativa, não medição:** na revisão de 22/12, 131 das 177 rejeições eram dos dois motivos (72 e 59). O número real antes e depois exige a
  coleta no PC, depois do piloto.

### F4-19, parte dos testes — guarda do banco real, 31/12/2026
- `tests/conftest.py` recusa também URI com autoridade ou percentual, link simbólico e `ATTACH` (parâmetro, literal, cursor e script). Provado que
  a exceção engolida pelo código derruba o teste, e na importação derruba a sessão; vale para o banco e para a rede.
- **Fica de fora:** quantidade acima do inteiro de 64 bits, porque a mudança em `database.py` exige liberação própria.

### Decisões pedidas ao Marcos em 31/12/2026 (F4B-10, F4B-11, F4B-13 e F4B-25)
- **F4B-25, medido no Informe Mensal da CVM (2023 a 2026, só fundos de bolsa):** em mês com DY zero, o valor a distribuir dividido pelo DY mediano
  positivo do fundo se separa em dois grupos, perto de zero e perto de 1. Janela até 11/2026: com limite de 10%, 25% e 50%, abstêm 36, 33 e
  32 dos 245 fundos de tijolo com rendimento. PVBI11 de 08/2024: 1,06. Proposta: 25%.
- **F4B-10:** limites propostos por critério, sem medição de preço (a B3 recusa a nuvem); só avisam.
- **F4B-11:** gravar os intermediários muda o golden; pedida a autorização, com predicado só aditivo.
- **F4B-13:** proposta de mostrar a data da moeda, sem corrigir até hoje.
- **Aprovadas pelo Marcos em 30/12/2026, 23h27 ("Aprovar as quatro"), e feitas:**
  - **F4B-25 (BUG-4B-16):** ficha FII §3e. Nos Informes reais, com resposta da B3 simulada sem eventos e preço fictício de R$ 100, a lente passa de
    147 para 128 fundos calculados em 30/12/2026; saem BRCO11, GTWR11, HTMX11 e PLAG11, entre outros. Em 31/10/2024, de 132 para 118, com PVBI11.
    O campo `dy` da cascata histórica (`dy_entregue_ate`) não traz a composição e continua somando o zero; a lente é que se abstém.
  - **F4B-10:** `sentinela/services/plausibilidade.py`; ficha do fechamento, seção 14.
  - **F4B-11 e F4B-13:** ficha de apresentação, seção 9. Resolve o achado baixo 2 da terceira revisão (payout projetado e alerta de teto gravados).
- **Golden dos motores regravado com essa autorização.** Predicado conferido antes: nas 2.303 entradas, sem os campos novos (`intermediarios`,
  `alertas`, `moeda_base`, `por_exercicio` e `ipca_ate_o_fim`), a saída é idêntica. Nenhum valor, versão ou motivo mudou.
- **Teste existente alterado:** `test_apresentacao_lentes.py`, só com os três campos novos do bloco.
- **Para a junção:** a lente de FII segue na versão 2.0.0, embora F4B-24 e F4B-25 mudem quem calcula. Subir a versão muda o golden além de campos
  novos e precisa de outra autorização; sem isso, reexecutar um dia do piloto com o código novo acusa divergência.

### Quarta revisão independente (`bdbbffd..f7afa09`), 31/12/2026
Nenhum achado grave e nenhum número errado.
- **Fila de proventos, corrigido (F4B-07, BUG-4B-15):** a fila não passava o corte nem a composição da unit. Agora o corte é o dia da coleta em
  São Paulo e a composição vem do índice oficial (`Fila.acoes_por_unit`). Provento com data passada ausente da relação segue rejeitado.
- **Banco da raiz nos testes, corrigido (BUG-4-44):** o `AppTest` deixava o `app.py` como `__main__`, e o processo `spawn` do teste do piloto o
  reexecutava sem a guarda. O `__main__` volta ao original depois de cada teste, e o processo filho carrega as guardas. A suíte completa não cria
  mais `sentinela_store.db` na raiz. A guarda de `ATTACH` pega também parâmetro nomeado, comentário e parênteses.
- **Para a junção com a interface:** falta o nome de `plausibilidade` em `TIPOS` (`sentinela/web/visao.py`), e a tela nova deve mostrar
  `moeda_base` ao lado do valor. Feito no branch da interface (`22ebb2e` e `7a29ad4`), segundo a tarefa dela.
- Efeito no número de rejeições: só no banco real, depois do piloto.
- **Correções reconferidas pela revisora:** sem achado aberto. Junção com a interface (`7a29ad4`) sem conflito; 7.229 testes passam e só falha o do root.
- **Limite baixo, sem mudança agora:** a relação confirmada com um anúncio ainda ausente só é aceita pela análise enquanto a aprovação ou a data
  com está no corte ou depois. Passado esse dia, a análise se abstém até a próxima coleta do emissor (ciclo de até 14 dias). Não é regressão:
  antes a coleta era rejeitada. Medir no banco real, depois do piloto, se compensa a fila priorizar esses emissores.

### F4B-01 — tabela de referência
- **Status:** sucesso parcial; `docs/decisoes/referencia-4b.md`.
- **O que foi feito:** 20 empresas com ações, LPA e VPA da CVM comparados com o cálculo do sistema; 7 eventos
  conferidos fora da CVM; proventos só da ABEV3.
- **Achado novo para o F4B-03:** SIMH3 e CYRE3 parecem divulgar o LPA já ajustado pelo evento, com as ações na base antiga.
- **Falta:** relação de proventos e COTAHIST da B3, que recusa a nuvem (403). O F4B-02 depende da mesma coleta.

## Sem medir até o piloto acabar

- Efeito do F4B-08 no backtest com o banco real: quantos ativos têm provento e evento na mesma ex.
- Fechamento retroativo da mesma data, antes e depois, em cópia do banco (regra 2 da fila). F4B-09 e F4B-16 não
  mudam fórmula, mas a contagem de falhas e o tempo do fechamento precisam ser comparados.
- F4B-03: Graham e Lynch antes e depois nas 457 ações; quantas passam a se abster por oferta de ações.
- F4B-06: quantos Bazin somem por coleta velha ou recusada; em 22/12, a medição de impacto listou 5 com falta provada e 35 com coleta velha.
- F4B-04: quantas empresas do banco o COTAHIST contradiz. A CBAV3 tem pregão de 10.043.400 ações contra 651.073 (auditoria).
- Disco cheio só foi simulado em teste.

## Testes

Base em `56b1cfa`: 6.821 passam e 1 falha (`test_script_wsl_log_sem_escrita_tem_codigo_proprio`, só porque a nuvem roda
como root). Depois de cada item, a suíte completa: a mesma falha única.
