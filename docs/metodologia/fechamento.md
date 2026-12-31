# Fechamento diário · contrato operacional · ficha F4-2a

**Estado** · Aprovada pelo Marcos em 07/12/2026, com os ajustes da seção 8 (decisões em `docs/decisoes/decisoes-fase4.md`). Ela fechou os dois `[DECISÃO]` do F4-2: o primeiro sobre cadência e janela (seções 1 a 4), o segundo sobre a histerese por lente (seção 6). Nenhum parâmetro desta ficha está em produção antes do F4-2. As frequências de publicação eram leitura do executor. O F4-6 conferiu nas fontes, em 09/12/2026, as da §2.1 (COTAHIST, Ibovespa, cadastro e arquivos da CVM, Informe de FII, Tesouro, Selic e CDI), sem mudar cadência nem tolerância; proventos B3, ANBIMA, Focus e IPCA/agenda do IBGE seguem a conferir.

Referências: ADR-0002 D6 (um job por dia, sem daemon, agendado pelo Windows via `wsl.exe`), PLANO F4-2, contrato de histerese da apresentação 1.0 (`docs/metodologia/apresentacao.md`, §7), inventário de relógios do F4-H13 (`docs/decisoes/relogios-fechamento-f4.md`) e decisões do Marcos de 07/12/2026 (gate de dez pregões, backup em `/mnt/e/sentinela-backups/`, digest em `outputs/`, incidentes registrados sem correção automática).

## 1. O que o fechamento faz

Um fechamento por dia civil D, em quatro etapas, nesta ordem:

1. **Coleta.** Atualiza cada fonte que vence em D (seção 2) no banco único, pelas cargas idempotentes que já existem (as do `scripts/backfill_fase3.py` e do `macro.gravar_series`). Cada carga grava o instante real da coleta (relógio de aquisição, F4-H13).
2. **Análise.** Chama `AnalysisService.analisar(ticker, as_of)` para o universo do índice em D mais a watchlist, pelo produtor histórico (o mesmo caminho do `--offline` do F4-1), com o comparador de pares corrente desligado (F4-H13).
3. **Gravação.** Grava em `resultados_analise` um resultado por (ticker, lente, versão, D), sem sobrescrever o resultado de outro D nem recalcular resultado antigo.
4. **Saídas.** Monta o relatório de saúde (seção 4), o digest (seção 5) e o estado do job. O backup (F4-5) é chamado pelo lançador assim que o fechamento termina, com uma tarefa às 12h00 só de repescagem (decisão de 17/12/2026, que substitui a tarefa única de horário fixo de 09/12). A repescagem nunca grava estado enquanto o fechamento de D estiver `iniciado`, e o backup encadeado espera até 20 min a trava de outro backup em vez de sair com 3 (decisão de 17/12/2026, noite, BUG-4-102). O backup copia se o fechamento de D estiver `concluido` ou `concluido_com_falhas` (D2 de 16/12). O fechamento seguinte transforma um backup que falhou em Bloqueio, sem tirar o próprio dia de `concluido`, e um backup ausente, ou dispensado num dia que depois ficou apto, em aviso (`docs/operacao.md`, «Backup diário»).

A coleta e a análise são separadas de propósito: uma falha de coleta não impede a análise, que usa o que o banco tem publicado antes de D e mostra o motivo de cada insumo ausente.

## 2. Cadência por fonte

O corte da análise é sempre o da regra de publicação: só entra o que foi publicado antes do dia de D (decisão 40), com as exceções já aprovadas (linha do COTAHIST pela data do pregão, decisão de 05/12/2026). A cadência abaixo diz só **quando o job tenta buscar**; ela não muda o corte.

