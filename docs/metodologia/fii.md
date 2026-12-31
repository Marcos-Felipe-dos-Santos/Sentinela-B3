# Rendimento do FII sobre NTN-B — proposta 1.4

**[DECISÃO] do Marcos — FII 1.4 (F4-D01).** Proposta de 26/11/2026. Aprovação
pendente após a auditoria FICHA conjunta do bloco 1. A versão 1.3 segue vigente
até a aprovação. As alterações propostas estão na seção 3d e na linha de P/VP da
tabela de insumos.

**Histórico:** versão 1.3 aprovada pelo Marcos em 25/10/2026, depois da auditoria de
fechamento da 2B: células vazias da composição e da amortização, e conflito de mesma
versão em qualquer campo usado (seção 3c). A versão 1.2, da mesma data, aceita a
quantidade de cotas fracionária do Informe (seção 3b). A versão 1.1 foi aprovada em
20/10/2026, com a conferência pelo rendimento oficial da B3 e a regra dos eventos de cota da seção 3a. A versão 1.0 foi
aprovada em 19/10/2026. Auditoria FICHA do Claude
sobre a versão 0.3: **pode seguir** (D30); promovida a 1.0 sem mudança de regra
ou número, conforme registro do marcador.
**Decisões:** [marcador](../decisoes/marcador-2b.md).
**Implementação:** F2B-2 (F2B-28 deu a reconstrução inicial); a 1.2 no F2B-55; a 1.3 nos
F2B-57 (conflito), F2B-59 (composição) e F2B-61 (amortização).

## 1. Fórmula e referência

`V0 = R_real / (y_real + s)`, com **crescimento real zero**.
Derivação: para q=y_real+s>0 e fluxo real anual constante a partir de t=1,
`V0 = soma[t=1..∞] R_real/(1+q)^t = R_real/q`.
Moeda-base t=0: fim do último mês do Informe usado. A soma retrospectiva é
tratada, por hipótese, como aproximação desse fluxo anual futuro em moeda-base.
Somar valores nominais passados e posicioná-los nessa data é aproximação
explicitada, não prova de atualização contratual nem de sustentabilidade real.
Não há ajuste intramensal pelo IPCA neste proxy; se ele não for representativo,
abster por fluxo não recorrente ou evento, em vez de afirmar fluxo real observado.

Na representação nominal coerente, `R_N,t = R_real × (1+π)^t`,
`1+q_N=(1+q)(1+π)` e `g_N=π`; a soma descontada dá o mesmo V0. O regime
real não autoriza esquecer a transformação dos fluxos (D22). O π de um cenário
de conferência seria o IPCA da mesma janela anual do Informe, conforme taxa-real;
nenhuma inflação Focus é necessária à fórmula real de crescimento zero.

