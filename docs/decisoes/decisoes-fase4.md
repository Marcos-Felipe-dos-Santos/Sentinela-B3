# Decisões da Fase 4 — preparação da fila

Decisões do Marcos de 23/11/2026, tomadas sobre o levantamento de dados do Gemini de 21/11
(`docs/decisoes/levantamento-dados-f4.md`, lacunas L1 a L7) e a auditoria completa do Gemini de 20/11
(`docs/loop/auditorias/projeto-v2-gemini.md`, achados 1 a 18; o achado 4 virou o BUG-3-63, corrigido
na `main` pelo PR #29, e o achado 10 foi corrigido no mesmo PR). A numeração continua a das decisões da
Fase 3 (a última foi a 51, de 20/11/2026). A proposta que as aplica é `docs/loop/fila-fase4-proposta.md`.

## 1. Decisões de dados (bloco 1 da proposta)

**52 · FII no histórico pelo Informe Mensal da CVM (L2).** Numa data passada, quando o complemento da
B3 do fundo (`b3_fundo`, sem data de publicação) não existe na data, a continuidade dos eventos de cota
é demonstrada pelo Informe Mensal da CVM: `Cotas_Emitidas` e `Valor_Patrimonial_Cotas` nos 13 meses
da janela, cada mês pela `Data_Entrega` anterior a D. Mês com salto de VP ou evento de cota que o
próprio Informe não explica abstém a lente, com o motivo. A ficha `docs/metodologia/fii.md` é
atualizada (versão nova, auditoria FICHA) **antes** do código; sem a ficha aprovada, o item de código
não começa. A banda do salto de VP e o que conta como evento "explicado" são da ficha, não do item.

**53 · Identidade dos proventos pelo código CVM (L3).** A identidade do emissor na relação de
proventos da B3 passa a exigir o código CVM da coleta igual ao código CVM do ativo (índice oficial na
data). Cada causa do levantamento (L3, causas C1 a C7) é tratada num item separado, cada um com o
teste vermelho antes (D27) e com a regra da causa escrita no item. A decisão 33 não é afrouxada de uma
vez: o que cada item relaxa vale só para a causa dele, e o resto da decisão 33 continua igual. A C8
(raiz reciclada) não tem caso na sonda; a guarda do C3-03/C3-03b (BUG-3-60) fica como está.

**54 · Ticker que mudou de raiz sem trocar de companhia (L6-A).** Quando o ticker mudou a raiz de
quatro letras e o código CVM e o CNPJ são os mesmos, o ativo é ligado pelo código CVM às coletas e
eventos de proventos já gravados no banco sob a raiz nova. Sem o mesmo código CVM e o mesmo CNPJ no
índice oficial, nada é ligado. Sem coleta nova.

**55 · BPP e DRE individuais sem consolidado (L4).** Quando a companhia não entrega BPP consolidado
no exercício e não tem controladas (provado no BPA individual do mesmo documento), o BPP e a DRE
individuais valem para o modelo do BPP e para as contas da companhia. A proveniência declara
"individual, sem controladas". Sem a prova de ausência de controladas, abstém como hoje. Os pares
das contas individuais entram em `sentinela/data/referencia/contas_cvm.csv`. Os 37 pares da sonda que
têm BPP consolidado e caem no mesmo motivo por documento sem números são do GA2b (F4-H01), não desta
decisão.

## 2. Já aprovadas antes e mantidas

- **Decisão 45 (L1):** conta `f` do FRE para os exercícios de 2010 a 2019 sem Composição do Capital
  na DFP, com a `DT_RECEB` anterior a D e a escala conferida pelo LPA divulgado na DRE; sem conferência,
  abstém. Era o F4-H04 da proposta anterior.
- **L5 (IPCA antes de 12/2016):** aplica a regra existente (DD-39) também ao índice do IPCA usado pelo
  Graham; não é decisão nova.
- **L6-C (companhias deslistadas sem fonte estruturada com data ex) e L7 (IF.data sem calendário de
  publicação):** viram limitação declarada; nenhum item de código.

## 3. Estrutura da fila

- **Bloco 0 — correções do app, antes de tudo.** Os achados críticos e médios da auditoria completa
  que se confirmarem com teste vermelho (1, 3, 5, 6, 7, 9, 2, 8, 14, 15, 17 e a parte confirmada do
  16; o README já descreve a V2), o cache da CVM e do Informe que vence no meio da análise, a gravação
  do instante do clique e do download real na proveniência, e o `AGENTS.md` e o `CLAUDE.md`
  desatualizados. A limpeza (achados 11, 12, 13 e 18) fecha o bloco. Achado que não fica vermelho
  fecha como "não confirmado", com o log, sem código.
- **Bloco 1 — dados, prazo de 2 semanas a partir do início do bloco**, na ordem do levantamento:
  L2 (decisão 52, ficha antes), L3 (decisão 53, uma causa por item), L6-A (decisão 54), L1 (decisão
  45), L5, L4 (decisão 55); no fim, uma sonda para medir o ganho. O que não fechar no prazo vira
  limitação declarada.
- **Bloco 2 — a Fase 4 original** (F4-1 a F4-9 do PLANO) e as heranças F4-H que restarem.

## 4. Regras novas

**R1 · Gate de fase com o app.** O gate de cada fase inclui (a) um teste manual do app pelo Marcos,
com rede real, em uma ação, uma unit e um FII, conferindo os motivos de abstenção, e (b) um teste
[e2e] automatizado do caminho de hoje com o `MarketEngine` real (fontes HTTP simuladas só na borda),
chamando `AnalysisService.analisar(ticker, as_of=agora)`.

**R2 · Auditoria externa por bloco.** A auditoria externa, por uma família diferente da do executor,
roda no fim de cada bloco, não só no fim da fase.

## 5. Regras que se mantêm

- A política de decisão autônoma (`docs/loop/politica-decisao-autonoma.md`).
- A regra 3 da decisão 49: a terceira reprovação de código de um item de auditoria não para o loop; o
  achado vira limitação declarada, com xfail estrito, e a fila segue. Na Fase 4 vale para os itens do
  bloco 0 e para os itens criados por uma auditoria de bloco (R2).
- A regra da decisão 48: achado novo que não seja resultado errado, vazamento de futuro ou perda de
  dado vai para depois (`docs/loop/ideias.md` ou a proposta da fase seguinte), não entra no bloco em
  curso.

## Adendo de 23/11/2026 — decisões do Marcos sobre a proposta

Prevalece sobre o texto acima onde diverge.

- **A1 · Ordem do L2.** A ficha FII 1.4 (decisão 52) é escrita no início do bloco 1 e auditada em
  paralelo; o `[DECISÃO]` da ficha e o código do FII vão para depois do item da decisão 55 (L4).
- **A2 · Faixa do P/VP do FII.** A faixa do `FiiNav` é aposentada: sem alertas de prêmio ou desconto.
  O P/VP continua só como número de contexto descritivo, inclusive quando a lente de rendimento
  abstém.
- **A3 · L6-B.** Autorizada a coleta nova da B3 para os cinco tickers de companhia ativa sem coleta
  (AESB3, CESP6, ENBR3, JBSS3, OIBR3); vira item do bloco 1. A companhia sem relação na B3 vira
  limitação declarada.
- **A4 · Caminhos locais.** O levantamento (`docs/decisoes/levantamento-dados-f4.md`) foi editado só
  para trocar os links locais do autor por caminhos relativos ao repositório. A afirmação original
  de que nenhum arquivo versionado guardava caminho local estava errada (o grep cobria só a home
  do WSL, não o perfil do Windows): os restantes saem no F4-A20 (adendo 2, item 7).
- **A5 · `BRAPI_TOKEN`.** O `.env.example` tem a linha (conferido pelo Marcos); a frase de que ela
  falta sai do `AGENTS.md` e do `CLAUDE.md` no item de documentação do bloco 0.

## Adendo 2 de 23/11/2026 — decisões do Marcos sobre a auditoria DOCUMENTO do Codex

Sobre `docs/loop/auditorias/documento-fase4-codex.md` (rodada 1, "ajustar antes de ativar").
Prevalece sobre o texto acima onde diverge.

1. **Ativação só dos blocos 0 e 1.** O bloco 2 vira uma lista de assuntos; a proposta detalhada
   dele, com aceites e arquivos, é escrita e auditada (DOCUMENTO) no checkpoint do bloco 1.
   **Desvio do ciclo:** a ativação acontece no próprio `v2/fase-4`, sem nova volta pela `main`
   (o ciclo de fase, etapas 2 e 3, previa corrigir a proposta na `main` e criar o branch depois).
2. **Permissões.** A "Fase atual" do `AGENTS.md` é do Marcos e será atualizada por ele na ativação,
   liberando para os blocos 0 e 1: `fii_engine.py` (F4-A01, A07, A07b), `config.py` só em
   `get_taxa_real` (F4-A04), `docs/loop/**` para a operação da fila e `sentinela/methods/**` só com
   ficha aprovada. O F4-A15 não toca na "Fase atual". O F4-D15 vem sempre antes do F4-D16,
   inclusive na regra de prazo.
3. **Ficha antes do código**, cada uma com auditoria FICHA e `[DECISÃO]` do Marcos: F4-A07b (ficha
   FII com o P/VP só descritivo, aprovada junto da 1.4); F4-D12 (Graham e Lynch com o FRE, com a
   regra de escala pelo LPA da DRE); F4-D14 (BPP/DRE individual, com o critério que distingue prova
   de ausência de controladas de falta de evidência no BPA); L3 (aceites apontando para a regra
   escrita de identidade e para a ficha de Bazin/retorno, sem repetir a regra no motor).
4. **Decisão 53, complemento.** O aceite geral do L3 fixa o código CVM do ativo no índice na data,
   preserva as condições não alteradas da decisão 33 e protege contra raiz reciclada (BUG-3-60).
   F4-D04 ganha o retorno de referência pela composição da unit e o caso de código CVM divergente;
   F4-D10 explicita a guarda por código CVM e o corte pelo anúncio; F4-D11 ganha o caso negativo de
   código CVM diferente e a coleta sob a raiz nova. **Exceção ao teste vermelho:** no F4-D07 e no
   F4-D08, se a causa já estiver resolvida por item anterior, o teste pode nascer verde e fica como
   regressão, com o registro no diário.
5. **Correções do achado 5 do Codex, aceitas por inteiro,** mais: F4-A03 com evento próprio
   aprovado em D ou depois; F4-A09/A10 com o cenário do IF.data/Bancos; F4-A11 com booleano e erro
   SQLite (ou adiamento registrado); F4-A12 com teste no texto e no JSON; F4-A19 com proventos no
   plano e, no checkpoint do bloco 0, a criação de um item de regeneração ou a lacuna declarada.
6. **Pacote de decisões só dos blocos 0 e 1,** com opções, recomendação e padrão provisório: a
   regeneração da Qualidade no golden (padrão: só o plano no F4-A19; decide no checkpoint do bloco 0)
   e os parâmetros do L2 (vão na ficha 1.4).
7. **Caminhos pessoais:** item novo no bloco 0 (F4-A20) que remove os caminhos do Windows/WSL do
   autor de todos os arquivos versionados; em `scripts/auditar.py`, o destino vira configurável
   (variável de ambiente com padrão em `outputs/`). Aceite: o grep não acha a pasta do WSL, a home
   nem o perfil do Windows do autor nos arquivos versionados.
8. **R2:** os achados da auditoria do último bloco vão para a fila da fase seguinte; o F4-9
   (arquivamento) fica dentro do bloco 2, que será detalhado depois.

## Adendo de 24/11/2026 — ativação dos blocos 0 e 1

A segunda rodada da auditoria DOCUMENTO do Codex (`docs/loop/auditorias/documento-fase4-codex-2.md`)
aprovou os blocos 0 e 1. O Marcos atualizou a "Fase atual" do `AGENTS.md` com as permissões e
ativou a fila. Prevalece sobre o texto acima onde diverge.

1. **F4-A00a, primeiro item do bloco 0.** O log da aplicação sai da pasta do projeto para
   `~/.local/state/sentinela-b3/` (configurável por variável de ambiente), com rotação por tamanho
   (10 MB × 3); nenhum caminho de log dentro do repositório; teste. O Marcos já moveu os logs
   antigos. O loop não altera as próprias permissões: lista no diário as linhas de negação de
   leitura do log que o Marcos deve acrescentar ao `.claude/settings.json` e ao Codex.
2. **Saída do Jules** (desligado em 31/12/2026): sai da divisão de trabalho no `AGENTS.md` (fora da
   "Fase atual") e no `CLAUDE.md`; a D31 e o F5-1 passam para o Codex. Item `docs:` no bloco 0
   (F4-A15b).
3. **Rodadas de auditoria:** a rodada 1 é completa; da segunda em diante, a auditoria olha só o
   diff, e só bloqueio reabre o item; ressalva vai para `docs/loop/pendencias.md`. Registrada no
   protocolo.
4. **Assuntos do bloco 2, sem item agora:** linha de base de medição de tokens; saída de testes em
   duas camadas; `CLAUDE.md` e `AGENTS.md` enxutos, com regras por pasta; mutação só no diff
   (mutmut 3.8); piloto de sessão nova por item (`claude -p`).

**Exceções autorizadas pelo Marcos em 24/11/2026.** O F4-A00a pode editar em `config.py`
somente o bloco de `logging.basicConfig` e vizinhos (linhas 15 a 22 na ativação). O F4-A11
pode editar `database.py` somente para validar `adicionar_posicao` e tratar erros SQLite em
`remover_posicao`, sem alterar esquema nem dados. O Marcos registrou as duas exceções em
"Fase atual" no `AGENTS.md`; a alteração dele entra no commit do F4-A00a.

## Decisões do Marcos de 26/11/2026 sobre a auditoria FICHA

- **D1 · Continuidade mensal do FII.** Banda inclusiva de ±25% do VP por cota, inclusive com cotas constantes. Aumento de cotas só é aceito como emissão quando o crescimento do PL total é compatível. Calibrar o limiar com os casos reais do L2 no F4-D02. Qualquer redução abstém, inclusive 32 cotas do HGLG11. Discutir de minimis só diante de custo medido na sonda. Predicado e controles na [ficha FII](../metodologia/fii.md).
- **D2 · Defasagem e P/VP.** Cobrir por pregão, com banda inclusiva de ±25% e limite de lacuna explicitado na ficha (zero pregões esperados sem negociação). Validar com eventos reais e março de 2020. Base comprovada permite P/VP de fundo de papel. Base indeterminada abstém o próprio P/VP com motivo específico.
- **D3 · Proventos.** CDAM no complemento pode ser provado pelas componentes da unit com composição documentada e igualdade exata na precisão da DD-06, sem exigir linha UNT. Divergência abstém e as representações entram uma só vez. C4 exige vínculo oficial histórico entre ISIN e código CVM, com controle de raiz reciclada. Para deslistada, provar o código no último pregão e conferir a continuidade desde a entrada. Fontes e oráculos no [F4-D01b](identidade-proventos-4.md).
- **D4 · FRE.** Ligar apenas com referencial de LPA demonstrável ou convergência de todas as classes. A unidade declarada prevalece e a inferência é conferência. Divergência abstém. A conferência de escala é distinta da prova de base acionária. Juntas e aceites na [ficha por ação](../metodologia/por-acao.md).
- **D5 · Individuais.** A exceção da decisão 55, quando aprovada e entregue, prevalece sobre o consolidado exigido na tabela e na matriz bancárias. ROE requer prova de perímetro também na abertura e no exercício. Perda da última controlada no período abstém a lente. Distinguir roteamento de banco de elegibilidade, incluindo a guarda da DVA. Regra e controles na [ficha de bancos](../metodologia/bancos.md).

## Decisões do Marcos de 03/12/2026 sobre as fichas do bloco 1

- **Fichas aprovadas como estão em `c0df8ef`:** F4-D01b (identidade dos proventos), F4-D01c (FRE)
  e F4-D01d (individuais e bancos), depois da auditoria FICHA do Codex (rodada 1) e do Claude no
  chat (rodada 2, sem bloqueador). Os `[DECISÃO]` das três fichas ficam resolvidos; o F4-D04, o
  F4-D12 e o F4-D14 podem começar.
- **Ressalva do F4-D05 (C4).** Antes de codificar o C4, o executor diz se existe no projeto
  resposta histórica do GetDetail da B3 arquivada e datada. Se não existir, o C4 abstém sempre e o
  ganho esperado do item é zero, registrado no diário.
- **F4-C15 aprovado** (auditoria Codex, rodada 4: sem achado).
- **Ficha FII 1.4 ainda não aprovada.** Bloqueio da rodada 4 do Codex
  (`outputs/auditorias/auditoria-fase-4-codex-4-relatorio.md`, fora do git), decidido assim: só
  vale carga COTAHIST com geração anterior a D; as cargas elegíveis são filtradas **antes** de
  montar os pregões; o intervalo termina no último pregão anterior a D (D excluído; dia sem sessão
  não conta); carga posterior a D nunca prova cobertura nem fornece pregão ou fechamento. Aceite
  pelo produtor real em três casos: carga anterior suficiente (passa), carga posterior como única
  prova (abstém) e as duas coexistindo (usa só a anterior). Valem também as ressalvas do mesmo
  relatório: o aceite do F4-D02 na fila se alinha à ficha (teto de +192 enquanto o `k_PL` não for
  aprovado; relatório de abstenções por lacuna) e o do F4-D15 registra o denominador de
  continuidades aceitas, a cobertura da fonte de eventos e a regra que associa a data da
  bonificação à competência, com o zero estrutural sem `k_PL`. A ficha volta ao Codex só pelo
  diff; o loop segue sem esperar e para no F4-A07b.

## Decisões do Marcos de 03/12/2026 sobre a auditoria Codex 5 do bloco 1

Respostas às perguntas da auditoria Codex 5 (`outputs/auditorias/auditoria-fase-4-codex-5-relatorio.md`,
fora do git) sobre o diff `5204a63..504317b`.

- **(a) FII 1.4, último pregão só numa carga inelegível.** Quando só uma carga inelegível
  (geração em D ou depois) mostra o último pregão anterior a D, o caminho histórico abstém por
  cobertura indeterminada, com o motivo do calendário; não encerra o intervalo no último pregão
  provado pela carga elegível. O caso entra no aceite da ficha (§3d, D2 e aceite 1) e no do
  F4-D02, cuja lista de arquivos passa a incluir `sentinela/data/proventos_b3.py` (o produtor
  `calendario_do_banco`). A ficha FII 1.4 continua sem aprovação.
- **(b) C1 e C2 só no caminho histórico nesta fase.** A exceção do complemento vazio (C1, F4-D09)
  e a regra da espécie analisada (C2, F4-D06 a F4-D08) ficam na releitura histórica
  (`proventos_ate` com o código CVM do ativo). A análise de hoje continua com a regra de base e
  vai para o bloco 2.
- **(c) C7 e a DD-90.** A DD-90 exige ao menos um par com data com até T (antes do corte). Um
  par só com data com futura (no corte ou depois) não prova identidade; a coleta cujo único par
  é futuro abstém por "nenhum provento do complemento na relação". O código de hoje (F4-D10) ainda
  aceita o par futuro: a correção entra na fila como F4-C24 (BUG-4-39), depois do F4-C23.
- **(d) C4 e a soma da unit.** Sem resposta histórica do GetDetail arquivada, o C4 abstém
  sempre, com ganho zero, e entra como limitação declarada no F4-D16. A soma das componentes
  (D3) na análise de hoje e a conferência da soma contra a linha UNT no retorno ficam para o
  bloco 2.
- **Correções da auditoria, nesta ordem, um `fix:` por bug com D27, [e2e] pelo produtor real,
  mutação ≥ 80% nas funções tocadas e golden igual** (fila F4-C16 a F4-C23): BUG-4-31 (CDAM só
  pela D3), BUG-4-32 (distribuição de unit completa e sem ambiguidade), BUG-4-33 (código CVM do
  retorno pelo índice em T; antes da correção, medir a queda de cobertura da janela do
  backtest; acima de 30%, `[!]` com os números), BUG-4-34 (composição pelo FCA vigente em T),
  BUG-4-35 (evento de componente pelo código CVM do emissor), BUG-4-38 (espécie analisada sem
  ISIN próprio em coleta válida para outra classe), BUG-4-37 (lote inválido e unidade por
  ação antes da D3) e BUG-4-36 (composição da unit no Bazin histórico).
- **Ressalvas baratas:** raiz reciclada com dois emissores da mesma raiz nos testes do F4-D07,
  D08, D09 e D10 (um `test:`); listas de arquivos da fila alinhadas à entrega (D04, D09, D10)
  e o registro de que o F4-D10 usou fixture sintética da Taesa em vez do recorte do BBDC (um
  `docs:`). Depois, a fila segue no F4-D11 até o F4-D14, com prazo em 10/12/2026.

## Decisões do Marcos de 03/12/2026 sobre a auditoria Codex 6 do bloco 1

Respostas à auditoria Codex 6 (`outputs/auditorias/auditoria-fase-4-codex-6-relatorio.md`, fora
do git) sobre o diff `504317b..6c6cc4a`. As correções entram antes do F4-C25, cada uma como
`fix:` com D27 (regressão xfail estrita no nome indicado pelo relatório), produtor real, mutação
≥ 80% nas funções tocadas, golden igual e revisão (fila F4-C27 a F4-C32).

- **(1) F4-C18 ratificado.** O código CVM do retorno vem do FCA datado: a entrega da referência
  mais nova com o ticker até o último pregão do horizonte, conferida com a entrada. O índice
  oficial montado no corte não é condição do retorno. Os 259 tickers da sonda C3 ausentes do
  índice no corte comparado vão para as pendências do bloco 2 (identificar a causa de cada
  ausência). O teste do BUG-4-33 ganha um CODISI novo entre o último pregão e T: o retorno sai
  calculado com a identidade antiga ou abstém explicitamente sem prova (F4-C27).
- **(2) BUG-4-40 (C19).** Versão mais nova da mesma referência entregue até T sem linhas
  guardadas abstém; a composição nunca recua para a versão superada. A v1 só vale se a v2 chegou
  depois de T. Referência nova que omite o ticker também abstém (F4-C28).
- **(3) BUG-4-41 (C20).** O mesmo evento gravado pelos dois códigos CVM da raiz, nas duas
  ordens, mantém o evento da própria componente (abstenção); o controle com declaração só
  alheia preserva o retorno. A correção é pela chave de deduplicação com o código CVM, com
  migração do banco só depois de backup verificado (política §3). Se a migração não couber
  até 10/12, a saída conservadora é abster quando o mesmo evento estiver gravado por outro
  código da mesma raiz, com a limitação declarada no F4-D16 (F4-C29).
- **(4) BUG-4-42 (C21).** Unit de coleta legada (anterior à migração 011) com componente sem
  ISIN próprio abstém, como na coleta com complemento (F4-C30).
- **(5) BUG-4-43 (C22).** Lote que torna inválida a aritmética da D3 (por exemplo, `1e-100`)
  abstém explicitamente, sem exceção; o controle de R$ 600 por mil ações continua (F4-C31).
- **(6)** O aceite do F4-D02 nomeia os quatro casos de carga do COTAHIST.
- **Sem mudança na decisão (c).** O F4-C24 continua `[!]`. Como a decisão segue vigente e o
  defeito está aberto, a regressão do BUG-4-39 é versionada como xfail estrita (F4-C32,
  `test:`), sem correção.

## Decisões do Marcos de 04/12/2026 sobre a auditoria Codex 7 do bloco 1

Respostas à auditoria Codex 7 (`outputs/auditorias/auditoria-fase-4-codex-7-relatorio.md`, fora
do git) sobre o diff `6c6cc4a..6ae6a20`, com veredito "não pode seguir". As correções entram
antes do F4-D12, cada uma com D27 (regressão xfail estrita), produtor real, mutação ≥ 80% nas
funções tocadas, golden igual e revisão (fila F4-C35 a F4-C39).

- **(1) D11, CODISI de terceiro.** A ligação de raiz nunca dispensa a prova da raiz do CODISI
  que veio do pregão. A regressão do BUG-4-33 (`tests/regressao/test_bug_4_33_*`) passa a
  exigir identidade original demonstrada ou abstenção explícita, mesmo com coleta da companhia
  sob a raiz nova (F4-C35).
- **(2) D11, evento sob o ISIN novo.** Sem vínculo oficial entre os ISINs (vigência e espécie na
  data ex), o retorno abstém explicitamente; nunca descarta o evento em silêncio. Regressão com
  bonificação de 10% sob o ISIN novo dentro da negociação do ticker antigo (F4-C36). Resposta à
  pergunta 1 do relatório.
- **(3) D17, ticker com mais de um CNPJ na referência do FCA.** Erro por ticker, nenhuma chamada
  à B3 e nenhuma gravação, nas duas ordens de leitura (F4-C37). Resposta à pergunta 2.
- **Saída de segurança.** Se (1) e (2) juntos passarem de meio dia de trabalho, a ligação de raiz
  do F4-D11 é desligada (volta ao comportamento anterior, com os testes do BUG-4-33 verdes) e o
  D11 é declarado como limitação no F4-D16, com registro no diário.
- **(4)** O ganho do F4-D11 é de janelas distintas (59, 57 e 55 em 12, 24 e 36 meses), não de
  linhas por lente; diário e fila corrigidos neste registro. A medição do que passa de abstenção
  a valor fica no F4-D15.
- **(5)** Proveniência em raiz reciclada (fonte, hash e código CVM da coleta escolhida, nas duas
  ordens de gravação) entra como `fix:` se couber no dia (F4-C38); senão, pendência do bloco 2.
- **(6)** Teste integrado provando que duas declarações da migração 013 geram um único fator no
  consumidor de fatores (F4-C39, `test:`).
- **F4-C24 pela opção (b):** a DD-90 com corte exige um par com data com até T só quando o
  complemento tem algum provento com data com até T; quando o complemento inteiro é posterior a
  T (sem fluxo conhecido até T para comparar), vale a regra vigente.
- As demais ressalvas do relatório vão para as pendências do bloco 2.

## Decisões do Marcos de 04/12/2026 sobre a auditoria Codex 8 (até `edcc7b6`)

Relatório em `outputs/auditorias/auditoria-fase-4-codex-8-relatorio.md` (fora do git). Correções
antes do F4-D12b, cada uma com D27 (regressão xfail estrita), mutação ≥ 80%, golden igual,
revisão e commit:

- **(a) BUG-4-50 (F4-C40).** Na seleção do FRE, ID do documento ou versão ausente abstém,
  inclusive quando as duas fontes omitem o mesmo campo.
- **(b) BUG-4-51 (F4-C41).** Quantidade `f` fora da faixa aritmética (por exemplo `1e309` e
  `1e306`, com lucro de R$ 4 milhões e LPA de R$ 2) abstém explicitamente, sem quantidade e sem
  exceção.
- **(c) BUG-4-49 (F4-C42).** No retorno, evento exclusivamente de outro emissor da mesma raiz
  (pelo `cd_cvm`/`cd_cvms`) preserva o retorno do controle sem evento; a declaração da própria
  companhia sob o ISIN novo sem vínculo oficial continua abstendo.
- Pendências: a proveniência completa do FRE (coleta, SHA-256 e linhas documentais de LPA) é
  aceite do F4-D12c; a normalização de código CVM com zero à esquerda vai para o bloco 2.

## Decisões do Marcos de 04/12/2026 sobre a auditoria Codex 9 (até `a12bf77`)

- **Bloqueio no F4-C42 (BUG-4-49), corrigido no F4-C43 antes do F4-D12b.** O retorno só ignora o
  evento quando a exclusividade do declarante alheio está demonstrada: `cd_cvm`/`cd_cvms`
  presentes e todos de outro emissor. Declarante ausente, vazio, ambíguo ou misto abstém.
- **Regra para auditorias futuras.** Um novo achado da família "evento em raiz reciclada" vira
  limitação declarada no F4-D16 (regra 3 da decisão 49), sem nova rodada de correção.
- As ressalvas do relatório vão para `pendencias.md`.

## Decisão do Marcos de 04/12/2026 sobre o `[!]` do F4-C24

- **Opção (ii)** ("par conhecido até T", nas palavras do Marcos; a leitura "conhecido até T" da
  pergunta em `pendencias.md`, que coincide com a regra vigente). O "conhecido até T" vale para
  o provento do complemento que dispara a exigência, não para o próprio par: com corte, todo
  provento do complemento conhecido até T (data com e aprovação antes do corte) precisa de par
  na relação, senão abstém ("ausente da relação"); o anunciado no corte ou depois fica fora da
  prova. Sem nenhum provento conhecido até T, vale a DD-90 vigente, e um par futuro prova,
  mesmo anunciado depois de T. Substitui a decisão (c) de 03/12 e a opção (b) da manhã de 04/12.
- O BUG-3-61 e o seu teste protegido ficam intactos. A regressão do BUG-4-39 é regravada para
  essa leitura, só com casos verdes, sem código novo; o F4-C24 fecha.

## Decisões do Marcos de 04/12/2026 (noite) sobre o `[!]` do F4-D12c e a DD-105

- **F4-D12c pela leitura (i).** O critério da metade do F4-D12 conta só as companhias com DRE
  consolidada na DFP de 2010 a 2019: 370 de 553 passam (66,9%), e a ligação do FRE fica. A sonda
  do F4-D15 refaz a conta com as duas populações (553 consolidadas e 969 com qualquer DRE) depois
  do F4-D14.
- **DD-105 ratificada** (extensão da referência no F4-C40: CNPJ, referência e versão na junta).
- A auditoria Codex 10 (`outputs/auditorias/auditoria-fase-4-codex-10-relatorio.md`) deu "pode
  seguir com ressalvas"; as ressalvas vão para `pendencias.md`, sem nova rodada de correção.

## Decisões do Marcos de 05/12/2026 sobre a DD-106 e a auditoria Codex 11

- **DD-106 ratificada, com limitação declarada no F4-D16.** A continuidade no exercício (D5) é
  provada pelos dois saldos zerados da mesma DFP: o fechamento e o comparativo de abertura. Dois
  saldos zerados não excluem um controle que comece e termine dentro do exercício. Nesse caso, a
  ausência do consolidado seria defeito de entrega (CPC 36, item 20 e B88), e não ausência de
  controle. O F4-D16 declara esse limite.
- **Abertura sem BPA comparativo continua abstendo.** A sonda do F4-D15 mede quantos casos teriam
  BPA da DFP anterior, do mesmo CNPJ e na data exata (a segunda fonte da junta D16).
- **Correções da auditoria Codex 11** (`outputs/auditorias/auditoria-fase-4-codex-11-relatorio.md`,
  "não pode seguir"). Cada uma com D27 (regressão em xfail estrito), produtor real, mutação ≥ 80%,
  golden igual, revisão e commit:
  - **BUG-4-54 (F4-C45):** com DRE individual e FRE só consolidado, o exercício conserva o LPA
    divulgado e abstém ações e VPA. O FRE individual compatível passa pelas demais guardas, e a
    combinação consolidada válida continua passando.
  - **BUG-4-55 (F4-C46):** a prova de abertura exige o BPA com `DT_FIM_EXERC` igual ao fim do
    exercício anterior (31/12/2023 para a DFP de 31/12/2024). Com a data errada, lucro e PL de
    fechamento ficam e o ROE abstém; com a data certa, o ROE é liberado.
- As ressalvas do relatório vão para o F4-D16 em `pendencias.md`: evidência da abertura na junta
  D16, data de evidência × data de publicação do IPCA, cobertura por companhia × janelas e lista
  de arquivos do F4-D14.
- **Depois das correções,** o loop para no `[DECISÃO]` da ficha FII 1.4, salvo aprovação escrita
  nesta sessão.

## Aprovação escrita do Marcos de 05/12/2026 — ficha FII 1.4

- **Ficha FII 1.4 aprovada** (`docs/metodologia/fii.md` §3d, texto do `31bd28c`), depois das
  auditorias FICHA do Codex e do Claude chat. O acréscimo posterior do `1b9c879` registra a
  decisão do Marcos de 03/12/2026 (auditoria Codex 5: o último pregão visto só pela carga
  inelegível abstém por cobertura indeterminada). Ele é mais restritivo e segue valendo junto com
  o texto aprovado.
- **Parâmetros do P2:**
  1. Banda de VP inclusiva de ±25%, também com cotas constantes. Qualquer redução de cotas
     abstém.
  2. Emissão (q > 0) abstém até o Marcos aprovar por escrito um valor de k_PL, tirado da
     calibração do F4-D02.
  3. Defasagem coberta por pregão, com o calendário cortado nas cargas geradas antes de D.
     Tolerância zero de pregões sem negociação como padrão inicial. Banda de preço de ±25%.
- **P/VP** só descritivo, com abstenção própria quando a base é indeterminada.
- **Limite conhecido:** bonificação com PL crescente no histórico; o F4-D15 mede.
- **Entregas do F4-D02 para decisão do Marcos:**
  - calibração do k_PL: valores de p e q nas emissões e reorganizações reais do L2, e erros por
    limiar;
  - relatório da tolerância de pregões.

  Os dois números são do Marcos.
- **Ordem:** F4-A07b, F4-D02, F4-D03, F4-D15 e F4-D16. Prazo: 10/12/2026. O que não fechar vira
  `[!]` "prazo do bloco 1".

## Decisões do Marcos de 05/12/2026 (noite) sobre o relatório do F4-D02c

1. **Corte das cargas do COTAHIST, opção (c).** A linha de um pregão anterior a D vale mesmo quando vem de um arquivo anual gerado depois de D.
   - **Por quê:** o fechamento do pregão é publicado pela B3 no próprio dia (decisão 40, publicação da fonte).
   - **Como fica:** a publicação da linha é a data do pregão, e o hash do arquivo entra na proveniência.
   - **Limite declarado no F4-D16:** o arquivo anual pode trazer correções posteriores ao pregão.
   - **Substitui** a decisão de 03/12/2026 sobre o corte por geração (auditorias Codex 4, 5 e 6).
2. **k_PL = 0,5.**
3. **De minimis de cotas:** variação relativa de cotas abaixo de 1e-6 conta como cotas constantes, nos dois sentidos.
4. **Banda de preço de ±25%:** mantida.
5. **Tolerância de pregões:** continua zero até a sonda com a regra (1) medir o custo.
6. **DD-107** (divisão do F4-D02 em a, b e c) ratificada.

Ordem dada: as regressões D27 de (1) a (3) como xfail estritas e o rascunho do F4-D16 enquanto a sonda do F4-D15 (PID 143845) roda; a implementação no F4-D02 só depois que ela terminar, e então a parte de FII da sonda de novo antes de fechar o F4-D15 e o F4-D16.

## Decisão do Marcos de 06/12/2026 sobre o `[!]` do F4-A07c

**Opção (b).** A regra do aceite 2 da ficha FII 1.4 vale só no caminho histórico (`MotorHistorico`), com o golden igual:
- a competência e a idade do VP ficam visíveis;
- o próprio P/VP abstém quando o VP é inválido, ausente, tem mais de três meses civis ou tem base indeterminada.

O caminho de hoje fica como está nesta fase:
- **Declarado no F4-D16:** o P/VP de hoje ainda pode vir de fonte sem VP datado.
- **Bloco 2:** entra o item "aplicar o aceite 2 da ficha FII 1.4 à análise de hoje (com predicado do golden)".
- **Ordem:** o F4-A07c volta de `[!]` para `[ ]` e é feito pelas regras de sempre (D27, mutação ≥ 80%, revisão e commit), depois do F4-D15 e do F4-D16, que já estão em andamento.

## Decisões do Marcos de 07/12/2026 sobre a ficha do fechamento (F4-2a)

Ficha em [`docs/metodologia/fechamento.md`](../metodologia/fechamento.md), seção 8.

1. **Cadência e janela aprovadas** como nas seções 2 e 3 da ficha, com dois ajustes:
   - (a) os eventos de cota de FII (B3) e o IF.data continuam sem carga no banco nesta fase. A carga nova vai para a Fase 5, e o motor histórico segue abstendo com `MOTIVO_FONTE_CORRENTE`;
   - (b) efeito no gate: execução atrasada no mesmo dia conta normalmente. Um pregão da B3 sem nenhum fechamento (estado `nao_executado`) interrompe a sequência de 10 pregões e reinicia a contagem.

   Sem retroativo automático, como proposto.
2. **Saúde, estado, incidentes** e os três níveis de escalonamento aprovados como na seção 4.
3. **Histerese: opção (b) mais o E5.** Na Fase 4 entram E1, E2, E3, E5 e E6; o E4 vai para a Fase 5. Persistência de 2 fechamentos, 0,25 pp no Bazin e 1 pp de saída na concentração aprovados.

Ordem dada: F4-H09a (com `fii_engine.py` autorizado só para a Selic do contexto), F4-10, F4-2 e os demais itens do nível A, sem novas paradas até o próximo `[!]`, o checkpoint ou o limite de uso.

## Decisões do Marcos de 08/12/2026 sobre o `[!]` do F4-2 e o agendamento

1. **F4-2: exceção registrada à regra de três reprovações.** Uma 4ª rodada de revisão, limitada aos achados da revisão 3, por ser o item central do gate. Correções com D27:
   - (a) fontes de cadência semanal ou mensal esperam a última segunda ou o último dia 1º, testado em dois dias seguidos;
   - (b) COTAHIST na virada do mês: a falha que deixa o último pregão do mês anterior fora do banco vira incidente, e a coleta seguinte busca o mês anterior incompleto;
   - (c) erro de banco na análise conta como falha (incidente), nunca como abstenção;
   - (d) fechamento com `--sem-coleta` não conta no gate.

   Achado novo fora desses pontos na 4ª rodada: só bloqueador reabre; ressalva vai para `docs/loop/pendencias.md`.
2. **Pontos do diário do F4-2:**
   - (a) `falhou` e `iniciado` interrompem o gate: confirmado;
   - (b) a cadência usa os feriados da B3 da DD-109 (`proventos_b3._feriados_do_listado`), sem tratar o dia seguinte a feriado como atraso;
   - (c) ANBIMA: tenta no dia 1º e, se falhar, todo dia até conseguir no mês;
   - (d) IPCA diário com 7 dias de tolerância: aceito;
   - (e) falha dentro da tolerância é aviso: confirmado.
3. **F4-3 autorizado.** Depois do commit do F4-2 e de um fechamento manual completo pela CLI sem falha, registrar a tarefa no Agendador do Windows (via `wsl.exe`), diária às 06h00, «executar assim que possível após horário perdido», sem execução simultânea; documentar em `docs/operacao.md` e mostrar o comando exato ao Marcos antes de registrar.

Ordem dada: F4-2 (4ª rodada e commit), F4-3, F4-5, F4-6. Parar no próximo `[!]`, antes do limite de uso (com passagem) ou quando o piloto estiver pronto para ligar.

## Decisões do Marcos de 08/12/2026 sobre o `[!]` do F4-3

1. **Correções autorizadas**, cada uma como item `fix:` com D27, mutação ≥ 80% (isolada com `setsid` e `--max-children 2`), golden igual, revisão e commit:
   - **BUG-4-68:** em `sentinela/cli.py`, dividir entre os ativos as remontagens dos ZIPs da CVM, como faz o backtest;
   - **BUG-4-69:** em `fechamento.py`, baixar no mês corrente os COTAHIST **diários** publicados até D; o mensal fica só para meses fechados. Corrigir também a tabela da §2 de `docs/metodologia/fechamento.md` sobre o COTAHIST.
2. **Duração.** Depois das duas correções, rodar um fechamento manual completo no banco real, com backup verificado antes em `/mnt/e`, e medir a duração total.
   - Até 3 h: a janela passa a ser das 06h00 às 10h00 (antes da abertura do pregão), com registro.
   - Acima de 3 h: parar com `[!]`, mostrar a medição e o uso de memória e propor a análise em dois processos paralelos.
   - A análise incremental fica para a Fase 5.
3. **Desvio registrado:** a primeira revisão do registro do `[!]` do F4-3 leu o log do fechamento.
4. **Trava de 08/12.** Antes do fechamento manual, conferir se a trava de 08/12 (estado `iniciado`) já expirou. A linha do estado não é apagada.

Se o fechamento manual terminar limpo e dentro de 3 h: reabrir o F4-3, aplicar o `stash@{0}`, mostrar ao Marcos o comando `Register-ScheduledTask` exato (às 06h00) e parar para ele autorizar o registro.

### Aplicação da decisão 2 (08/12/2026, executor claude-code)

- **Medição:** fechamento manual pela CLI no banco real, depois do F4-3a e do F4-3b (commit `ed1e77e`), com backup verificado antes em `/mnt/e/sentinela-backups/2026-12-08-f4-3-medida/`. Duração total de **2:58:33** (12h57 às 15h56, `/usr/bin/time -v`), pico de memória residente de 5,8 GB, um núcleo a 99%, 762 ativos analisados e nenhuma falha de análise.
- **Janela:** pela regra «até 3 h», a janela passa a ser **das 06h00 às 10h00**. A §3 de `docs/metodologia/fechamento.md` foi atualizada.
- **Ressalvas da medição:**
  - a folga sobre as 3 h é de 1 min 27 s;
  - DFP, ITR, FRE, FCA e o Informe de FII não foram baixados de novo, porque a execução interrompida da manhã já os tinha baixado em D. Uma execução às 06h00 faz esses downloads; o tempo deles não foi medido.
- **Execução não limpa:** o estado final de 08/12 é `concluido_com_falhas`.
  - A fonte `cdi` (SGS 12, tolerância de 1 dia útil) ficou atrasada: a coleta das 12h57 trouxe dados só até 04/12, para 07/12 esperado. Às 16h o SGS já devolvia 07/12. Se o SGS publica o CDI de D−1 só depois das 06h00, o fechamento das 06h00 terminaria `concluido_com_falhas` todos os dias. A hora de publicação não foi verificada.
  - Os 19 incidentes de divergência abertos (8 ativos) vêm da execução interrompida da manhã, que analisou com preços até 30/11. Agora há preços até 07/12.
- Por isso o F4-3 **não foi reaberto** e o `stash@{0}` segue guardado: a condição «limpo» da decisão não foi cumprida.

## Decisões do Marcos de 08/12/2026 (tarde) sobre o fechamento medido

1. **CDI (SGS 12):** tolerância de 2 dias úteis só para o CDI (1 dia útil de atraso é normal; acima de 2, incidente). O F4-6 confere o horário real de publicação do BCB e propõe ajuste com evidência, se preciso. Implementação com D27, mutação isolada (`setsid`, `--max-children 2`), revisão e commit: item F4-3c.
2. **Duração:** o critério é terminar antes das 10h00. Até 3h45 de duração total segue como está; acima disso, em fechamento real, abrir item para a análise em dois processos paralelos (com a memória medida). Fica registrado que os downloads da CVM não entraram na medição de 2:58:33.
3. **Divergências de 08/12:** as 19 divergências vêm da execução interrompida com preços até 30/11; registradas como explicadas, sem bug.

Depois do F4-3c: novo fechamento manual limpo, com backup verificado antes em `/mnt/e`. Se terminar `concluido`, reabrir o F4-3, aplicar o `stash@{0}`, mostrar ao Marcos o comando `Register-ScheduledTask` exato das 06h00 e parar para ele autorizar.

**Errata (executor, F4-3c):** a seção «Aplicação da decisão 2» atribuiu o `concluido_com_falhas` de 08/12 ao CDI. Isso estava errado. O CDI teve atraso 1 com tolerância 1, que é aviso pela §4 da ficha. As únicas ocorrências que tiraram o fechamento de `concluido` foram as 19 divergências. A decisão 1 acima vale como regra própria.

## Decisões do Marcos de 09/12/2026 sobre o registro da tarefa

1. **Registro autorizado** exatamente como mostrado: `\Sentinela\Fechamento diario`, diário às 06h00, logon `Interactive`. Conferir com `Get-ScheduledTask` e `Get-ScheduledTaskInfo` e fazer a prova de atraso e de falha do aceite; depois gate, revisão e commit do F4-3.
2. **`docs/operacao.md`** documenta como desativar (`Disable-ScheduledTask`) e remover (`Unregister-ScheduledTask`) a tarefa.
3. **Ensaio:** as execuções diárias antes do início oficial do piloto são ensaio e não contam no gate. A contagem só começa depois de concluídos o F4-5 e o F4-6, com a versão estabilizada.
4. **Ordem:** F4-5, F4-6 e F4-4, parando antes do limite de uso, com passagem.

## Decisões do Marcos de 09/12/2026 sobre o `[!]` do F4-5

1. **Backup (F4-5): opção (2) com (3).**
   - **Agendamento:** tarefa própria no Agendador às 10h00. Ela só roda se o fechamento do dia estiver `concluido`; senão, registra aviso no estado, sem backup.
   - **Diário leve:** snapshot consistente, manifesto e checksum em `/mnt/e/sentinela-backups/`.
   - **Restauração completa de teste:** semanal, aos domingos.
   - **Retenção:** os 3 backups verificados mais recentes.
   - **Falha:** a falha do backup é incidente de nível Bloqueio, como na ficha.
   - Reabrir o F4-5 com esse desenho, mostrar ao Marcos o comando `Register-ScheduledTask` da tarefa de backup e parar para ele autorizar.
2. **F4-6, F4-4 e F4-7 liberados** para execução, na ordem que o `fila.py` permitir, independentemente do F4-5.

**Escolhas do executor no desenho** (técnicas, classe 4 da política; revisáveis no checkpoint):
- O estado do backup de cada dia fica num arquivo local, `outputs/backup/<D>.json`, e não no banco. Assim a cópia não contém o próprio estado e não há migração do banco, que a política só permite depois de backup verificado.
- O snapshot é gravado primeiro no disco local do WSL e depois copiado para `/mnt/e`, com o SHA-256 conferido nos dois lados.
- O manifesto é o último arquivo gravado e marca o backup verificado.
- A retenção só apaga pastas criadas pelo próprio backup diário, em `/mnt/e/sentinela-backups/diario/`, que têm manifesto. Os backups manuais das outras pastas não são tocados.
- No fechamento seguinte, o backup que falhou vira Bloqueio. O backup ausente para um dia `concluido` (tarefa que não rodou) vira aviso.
- Revisões 1 e 2 do F4-5, a confirmar no checkpoint:
  - **Bloqueio sem tirar D de `concluido`:** o Bloqueio do backup anterior aparece no digest e dá saída 2, mas não tira o fechamento de D de `concluido`. Senão o backup de D não rodaria e o Bloqueio se repetiria sem saída. O dia com esse Bloqueio conta no gate pelo `no_prazo`; o F4-9 pode decidir que não conte.
  - **Bloqueio repetido:** enquanto não houver dia `concluido` depois do backup que falhou, o Bloqueio se repete a cada fechamento.
  - **Dispensado às 10h00:** o backup dispensado (`nao_executado`) num dia que depois ficou `concluido` vira aviso.
  - **Backups simultâneos:** a trava `fcntl` em `outputs/backup/.trava` faz o segundo sair com 3, sem tocar em nada. Um backup já verificado nunca é sobrescrito.
  - **Pasta local:** o snapshot e a restauração ficam na pasta local (`--local`, padrão `~/.cache/sentinela-backup`); uma pasta no `/tmp` faz o backup falhar (DD-46).

## Decisões do Marcos de 09/12/2026 (manhã), depois do `[!]` do F4-5

1. **F4-5, 4ª rodada (exceção registrada):** limitada aos achados da 3ª revisão:
   - (a) a pasta proibida do snapshot vira constante, e os testes a apontam para uma pasta deles, porque o CI roda sem `TMPDIR` próprio;
   - (b) teste do banco sem a tabela do fechamento;
   - (c) estado de backup desconhecido vira Bloqueio;
   - (d) a cópia nunca apaga destino preexistente quando a falha é na origem;
   - (e) a restauração de teste nunca abre a cópia verificada em `/mnt/e` em modo de escrita;
   - (f) a trava contra dois backups cobre a pasta de destino.

   Achado novo fora disso: só bloqueador reabre. Depois, mostrar o comando `Register-ScheduledTask` da tarefa das 10h00 e parar para autorização.
2. **Desenho confirmado:**
   - o backup que falha gera Bloqueio no fechamento seguinte sem tirar o dia de `concluido` (falha visível; o dia conta no gate);
   - o Bloqueio se repete até um dia `concluido` com backup verificado;
   - o segundo backup simultâneo sai com código 3, sem tocar em nada;
   - o snapshot fica em `~/.cache/sentinela-backup`.
3. **`stash@{1}` (wip F4-3):** conferir contra o `4616cb9` e descartar se não houver diferença relevante.
4. **Depois do registro da tarefa de backup:** seguir com F4-6, F4-4 e F4-7, que estão liberados.

## Decisões do Marcos de 09/12/2026 — R2 do bloco 2

1. O piloto começa no primeiro fechamento automático após o commit que fechar
   as correções e a reauditoria da R2. A data desse fechamento e o hash da versão
   executada ficam em registro versionado. O gate conta somente a partir desse
   registro.
2. As séries de risco de FII seguem abstendo até a Fase 5.
3. O contexto histórico da Selic aceita a série do banco apenas para datas
   estritamente anteriores a D.
4. O corte macro segue a publicação de cada série. No Tesouro, a data-base X
   é elegível se a publicação, às 07h21 do dia útil seguinte, for anterior a D.
   Para CDI e demais séries SGS, valem as regras medidas no F4-6. A hora de
   coleta não determina a elegibilidade.
5. Se uma tentativa de rede falhar e a fonte servir o cache, o estado da fonte
   é falha. A cobertura usa a data real do dado.
6. A tolerância do índice de referência é de 8 dias.

## Decisões do Marcos de 16/12/2026 — operação antes do piloto

- **D1 · Proventos.** Fila rotativa pelo código CVM do emissor. Cada fechamento
  atende primeiro a watchlist diária, depois emissores do universo nunca
  confirmados e, em seguida, os de confirmação mais antiga. A virada da semana
  preserva o progresso. A migração reaproveita os checkpoints e confirmações
  dos ciclos de 07/12 e 14/12. O universo conserva o orçamento por execução
  de 300 requisições e 900 segundos e a parada após três `ReadTimeout`
  consecutivos no cadastro da B3. Com confirmação de até 14 dias, a saúde é
  `ok` para cobertura de pelo menos 90%, `atrasada` com aviso de 75% a menos de
  90% e incidente abaixo de 75%. Falhas de transporte emitem aviso quando a
  cobertura atinge 75%. A análise de D só utiliza coletas anteriores a D.
- **D2 · Backup.** São elegíveis os fechamentos terminados em `concluido` ou
  `concluido_com_falhas`. Um fechamento em andamento ou um dia sem fechamento
  elegível não produz cópia. Continuam valendo a verificação, a retenção de
  três cópias e o bloqueio se o backup falhar.
- **D3 · Órfão.** No início do fechamento, uma linha anterior em `iniciado` com
  trava vencida e sem processo vivo passa a `interrompido`, com um incidente
  único. O dia interrompido quebra o gate. A regularização histórica permite
  concluir o fechamento atual. O retroativo manual permanece disponível.
- **D4 · Piloto.** A primeira conclusão automática `concluido` após o novo
  aceite independente inicia a elegibilidade. A versão executada deve ser o
  próprio SHA do aceite ou descendente. O registro oficial e os agendamentos
  ficam preservados durante a implementação e a validação isolada. A migração
  de produção exige aceite e cópia independente verificada em `/mnt/e`.

## Aceite independente de 16/12/2026 — operação do piloto

Aceite independente de 016dcc2..f2e34c6 (D1 fila rotativa, D2 backup em estado final, D3 órfão interrompido, trava em arquivo separado, ordem por última tentativa), pelo Claude chat em 16/12/2026, sem bloqueio.

O commit deste registro é o novo aceite do piloto pela D4.

## Decisões do Marcos de 17/12/2026 — bloqueios operacionais do piloto

- **Proventos.** Os timeouts das 08h são de horário, do lado da B3. O diagnóstico das 14h47
  (`curl -4` ao `GetDetail` do código CVM 20494 com HTTP 200 em 0,30 s; `curl -6` sem resolver,
  por falta de registro AAAA) afasta IPv6 e a rede do WSL, e o cliente não força IPv4. A
  correção é uma coleta separada do fechamento, só da fila, às 14h00 e às 20h00, com o mesmo
  orçamento, corte de timeouts e checkpoints. O corte ponto-no-tempo não muda.
- **Backup.** Deixa de ter horário fixo: o lançador do fechamento chama o backup assim que o
  fechamento termina em estado apto. A tarefa das 12h00 fica como repescagem, sem duplicar o
  backup do mesmo dia.
- **Autorizações do fim do dia.** Registrar a tarefa «Coleta de proventos» às 14h00 e 20h00,
  ampliar para 9 h o limite da tarefa «Fechamento diario» e dar baixa nos 54 incidentes da
  [proposta](../loop/auditorias/proposta-baixa-incidentes-2026-12-17.md). As 19 divergências que
  envolvem 08/12 ficam abertas.
- **D5 · Saúde dos proventos por resposta definitiva.** A saúde de `proventos_universo` mede
  respostas definitivas recentes, não só confirmações. Conta na cobertura de 14 dias o emissor com
  confirmação ou com rejeição definitiva gravada (a B3 respondeu e a guarda concluiu identidade
  não comprovada ou cadastro incompleto), com o motivo e a data em `proventos_fila`. Timeout, erro
  de rede e erro HTTP não contam. A análise não muda: emissor rejeitado segue sem proventos, e a
  lente abstém com o motivo. O rejeitado volta ao fim da fila, pela última tentativa, e é
  reconsultado normalmente. O digest e a saúde mostram confirmados e rejeitados separadamente.
  Faixas de 75% e 90% inalteradas. Detalhes de aplicação na ficha do fechamento, §11.

## Decisões do Marcos de 17/12/2026 (noite) — auditoria Codex 14

Correções dos bloqueios e das ressalvas da auditoria Codex 14 sobre `ed6c702..e727f9d`, cada
uma num item `fix:` próprio, com regressão (F4-P10 em diante):

- **Backup (BUG-4-102).** A repescagem nunca grava `nao_executado` enquanto o fechamento de D
  estiver `iniciado`: sai sem registrar estado e deixa a cópia para o backup encadeado. O
  encadeado, ao encontrar a trava ocupada, espera até 20 min em vez de sair com 3.
- **Leiaute estrito (BUG-4-103).** O formato é validado de modo estrito antes de classificar
  uma recusa como rejeição: `issuingCompany` que não é texto, espécie vazia e lista de ISINs com
  qualquer item fora do leiaute são falha de coleta com motivo, sem rejeição gravada e sem
  contribuição à cobertura.
- **Leiaute sempre checado (BUG-4-104).** O sinal de leiaute do provedor é checado sempre,
  também com par válido: linha com data ilegível ou valor não finito na mesma resposta é falha
  de coleta, sem confirmação, sem rejeição e sem coleta elegível.
- **Ressalvas, com o mesmo rito, cada uma no seu item.** (a) A CLI de coleta deve obter a trava
  antes de abrir ou migrar o banco padrão e, com ela ocupada, sair com 3 sem abri-lo (F4-P13,
  BUG-4-105). (b) Índice com JSON válido e estrutura inválida deve sair com 2 e resumo, sem
  consultar a B3 (F4-P14, BUG-4-106). (c) Resposta definitiva de emissor da watchlist fora do universo deve sair com
  0, sem mudar o denominador (F4-P15, BUG-4-107). (d) A proposta de baixa dos incidentes deve datar o «JSONL intacto»
  como estado da proposta (F4-P16).
- **D6 · Aviso de rejeição em massa.** Aviso de saúde quando mais de 80% das respostas
  definitivas de uma rodada forem rejeições, sem mudar o cálculo da D5. Aplicação na ficha do
  fechamento, §12 (F4-P17).
- **D7 · Janela de cobertura.** Mantida em «até 14 dias de idade»: D−14 entra, D−15 sai.
- **D8 · Início do piloto.** O início do piloto é o primeiro fechamento automático `concluido`
  com SHA igual ou descendente do novo aceite que virá da correção da auditoria Codex 14 (F4-P10
  em diante). Os concluídos anteriores são ensaio.

## Decisões do Marcos de 18/12/2026 — auditoria Codex 15

- **Bloqueio (F4-P18, BUG-4-108).** A conferência do leiaute de todos os campos do cadastro
  (nome de pregão, emissor, código CVM e ISINs) roda antes de qualquer rejeição antecipada.
  Cadastro incompleto e malformado ao mesmo tempo é falha de coleta com o motivo de leiaute, sem
  rejeição gravada e sem contribuição à cobertura. O cadastro inteiro vazio (`{}`) segue
  rejeição legítima.
  - **Decidido pelo Marcos em 18/12/2026 (controle):** o controle de rejeição legítima é o
    cadastro inteiro vazio `{}`; `otherCodes: {}` num cadastro completo é falha de leiaute
    (BUG-4-103). A leitura do executor, antes pendente, ficou confirmada.
  - **Decidido pelo Marcos em 18/12/2026 (espécie):** a espécie fica fora da conferência
    antecipada porque vem na relação, e não no cadastro; segue conferida depois, com as datas e
    os valores da relação, como desde o BUG-4-103 e o BUG-4-104. Sem nome de pregão, a relação
    nem é consultada.
- **Ciclo semanal legado fora do escopo (F4-P19).** `proventos_semanais.Ciclo`, inclusive
  `Ciclo.watchlist` e `Ciclo.coletar`, sai do escopo: a coleta de proventos é só a `Fila`. A
  busca de 18/12/2026 não achou chamador de produção, CLI, script ou lançador; a única
  referência era o parâmetro opcional `ciclo_proventos` de `fechamento.fontes_padrao`, que a CLI
  nunca passava. O código saiu num refactor, com o parâmetro e o campo
  `Fonte.ultima_coleta_persistida`, que só o ciclo preenchia. A ressalva do BUG-4-109 (a
  watchlist do ciclo gravava leiaute inválido) cai com ele. As tabelas antigas do banco
  (`proventos_ciclos`, `proventos_ciclo_emissores`) não são tocadas; os testes de migração
  geram as mesmas linhas legadas sem o `Ciclo`.
- **Novo aceite do piloto (D8).** Aceite independente de e727f9d..81a040a (correções das auditorias Codex 14, 15 e 16: backup sem disputa, leiaute estrito, BUG-4-108, retirada do Ciclo legado, D6 a D8), pela auditoria Codex 16 de 18/12/2026, com ressalvas. O commit deste registro (F4-P21) é o aceite da D8:
  o piloto começa no primeiro fechamento automático `concluido` com SHA igual ou descendente
  dele; os concluídos anteriores são ensaio. As ressalvas da auditoria Codex 16 vão para
  `docs/loop/pendencias.md`, sem nova rodada de correção. `piloto-bloco2.json` fica com o
  Marcos.

## Decisões do Marcos de 18/12/2026 — coleta de proventos pelo diagnóstico do dia

Diagnóstico de 18/12/2026, só leitura e uma consulta ao vivo por endpoint: o
`GetListedSupplementCompany` estoura os 30 s a qualquer hora (às 08h00, 14h00, 16h00 e
20h00), enquanto o `GetDetail` e o `GetListedCashDividends` respondem em menos de 6 s. O corte
de três timeouts só contava o `GetDetail`, que respondia e zerava o contador; cada emissor
gastava cerca de 36 s, e a rodada acabava pelo prazo de 900 s com 72 a 77 requisições e quase
nenhuma confirmação (0 às 08h00 de 18/12 e às 20h00 de 17/12; 6 às 14h00 de 18/12).

- **D9 · Timeout de leitura por endpoint.** `GetDetail` e `GetListedCashDividends`: 30 s.
  `GetListedSupplementCompany`: 120 s.
- **D10 · Corte por endpoint.** Três `ReadTimeout` consecutivos do mesmo endpoint encerram a
  rodada. Vale para os três endpoints; o sucesso de um endpoint zera só o contador dele.
- **D11 · Orçamento.** As coletas separadas (14h00 e 20h00) têm 1500 s e 300 requisições; o
  fechamento mantém 900 s. O limite da tarefa `\Sentinela\Coleta de proventos` no Agendador
  passa a 40 min, alterado só com a autorização do Marcos (o executor mostra o comando e para).
- **D12 · Registro por requisição.** Cada rodada grava em `<banco>.proventos.rodadas`, por
  requisição, o endpoint, o emissor, a duração e o resultado (sucesso, timeout, HTTP, leiaute),
  para diagnóstico.
- **D13 · Complemento sem proventos.** A rejeição por «complemento sem proventos para
  conferir» só é definitiva quando o complemento respondeu completo e dentro do leiaute.
  Resposta degradada ou truncada é falha de coleta, não rejeição.

Implementação: um `fix:` por decisão (D9 e D10 juntos), cada um com a regressão D27 (F4-P23 a
F4-P26).

## Decisões do Marcos de 18/12/2026 (noite) — Agendador, espera da trava e rejeições de 18/12

- **D14 · Limite de 40 min aplicado.** O Marcos autorizou o limite de 40 min na tarefa
  `\Sentinela\Coleta de proventos` (D11). Aplicado em 18/12/2026 (`PT30M` → `PT40M`, conferido
  com `Get-ScheduledTask` e `Get-ScheduledTaskInfo`); o bloco de registro do zero em
  `docs/operacao.md` também passa a 40 min.
- **D15 · Espera do fechamento pela coleta: 45 min.** O fechamento que encontra a trava da coleta
  de proventos espera até 45 min, mais que o limite de 40 min da tarefa de coleta; antes, 20 min,
  menos que uma coleta separada de até 1500 s (pendência do F4-P24).
- **D16 · Rejeições de 18/12 às 14h00.** As 6 rejeições por «complemento sem proventos para
  conferir» da rodada das 14h00 de 18/12/2026 ficam como estão e expiram pela janela de 14 dias
  (D7); a D13 não as revê.