| Fonte | Carga no banco | Publicação (as fontes da §2.1 foram conferidas no F4-6 em 09/12/2026; as demais seguem a conferir) | Cadência proposta | Atraso tolerado antes de incidente |
|---|---|---|---|---|
| COTAHIST (B3): no mês de D, o arquivo diário `COTAHIST_D{ddmmaaaa}` de cada pregão até o esperado que falta no banco; mês já fechado, o arquivo mensal `COTAHIST_M{mmaaaa}` (BUG-4-69, decisão de 08/12/2026) | `b3_cotahist.carregar` | arquivo diário a cada pregão, à noite; o mensal só depois do fim do mês (em 08/12/2026, `COTAHIST_M122026` dava 404 e `COTAHIST_D07122026` existia) | diária, em dia seguinte a pregão | 1 pregão |
| Ibovespa (B3) | `b3_indices.coletar` e `gravar_ibovespa` | diária, antes da meia-noite do próprio pregão (§2.1) | diária, em dia seguinte a pregão | 1 pregão |
| Proventos e eventos em ações (B3, por companhia) | `b3_proventos.coletar`, `gravar_eventos` e `gravar_proventos` | por anúncio | diária, com prioridade para a watchlist, seguida da fila rotativa do universo | confirmação ou rejeição definitiva de até 14 dias para pelo menos 75% do universo (D5, §11), 1 dia na watchlist |
| Eventos de cota de FII (B3, complemento do fundo) | nenhuma hoje: `b3_fundos.coletar` só consulta a fonte corrente | por anúncio | Fase 5: diária para os FIIs do universo | 1 dia |
| DFP, ITR, FCA e FRE (CVM, arquivos do ano anterior e do corrente; o 404 do ano corrente só é aceito até a primeira carga dele, BUG-4-116) | `carga_cvm` | arquivos do ano reescritos sem frequência diária: em 09/12/2026, última alteração no domingo 06/12 (DFP, ITR, FCA e FRE) | diária, com reaproveitamento pelo hash | 3 dias |
| Informe Mensal de FII (CVM, os mesmos dois anos) | `carga_cvm` (`FII_INFORME`) | idem | diária, com reaproveitamento pelo hash | 3 dias |
| Cadastro de companhias (CVM) | `sentinela/data/referencia` (índice oficial) | diária, de madrugada (alterado em 09/12/2026 às 01h19) | diária | 3 dias |
| Taxas do Tesouro Direto (CSV histórico) | `macro.gravar_series` (`tesouro`) | diária, às 07h21, com data-base do dia útil anterior (§2.1) | diária, em dia útil | 1 dia útil |
| Feriados ANBIMA | `macro.gravar_series` (`anbima`) | anual | mensal, e no primeiro fechamento de cada ano | 1 mês |
| Focus (BCB) | `macro.gravar_series` (`focus`) | semanal, às segundas, com a pesquisa do último dia útil até a sexta anterior (BUG-4-115; com a agenda do ano ainda vazia, a edição é inferida no primeiro dia útil da semana, BUG-4-117) | diária, com reaproveitamento pelo hash | 1 semana |
| IPCA e agenda do IBGE | `macro.gravar_series` (`ipca`) | mensal, na data da agenda | diária na semana da divulgação; semanal no resto do mês | 1 dia depois da data da agenda |
| Meta Selic (SGS 432) | `macro.gravar_series` (`selic`) | diária, no próprio dia (§2.1) | diária, em dia útil | 1 dia útil |
| CDI (SGS 12) | `macro.gravar_cdi` | diária, com o dia útil anterior, na tarde do dia seguinte (§2.1) | diária, em dia útil | 2 dias úteis (decisão de 08/12/2026, tarde) |
| IF.data (BCB) | nenhuma hoje: `ifdata` só consulta a fonte corrente | trimestral | Fase 5: semanal | 1 trimestre depois da data-base esperada |
| Universo | `universo.gerar` | derivado das cargas acima | diária, depois das cargas | — |

### 2.1 Publicação conferida (F4-6, 09/12/2026)

Consulta às 14h16 (Brasília) de 09/12/2026, quarta-feira; o Ibovespa às 14h32. As respostas dessa consulta estão em `tests/fixtures/contratos/` (o Ibovespa não: a fixture dele é de 2024), e os cabeçalhos HTTP em `outputs/F4-6/`, fora do git. As observações do CDI em 08/12 e as coletas do banco citadas abaixo não têm resposta gravada: são o horário da consulta e a coluna `coleta` da tabela `benchmarks`.

| Fonte | O que foi visto | Efeito no fechamento das 06h00 |
|---|---|---|
| COTAHIST diário | `COTAHIST_D08122026.ZIP` alterado em 08/12 às 20h25; `COTAHIST_D09122026.ZIP` ainda dava 404 | o pregão anterior já está publicado |
| Ibovespa (B3) | às 14h32 de 09/12, o último fechamento era 08/12; a coleta do fechamento às 00h05 de 09/12 já tinha gravado o de 08/12, e a de 05h13 de 08/12, o de 07/12 | o pregão anterior já está publicado |
| Cadastro de companhias (CVM) | alterado em 09/12 às 01h19 | a versão do dia já está publicada |
| DFP, ITR, FCA e FRE de 2026 (CVM) | última alteração no domingo, 06/12, entre 07h03 e 07h50 | não são diários; a cadência diária só reaproveita o hash, e a tolerância de 3 dias vale sobre a coleta |
| Informe Mensal de FII de 2026 (CVM) | última alteração no sábado, 05/12, às 15h44 | idem |
| CSV do Tesouro Direto | alterado em 09/12 às 07h21, já com a data-base de 08/12 | às 06h00 ainda traz a data-base de dois dias úteis antes: atraso de 1 dia útil, dentro da tolerância de 1 |
| CDI (SGS 12) | às 14h16 de 09/12, o último dado era 08/12; em 08/12, às 12h57 o último era 04/12 e às 16h já era 07/12 | às 06h00 o último CDI é sempre de dois dias úteis antes: atraso de 1 dia útil, dentro da tolerância de 2 (decisão de 08/12/2026, tarde). As observações indicam publicação depois das 12h57 e até as 14h16 do dia seguinte, sem ajuste proposto. Na coleta das 00h05 de 09/12, o último CDI gravado era 07/12 |
| Meta Selic (SGS 432) | às 14h16 de 09/12, o último dado era o próprio 09/12 | o dia útil anterior já está publicado |