Referência consultada para o desconto de fluxo estável: Damodaran,
*Investment Valuation*, **2ª ed.**, Wiley, 2002,
[cap. 13, seção I, “The Gordon Growth Model”, “The Model”](https://pages.stern.nyu.edu/~adamodar/pdfiles/valn2ed/ch13.pdf).
Correspondência na **3ª ed., 2012, cap. 13: a conferir pelo auditor**.
A perpetuidade acima é derivada, não atribuição de que a NTN-B mais spread
seja taxa universal de FII. Essa taxa é decisão do Marcos. Base do DY: Resolução
CVM 184, Anexo K, Suplemento I, item 7.2, nota 3, conferida na cópia oficial
`resol184.docx` do levantamento: rendimentos **declarados** por cota sobre VP
do fim do mês anterior; não confundir com fluxo pago nem com cotação.

## 2. Insumos

| Insumo | Fonte, unidade e construção |
|---|---|
| DY_m | Informe CVM complemento, Percentual_Dividend_Yield_Mes em razão mensal, não %; maior versão elegível por mês |
| VP_m | Valor_Patrimonial_Cotas em R$/cota do fim do mês; 13 meses para reconstruir 12 rendimentos |
| R | soma de DY_m × VP_(m−1), 12 meses consecutivos, R$/cota na mesma base de cotas |
| Preço | COTAHIST/cascata, R$/cota, mesmo direito; DY_12m=R/preço |
| y_real | Média NTN-B escolhida na taxa-real 0.3, taxa_aplicacao, sem prêmio das ações |
| s | Mediana de 5 anos do grupo tijolo contra a mesma taxa_aplicacao e mesma definição de R e preço; constante datada, depois de recalibrada no F2B-2 |
| Tipo | Informe CVM ativo_passivo; regra de composição de universo-inicial, seção de fontes: fração >50% da soma dos ativos imobiliários identificados |
| Eventos | Cotas_Emitidas, VP e documentos oficiais de eventos da CVM/B3/administrador, disponíveis até as_of; critério de abstenção pela §3a (B3, `fundsCall`) |
| P/VP | Na proposta 1.4, só contexto descritivo, conforme §3d |
| Selic e vacância | Contexto. Não entram em R nem em V0 |

Classificação: recebíveis (CRI/CRA, LCI/LCA, letras hipotecárias, LIG) = papel;
imóveis, terrenos, direitos reais, participações imobiliárias = tijolo; cotas de
FII = fundos de fundos. Denominador é a soma desses grupos, sem caixa/renda
fixa; declarar a fração sobre ativos investidos, não sobre patrimônio total.
Aplicar à composição do mesmo mês do último Informe elegível. Grupo sem maioria
estrita, base zero, dados inválidos ou composição não disponível: desconhecido,
abstenção. A amostra de agosto/2026 não prova o tipo nos cinco anos anteriores.

## 3. Regime, janela e data

Doze meses civis consecutivos até o último mês elegível, com VP do mês anterior
ao primeiro: **13 VPs**. Selecionar cada mês pela maior versão numérica **entregue
até as_of**; sem entrega demonstrada não escolher a versão atual como se histórica.
Maior versão empatada e conflitante abstém. Informe mais recente até **3 meses
civis** antes de as_of, medidos pelo mês de referência; sem deslocar a janela
para esconder buraco. A composição usada na classificação tem a mesma idade
máxima e o mesmo corte. Preço último pregão; NTN-B até 5 dias úteis; publicação,
calendário e datas conforme registro §2. Não anualizar história curta.

**Decisão do Marcos de 19/10/2026 após auditoria da 0.2:** quanto à base de
cotas, abster apenas com **desdobramento ou grupamento**, ou salto de **VP por
cota incompatível com a continuidade**. Não há ajuste desses eventos na 2B.
**Emissão com VP contínuo é aceita** e registrada como contexto, com mês,
quantidades e VP antes/depois. Alteração de Cotas_Emitidas sozinha não é veto:
o rendimento é reconstruído por cota, não pelo total emitido. Conferir a série
dos 13 VPs e documentos oficiais de eventos, sem criar percentual arbitrário
como limite de salto (pela §3a, o critério de abstenção é o evento oficial; a série
de VPs fica como contexto). Um dado inválido ou continuidade não demonstrável ainda
abstém por base incompatível; não confundir falta de prova com emissão constatada.
Verificação cobre as 13 bases e o intervalo até o preço.
Amortização/devolução de capital não é rendimento: não somar Percentual_Amortizacao;
se positiva na janela, ou liquidação/distribuição extraordinária não recorrente
identificada, abster por fluxo não representativo. Contratos indexados não garantem
constância real da distribuição; sustentabilidade permanece hipótese declarada.

## 3a. Revisão 1.1 — conferência oficial e eventos de cota (Marcos, 20/10/2026)

- **Rendimento oficial da B3 é conferência.** A B3 publica o rendimento por cota e mês
  (`fundsProxy/fundsCall/GetListedSupplementFunds`, `cashDividends`: `rate`, `relatedTo`,
  `lastDatePrior`). Ele é comparado, mês a mês, com o rendimento reconstruído do Informe
  (DY_m × VP_(m−1)). Divergência gera aviso com os meses e as diferenças, **sem
  abstenção**; o valor continua o do Informe. Levantamento de 20/10/2026: HGLG11,
  setembro/2026, B3 R$ 1,17 por cota contra R$ 1,170289 reconstruídos.
- **Eventos de cota.** Decisão sobre a proposta do diário do F2B-2 (20/10/2026) para a regra
  "salto de VP incompatível, sem percentual arbitrário" da §3: o critério de abstenção pela
  base de cotas é o evento oficial. Desdobramento ou grupamento oficial na janela (13 bases e
  o intervalo até o preço) abstém; a fonte de eventos indisponível também abstém
  ("continuidade não demonstrável"). Não há limite percentual de variação de VP. Onde as §3 a
  §7 dizem "salto de VP incompatível", vale este critério. Emissão com VP contínuo segue
  aceita, em contexto.
- **Complemento decidido pelo Marcos em 20/10/2026.** (a) A conferência compara o
  rendimento reconstruído, arredondado a duas casas, com o valor da B3: igual é conferido,
  diferente gera aviso; sem tolerância percentual. (b) A lista de eventos vazia só vale como
  "sem evento" se a resposta da B3 for válida (sucesso e estrutura esperada); erro ou
  formato inesperado é fonte indisponível, e o FII se abstém.
- **XPML11**, o caso de controle: a anomalia observada não é desdobramento, e sim DY
  mensal negativo declarado no Informe (−5,8778% em 01/2026), e a guarda de DY_m negativo
  da seção 4 a abstém.

## 3b. Revisão 1.2 — cotas fracionárias (Marcos, 25/10/2026)

- **Quantidade de cotas.** `Cotas_Emitidas` do Informe vale se for positiva e finita, com ou
  sem fração; a quantidade não inteira deixa de ser dado inválido. Motivo: 35% das linhas do
  Informe de 2026 trazem fração (por exemplo 1.324.930,00003248), e a regra da 1.1 tirava da
  lente fundos sem evento de cota (VISC11, XPLG11 e RBRP11 no universo inicial).
- **Uso.** A quantidade só serve à detecção de eventos de cota: as emissões ficam em contexto
  e o critério de abstenção continua o evento oficial da B3 (§3a). Ela não entra no
  rendimento, no VP nem no preço justo.
- **Spread.** A constante de 3,5058% fica (decisão de 25/10/2026, constante datada); a
  calibração refeita com a regra 1.2 é registrada na §6a, sem trocar a constante. Mantida
  por decisão de 25/10/2026; a recalibração posterior (3,5124% contra 3,5058%, diferença de
  0,0066 pp) confirma que a diferença é imaterial.

## 3c. Revisão 1.3 — células vazias (Marcos, 25/10/2026)

Decisões 3 e 4 do Marcos sobre as perguntas da auditoria de fechamento do Codex
(`docs/loop/historico/fase-2b/auditoria-externa.md`).

- **Composição (`ativo_passivo`).** Célula vazia vale zero só quando o registro de composição
  do fundo-mês existe, é da mesma versão do complemento selecionado e tem ao menos uma
  posição preenchida. Registro ausente, de outra versão, ou com todas as posições vazias é
  tipo desconhecido e abstém. Duas linhas de composição da mesma versão com valores
  diferentes são conflito e abstêm.
- **Amortização (`Percentual_Amortizacao_Cotas_Mes`).** Vazia dentro de um registro de
  complemento válido, da mesma versão selecionada, vale amortização zero: o campo do
  formulário é preenchido só quando há evento. NaN declarado, texto ou valor negativo abstém
  ("amortização inválida no Informe"); positiva continua abstendo por devolução de capital.
- **Especificação oficial conferida.** O dicionário de dados da CVM do Informe Mensal
  (`https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/META/meta_inf_mensal_fii.zip`,
  coletado em 25/10/2026, SHA-256
  `4db505e637e21676dc4408d51ba1dc78dabacb79087e6a8d8acd3751bb48ef55`) descreve o campo
  só como "Percentual de amortizações de cotas do Mês de Referência", domínio numérico,
  sem regra para o vazio: nada em sentido contrário à decisão 4.
- **Conflito de mesma versão.** Qualquer campo usado (DY, VP, cotas, amortização,
  composição) com valores diferentes em linhas da mesma versão abstém, nas duas ordens
  das linhas (BUG-2B-37, reaberto).

## 3d. Proposta 1.4 — continuidade histórica e P/VP

### Método e fontes

A [decisão 52 e o adendo 1, A2](../decisoes/decisoes-fase4.md) autorizam a
proposta. Na data histórica D, quando falta complemento da B3 com disponibilidade
demonstrada na data, a prova da continuidade por cota usa o Informe Mensal da CVM
e o COTAHIST. A fórmula continua `V0 = R_real / (y_real + s)`, com crescimento
real zero. A composição de tijolo, a idade máxima do Informe, DY, amortização,
recorrência, preço e taxa real seguem as guardas vigentes. A análise de hoje
continua usando o critério de eventos oficiais da B3 (§3a).

- O Informe Mensal fornece `Cotas_Emitidas` e `Valor_Patrimonial_Cotas` no
  complemento e `Data_Entrega` no arquivo geral. Usar a maior versão numérica
  comprovadamente entregue **antes de D** para o fundo e para cada uma das 13
  competências consecutivas. Informes entregues em D ou depois ficam de fora.
  Versão anterior elegível continua válida. Buraco, entrega ilegível, conflito
  da mesma versão, VP ou quantidade não positivos ou não finitos impedem a
  prova. Quantidade fracionária positiva e finita é válida.
- No histórico, `Data_Entrega < D` da §3d prevalece sobre «até as_of»
  da §3 para todos os campos do Informe, inclusive composição e VP do P/VP.
  Se a maior versão foi entregue em D, manter a versão anterior elegível.
  Juntar geral e complemento pelo fundo (CNPJ), competência e versão.
  Registrar essa junta com fonte/arquivo, identificador do documento, coleta
  e SHA-256 do conteúdo selecionado, além do trio documental (D16).
- **D1, decisão do Marcos de 26/11/2026.** Para cada par de competências
  adjacentes, definir `q = Q_m/Q_(m−1) − 1`, `v = VP_m/VP_(m−1) − 1` e
  `p = (Q_m × VP_m)/(Q_(m−1) × VP_(m−1)) − 1`. Q e VP positivos e finitos.
  A banda é inclusiva `−0,25 ≤ v ≤ 0,25`; fora dela abstém. Com `q = 0`,
  a banda é a guarda de VP. Com `q < 0`, qualquer redução abstém, inclusive
  32 cotas do HGLG11. Um limite de minimis só será discutido se a sonda
  demonstrar custo relevante de cobertura.
- Com `q > 0`, só admitir emissão se, além da banda, `p > 0` e
  `p/q ≥ k_PL`. Calibrar o limiar positivo `k_PL` nos casos reais do L2
  no F4-D02 e registrar o valor e os erros observados antes de usar a regra.
  **Padrão até a calibração:** enquanto o Marcos não aprovar por escrito o
  valor de `k_PL`, o limiar não existe e qualquer aumento de cotas (`q > 0`)
  abstém com o motivo de evento de cotas inexplicado; a calibração só mede,
  e o uso da regra começa na aprovação.
  **Decisões do Marcos de 05/12/2026 (noite), depois da calibração do
  F4-D02c:** `k_PL = 0,5` (com `q > 0`, a banda e `p > 0`, passa
  `p/q ≥ 0,5`). Uma variação relativa de cotas com `|q| < 1e-6` conta como
  cotas constantes (`q = 0`) nos dois sentidos: o resíduo de cotas
  fracionárias não é emissão nem redução.
  Igualdade no limiar calibrado passa, PL estável ou em queda abstém com
  «suspeita de desdobramento ou bonificação: PL sem aumento compatível».
  Onde houver fonte documental de eventos disponível no corte, isto é, no
  caminho de hoje com o complemento e os eventos de cota da B3 (§3a),
  desdobramento, grupamento, bonificação ou troca de base documentados
  abstêm ainda que os números passem. No caminho histórico desta seção não
  há essa fonte: a prova é só numérica, e vale o limite conhecido abaixo.
  Registrar cotas, VP e PL dos dois meses e explicitar a possível diluição
  em mês de emissão.
- **D2, decisão do Marcos de 26/11/2026.** Cobrir o intervalo do fim da
  última competência até D com o calendário de pregões da B3 e fechamentos
  brutos do COTAHIST, no mesmo ISIN e base, disponíveis no corte. O
  calendário é o do próprio COTAHIST guardado no banco único
  (`precos` e `cargas_cotahist`), montado por
  `sentinela/data/proventos_b3.py` (`calendario_do_banco`, sobre
  `calendario_anual`), com a definição e a cobertura de
  [calendario-proventos-3.md, §2](../decisoes/calendario-proventos-3.md):
  pregão esperado é a data com pelo menos um negócio no mercado à vista
  (`tipo_mercado = 010`) em qualquer ativo.
  **Corte das cargas (decisão do Marcos de 03/12/2026, bloqueio da
  rodada 4 do Codex).** Só vale carga do COTAHIST (`cargas_cotahist`) com
  data de geração **anterior a D**. As cargas elegíveis são filtradas
  **antes** de montar os pregões: a escolha anual de `calendario_anual`
  (a de geração mais nova) corre só entre elas, nunca entre todas para
  filtrar depois, o que perderia uma carga anterior elegível. Carga com
  geração em D ou depois nunca prova cobertura nem fornece pregão ou
  fechamento, nem quando é a única que guarda o intervalo. Os pregões e os
  fechamentos do intervalo vêm só de linhas de `precos` cujo `hash_sha256`
  é o de uma carga elegível, em datas até a geração dela. O banco é só de
  inserção e guarda o hash da carga que inseriu a linha; a linha que uma
  carga posterior a D inseriu antes não prova que a elegível a continha, e
  não é usada, nem quando a elegível registrou zero conflitos. Data que só
  tenha linhas de carga não elegível não é pregão provado; se o intervalo
  depender dela, abster com o motivo do calendário. Pela decisão do Marcos de
  03/12/2026 (auditoria Codex 5), se só uma carga inelegível mostra o
  último pregão anterior a D (todas as linhas desse pregão foram inseridas
  por ela), o caminho abstém por cobertura indeterminada, com o motivo do
  calendário: o intervalo não termina no último pregão provado pela carga
  elegível. O intervalo vai da
  âncora (o último fechamento elegível até o fim da competência) ao
  **último pregão anterior a D** entre esses pregões:
  D fica fora (o pregão de D só se completa depois do fechamento, como em
  `b3_cotahist.cotacoes_ate`) e dia sem sessão não conta. O ano só conta
  coberto quando a geração da carga elegível alcança esse último pregão
  (decisão 44 aplicada ao fim do intervalo). Limite herdado da decisão 44:
  se a carga elegível parou antes de um pregão real anterior a D, o banco,
  sem carga posterior, não distingue esse caso; o fechamento usado é o do
  último pregão provado e a proveniência mostra a geração da carga. A
  interface de hoje (`calendario_do_banco(conn, inicio, fim)`) não recebe
  o corte: o F4-D02 passa D ao produtor do calendário e aplica o filtro
  dentro dele, não no consumidor.
  **Corte das cargas, decisão do Marcos de 05/12/2026 (noite), que
  substitui o corte por geração de 03/12/2026 descrito acima.** Pela
  regra de publicação da fonte (decisão 40), o fechamento de um pregão é
  publicado pela B3 no próprio dia. A publicação da linha é a data do
  pregão, e a linha de um pregão anterior a D vale mesmo quando vem de um
  arquivo anual gerado depois de D. O hash do arquivo que inseriu a linha
  entra na proveniência. O limite fica declarado no F4-D16: o arquivo
  anual pode trazer correções posteriores ao pregão, e o banco não as
  distingue da publicação original. Continuam valendo o intervalo até o
  último pregão anterior a D, a tolerância zero de pregões sem negociação
  (mantida até a sonda com esta regra medir o custo) e a banda de preço
  de ±25%.
  Sem essa cobertura, abster com o motivo do calendário. Usar o
  último fechamento elegível até o fim da competência como âncora.
  Exigir preço válido e negociação em cada pregão esperado do intervalo
  até o pregão do preço de análise. Tolerância adotada para a ficha, como
  **padrão inicial**: **zero pregões esperados sem negociação ou registro
  válido**. Uma única lacuna invalida a cobertura; dia sem sessão da B3 não
  conta. O F4-D02 reporta quantas abstenções essa tolerância causou (fundos
  e datas, com o número de pregões faltantes de cada uma), para o Marcos
  reabrir o número com dados; até lá, vale zero. Sem âncora,
  com identidade divergente ou com evento que altere a base, abster.
- Comparar pregões consecutivos. `−0,25 ≤ P_t/P_(t−1) − 1 ≤ 0,25` passa
  pela guarda de preço. Fora da banda, só admitir evidência oficial,
  datada e disponível no corte que explique o movimento de preço na
  mesma base. Sem essa prova, abster. Um evento documentado de mudança
  de base, quando houver fonte disponível no corte, veta a continuidade
  mesmo dentro da banda; esta guarda não
  ajusta desdobramento, grupamento ou bonificação. Registrar intervalo,
  pregões faltantes, saltos e documentos de evento usados.

Validar o predicado com emissões e reorganizações reais do L2, controles
na fronteira e pregões de março de 2020. Um desdobramento de 5 para 4 tem
`q = 25%`, `v = −20%` e `p = 0`. Medir falsa abstenção de
emissão autêntica barrada pelo limiar do PL e de salto de mercado sem
mudança de base. A redução de 32 cotas é uma abstenção deliberada.
O levantamento anterior estimou +192 casos com cotas constantes e até
+301 com emissões em 12 meses, antes destas guardas. Enquanto o `k_PL`
não estiver aprovado, toda emissão abstém e o teto é o dos casos com cotas
constantes (+192). A sonda mede a cobertura efetiva.

**Limite conhecido do método (bonificação com PL crescente).** No caminho
histórico não há fonte de eventos de cota disponível no corte: o Informe
Mensal e o COTAHIST não registram bonificação, e o complemento da B3 é
justamente o que falta na data. Uma bonificação com reprecificação na mesma
competência em que o PL cresce (por emissão, resultado ou reavaliação) pode
satisfazer a banda de VP, `p > 0` e `p/q ≥ k_PL`, e passa pelos números como
emissão. O método não a veta e declara a limitação; não há teste de veto,
porque não existe evidência no corte que o produtor possa ler. O aceite é
medir a ocorrência na sonda F4-D15: entre as continuidades com `q > 0`
aceitas pelo caminho histórico, contar as que coincidem com bonificação nos
eventos de cota da B3 conhecidos na data da sonda. Essa fonte é posterior ao
corte e serve só para medir, nunca para decidir a lente. O número vai ao
F4-D16 como limitação declarada. Sem `k_PL` aprovado, nenhuma continuidade
com `q > 0` é aceita e a contagem é zero por construção; a sonda informa
isso, e o zero não vale como ausência do risco. A medição não entra em
nenhum caminho de análise, fixture ou golden.

### Abstenções e P/VP

Distinguir no resultado a lacuna do Informe, o salto de VP, o evento de cotas
inexplicado e a defasagem sem prova pelo COTAHIST. A abstenção da lente retira
V0 e a distância ao preço. Emitir o P/VP como contexto sempre que preço e VP
por cota sejam positivos, finitos, da mesma base e admissíveis no corte. Usar
`P/VP = preço / VP por cota`, sem faixa, sem alerta de prêmio ou desconto e
sem efeito na lente. Esse contexto também vale para fundos com a lente
abstida. O VP tem idade máxima de três meses civis no corte, conforme §3.
A saída mostra a competência e a idade do VP utilizado. Para P/VP, a
prova cobre o intervalo **a partir do próprio VP selecionado** até o preço,
com a mesma identidade e base e a cobertura da D2 no histórico. Uma
abstenção da lente por papel não impede essa prova. Quando a base for
indeterminada, abster o próprio P/VP com o motivo «base entre VP e preço
indeterminada». Dado inválido,
ausente ou acima dessa idade impede o próprio P/VP.

### Critérios de aceite

1. No F4-D02, testar pelo produtor `fii_informe_linhas` e pelo caminho histórico
   com 13 competências. Fundo com cotas constantes e janela válida passa. Emissão
   com VP contínuo segue a opção aprovada. Salto de VP, desdobramento/grupamento
   ou evento inexplicado abstêm com motivo específico. Conferir os dois limites
   da banda aprovada, uma competência faltante, conflito de versão e entrega em
   D. O produtor devolve `(competência, versão, data de entrega)` em cada linha
   e o consumidor usa exatamente esse trio, sem reeleger documentos. Testar
   duas competências com duas versões em uma delas, uma entregue em D, e
   conferir o trio e os números lidos do documento elegível. Se a leitura desse
   trio falhar, abster. É a mesma classe de erro dos BUG-4-23 e BUG-4-25.
   Testar emissão com PL compatível e o evento de 5 para 4 com PL estável e
   motivo próprio; sem `k_PL` aprovado, o teste de emissão exige abstenção
   pelo padrão desta ficha. Validar a cobertura do COTAHIST até o último pregão
   anterior a D, o limiar de preço com pregões de março de 2020 e o caminho de hoje
   com complemento da B3. Pelo produtor real do calendário (banco único com
   `precos` e `cargas_cotahist`), três casos do corte das cargas: carga com
   geração anterior a D suficiente passa; carga com geração em D ou depois como
   única prova abstém com o motivo do calendário; as duas coexistindo usam só a
   anterior (pregões, fechamentos e proveniência dela): com a anterior carregada
   primeiro, passa; com a posterior carregada primeiro, as linhas que ela inseriu
   não são usadas e o intervalo que dependa delas abstém. Quarto caso: a
   posterior, carregada primeiro, é a única a mostrar o último pregão
   anterior a D; o caminho abstém por cobertura indeterminada, sem encurtar
   o intervalo.
   O item reporta as abstenções causadas pela tolerância zero de pregões, por
   fundo e data, com o número de pregões faltantes e a causa (falta de negócio
   do fundo, falta de cobertura da carga ou preço inválido).
2. Testar separadamente o fundo de papel abstido na lente, com base
   comprovada e P/VP mantido, e o caso de base indeterminada, com abstenção
   do próprio P/VP e motivo específico. No F4-A07b, conferir ausência de faixas e
   alertas, competência e idade do VP visíveis, além de abstenção para P/VP não
   positivo ou VP com mais de três meses civis. O predicado é golden
   igual para a retirada da faixa.
3. No F4-D03, conferir o percurso histórico com recortes do mesmo FII de tijolo
   pelo produtor real (COTAHIST, 13 Informes e NTN-B). Conferir a proveniência,
   cada guarda intermediária e o valor por cálculo independente, conforme a fila.
4. No F4-D15, medir a ocorrência do limite conhecido (bonificação com PL
   crescente aceita como emissão), conforme o parágrafo do limite acima.
   Não há teste de veto desse caso no F4-D02. Registrar o denominador (as
   continuidades com `q > 0` aceitas), a cobertura da fonte de eventos (fundos
   e meses com eventos de cota da B3 disponíveis na data da sonda, para não
   ler falta de cobertura como ausência de evento) e a regra de associação: a
   bonificação coincide com a continuidade do fundo quando a data em que as
   cotas novas passam a existir cai no mês da competência em que `q > 0`.
   Sem `k_PL` aprovado, registrar o zero estrutural, que não vale como
   ausência do risco.
5. Aprovar a ficha e os parâmetros por escrito após auditoria FICHA por outra
   família. O F4-A07b, o F4-D02 e o F4-D03 dependem dessa aprovação.

## 3e. DY zero com rendimento a distribuir (Marcos, 31/12/2026)

Mês da janela com DY declarado zero e `Rendimentos_Distribuir` relevante no `ativo_passivo` da
mesma versão abstém, com o mês no motivo. Relevante: valor a distribuir ÷ (cotas × VP do mês)
a partir de **25% do DY mensal mediano positivo** da janela. Abaixo disso é resíduo, e o zero vale.
Sem a composição do mês ou sem número, nada contradiz o zero. O 13º mês, que só dá o VP, não conta.

Medição no Informe de 2023 a 2026 (fundos de bolsa): a razão se separa em dois grupos, perto de 0 e
perto de 1. Limites de 10%, 25% e 50% barram 36, 33 e 32 dos 245 fundos de tijolo com rendimento
(janela até 11/2026). Caso de aceite: PVBI11 de 08/2024, 0,6184% a distribuir contra DY de 0,6136%
em 07/2024.

## 4. Escopo e matriz de validade

Só classe oficial FII e tipo **tijolo**. Papel (KNCR11/MXRF11/HCTR11), fundos
de fundos (CPTS11/HFOF11), tipo desconhecido/misto sem maioria: "tipo de FII
fora do escopo na 2B" ou "classificação de FII desconhecida"; aguardam 2C.
HGLG11/KNRI11 precisam ainda cumprir todas as guardas. XPML11 é caso de
controle de salto de VP/desdobramento/grupamento, conforme a evidência do evento (pela §3a, a
evidência observada é DY mensal negativo, não evento de cota);
emissão, isoladamente, não é motivo de exclusão.
Ações, bancos, seguradoras, holdings, units, preferenciais, ETF, BDR e UNKNOWN
não entram: "classe fora do escopo FII". Setor ou ticker não substitui a classe.

Cada linha aplica antes das contas os motivos separados de ausente, não numérico,
NaN e infinito do registro §2.1, salvo a célula vazia da amortização e das posições da
composição nas condições da §3c; contexto inválido é indicado sem alterar o valor.

| Insumo | Zero | Negativo | Fora de faixa / motivo |
|---|---|---|---|
| Preço e cada VP | abstém: não positivo | abstém | unidade/base divergente: base de cota incompatível |
| Cada DY_m | válido como mês sem rendimento, se informado; com rendimento a distribuir relevante, abstém (§3e) | abstém | >25% mensal: fora da faixa da fronteira atual; não confundir com validação de recorrência |
| DY_12m e R | abstém: rendimento anual não positivo | abstém | DY_12m>25%: rendimento não confiável; 25% é teto de domínio existente, não parâmetro de valor |
| Cotas_Emitidas | abstém: cotas não positivas | abstém | quantidade fracionária positiva e finita: válida (1.2, §3b); desdobramento/grupamento ou salto de VP incompatível: abstém; emissão no caminho atual: contexto; histórico pela D1 da §3d |
| Amortização | válida sem amortização; vazia vale zero em complemento válido da mesma versão (1.3, §3c) | abstém: dado inválido | positiva: devolução de capital na janela, abstenção; NaN ou texto: dado inválido |
| Cada posição da classificação | válido; vazia vale zero só em registro da mesma versão com posição preenchida (1.3, §3c) | abstém | soma zero, sem maioria estrita, fração >1, registro ausente, de outra versão ou todo vazio: tipo desconhecido |
| y_real | válido | válido se >−1 e q>0 | ≤−1 ou fonte/idade inválida: taxa indisponível |
| s | zero matematicamente válido, só se mediana comprovada | permitido se mediana comprovada e q>0 | não recalibrado/sem versão: spread indisponível |
| q=y+s | abstém: taxa não positiva | abstém | não finito: taxa inválida |
| Resultado/intermediário | abstém com R>0 | abstém | não finito: resultado não finito |

Não impor fator de 0,85: **spread bruto sobre benchmark bruto**, com a diferença
tributária já na série. Não extrapolar isenção individual; a calibração observada
não é parecer tributário. Sem spread validado não há valor numérico operacional.

## 5. Exemplo independente

**HGLG11**, CNPJ 11.728.688/0001-47, janela 01/10/2025–30/09/2026,
moeda-base de cenário **R$ de 30/09/2026**, as_of 19/10/2026 17:10 Brasília.
Complementos CVM 2025/2026; hashes completos no registro §2.3. Seleção por maior
versão numérica nos snapshots — demonstração aritmética, sem presumir as entregas
históricas ainda não conciliadas. Valores abaixo preservam a precisão publicada:

| Mês | Versão | DY_m | VP_(m−1), R$ |
|---|---|---|---|
| 2025-10 | 1 | 0,006769 | 162,498293155102 |
| 2025-11 | 1 | 0,005901 | 162,238906796951 |
| 2025-12 | 1 | 0,006635 | 165,789388949214 |
| 2026-01 | 1 | 0,006604 | 166,576588317915 |
| 2026-02 | 1 | 0,006610 | 166,408892392171 |
| 2026-03 | 1 | 0,006637 | 165,744203362955 |
| 2026-04 | 2 | 0,006477 | 165,712610785485 |
| 2026-05 | 1 | 0,006607 | 166,490023171738 |
| 2026-06 | 1 | 0,006626 | 166,003651097124 |
| 2026-07 | 1 | 0,007023 | 166,603102910645 |
| 2026-08 | 2 | 0,007027 | 166,431221117306 |
| 2026-09 | 1 | 0,007052 | 165,951408188109 |

VP final de setembro/2026: 165,476630173739 (13º VP).
Soma dos produtos exatos = **R$ 13,240529645135538184/cota**.
No cenário de conferência de setembro, fechamento COTAHIST de
30/09/2026 a R$ 147,95 (mercado 010), DY 8,949327% e P/VP 0,894084.
No corte histórico de 19/10, o fechamento anterior foi **16/10/2026,
R$ 156,42**, com DY de conferência **8,464729%** e P/VP aritmético
**0,945269**. A saída operacional depende da prova da base do VP até o preço.

**Continuidade conferida nos 13 VPs dos snapshots:** nas emissões apontadas,
a quantidade aumenta, mas o VP por cota mantém a escala em R$; não ocorre a
multiplicação/divisão de VP de um desdobramento/grupamento.

| Emissão, contexto | Cotas antes → depois | VP anterior → atual, R$/cota | Variação do VP |
|---|---|---|---|
| nov/2025 | 33.787.575 → 42.404.675 | 162,238906796951 → 165,789388949214 | +2,188428301423% |
| abr/2026 | 42.404.675 → 43.455.524 | 165,712610785485 → 166,490023171738 | +0,469132905799% |
| mai/2026 | 43.455.524 → 45.601.745 | 166,490023171738 → 166,003651097124 | −0,292132864990% |

Na série inteira, variações mensais de VP vão de −0,399431196050% a
+2,188428301423%, sem salto de escala aparente; essa faixa é evidência do
exemplo, **não limiar novo de elegibilidade**. Em agosto/2026, a quantidade cai
32 cotas (45.601.745 → 45.601.713), enquanto VP varia −0,288295024200%:
o caminho histórico da §3d **abstém a lente pela redução de cotas**.
Nos três aumentos da tabela, os PLs implícitos variam +28,2503%,
+2,9589% e +4,6323%. Aceite de cada emissão fica condicionado à calibração
da D1 e à ausência de evento incompatível. A queda de agosto precede a
competência de setembro do VP usado no P/VP. A conferência desse P/VP
começa no fim de setembro e tem prova própria.

Para teste independente da fórmula, cenário **condicional**, não resultado do
HGLG11: R=13,240529645135538184, y=74,38/1100, s=2 pp hipotéticos dão
**R$ 151,116233758550**; emissão com VP contínuo preserva essa conta.
Se s estiver ausente, houver desdobramento/grupamento ou salto de VP incompatível,
o teste espera abstenção.
Confronto com avisos oficiais para validar o rendimento: pela §3a, é a conferência com o
rendimento oficial por cota da B3, com aviso; o próprio Informe não é segunda fonte
independente.

## 6. Sensibilidade e recalibração

Mesma definição de R em todos os cenários condicionais acima:

| Spread hipotético | Valor aritmético (R$) |
|---|---|
| 1 pp | 170,585414 |
| 2 pp | 151,116234 |
| 3 pp | 135,635897 |

Nenhum desses é a constante escolhida. Os **2,65 pp da 0.1 não são reutilizados**:
foram medidos com taxa_resgate e eventos sem ajuste. Não é correto acrescentar
0,12 pp à mediana antiga: o diferencial histórico e as exclusões variam por mês.

**Pendência autorizada no F2B-2:** usar scripts/levantamento_fase2b.py como base
para recalcular 60 meses encerrados no último mês elegível. Em cada mês: R de
12 meses/fechamento do mês − média da taxa_aplicacao da última data-base elegível
até esse fechamento; mediana entre os tijolos elegíveis, depois mediana das 60
medianas mensais (mesmo peso por mês). Reconstruir disponibilidade, versões,
classificação e eventos à época, inclusive as bases anteriores às janelas.
Mês sem fundos válidos é lacuna, não zero; sem 60 medianas válidas contíguas,
spread indisponível, sem reduzir janela silenciosamente. Publicar número de
fundos/meses antes e depois das exclusões por desdobramento/grupamento ou salto
de VP incompatível (critério da §3a), emissões contínuas mantidas como contexto, meses removidos, mudança da mediana,
p25/p75 e limites da amostra. Comparar 1/2/3 pp e mediana recalibrada sobre o
mesmo rendimento, sem misturar DY da cascata com Informe. Seleção só de fundos
atuais mantém viés de sobrevivência: declarar e medir cobertura; não dizer que
representa todos os listados. A composição atual não classifica todo o passado.

## 6a. Registro da calibração do spread (F2B-2, 21/10/2026)

Executada por `scripts/calibrar_spread_fii.py --mes-final 2026-09`, pelas regras da seção 3
do plano final da 2B (`docs/decisoes/plano-final-2b.md`), sobre os arquivos do levantamento
do F2B-21 (`outputs/levantamento_cache/f2b21/`: Informes de 2019 a 2026, COTAHIST anuais de
2020 a 2026 e o histórico do Tesouro, SHA-256 abaixo) e a resposta da B3 (`fundsCall`) de
cada fundo candidato, coletada em 21/10/2026.

- **Spread: 3,5058% ao ano** (0,03505842448151178), mediana das 60 medianas mensais de
  outubro/2021 a setembro/2026. p25 3,1700%; p75 3,7734%. Constante datada em
  `MacroContext.FII_SPREAD_TIJOLO`, com o registro em `FII_SPREAD_CALIBRACAO`; sem
  recalibração em execução.
- **Observação de cada mês:** a lente em produção num as_of no dia seguinte ao último pregão
  do mês: linhas do Informe entregues até esse pregão, Informe de até 3 meses, guardas da §4,
  tijolo pela composição do mês final, sem desdobramento ou grupamento da B3 na janela;
  liquidez do F2A-10 (presença ≥ 80% e volume mediano ≥ R$ 100 mil em 63 pregões); preço
  bruto do COTAHIST no último pregão do mês em que o fundo negociou; NTN-B pela média da
  taxa de aplicação da cesta da taxa real (NTN-B e NTN-B Principal a partir de 2035) na
  última data-base até o pregão (5,66% em outubro/2021; 7,15% em setembro/2026).
- **Fundos por mês:** mínimo 30, mediana 36, máximo 41 (2.162 fundos-mês válidos).
- **População e cobertura:** 1.712 fundos no Informe; 454 ligados a um ticker pelo ISIN do
  `geral` igual ao do COTAHIST (mercado à vista, final 11); 175 sem ISIN no Informe, 1.046
  sem ticker no COTAHIST e 37 com ISIN em mais de um ticker, fora. Só fundos com Informe e
  negociação no período entram: o viés de sobrevivência que sobra não é medido além dessa
  contagem.
- **Exclusões, somadas nos 60 meses (fundo-mês):** sem negócio na janela de liquidez 8.782;
  tipo fora do escopo 4.842; liquidez abaixo do mínimo 3.133; menos de 12 meses 2.247; cotas
  emitidas inválidas 1.757 (quantidade não inteira, pela linha "Cotas_Emitidas" da §4 na versão 1.1); DY
  mensal negativo 1.320; rendimento anual não positivo 1.035; amortização na janela 685;
  Informe sem meses 389; Informe com mais de 3 meses 236; classificação desconhecida 182;
  DY acima de 25% 168; amortização inválida 150; fonte de eventos indisponível 111; linhas
  conflitantes 21; desdobramento 19; grupamento 1.
- **Sensibilidade (não é a constante):** com as cotas fracionárias arredondadas, em vez de
  inválidas, o spread seria 3,5124% (p25 3,1738%, p75 3,7345%; 30 a 44 fundos por mês).
- **Recalibração com a regra 1.2 (F2B-55, 25/10/2026; informativa, a constante não muda):**
  mesmos arquivos e mês final, cotas fracionárias válidas. Spread 3,5124%
  (0,035124386653470424); p25 3,1738%, p75 3,7345%; 30 a 44 fundos por mês, mediana 39,5;
  2.351 fundos-mês válidos (eram 2.162). Exclusões que mudam: cotas emitidas inválidas
  1.757 → 35 (só não positivas ou ausentes); tipo fora do escopo 4.842 → 5.090; liquidez
  abaixo do mínimo 3.133 → 3.372; menos de 12 meses 2.247 → 2.650; rendimento anual não
  positivo 1.035 → 1.422; DY mensal negativo 1.320 → 1.336; amortização na janela 685 →
  815; classificação desconhecida 182 → 244; DY acima de 25% 168 → 196; amortização
  inválida 150 → 165; linhas conflitantes 21 → 25; grupamento 1 → 2. As demais ficam
  iguais. É o mesmo número da sensibilidade acima. **Constante:** mantida por decisão de
  25/10/2026; a recalibração posterior (3,5124% contra 3,5058%, diferença de 0,0066 pp:
  0,035124386653470424 − 0,03505842448151178) confirma que a diferença é imaterial. As
  medianas mensais abaixo são as da constante (regra 1.1).
- **Medição depois do fechamento da 2B (F2B-65, 25/10/2026; só medição, a constante não
  muda):** mesmos arquivos e mês final, com as regras dos F2B-57 a F2B-62 (conflito em qualquer
  campo, composição da versão selecionada, os 13 VPs, amortização pela ficha 1.3) e a leitura
  literal do CSV (vazio e `NaN` declarado separados, como no provedor). Spread **3,5124%**,
  p25 3,1738%, p75 3,7345%, 30 a 44 fundos por mês (mediana 39,5), 2.351 fundos-mês válidos:
  os mesmos números do F2B-55. Mudam só os motivos das exclusões, que passam por outra guarda
  antes: VP inválido 0 → 105 (o motivo é novo), que somam as reduções de cotas emitidas
  inválidas 35 → 0, "menos de 12 meses" 2.650 → 2.618, "DY mensal negativo" 1.336 → 1.306,
  amortização na janela 815 → 809, amortização inválida 165 → 164 e rendimento anual não
  positivo 1.422 → 1.421 (35 + 32 + 30 + 6 + 1 + 1 = 105). A leitura literal não muda nenhum
  número (rodada também com a leitura antiga: idêntica). As medianas mensais abaixo continuam
  as da constante (regra 1.1).
- **Medianas mensais (%, fundos):** 2021-10 2,24 (30); 2021-11 3,13 (32); 2021-12 2,68 (35);
  2022-01 2,31 (37); 2022-02 2,82 (39); 2022-03 3,20 (36); 2022-04 2,80 (37); 2022-05 2,72
  (37); 2022-06 2,99 (39); 2022-07 2,44 (38); 2022-08 2,02 (37); 2022-09 2,50 (34); 2022-10
  2,52 (36); 2022-11 3,27 (36); 2022-12 3,50 (35); 2023-01 3,51 (33); 2023-02 3,52 (30);
  2023-03 3,83 (30); 2023-04 3,51 (35); 2023-05 3,65 (36); 2023-06 3,52 (37); 2023-07 3,50
  (38); 2023-08 3,57 (36); 2023-09 3,42 (40); 2023-10 3,49 (39); 2023-11 3,44 (36); 2023-12
  3,50 (35); 2024-01 3,18 (39); 2024-02 3,30 (37); 2024-03 3,26 (38); 2024-04 3,58 (35);
  2024-05 3,47 (33); 2024-06 3,63 (35); 2024-07 3,98 (34); 2024-08 3,70 (32); 2024-09 3,97
  (33); 2024-10 4,09 (36); 2024-11 3,60 (33); 2024-12 3,73 (37); 2025-01 4,76 (41); 2025-02
  4,45 (39); 2025-03 2,80 (38); 2025-04 3,14 (39); 2025-05 3,39 (37); 2025-06 4,11 (35);
  2025-07 3,72 (37); 2025-08 3,35 (36); 2025-09 2,72 (38); 2025-10 3,24 (40); 2025-11 3,97
  (41); 2025-12 3,76 (39); 2026-01 3,65 (37); 2026-02 3,71 (39); 2026-03 3,88 (37); 2026-04
  3,81 (36); 2026-05 4,27 (36); 2026-06 4,47 (32); 2026-07 4,13 (33); 2026-08 4,62 (33);
  2026-09 4,66 (34).
- **SHA-256 das fontes** (os arquivos que o script lê):
  - `fii_anual_2019.resposta`: `ba542efca10362e6ab5a49b56add4374748f6f4eb81c0a2bedb107d144e385b9`
  - `fii_anual_2020.resposta`: `aec2dbc88d324d002517e96cc2cf74f404bfe038c1a254f6935ef0af5c411ba5`
  - `fii_anual_2021.resposta`: `d7450231a77295b9f8a0daac94510062912f6ca8335b0dedc48571123526de0b`
  - `fii_anual_2022.resposta`: `9ef1736d79eba7a0cbc1091bdb124ee8a196050df78dcf310d87f6f6a0d6d65c`
  - `fii_anual_2023.resposta`: `0eab13e3e8ea63d54288fb4ab26898c64ce8cbc6aa15a9ae9f159eae7e8a65bd`
  - `fii_anual_2024.resposta`: `2ff3ed063302576ef206097ab7978eb529d3e3c07d43869e3f9eba34fc37e3b5`
  - `fii_anual_2025.resposta`: `0413308766b306a557bc19fa00fb5dd0ed63f8f3dffe760ee59c59682b0750ca`
  - `fii_anual_2026.resposta`: `eac25b77664933c8b79a19056ea51c591f23e7fdc1c0c101a978d83d87f22fbb`
  - `cotahist_anual_2020.resposta`: `86442168939b9da7b3cc1ec1662c333ee5ab4c75f2be1865b5bf55ba4c52168f`
  - `cotahist_anual_2021.resposta`: `b0d4aed17d609c7ba615a23320c2fd513b580a251ae7d884a5015ef8a3fe4705`
  - `cotahist_anual_2022.resposta`: `a4f9015b755f797d9c08b0d13f19dbfab18a6c75f379c0271a1cf1b5f6323cd8`
  - `cotahist_anual_2023.resposta`: `ad1603788d78aaa1de806498572277f1d9443f88ae116452751b5800cb23523e`
  - `cotahist_anual_2024.resposta`: `96a003d10fab0fa2ace0c64cdc2b892b4c111adf9da8e538aa0b28437bd2a172`
  - `cotahist_anual_2025.resposta`: `6cc0ad851c8f605ca30418acac48be81f1767f6ed05b4f563772d06ae448047d`
  - `cotahist_anual_2026.resposta`: `1a78ad7f46ced05c723a5b09089e48378dfc5b7fe9cb6558cbcae569c66e51ad`
  - `tesouro_historico.resposta`: `f4f9b0fb9a1850da4cbca47d5b896464c04b21b302cf591de178726a426e2972`

## 7. Parâmetros e justificativa

**Todas [DECISÃO] decididas pelo Marcos em 19/10/2026:**

| Opção da 0.1 | Decidida |
|---|---|
| 7.1 Spread | mediana de 5 anos dos tijolos; recalcular com taxa_aplicacao no F2B-2, constante datada após validação |
| 7.2 Vértice | mesma média da taxa-real 0.3, sem prêmio das ações |
| 7.3 Rendimento | Informe, declarado, reconstruído; 12 meses/13 VPs, corte por entrega e idade de 3 meses |
| 7.4 Score | inalterado na 2B, inclusive comparação existente com Selic; exceção temporária ao princípio 9 do PLANO, não misturar com fórmula de V0 |
| 7.5 Tipo | só tijolo; demais e desconhecido abstêm até 2C |
| 7.6 Vacância | sem fonte oficial; manter o tratamento atual, sem inventar ajuste ou pontuação nova |
| 7.7 P/VP | Registro histórico da 2B: pontos e score inalterados. Para a 1.4, prevalece a regra descritiva da §3d. |
| 7.8 Tributação | spread bruto sobre bruto, sem desconto tributário adicional |

**Complemento decidido pelo Marcos em 19/10/2026:** desdobramento/grupamento
ou salto de VP incompatível abstêm (critério operacional na §3a, 20/10/2026); emissão com VP contínuo é aceita, em contexto.
Crescimento **real** zero explicitamente derivado.
As decisões não transformam a reconstrução do F2B-28 em fluxo validado nem
aprovam uma constante ainda não calculada. Pendências autorizadas estão na seção 6.