Limites: uma consulta só, num dia, sem medir o instante exato de publicação. Tesouro e CDI aparecem na saúde como `atrasada` em todo fechamento das 06h00, com atraso de 1 dia útil dentro da tolerância: é o estado esperado, que só vira incidente acima dela. Os horários vêm do cabeçalho `Last-Modified` (convertido de GMT) ou da última data da série.

Regras gerais:

- **Fontes sem carga no banco.** Os eventos de cota de FII da B3 e o IF.data são hoje só consultas correntes, e o motor histórico os abstém (`MOTIVO_FONTE_CORRENTE`). Gravá-los a cada fechamento criaria o histórico que hoje falta, mas exige carga nova, com tabela e migração. **Decisão de 07/12/2026:** os dois continuam sem carga no banco nesta fase; a carga nova vai para a Fase 5, e o motor histórico segue abstendo com `MOTIVO_FONTE_CORRENTE`. As duas linhas da tabela valem só a partir da Fase 5.
- Downloads um de cada vez, com a pausa da decisão 38. O limite de 100 GB de brutos da decisão 39 continua valendo.
- Uma fonte que falha não bloqueia as outras. A falha vai ao relatório de saúde e ao estado do job, com o motivo.
- Nenhuma fonte usa contingência numérica. Ausência continua ausência, com motivo na lente.
- O atraso tolerado conta a partir da última publicação esperada. Dentro dele, a fonte aparece como «atrasada» no relatório de saúde, sem incidente. Passado o limite, abre incidente (seção 4).

## 3. Corte e janela de execução

- **Instante de referência.** O `as_of` do fechamento é o instante de início do job, com fuso de São Paulo, capturado uma vez na borda e repassado a todas as etapas (F4-H13). O dia D é o dia local desse instante. Nenhuma etapa lê o relógio para decidir o corte.
- **Janela.** De 06h00 a 10h00 em São Paulo, todos os dias civis (ampliada de 09h00 para 10h00 pela regra do Marcos de 08/12/2026, depois do fechamento manual medido em 2:58:33; registro em `docs/decisoes/decisoes-fase4.md`). Critério de duração (decisão de 08/12/2026, tarde): o fechamento termina antes das 10h00. Até 3h45 de duração total, segue como está; acima disso, num fechamento real, abre-se item para a análise em dois processos paralelos, com a memória medida. A medição de 2:58:33 não incluiu os downloads da CVM (DFP, ITR, FCA, FRE e Informe de FII), já feitos em D por uma execução anterior. Às 06h00, o COTAHIST e o Ibovespa do pregão anterior já estão publicados; o CSV do Tesouro e o CDI ainda trazem a data-base de dois dias úteis antes (conferido no F4-6, §2.1). A janela termina antes da abertura do pregão, para que nenhum dado do próprio dia entre por engano.
- **Dias sem pregão.** O job roda igual: coleta o que vence, registra log e estado e analisa com os dados publicados antes de D. O digest diz «sem pregão desde o último fechamento». Esses dias não contam no gate. A exceção de falha de execução sem prova de coleta do pregão anterior continua valendo.
- **Efeito no gate** (decisão de 07/12/2026). A execução atrasada no mesmo dia conta normalmente. Um pregão da B3 sem nenhum fechamento (estado `nao_executado`) ou com fechamento `interrompido` interrompe a sequência de dez pregões e reinicia a contagem. As execuções diárias antes do início oficial do piloto são ensaio e não contam no gate. A contagem só começa depois de concluídos o F4-5 e o F4-6, com a versão estabilizada (decisão de 09/12/2026).
- **Execução atrasada.** Se o computador estava desligado às 06h00, o agendador (F4-3) deve rodar o job assim que possível no mesmo dia (`StartWhenAvailable`; não provado no ensaio de 09/12/2026, ver `docs/operacao.md`). O `as_of` é o instante real do início, e o estado registra «fora da janela».
- **Dia perdido inteiro.** Não há fechamento retroativo automático (aprovado em 07/12/2026). O dia fica no estado como `nao_executado`, e o próximo fechamento abre incidente. Um fechamento retroativo pode ser pedido pelo Marcos pela CLI (`fechamento --as-of`), com o rótulo «retroativo» no resultado e no digest. A análise é ponto-no-tempo, então o resultado retroativo é o mesmo que o da janela, salvo coletas que só existem depois (por exemplo, os eventos de cota da B3, que não têm histórico).
- **Sem sobreposição.** Uma trava em `<banco>.fechamento.lock` impede dois fechamentos simultâneos. O segundo sai com código próprio e registra a tentativa.
- **Idempotência.** A chave do resultado é (ticker, lente, versão do método, D). Reexecutar o mesmo D não duplica linha nem muda o resultado já gravado. Se o resultado novo diverge do gravado para a mesma chave, o job registra incidente de divergência e mantém os dois, sem sobrescrever.

## 4. Saúde, estado e incidentes

**Estado do job** (uma linha por D, no banco): `iniciado`, `concluido`, `concluido_com_falhas`, `falhou` ou `interrompido`, com o instante de início e de fim, o `as_of`, a janela (dentro ou fora), a versão do código (hash do commit) e as contagens:

- ativos analisados, com pelo menos uma lente calculada, só com abstenções e com falha de execução;
- por lente: calculadas, abstidas (por motivo) e falhas;
- por fonte: carregada, reaproveitada pelo hash, atrasada ou falha.

**Relatório de saúde** (arquivo em `outputs/fechamento/<D>/saude.json` e seção no topo do digest): para cada fonte, a última coleta bem-sucedida, a última data coberta, o atraso contra a publicação esperada e o estado (`ok`, `atrasada`, `falha`).

**Falha silenciosa** é qualquer uma destas situações sem incidente aberto:

- o job não rodou em D, ou terminou sem estado final;
- uma fonte passou do atraso tolerado;
- a contagem de analisados ficou abaixo do universo em D sem o motivo de cada diferença;
- uma lente que calculava em D−1 abstém em D por erro de execução (exceção), e não por motivo de dado.

**Falha de leitura (F4B-09, 26/12/2026).** Erro do sistema ao gravar ou ler os ZIPs remontados da CVM (disco cheio, erro de leitura, arquivo corrompido) ou ao ler o banco conta como falha de execução do ativo, e não como abstenção. Universo vazio em D abre o incidente `universo_vazio`, mesmo com watchlist. Nos dois casos o dia não termina `concluido`. Documento que a CVM não publicou, ou tabela que o banco não tem, continua abstenção com motivo.

O gate do F4-9 conta pregões consecutivos sem falha silenciosa.

**Incidentes** (arquivo `outputs/fechamento/incidentes.jsonl`, uma linha por evento, e seção no digest): tipo, fonte ou etapa, primeiro e último D em que ocorreu, contagem, motivo e estado (`aberto` ou `resolvido`). Um incidente aberto reaparece no topo de cada digest até ser resolvido, com a idade em dias. O job **não corrige nada sozinho**: não refaz carga com outro parâmetro, não troca de fonte e não apaga linha. A correção é do Marcos, que marca o incidente como resolvido.

**Escalonamento ao Marcos.** Sem canal externo nesta fase (PLANO: e-mail e Telegram ficam fora). Proposta em três níveis, todos no digest local:

| Nível | Quando | Como aparece |
|---|---|---|
| Aviso | fonte atrasada dentro do tolerado; execução fora da janela | linha na seção de saúde |
| Incidente | fonte além do tolerado; falha de carga; divergência de reexecução; contagem sem motivo | seção «Incidentes» no topo do digest |
| Bloqueio | banco ilegível; dois dias seguidos sem fechamento; backup do F4-5 falhou | primeira linha do digest e código de saída diferente de zero, visível no log do agendador (F4-3) |

## 5. Digest local

- Arquivo por D em `outputs/digest/<D>.md` (e `.json` com o mesmo conteúdo), fora do git. Contém dado da carteira só pela integração do F4-7, que fica local.
- Seções, nesta ordem: bloqueios e incidentes; saúde das fontes; transições de lente da seção 6 (universo e watchlist separados); alertas de risco da carteira (F4-7, concentração acima do limite aprovado e motivos de indisponibilidade); contagens do estado.
- Vocabulário da apresentação 1.0: valor ou motivo, distância ao preço e critério do Bazin. Sem rótulo agregado, sem score e sem as palavras proibidas do `CLAUDE.md`.
- O digest é derivado dos resultados gravados e do estado de alerta. Gerar o digest de novo para o mesmo D produz o mesmo arquivo.

## 6. Histerese por lente

### 6.1 Ponto de partida

O §7 da apresentação 1.0 separa `resultado_calculado` de `estado_alerta` e define a histerese com `b_entrada ≥ b_saida ≥ 0` sobre a distância ao preço. Só que a banda e os sinais por lente nunca foram aprovados: a 2C os adiou para a Fase 3, e a proposta F3-8d terminou «não calibrada, dados insuficientes» em todas as lentes (`docs/decisoes/banda-neutra-proposta-3.md`). Sem banda, não há sinal positivo nem negativo por distância. Esta ficha **não** inventa uma banda.

A proposta usa o mesmo contrato (estado separado do resultado, o método não lê o estado anterior, evento com identificador idempotente), mas aplica a histerese a eventos que não dependem de banda de preço.

### 6.2 Eventos propostos

| Evento | Lentes | Regra de entrada | Regra de saída ou repetição |
|---|---|---|---|
| E1 · Lente passou a abster | todas | abstém por motivo de dado em **2 fechamentos seguidos**, depois de calcular | volta a calcular em 2 fechamentos seguidos (evento E2) |
| E2 · Lente voltou a calcular | todas | calcula em 2 fechamentos seguidos, depois de abster | — |
| E3 · Motivo de abstenção mudou | todas | motivo novo em 2 fechamentos seguidos | — |
| E4 · Valor recalculado por documento novo | Graham, Lynch, Gordon, Bancos, FII yield | o valor mudou porque um insumo documental mudou (DFP, ITR, Informe, provento), conferido pela proveniência | um evento por documento novo; a variação só de preço não gera evento |
| E5 · Critério do Bazin | Bazin | passa a atingir 6% com DY bruto ≥ 6,25%, ou deixa de atingir com DY < 5,75% (`b_entrada = b_saida = 0,25 pp`) | dentro de 5,75% a 6,25%, mantém o último estado do alerta |
| E6 · Concentração da carteira | risco (F4-7) | peso acima do limite aprovado (estritamente maior, ficha F4-7a) | sai quando o peso fica ≤ limite − 1 pp |

Regras comuns:

- **Persistência de 2 fechamentos** (E1 a E3): uma falha de fonte de um dia vira incidente de saúde, não transição de lente. Uma abstenção por erro de execução nunca é transição; é falha (seção 4).
- **Lente abstida suspende o alerta** do E5 e do E6, preservando o motivo, como no §7: não emite o estado oposto.
- **Recuperação de fonte** reavalia a entrada pela regra, e não retoma o rótulo antigo (§7).
- **Sem repetição diária.** Dentro do mesmo estado, o digest não repete o evento. A lista de estados atuais fica numa seção de consulta, separada dos eventos.
- **Idempotência.** O identificador do evento é (ticker, lente, versão, tipo, D da transição). Reexecutar D não emite evento duplicado.
- **Versão de método nova** (por exemplo, Graham 2.1.0 para 2.2.0) reinicia o estado de alerta daquela lente, com um evento único «versão nova», sem transições derivadas da troca.
- O resultado gravado da lente nunca muda por causa do estado de alerta. O E5 não altera o «atinge / não atinge 6%» da lente, que segue exato; muda só quando o digest anuncia.

### 6.3 Exemplos

1. **E1 com falha de um dia.** O Graham de um ativo calcula em D1, abstém em D2 por «série CVM indisponível» (fonte CVM em falha) e calcula em D3. Não há evento de lente. D2 aparece como incidente de fonte se o atraso passou do tolerado, ou como aviso se não passou.
2. **E1 confirmado.** O Gordon calcula em D1 e abstém em D2 e D3 com «base acionária incompatível». O evento E1 sai em D3, com o motivo e a data do primeiro dia abstido (D2).
3. **E4.** Uma DFP nova entra no banco em D5 e muda o LPA médio do Graham de 2,10 para 2,30. Sai um evento E4 com o documento, o valor anterior e o novo. Em D6, só o preço muda, e não sai evento.
4. **E5.** O DY bruto de 12 meses vai de 5,9% para 6,1% e depois para 6,3%. A lente mostra «não atinge», «atinge» e «atinge». O alerta só entra em 6,3%. Se o DY cair a 5,8%, o alerta se mantém; a 5,7%, sai.
5. **E6.** O limite por ativo é 15%. Com peso de 15,0%, não há alerta (igualdade, ficha F4-7a). Com 15,4%, entra. Com 14,5%, o alerta continua. Com 13,9%, sai.
6. **Versão nova.** O Lynch passa de 2.1.0 para 2.2.0 entre D7 e D8. Em D8 sai um evento «versão nova» por ativo com a lente calculada, e nenhum E1, E2 ou E4 derivado da troca.

### 6.4 Alternativas para o Marcos

- **(a) Proposta desta ficha:** E1 a E6, sem sinal por distância ao preço.
- **(b) Mínima:** só E1 a E3 e E6 no digest da Fase 4. O E4 e o E5 ficam para quando o F4-4 tiver o histórico imutável por lente.
- **(c) Com banda:** aplicar o §7 com uma banda por lente. Exige calibrar a banda antes, e a F3-8d mostrou que a amostra atual não forma quintis. Fica fora desta proposta.

**Decisão de 07/12/2026:** opção (b) mais o E5. Na Fase 4 entram E1, E2, E3, E5 e E6; o E4 vai para a Fase 5. Persistência de 2 fechamentos, 0,25 pp no Bazin e 1 pp de saída na concentração aprovados.

## 7. Aceite do F4-2 derivado desta ficha

Pelo serviço, com dados sintéticos ou públicos gravados:

- reexecução do mesmo D sem linha nova nem evento duplicado;
- fonte em falha: a análise roda, o relatório de saúde e o estado mostram a falha e o incidente abre só depois do atraso tolerado;
- dia sem pregão com log e estado, fora da contagem do gate;
- execução fora da janela registrada, com o `as_of` do início real;
- trava de sobreposição;
- os exemplos da seção 6.3 como testes do estado de alerta, exceto o 3 (E4, na Fase 5);
- pregão sem nenhum fechamento (`nao_executado`) reinicia a contagem do gate; execução atrasada no mesmo dia conta;
- a auditoria de relógios do F4-H13 sobre a construção real do serviço e sobre uma reexecução do mesmo D.

## 8. Decisões do Marcos (07/12/2026)

1. **Cadência e janela** (`[DECISÃO]` 1 do F4-2): aprovadas como nas seções 2 e 3, com dois ajustes.
   - (a) Os eventos de cota de FII (B3) e o IF.data continuam sem carga no banco nesta fase. A carga nova vai para a Fase 5, e o motor histórico segue abstendo com `MOTIVO_FONTE_CORRENTE`.
   - (b) Efeito no gate: a execução atrasada no mesmo dia conta normalmente; um pregão da B3 sem nenhum fechamento (estado `nao_executado`) interrompe a sequência de dez pregões e reinicia a contagem.
   - Sem retroativo automático, como proposto.
2. **Saúde e incidentes:** estado, incidentes e os três níveis de escalonamento aprovados como na seção 4.
3. **Histerese** (`[DECISÃO]` 2 do F4-2): opção (b) mais o E5. Na Fase 4, E1, E2, E3, E5 e E6; o E4 vai para a Fase 5. Persistência de 2 fechamentos, 0,25 pp no Bazin e 1 pp de saída na concentração aprovados.

## 9. Decisões do Marcos (08/12/2026, tarde)

1. **CDI (SGS 12):** tolerância de 2 dias úteis só para o CDI. Um dia útil de atraso é normal; acima de 2, incidente. A meta Selic segue com 1 dia útil. O F4-6 confere o horário real de publicação do BCB e propõe ajuste com evidência, se preciso. Implementada no F4-3c.
2. **Duração:** o critério é terminar antes das 10h00 (seção 3). Até 3h45 de duração total, segue como está; acima disso, num fechamento real, abre-se item para a análise em dois processos paralelos, com a memória medida. A medição de 2:58:33 não incluiu os downloads da CVM.
3. **Divergências de 08/12:** as 19 divergências (8 ativos) vêm da execução interrompida da manhã, que analisou com preços até 30/11. Estão explicadas e não são bug.

## 10. Decisões do Marcos (16/12/2026)

- **D1.** A fila do universo roda diariamente dentro de 300 requisições e 900
  segundos, com parada após três `ReadTimeout` consecutivos no cadastro B3.
  A watchlist diária tem prioridade. A fila usa o código CVM e começa pelos
  emissores nunca confirmados. Dentro de cada grupo, ordena pelo mais antigo
  entre os instantes efetivos de prioridade. Para cada emissor, esse instante
  é o mais recente entre a confirmação e a última tentativa. A contagem de
  tentativas desempata. A saúde usa somente confirmações (mudado pela D5, §11). O progresso sobrevive
  à virada da semana. A migração reaproveita as tentativas e confirmações dos
  ciclos de 07/12 e 14/12. O instante da última tentativa histórica fica vazio
  porque os ciclos guardavam apenas a contagem. A saúde usa a fração do universo
  atual com confirmação de até 14 dias corridos. A partir de 90% é `ok`, de
  75% a menos de 90% é `atrasada` com aviso e abaixo de 75% é incidente.
  Timeout ou falha da B3 é aviso quando a cobertura é de pelo menos 75%.
  A análise de D só usa dados de coletas anteriores a D.
- **D2.** O backup diário aceita `concluido` e `concluido_com_falhas`.
  Sem fechamento elegível ou com execução em andamento, fica dispensado.
  Verificação, retenção de três e bloqueio quando o backup falha continuam.
- **D3.** Ao obter a trava do processo, um `iniciado` de dia anterior passa a
  `interrompido` e registra um só incidente. Uma linha do próprio dia é reiniciada
  imediatamente.
  O dia interrompido quebra a sequência de pregões e deixa o próximo dia
  concluir. Um dia perdido registrado na retomada interrompe a sequência em
  sua própria data. O retroativo manual continua disponível.
- **D4.** A primeira conclusão automática `concluido`, após o novo aceite
  independente e com SHA igual ou descendente, habilita o início do piloto.

## 11. Decisão do Marcos (17/12/2026)

- **D5.** A saúde de `proventos_universo` mede respostas definitivas recentes, e não só
  confirmações. Na cobertura de 14 dias conta o emissor com confirmação ou com rejeição
  definitiva gravada: a B3 respondeu, e a guarda concluiu identidade não comprovada ou cadastro
  incompleto. O motivo e a data ficam em `proventos_fila` (`rejeicao` e `rejeitado_em`).
  Timeout, erro de rede e erro HTTP não contam. As faixas de 75% e 90% não mudam.
  - A análise não muda: o emissor rejeitado segue sem proventos, e a lente abstém com o motivo.
  - O rejeitado volta ao fim da fila, pela última tentativa, e é reconsultado normalmente. A
    prioridade da D1 passa a ser de quem nunca teve resposta definitiva.
  - O digest e a saúde mostram confirmados e rejeitados separadamente. O emissor com as duas
    respostas na janela conta uma vez, como confirmado; uma confirmação nova apaga a rejeição.
  - Código CVM divergente no `GetDetail` é falta de identidade e conta como rejeição. Paginação
    incompleta e recusa com campo fora do leiaute (cadastro, código CVM, ISINs, espécie, data com
    ou valor, ausente ou ilegível) não provam nada do emissor e contam como falha: uma mudança de
    formato nesses campos não vira cobertura. O formato é conferido de modo estrito antes de
    classificar a recusa (decisão de 17/12/2026, noite, BUG-4-103): nome de pregão ou emissor
    que não é texto nem nulo, espécie vazia, `otherCodes` que não é nulo nem lista, ou lista com
    qualquer item sem ISIN na forma (duas letras, nove letras ou dígitos e um dígito final; o
    verificador não é calculado), são falha, mesmo com outro ISIN aproveitável. O sinal de leiaute é checado
    sempre, também quando um par válido comprova a identidade (BUG-4-104): uma linha com a
    data com ilegível, ou com valor não finito, na mesma resposta é falha, sem confirmação, sem
    rejeição e sem coleta elegível para a lente. Vale para todo desvio acima, inclusive espécie
    vazia, `otherCodes` ausente ou com item fora da forma. O código CVM só entra aí quando ilegível: ausente,
    não é conferido e não muda a classificação. A conferência de todos os campos do cadastro
    (nome, emissor, código CVM e ISINs) vem antes de qualquer rejeição: cadastro incompleto e
    malformado ao mesmo tempo é falha, com o motivo de leiaute (BUG-4-108). Cadastro vazio (`{}`)
    conta como incompleto e segue rejeição; se a B3 o devolvesse para todos, a cobertura subiria,
    só com o aviso da D6.
  - Rejeição sozinha não muda o estado da saúde do universo, nem quando todos são rejeitados. O
    aviso da D6, abaixo, só torna visível a rejeição em massa numa rodada.
  - A falha da watchlist continua a ser aviso com cobertura de 75% ou mais (D1), agora com os
    rejeitados na conta. Um emissor da watchlist sempre rejeitado fica, então, como aviso.

## 12. Decisões do Marcos (17/12/2026, noite)

- **D6.** A saúde de `proventos_universo` ganha um aviso quando mais de 80% das respostas
  definitivas de uma rodada forem rejeições. O cálculo da D5 (cobertura, faixas e estado) não
  muda: o aviso só acrescenta o nível `aviso` e o motivo, com o início da rodada e a contagem.
  - Rodada é cada execução da fila de proventos (`Fila.coletar`), no fechamento ou na coleta
    separada das 14h00 e 20h00. Só entram as respostas definitivas da fila do universo; as da
    watchlist ficam fora da conta. Timeout e erro de rede não são respostas definitivas.
  - Cada rodada é gravada em `<banco>.proventos.rodadas`, ao lado do banco e fora do git (uma
    linha JSON com o início, os confirmados e os rejeitados). O fechamento olha as rodadas das
    últimas 24 h até o início da própria coleta, inclusive a dele. Banco em memória não grava.
  - A coleta separada também traz o aviso no próprio resumo (`aviso`). Se o arquivo não puder
    ser gravado, a coleta vale e o resumo traz `falha_registro_rodada`.
  - Exatamente 80% não avisa; rodada sem resposta definitiva também não.
- **D7.** A janela de cobertura continua «até 14 dias de idade»: entra a resposta de D−14 até
  D, inclusive, e sai a de D−15 (`proventos_semanais._janela`, sem mudança).
- **D8.** O início do piloto é o primeiro fechamento automático `concluido` com SHA igual ou
  descendente do novo aceite que virá da correção da auditoria Codex 14 (F4-P10 em diante). Os
  fechamentos concluídos antes dele são ensaio. A D8 substitui, para essa contagem, o aceite a
  que a D4 se referia; o registro versionado `docs/loop/auditorias/piloto-bloco2.json` é
  atualizado pelo Marcos.

## 13. Decisões do Marcos (18/12/2026), pelo diagnóstico da coleta de proventos

O `GetListedSupplementCompany` estoura os 30 s a qualquer hora; o corte de três timeouts só
contava o `GetDetail`, e cada rodada acabava pelo prazo com quase nenhuma confirmação
(`decisoes-fase4.md`, seção de 18/12/2026).

- **D9.** Timeout de leitura por endpoint: `GetDetail` e `GetListedCashDividends` 30 s;
  `GetListedSupplementCompany` 120 s.
- **D10.** Três `ReadTimeout` consecutivos do mesmo endpoint encerram a rodada, para os três
  endpoints; o sucesso de um endpoint zera só o contador dele.
- **D11.** Coletas separadas (14h00 e 20h00) com 1500 s e 300 requisições; o fechamento mantém
  900 s. O limite da tarefa de coleta no Agendador passa a 40 min, só com a autorização do
  Marcos.
- **D12.** Cada rodada registra em `<banco>.proventos.rodadas`, por requisição, o endpoint, o
  emissor, a duração e o resultado (sucesso, timeout, HTTP, leiaute).
- **D13.** A rejeição por «complemento sem proventos para conferir» só é definitiva com o
  complemento completo e dentro do leiaute; resposta degradada ou truncada é falha de coleta.
  Completo (leitura do executor, a confirmar pelo Marcos): `code` igual ao emissor do
  `GetDetail`, `codeCVM` igual ao código consultado, `tradingName` preenchido e as três listas
  (`cashDividends`, `stockDividends`, `subscriptions`), como o complemento real consultado ao
  vivo em 18/12/2026. A regra só atua nessa rejeição; o vazio comprovado (relação e complemento
  vazios, com ISIN da companhia) segue confirmado como antes.
  - **F4B-07 (BUG-4B-15):** com o código CVM e o ISIN conferidos, o complemento completo e vazio
    passa a ser confirmado e gravado, porque a análise já o aceita (F4-D09); o mesmo vale para a
    espécie histórica sem ISIN (F4-D06), para o provento anunciado ou com data com no dia da coleta
    ou depois (F4-D10) e para a unit provada pela soma das ações (F4-D04). Sem eles, segue rejeição. A cobertura não muda.
- **D15 (18/12/2026, noite).** O fechamento espera a trava da coleta de proventos até 45 min,
  mais que o limite de 40 min da tarefa de coleta (D14); antes, 20 min (BUG-4-114).

## 14. Decisão do Marcos (31/12/2026) — checagem diária de plausibilidade (F4B-10)

Só aviso (`plausibilidade`), no digest: não muda valor, estado de D nem incidentes.

| Sinal | Limite |
|---|---|
| Preço ÷ valor patrimonial | positivo e fora de 0,03 a 50; a lista fica em `contagens.pvp_fora_da_faixa` |
| Lente que zera | 5 ou mais calculadas no fechamento válido anterior e nenhuma em D |
| Queda brusca | 20% ou mais abaixo do anterior, com pelo menos 10 calculadas antes |
| Provento velho | mais de 10% das ações do Bazin abstidas por coleta com mais de 14 dias |

Os limites são critério, não medição. A frequência dos avisos é conferida no banco real, depois do piloto.
