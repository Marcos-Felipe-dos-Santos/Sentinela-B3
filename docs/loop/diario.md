# Diário — Fase 4 (blocos 0 e 1)

Fila ativa: `docs/loop/fila.md`. Protocolo: `docs/loop/protocolo.md`. Decisões: `docs/decisoes/decisoes-fase4.md`. A fila e o diário do checkpoint da Fase 3 foram arquivados na ativação em `docs/loop/historico/fase-3/fila-checkpoint.md` e `diario-checkpoint.md`.

### ATIVACAO — chore: activate phase 4 queue
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** ativação dos blocos 0 e 1 pela decisão do Marcos de 24/11/2026, depois da segunda rodada da auditoria DOCUMENTO do Codex (`docs/loop/auditorias/documento-fase4-codex-2.md`, commit `bcb4139`). `git mv` da proposta para `docs/loop/fila.md`; a fila e o diário do checkpoint da Fase 3 (o `[DECISÃO]` dele foi resolvido pelo merge do PR #28 e pela tag `v2-fase-3`) arquivados em `docs/loop/historico/fase-3/`; a "Fase atual" do `AGENTS.md`, escrita pelo Marcos, entra neste commit sem edição do loop; o "Estado da fase", a contagem da suíte e a lista "Fases" (2C e 3 fechadas, 4 ativa nos blocos 0 e 1) do `CLAUDE.md` atualizados para a ativação.
- **Baseline reconferida:** branch `v2/fase-4`, `which python` → `venv/bin/python`; suíte 5220 passed, 1 skipped, 24 xfailed (8 do BUG-3-49, 15 do BUG-3-50, 1 do FII do E2E); Ruff CI e Ruff completo em `sentinela/data` e `sentinela/methods` limpos; golden `500645a3263ad25e…` igual ao `HEAD`; `python scripts/fila.py proximo` → F4-A00a.
- **Dificuldades:** a "Fase atual" trava o `database.py` sem exceção (o F4-A11 precisa dele) e não diz se a exceção `logging_config` cobre o bloco do `logging.basicConfig` no `config.py` (o F4-A00a precisa dele). Os dois casos estão escritos na fila, seção "Permissões".
- **Como resolvi:** nenhum código tocado; os dois pontos ficam para o Marcos antes dos itens.
- **Testes:** 5220 passed, 1 skipped, 24 xfailed → igual.
- **Resíduos:** nenhum. `stash@{0}` antigo (F3-2a-fix) segue guardado.
- **Decisões que ficaram para o Marcos:** exceção escrita para o `database.py` no F4-A11; confirmação de que a exceção `logging_config` cobre o `basicConfig` do `config.py` no F4-A00a.
- **Para o Marcos revisar:** a fila ativa (bloco 0 com 23 itens até o primeiro `[DECISÃO]`).

### F4-A00a — fix: write the application log outside the repository with rotation
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** `config.py` delega a configuração do logger raiz a `logging_config.py`. O padrão é `~/.local/state/sentinela-b3/sentinela.log`, com diretório configurável por `SENTINELA_LOG_DIR`, criação automática e abertura no primeiro registro. O handler retém três backups de 10 MiB; formato, nível INFO e saída no console foram preservados. As duas exceções autorizadas em 24/11 constam no adendo e na fila, com o `AGENTS.md` do Marcos incluído como recebido.
- **Dificuldades:** o módulo novo estava fora de `source_paths` do mutmut. A sonda por subprocesso verificou o import no gate; as sondas em processo mediram os mutantes.
- **Como resolvi:** foco local do mutmut em `logging_config.py` por `outputs/F4-A00a/mutar.py`, reaproveitando a configuração do projeto. Revisão de entrada: DD-23 contestada e encerrada antes desta sessão por acordo na DD-29; DD-89 contestada no checkpoint da Fase 3 e resolvida pela decisão 51 (BUG-3-59), com desfecho vinculado em pendências; DD-90 conferida conforme a regra de identidade ratificada no checkpoint da Fase 3.
- **Testes:** baseline de ativação 5220 passed, 1 skipped, 24 xfailed. BUG-4-01 reproduzido com xfail estrito em `outputs/F4-A00a/regressao-antes.txt`, seguido de PASS. Gate final 5224 passed, 1 skipped, 24 xfailed, Ruff CI e Ruff completo do gate limpos, golden `500645a3263ad25e…` intacto. Mutmut 56/60, 93,3%, em `outputs/F4-A00a/mutacao-r3.txt`. Busca em produção por `FileHandler` e arquivos `.log` encontrou a configuração rotativa.
- **Resíduos:** evidências locais em `outputs/F4-A00a/` e cache do mutmut em `mutants/`.
- **Decisão delegada:** decisão delegada DD-91: aplicação do aceite de log externo ao caminho configurável → resolver o caminho antes de criar a pasta e recusar destino dentro da raiz do repositório (classe 4, desempate 6; alternativas: aceitar o destino informado, que permitiria log no repositório, ou voltar em silêncio ao padrão).
- **Decisões que ficaram para o Marcos:** nenhuma sobre o item. Para negar a leitura, adicionar em `.claude/settings.json`, dentro de `permissions.deny`, a entrada `"Read(//home/<usuário>/.local/state/sentinela-b3/**)"`. No Codex gerenciado, adicionar em `requirements.toml` a seção `[permissions.filesystem]` com `deny_read = ["/home/<usuário>/.local/state/sentinela-b3"]` ou incluir o caminho na lista já existente. Se usar `SENTINELA_LOG_DIR`, aplicar as duas entradas ao diretório absoluto efetivo.
- **Para o Marcos revisar:** negação de leitura no perfil que executa cada agente.

### F4-A00 — test: run today's analysis end to end through the real market engine
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** matriz da análise do dia para ABEV3, TAEE11 e HGLG11, com serviço, cascata, coletores e motores reais. O teste reaproveita o relógio, o índice semeado e os dublês da borda do BUG-3-63. Os provedores reais leem arquivos locais remontados de recortes oficiais de DFP e Informe Mensal. O HTTP reproduz as respostas públicas da B3 para ABEV3 e HGLG11, do Tesouro e da ANBIMA. O contrato do yfinance registra preço, ações em circulação e proventos de TAEE11 com fonte e hash.
- **Dificuldades:** o registro do yfinance da unit não traz a série de fechamentos. O cenário contém uma DFP por companhia e omite o GetDetail da unit e o IPCA do Gordon.
- **Como resolvi:** o dublê do yfinance expõe somente o fechamento registrado e os proventos; a matriz exige os motivos exatos de cada abstenção. A revisão 1 identificou dublês internos dos provedores herdados da regressão. Eles foram substituídos pelos provedores reais com caches semeados e dublês de HTTP e yfinance. As lentes numéricas usam tolerância relativa de 1e-6. O FII com Informe válido e DY ausente na cascata tem um caso em xfail estrito, limitado à abstenção exata do achado 1 (F4-A01).
- **Testes:** módulo e contratos: 32 passed e 1 xfailed. A sonda do carimbo fez os casos da ação e do FII falharem ao repor o relógio da coleta em lugar do instante do clique (`outputs/F4-A00/mutante-carimbo.txt`). Nenhum módulo de produção mudou.
- **Resíduos:** evidência da sonda em `outputs/F4-A00/` e sonda no cache de testes do executor.
- **Decisões que ficaram para o Marcos:** teste manual da R1 no checkpoint.
- **Para o Marcos revisar:** a matriz e o caso em xfail do FII.

### F4-A01 — fix: read the FII yield lens from the CVM report, not the cascade dividend yield
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** na análise corrente, a lente avalia o Informe Mensal mesmo com DY ausente, zero ou inválido na cascata. Quando a lente é elegível, o DY e o DY efetivo da saída vêm das entradas do Informe. O caminho por publicação mantém o DY selecionado por `MotorHistorico._dy_do_informe`. O e2e do F4-A00 passa também com DY ausente na cascata.
- **Dificuldades:** a sonda do logging em subprocesso falhou durante a coleta da primeira mutação, com módulos de apoio instrumentados.
- **Como resolvi:** executei o mutmut 3.8 com a configuração do projeto, dois filhos e só o motor FII instrumentado, mantendo a seleção da suíte e copiando `logging_config.py` como apoio. O candidato do golden foi gerado fora do fixture versionado, com o guardião de rede da suíte, e comparado antes de ser aplicado.
- **Testes:** BUG-4-02, 1 passed e 4 xfailed antes, 7 passed depois, incluindo dois testes de preservação histórica. Regressão, e2e e equivalência em conjunto 15 passed e 1 skipped. Suíte preliminar 5241 passed, 1 skipped, 24 xfailed. Mutmut: 331/371 (89,22%) no módulo e 242/278 (87,05%) na função alterada. Golden atualizado pelo predicado (ii): 32 diferenças nos campos `dy` e `dy_efetivo` de FIIs, zero casos fora do predicado. Novo SHA256 `1103fcadbe3a745d9644c9fb98a9714052d7643132b408bb3f050bc6593d7011`.
- **Resíduos:** evidências em `outputs/F4-A01/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma sobre o item.
- **Para o Marcos revisar:** o DY de saída quando o Informe e a cascata discordam e o predicado aplicado ao golden.

### F4-A02 — fix: map every preferred class ISIN to its species
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** o mapeamento compartilhado reconhece `ACNPC` a `ACNPH` como PNC a PNH, as classes do índice oficial. As regressões passam pelo retorno total com COTAHIST e proventos produzidos pela B3 simulada, pelo fator de desdobramento e pela janela de proventos. A unit `CDAM` fica no F4-D04.
- **Dificuldades:** a primeira coleta do mutmut reaproveitou estatísticas de uma instrumentação de outro módulo.
- **Como resolvi:** limpei o cache local autorizado de mutantes e rodei a coleta completa com apenas o módulo de proventos instrumentado e dois filhos.
- **Testes:** BUG-4-03, 18 xfails estritos antes → 18 passam. Regressões e fatores juntos, 120 passam. Gate preliminar, 5259 passed, 1 skipped, 24 xfailed. Mutmut 941/974 (96,61%), com zero sem associação a testes. Golden `1103fcadbe3a745d…` intacto.
- **Resíduos:** evidências em `outputs/F4-A02/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma sobre o item.
- **Para o Marcos revisar:** os seis códigos complementares da B3 e a distinção entre as classes no retorno.

### F4-A03 — fix: exclude same-day approvals and other issuers' events from the 12-month dividends
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** proventos sem hora aprovados em D ficam fora da janela do Bazin. O filtro de eventos em ações usa a mesma fronteira de aprovação e os ISINs do emissor recebidos no bloco de proventos. Proventos aprovados em D ou depois ficam fora antes de validar os campos e de provar a cobertura temporal e por espécie.
- **Dificuldades:** o teste unitário preexistente afirmava que aprovação em D entrava na janela. A revisão 1 encontrou registros excluídos que ainda podiam causar abstenção ou demonstrar cobertura.
- **Como resolvi:** decisão delegada DD-92: teste unitário preexistente da janela aceitava aprovação no próprio D → conferir D e D+1 excluídos, com D−1 incluído como controle, no mesmo teste (classe 4, desempates 4 e 6; alternativas: mudar apenas o esperado de D ou transferir toda a cobertura ao BUG-4-04).
- **Identidade:** decisão delegada DD-93: evento sem ISIN completo e conjunto de ISINs do emissor conhecido → conservar a abstenção quando o evento ainda pode atingir a janela; excluir por identidade só um ISIN completo ausente do conjunto (classe 3, desempate 1; alternativas: tratar ISIN vazio ou incompleto como alheio, ou exigir ISIN em todo evento). Revisão cruzada pendente.
- **Testes:** BUG-4-04, 2 passed e 4 xfailed estritos antes → 6 passed. Antes da correção da revisão 1, 3 novos xfails estritos → 9 passed no BUG-4-04. Região afetada, e2e e equivalência, 133 passed e 1 skipped. Gate preliminar, 5268 passed, 1 skipped, 24 xfailed, golden `1103fcadbe3a745d…` intacto. Mutmut: 960/1000 (96,00%) no módulo e 193/196, 51/54 e 153/156 nas funções alteradas.
- **Resíduos:** evidências em `outputs/F4-A03/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** ratificação das decisões delegadas no checkpoint.
- **Para o Marcos revisar:** o motivo conservador de abstenção quando a identidade do evento não pode ser resolvida.

### F4-A00b — docs: rewrite the README for phase 4
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** README proposto pelo Marcos atualizado com a ampliação histórica da Fase 4, modo offline, selo do CI, mais de 5.000 testes e auditoria cruzada entre Claude, Codex e Gemini. A cobertura parcial e seus limites são vinculados a `docs/loop/historico/fase-3/pr-fase-3.md`, seção de cobertura por lente, com o recorte da sonda explicitado.
- **Fontes conferidas:** Gordon em `docs/metodologia/gordon.md` §1 e `docs/metodologia/taxa-real.md` §1, com `sentinela/methods/gordon.py` (`Gordon._calcular`) e `sentinela/data/taxas.py` (`calcular`). Bazin em `docs/metodologia/bazin.md` §§2 e 4, `sentinela/methods/bazin.py` (`Bazin._calcular`), `valuation_engine.py` (perfil e parâmetros) e `config.py` (`BAZIN_DY_MIN`). Lynch em `docs/metodologia/lynch.md` (decisão de 28/10 e exemplo dos quatro intervalos, com crescimento em pontos percentuais) e `sentinela/methods/lynch.py` (`Lynch._calcular`).
- **Fontes conferidas:** FII em `docs/metodologia/fii.md` §§3 e 6a, `config.py` (`FII_SPREAD_TIJOLO`) e `fii_engine.py` (`FIIEngine._calcular_rendimento`). A constante calibrada foi mantida em 25/10. Rede em `tests/conftest.py` (`_connect_bloqueado` e `_sem_rede`), com exceção de sockets Unix locais. Preço em `market_engine.py` (`_buscar_yfinance` e `_buscar_brapi`) e `brapi_provider.py` (`regularMarketPrice`). O histórico usa o COTAHIST em `sentinela/services/historico.py` (`MotorHistorico._buscar_yfinance`).
- **Dificuldades:** o preço de hoje admite contingências sem data de fechamento, e o bloqueio da suíte atua sobre `socket.connect` no processo Python de teste.
- **Como resolvi:** o README descreve a prioridade e as contingências do preço, o alcance do guardião de rede e a calibração registrada na ficha do FII. A revisão leve precisou a unidade do crescimento de Lynch e a limitação do recuo histórico, registrada no resumo da Fase 3 e no BUG-3-50.
- **Testes:** alteração documental. Conferência de links locais versionados, termos vetados e gate completo do item.
- **Resíduos:** nenhum.
- **Decisões que ficaram para o Marcos:** nenhuma sobre o item.
- **Para o Marcos revisar:** afirmações metodológicas, cobertura parcial do histórico e próximos passos.

### F4-A04 — fix: keep historical real-rate reads out of the network cache
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** a leitura histórica de `get_taxa_real` volta ao banco antes de acessar o cache. A rede corrente mantém o TTL de 24 h e a invalidação pela edição do Focus. O argumento opcional `hoje` deixa o chamador determinar o corte sem consultar o relógio quando também fornece `as_of`. No produtor histórico do serviço, a data escolhida pelo serviço já leva ao `MotorHistorico`, que lê `series_macro` diretamente.
- **Dificuldades:** a auditoria descreveu abstenção histórica cacheada, mas a condição anterior já excluía abstenções. A regressão confirmou cache de registros históricos válidos e leitura de um registro de rede ao revisitar um dia passado.
- **Como resolvi:** decisão delegada DD-94: referência de hoje nas chamadas isoladas da taxa → aceitar dia explícito e manter o relógio como referência de compatibilidade quando o chamador legado omite o dia (classe 4, desempates 4 e 5; alternativas: tornar o dia obrigatório e quebrar chamadas existentes, ou manter só o relógio). O serviço histórico conserva seu leitor próprio.
- **Testes:** BUG-4-05, 1 passed e 3 xfailed estritos antes → 4 passed. Contexto macro, série histórica, relógio do serviço e taxa corrente, 92 passed. A recuperação após carga tem controle dedicado. Suíte preliminar 5272 passed, 1 skipped, 24 xfailed e golden `1103fcadbe3a745d…` intacto. Mutmut 54/58 (93,10%) em `get_taxa_real` e 283/332 (85,24%) em `config.py`, incluindo seis sem cobertura. Na mutação, a sonda de logging em subprocesso importou o checkout original para manter o mesmo teste sem instrumentação fora do runner.
- **Resíduos:** evidências em `outputs/F4-A04/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** ratificação da decisão delegada no checkpoint.
- **Para o Marcos revisar:** origem da taxa numa nova leitura histórica após carga.

### F4-A05 — fix: discard other issuers' events before checking their species
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** um ISIN legível ausente do conjunto do emissor permite descartar o evento antes da data com e da conversão de espécie. O evento próprio ainda precisa ter espécie demonstrada. O caso de ISIN ilegível continua conservador, com o tratamento legado preservado.
- **Dificuldades:** o BUG-3-60 protegido tem um código de 12 caracteres sem dígito verificador correto. O comprimento sozinho o confundiria com um ISIN legível.
- **Como resolvi:** decisão delegada DD-95: legibilidade do ISIN para descarte antecipado → exigir a estrutura e o dígito verificador da ISO 6166, mais ausência no conjunto do próprio emissor (classe 3, desempates 1 e 5; alternativas: aceitar só comprimento, ou exigir espécie mapeada antes do descarte). Fonte: diretrizes ISO 6166 da ANNA, https://anna-web.org/identifiers/. Revisão cruzada pendente.
- **Testes:** BUG-4-06, 14 passed e 2 xfailed estritos antes → 16 passed no arquivo protegido, com adição exclusiva dos novos casos. Teste focado dos fatores e regressões, 116 passed. Suíte preliminar 5275 passed, 1 skipped, 24 xfailed. Golden `1103fcadbe3a745d…` intacto. Mutmut 530/570 (92,98%) no módulo, 124/147 em `_fator_do_par` e 38/39 em `_isin_legivel`.
- **Resíduos:** evidências em `outputs/F4-A05/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** ratificação da decisão delegada no checkpoint.
- **Para o Marcos revisar:** descarte da unit alheia e preservação da abstenção para evento próprio sem espécie.

### F4-A06 — fix: filter unproven dividends and events by the ticker's species in backtest returns
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** o retorno de um ticker com identidade demonstrada ignora pendências de proventos de outra espécie e pendências de eventos de outro ISIN. Permanecem as abstenções por pendência do próprio papel, informação ausente ou impossível de comparar e os cortes de horizonte existentes.
- **Dificuldades:** havia três ramos que podiam abster antes da conferência de identidade: provento sem prova, evento sem prova e evento sem data ex.
- **Como resolvi:** apliquei o filtro de identidade aos três ramos e preservei os motivos que já descreviam cada abstenção. Na revisão 1, mantive também a abstenção quando a espécie ou o ISIN chegam com espaços nas extremidades ou em branco.
- **Testes:** BUG-4-07, 12 passed e 3 xfailed estritos antes → 15 passed. Revisão 1: seis casos novos de espaços em xfail estrito antes → 21 passaram no BUG-4-07. Retornos e regressões focadas, 91 passed. Suíte preliminar 5296 passed, 1 skipped, 24 xfailed. Golden `1103fcadbe3a745d…` intacto. Mutmut 2087/2180 (95,73%) no módulo e 479/494 (96,96%) em `_retornos`.
- **Resíduos:** evidências em `outputs/F4-A06/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma sobre o item.
- **Para o Marcos revisar:** os controles de ITUB3 para pendências da PN, da ON e de identidade ausente.

### F4-A07 — fix: keep the FII price-to-book context when the yield lens abstains
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** P/VP e Selic líquida usam o mesmo cálculo de contexto descritivo na saída com valor e na saída com abstenção, conforme a ficha do FII 1.3 §3. A lente continua sem número e sem distância quando se abstém. A faixa do P/VP continua reservada ao F4-A07b.
- **Dificuldades:** as saídas de abstenção retornavam antes do bloco de contexto.
- **Como resolvi:** a saída final recebe o contexto quando a análise ainda não o incluiu. O P/VP inválido e a Selic não finita ficam sem número. O método de rendimento e os motivos de abstenção foram preservados. Na revisão 1, o teste com a fonte corrente proibida demonstrou o acesso adicional na abstenção histórica.
- **Decisão delegada:** DD-96: Selic líquida no contexto novo de uma abstenção histórica → manter P/VP e Selic líquida nula quando o motor histórico não demonstra Selic, sem consultar SGS corrente (classe 2, desempates 1 e 4; alternativas: consultar a fonte corrente, ou ampliar a fronteira histórica antes do F4-H09). Revisão cruzada pendente.
- **Testes:** BUG-4-08, 4 xfails estritos antes → 4 passam. Revisão 1: xfail estrito da fonte corrente histórica → 5 passam. Golden atualizado pelo predicado do item em 81 casos de FII abstidos, somente para acrescentar `pvp` e `selic_liquida`, com zero casos fora do predicado. Suíte preliminar 5301 passed, 1 skipped, 24 xfailed. Mutmut 355/396 (89,65%) no módulo, 32/33 em `analisar`, 29/32 em `_contexto_descritivo` e 222/256 em `_analisar_lentes`. Novo SHA256 `1759c55f7e5995f54075cc78cf64e0ea7d0580089ec68902ee3fe153cc84b1d8`.
- **Resíduos:** evidências em `outputs/F4-A07/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma sobre o item. A ficha da faixa P/VP tem decisão própria no bloco 1.
- **Para o Marcos revisar:** o contexto de FII de papel, fundo de fundos e Informe ausente.

### F4-A08 — fix: require the annual filing delivered before the reference date
- **Executor:** codex (GPT-6) até a mutação; claude-code (Opus 5.5) na retomada, mutação, gate, revisão e commit
- **Status:** sucesso
- **O que foi feito:** a promoção do exercício não civil exige uma DFP identificada por CNPJ, referência e versão no índice, com `DT_RECEB` anterior ao corte. Entrega em D ou posterior mantém o exercício anterior. Um ZIP sem índice gera a abstenção explícita “DFP sem índice de entregas”.
- **Dificuldades:** o BUG-2C-66 e dois casos equivalentes exigiam selecionar 2026 usando ZIPs sintéticos sem índice, o que bloqueou a primeira rodada.
- **Como resolvi:** na decisão de 24/11, Marcos autorizou completar o índice sintético no formato oficial da CVM em `test_ultimo_exercicio_nao_civil_chega_ao_motor` (BUG-2C-66) e nos casos fevereiro e março de `test_exercicio_anual_e_periodo_completo_encerrado` (`tests/test_cvm_fronteiras_2c.py`). As três fixtures passaram a demonstrar `DT_RECEB` anterior ao corte e preservam todas as asserções.
- **Testes:** BUG-4-09, 1 passed e 3 xfailed estritos antes → 4 passed. Região focada, 27 passed. Gate preliminar, 5305 passed, 1 skipped, 24 xfailed. Golden `1759c55f7e5995f5…` igual. A primeira medição reaproveitou estatísticas de outro módulo e foi descartada. Rodada limpa (claude-code, `mutants/` apagado antes) em `exercicio_anual_mais_recente`: 80/88 = 90,9%. Dos oito sobreviventes, quatro mostravam casos faltando (período incompleto entregue; `continue` trocado por `break` nas linhas sem prova). Dois testes novos na regressão BUG-4-09 matam os quatro, conferidos com o mutante aplicado à mão. Os outros quatro são equivalentes: o padrão `None` do `getattr` no 404, já existente, e o corte `fim ≤ referência`, implícito em `DT_RECEB < referência`. Regressão BUG-4-09 com 6 casos. Gate final no stage (claude-code): 5307 passed, 1 skipped, 24 xfailed, Ruff verde, golden `1759c55f7e5995f5…` igual; o aviso de arquivos fora da linha do item cobre as três fixtures autorizadas e a regressão nova.
- **Resíduos:** evidências em `outputs/F4-A08/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma sobre o item.
- **Para o Marcos revisar:** a abstenção explícita por ZIP sem índice e a seleção só após o dia de entrega.

### F4-A09 — fix: count a download of this run as available at today's as_of
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** o `MarketEngine` abre `proveniencia.coleta_da_execucao` só na análise de hoje, com o instante da execução, `min(as_of, relógio)` do BUG-3-63. O `baixar_arquivo` (ZIP da CVM e do Informe) e o `_buscar` do IF.data marcam o arquivo que acabaram de baixar. Para esse arquivo, com o mesmo `mtime` e tamanho, o `registrar_arquivo`, leitura de todas as guardas de coleta, devolve a coleta no instante da execução, e só dentro dela. O arquivo e o registro lateral guardam o `mtime` real. O cache de outra execução depois do as_of continua barrado. Numa data passada, ou sem as_of, nada muda.
- **Dificuldades:** a revisão 1 aprovou o primeiro desenho, mas apontou que carimbar o `mtime` deixava o instante adiantado no cache compartilhado. Uma análise concorrente com as_of entre o carimbo e o download real aceitaria o arquivo. Isso é vazamento de futuro e foi corrigido no próprio item (decisão 48). Os dublês dos testes usam `baixar_arquivo(url, destino)` com dois argumentos, o que impede mudar a assinatura.
- **Como resolvi:** a leitura da execução fica num ponto só, em `sentinela/data/proveniencia.py` (DD-97). O arquivo não está na lista do item, mas está no F4-A10 e não é travado. O instante chega por `ContextVar`, sem mudar assinaturas. `cvm_provider.py` e `cvm_fii_provider.py`, listados no item, não precisaram mudar: os dois baixam pelo `baixar_arquivo` e registram pelo `registrar_arquivo`. Em produção, o `IFDataProvider` do motor não tem calendário de publicação, e a inadimplência continua abstida por “calendário oficial de publicação IF.data indisponível”. Por isso, o cenário de banco roda com o calendário sintético dos testes.
- **Decisão delegada:** DD-97, em `docs/loop/pendencias.md`. Revisão cruzada pendente.
- **Testes:** BUG-4-10 (`tests/regressao/test_bug_4_10_download_da_execucao_no_as_of.py`), com o `MarketEngine.buscar_dados_ticker` real, as etapas fora do teste inertes e o relógio do motor 3 s depois do clique.
  - Correção, quatro casos: ZIP da CVM vencido, Informe vencido, IF.data do banco e outra execução lendo o mesmo ZIP pela hora real. Os três primeiros nasceram xfail estritos (`outputs/F4-A09/regressao-antes.txt`). O quarto, acrescentado na revisão, falha no HEAD e no primeiro desenho (`regressao-antes-r2.txt`).
  - Guardas, quatro casos, verdes antes e depois: ZIP de outra execução depois do as_of; data passada; IF.data de outra execução com a fonte fora do ar, com o texto exato “inadimplência IF.data não informada: coleta não demonstrada até o as_of”; e a lente Bancos igual com e sem a coleta. O último só compara abstenções, porque o dublê da CVM não fornece DVA, PL nem base acionária. Ele prova que o IF.data não muda a saída da lente nesse caminho, mas não a prova com número.
  - Contagem: de 4 passed e 3 xfailed para 8 passed. Região afetada: 313 passed.
  - Mutação, rodada limpa com o desenho final (`mutants/` apagado antes; `outputs/F4-A09/mutacao-r2.txt`):
    - código novo: `marcar_baixado` 7/7; `_lido_na_execucao` 18/19. O sobrevivente formata o instante em outro fuso e mantém o mesmo instante.
    - `registrar_arquivo`, 72/93 = 77,4%. Os 21 sobreviventes estão no código anterior ao item: 20 em parâmetros do temporário e do JSON lateral (`encoding`, `dir`, `prefix`, `suffix`, `delete`, `indent`, `ensure_ascii`) e o mutante 16 na comparação do motivo. Sem os 20 equivalentes de formato, 72/73 = 98,6%.
    - `buscar_dados_ticker`, 180/216 = 83,3%.
    - `baixar_arquivo`, 60/93; sem os 22 mutantes de mensagem de log, 60/71 = 84,5%.
    - `IFDataProvider._buscar`, 46/68; sem os 5 de log, 46/63 = 73,0%. Sem mais 11 equivalentes (`utf-8`/`UTF-8`, `encoding=None` com locale UTF-8, `ensure_ascii` com o JSON relido igual, sufixo `.TMP`), 46/52 = 88,5%. Os sobreviventes restantes (`timeout`, `chunk_size`, `stream`, `parents` do `mkdir`, texto do `ValueError`) são de código anterior ao item.
  - Gate no stage: 5315 passed, 1 skipped, 24 xfailed, Ruff verde, golden `1759c55f7e5995f5…` igual. O aviso de arquivo fora da linha do item cobre `sentinela/data/proveniencia.py` (DD-97) e a regressão nova.
- **Resíduos:** evidências em `outputs/F4-A09/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma sobre o item. A inadimplência em produção depende de um calendário oficial de publicação do IF.data, que não existe (L7).
- **Para o Marcos revisar:** a leitura por execução na proveniência (DD-97) e a marcação do COTAHIST baixado hoje, sem efeito.

### F4-A10 — feat: record the click instant and the actual download time in provenance
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** na análise de hoje, a proveniência de cada coleta da execução traz dois instantes rotulados: `as_of_analise`, o clique, e `baixado_em`, o instante real do download.
  - **Arquivos** (ZIP da CVM, Informe e relatórios do IF.data): o `registrar_arquivo`, lido dentro de `proveniencia.coleta_da_execucao`, devolve um `ProvenienciaDaExecucao` para o arquivo que a própria execução baixou. É uma subclasse com os dois campos, em que `baixado_em` é o `mtime` real, preservado desde o F4-A09. O registro gravado ao lado do arquivo continua um `Proveniencia`, sem os campos novos, e o cache de outra execução não os ganha.
  - **B3** (relação de proventos e complemento do fundo): o `MarketEngine` mede o relógio logo depois da consulta e grava os dois campos ao lado da `coleta`.
  - **Guardas:** continuam lendo só a coleta da execução (`data_coleta` e `coleta`), e nenhum valor de lente muda.
- **Dificuldades:** `tests/test_proveniencia.py::test_registro_tem_todos_os_campos` fixa o conjunto de campos do registro gravado. Acrescentar os campos ao `Proveniencia` mudaria esse contrato.
- **Como resolvi:** os campos ficam numa subclasse que só existe na leitura da execução. O esquema do registro persistido e o teste existente ficam intactos. Numa data passada, ou sem as_of, nada muda.
- **Testes:** `tests/test_proveniencia_dois_instantes.py`, com 7 testes e o relógio fixo dos arranjos BUG-3-63 e BUG-4-10. Cobre B3 da ação, B3 do fundo, ZIP da CVM (no registro do arquivo e no do documento, via `do_documento` e `para_dict`), Informe, IF.data de banco (com `baixado_em` igual ao `mtime` de cada relatório e a inadimplência no contexto) e o cache de outra execução sem os campos. Os seis primeiros falhavam antes pelo campo ausente (`outputs/F4-A10/testes-antes.txt`). O sétimo, da data passada sem os campos na B3, entrou na revisão 1 e mata o mutante `_as_of_analise = as_of` sem o `if hoje`, conferido à mão. Depois, 7 passed. Suíte: 5322 passed, 1 skipped, 24 xfailed. Mutação (`mutants/` apagado antes; `outputs/F4-A10/mutacao.txt`): `_lido_na_execucao` 21/22, com o sobrevivente equivalente de fuso de formatação; `_instantes_da_consulta` 10/10; `_buscar_rendimento_fii` 95/99 = 96,0%; `_buscar_proventos_b3` 158/169 = 93,5%. Gate no stage: 5322 passed, 1 skipped, 24 xfailed, Ruff verde, golden `1759c55f7e5995f5…` igual. Revisão 1: PODE COMMITAR; os três médios de cobertura de teste foram fechados antes do commit. Ressalva baixa mantida: na B3, `baixado_em` é o fim da consulta, que pode vir do cache em memória da mesma coleta. O stage leva também a linha do F4-A09 em `docs/loop/pendencias.md`, com as ressalvas baixas da revisão 2 do item anterior.
- **Resíduos:** evidências em `outputs/F4-A10/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** os nomes dos rótulos (`as_of_analise` e `baixado_em`) e a subclasse só de leitura.

### F4-A08 (ressalva) — test: complete the delivery index in the negative annual-period fixtures
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** decisão 1 do Marcos de 25/11. Os três casos negativos de `test_exercicio_anual_e_periodo_completo_encerrado` (`tests/test_cvm_fronteiras_2c.py`) recebem no índice de entregas a mesma linha dos positivos, com `DT_RECEB` 2026-06-15, anterior ao corte de 26/10/2026. As asserções não mudam. Desde o F4-A08 eles passavam por falta de entrega e não pela regra de período que testam.
- **Testes:** 5 passed nos casos parametrizados. Mutação manual em `cvm_provider.exercicio_anual_mais_recente` (`outputs/F4-A08/mutacao-manual-negativos.txt`): sem `fim > referencia`, falha o caso 2026-01-01..2026-12-31; sem `_meses(inicio, fim) != 12`, falham 2026-01-01..2026-09-30 e 2025-03-02..2026-02-28; sem a regra inteira, falham os três. Código de produção intocado.
- **Resíduos:** evidência em `outputs/F4-A08/`.
- **Decisões que ficaram para o Marcos:** nenhuma. A ressalva do F4-A08 em `docs/loop/pendencias.md` está fechada.

### Registro — docs: queue the ISIN check alignment and note a process deviation
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** decisões 2 e 3 do Marcos de 25/11.
  - Decisão 2 (DD-93): a validação do ISIN com dígito verificador no `proventos_b3` entra na fila em dois itens, F4-A11b e F4-A11c, logo depois do F4-A11. O pedido era de um item, mas exige mover `_isin_legivel` para `proventos_b3` (o `fatores_acoes_b3` já importa `proventos_b3`, e o inverso criaria ciclo), e mover é refactor. Refactor e mudança de comportamento não podem ir no mesmo commit. A observação da DD-93 em `docs/loop/pendencias.md` aponta para os itens.
  - Decisão 3: **desvio de processo.** O commit `bf73c5a` (`docs: record the cross-review of delegated decisions DD-93, DD-95 and DD-96`) foi feito sem o `/review-diff-leve` que o protocolo exige para itens `docs`. O conteúdo é só documentação (as três revisões cruzadas em `pendencias.md`), e não houve reabertura.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-A11 — fix: validate tickers and prices before storing portfolio positions
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-11 (achado 14 do Gemini).
  - `database.adicionar_posicao` valida a entrada antes de abrir o banco, por `_posicao_valida`. O ticker passa por `sentinela.domain.ticker.validar` (lista permitida). A quantidade é inteira, não nula e não booleana. O preço é real, finito e positivo, também na redução. Entrada inválida levanta `ValueError` com o motivo, sem gravar linha.
  - `adicionar_posicao` e `remover_posicao` tratam `sqlite3.Error` como `salvar_analise`: registram no log e devolvem `False`; sem erro, `True`. A gravação ficou em `_gravar_posicao`, com o corpo anterior sem mudança.
  - Aba Carteira (`app.py`): mostra o motivo do `ValueError` ou o erro do banco, e só diz "Salvo!" ou "removido" quando gravou. Esquema e dados intactos.
- **Dificuldades:**
  - `tests/test_database_posicoes.py` usava `TST3`, que fica fora do padrão da B3 e passa a ser recusado.
  - `tests/test_app_analysis_service.py` fixa por hash todo o trecho de renderização do `app.py`, inclusive a aba Carteira.
- **Como resolvi:**
  - Em `test_database_posicoes.py` (na lista do item), o ticker virou `TSTA3`, e o caso de quantidade zero passa a exigir `ValueError`, continuando sem gravar.
  - O hash `RENDER_ANTERIOR` foi atualizado com comentário datado (DD-98). O `git diff app.py` tem só os dois blocos da aba Carteira.
- **Decisão delegada:** DD-98, em `docs/loop/pendencias.md`. Falta a revisão cruzada.
- **Testes:**
  - BUG-4-11 (`tests/regressao/test_bug_4_11_posicao_invalida_na_carteira.py`): 15 casos nasceram xfail estritos (`outputs/F4-A11/regressao-antes.txt`): ticker vazio, só espaços, sem dígito, fora do padrão; quantidade `True`, 2,5 e zero; preço `NaN`, infinito, zero, negativo e `True`; redução com preço `NaN`; erro SQLite simulado na inclusão e na remoção. Depois da revisão de mutação entraram a mensagem de cada `ValueError`, o retorno `True` e a remoção bem-sucedida, que apaga só o ticker normalizado. Agora são 17 passed.
  - Suíte: 5339 passed, 1 skipped, 24 xfailed.
  - Mutação (`mutants/` apagado antes; `outputs/F4-A11/mutacao-r2.txt`): `_posicao_valida` 17/17; `adicionar_posicao` 16/16; `remover_posicao` 12/14, com os dois sobreviventes de maiúsculas e minúsculas no SQL; `_gravar_posicao` 42/55. Os 13 sobreviventes de `_gravar_posicao` são equivalentes: 8 de maiúsculas e minúsculas no SQL, 2 de chave do `sqlite3.Row` (que ignora maiúsculas e minúsculas) e 3 de `qtd == 0`, que não chega mais ali. Nas quatro funções tocadas, 87/102 = 85,3%. Na primeira rodada (`mutacao.txt`), `remover_posicao` estava em 3/14 por falta de teste da remoção bem-sucedida.
- **Resíduos:** evidências em `outputs/F4-A11/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma. O tratamento do erro SQLite na remoção só exigiu a mensagem no `app.py`; nada foi adiado.
- **Para o Marcos revisar:** a DD-98 (hash da renderização) e o `ValueError` como contrato da entrada inválida.

### F4-A11b — refactor: share the ISIN check digit validation from the dividends boundary
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** decisão 2 do Marcos de 25/11, primeira parte. `_isin_legivel` saiu de `sentinela/data/fatores_acoes_b3.py` e virou `proventos_b3.isin_legivel`, com o mesmo corpo (estrutura e dígito verificador, ISO 6166). O `fatores_acoes_b3` a chama por `pb.isin_legivel`, e o `import re` foi junto. Nenhum teste mudou e nenhum comportamento mudou: o `proventos_b3` ainda não usa a função, o que fica para o F4-A11c.
- **Testes:** suíte com 5339 passed, 1 skipped, 24 xfailed, igual ao HEAD. Mutação (`mutants/` apagado antes; `outputs/F4-A11b/mutacao.txt`): `isin_legivel` 38/39. O sobrevivente (`total -=` em vez de `+=`) é equivalente, porque a soma negada também é múltipla de 10 nos mesmos casos.
- **Resíduos:** evidências em `outputs/F4-A11b/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-A11c — fix: require a valid ISIN check digit before discarding a dividend-boundary event as foreign
- **Executor:** claude-code (Opus 5.5)
- **Status:** [!] — parada da política §3 (teste protegido)
- **O que foi feito:** a correção foi tentada no diretório de trabalho e revertida: `if isins and isin not in isins and isin_legivel(isin)`, no lugar do teste de 12 caracteres, em `proventos_b3._evento_de_acoes_na_janela`. A suíte deu 1 failed e 5338 passed. Só falha `tests/regressao/test_bug_4_04_corte_e_emissor_da_janela_b3.py::test_evento_de_outro_emissor_da_mesma_especie_fica_fora`.
- **Dificuldades:** o ISIN "de outro emissor" da fixture, `BRALHEACNOR0`, tem dígito verificador inválido. Pela regra pedida ele é ilegível, e o evento conserva a abstenção em vez de ser descartado. Manter o teste exige trocar o literal por `BRALHEACNOR9`, o único dígito válido, com a asserção igual. O arquivo é regressão protegida.
- **Decisões que ficaram para o Marcos:** autorizar a troca desse literal na BUG-4-04, como no precedente do F4-A08. Com a autorização, o item segue: regressão xfail estrita (ISIN alheio de 12 caracteres com dígito inválido conserva a abstenção), correção, mutação e commit. Patch da tentativa em `outputs/F4-A11c/correcao-tentativa.patch`.

### F4-A11c (retomada) — fix: require a valid ISIN check digit before discarding a dividend-boundary event as foreign
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-12, decisão do Marcos de 25/11 que resolveu o `[!]`. `proventos_b3._evento_de_acoes_na_janela` só descarta como alheio o ISIN fora do conjunto do emissor quando `isin_legivel` o confirma (estrutura e dígito verificador), a mesma função do `fatores_acoes_b3`. ISIN de 12 caracteres com dígito inválido é ilegível e conserva a abstenção, pela DD-93. Efeito colateral conservador: um ISIN alheio que chegue em minúsculas ou com espaço também passa a abster, como no `fatores_acoes_b3`. As duas linhas de `pendencias.md` (o `[!]` resolvido e as ressalvas do F4-A11 enviadas ao bloco 2) foram atualizadas.
- **Dificuldades:** a fixture da regressão protegida BUG-4-04 usava como ISIN "de outro emissor" o `BRALHEACNOR0`, que tem **dígito verificador inválido**. Ela passava pelo teste antigo de 12 caracteres, e com a regra nova virava ilegível.
- **Como resolvi:** com a autorização do Marcos, só esse literal foi trocado por `BRALHEACNOR9`, o único dígito válido. A asserção ficou igual.
- **Testes:**
  - Mutação manual (`outputs/F4-A11c/mutacao-manual-filtro.txt`): sem o filtro de emissor, falham o teste da BUG-4-04 com o literal novo e o caso do ISIN alheio legível. O teste confere "outro emissor", e não "ISIN ilegível".
  - Regressão BUG-4-12 (`tests/regressao/test_bug_4_12_isin_sem_digito_verificador_no_bazin.py`): ISIN alheio com dígito inválido (`…R0`, `…R1` e um com minúsculas) abstém, com o motivo "evento em ações na janela sem reconciliação" e o rótulo do evento, sem descarte silencioso. Esses 3 nasceram xfail estritos (`outputs/F4-A11c/regressao-antes.txt`). Junto, o ISIN alheio legível continua descartado, e o ISIN do emissor continua abstendo.
  - Suíte: 5344 passed, 1 skipped, 24 xfailed.
  - Mutação (`mutants/` apagado antes; `outputs/F4-A11c/mutacao.txt`): `_evento_de_acoes_na_janela` 50/53 = 94,3%. Os três sobreviventes estão no código anterior: dois `continue` → `break` (aprovação futura e espécie) e o padrão `"XXXX"` do ISIN ausente, que é equivalente.
- **Resíduos:** evidências em `outputs/F4-A11c/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma. As ressalvas (1) e (2) do F4-A11 vão para o bloco 2, por decisão de 25/11.

### F4-A12 — fix: read the single store and write audit output under outputs
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-13 (achado 15 do Gemini).
  - `auditoria.auditar_banco` lê `unico.caminho_padrao()`. Com só os bancos antigos no disco, o `RuntimeError` dele vira erro no relatório, sem ler o banco antigo nem criar o único.
  - O `.txt` e o `.json` vão para `outputs/auditoria/`, relativo ao diretório corrente, como o banco. Assim a regressão protegida BUG-2C-29, que faz `chdir` para o `tmp_path`, continua gravando fora do repositório.
  - A carteira sai só como contagem (`{"posicoes": N}` no JSON e "N posições" no texto). Com `--com-carteira`, o texto e o JSON (`itens`) trazem as posições, ainda em `outputs/`.
  - O `DB_PATH` saiu. `meta.db_path` diz "banco único", e `banco.arquivo` traz o caminho lido.
  - Efeito colateral do `caminho_padrao()`: sem nenhum banco no diretório corrente, a auditoria cria o único pelo esquema das migrações. Num banco único existente, aplica as migrações pendentes, como o app. Antes ela só lia (ressalva em `pendencias.md`).
- **Testes:**
  - Regressão BUG-4-13 (`tests/regressao/test_bug_4_13_auditoria_banco_unico_e_saida.py`): banco único temporário em `tmp_path`, sob o `--basetemp` do executor e fora do `/tmp`, com duas posições fictícias e `main()` em `--db-only`. Ela confere os dois arquivos: nenhum relatório no diretório corrente, só a contagem, e nenhum ticker ou preço no texto e no JSON. Com a flag, as posições aparecem. Os 2 casos nasceram xfail estritos (`outputs/F4-A12/regressao-antes.txt`).
  - Casos novos em `tests/test_auditoria_contrato.py`: banco único ausente com banco antigo vira erro, sem criar o único; carteira vazia registra contagem zero.
  - Suíte: 5348 passed, 1 skipped, 24 xfailed.
- **Mutação:** não rodou (`outputs/F4-A12/mutacao.txt`). O `auditoria.py` está em `also_copy` no `[tool.mutmut]`: é copiado, mas não instrumentado. Ele é um script, não módulo de cálculo nem de fronteira, e o mínimo de 80% não se aplica. Mudar a configuração do mutmut fica fora deste item.
- **Resíduos:** evidências em `outputs/F4-A12/`.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** o nome da flag `--com-carteira`.

### F4-A13 — fix: classify assets in the audit script by the official index
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-14 (achado 17 do Gemini, primeira parte). O roteamento FII × ação de `auditoria.main` usa `AssetClassifier().is_fii(ticker, dados)`, como o `app.py`. A classe vem de `dados['classe_ativo']`, depois do índice local e por fim das listas fixas; ticker terminado em 11 sem dado oficial fica `UNKNOWN`. A heurística do sufixo e do `quote_type` `MUTUALFUND` saiu, e o aviso do perfil FII não cita mais o `quoteType`.
- **Testes:**
  - Regressão BUG-4-14 (`tests/regressao/test_bug_4_14_auditoria_classe_pelo_indice.py`), com o arranjo da BUG-2C-29 e o `main()` real. BOVA11 com classe ETF, uma unit fora de `UNITS_CONHECIDAS` (TSTA11, classe UNIT) e um ticker 11 sem classe oficial não chamam o `FIIEngine`; os dois primeiros vão ao valuation de ações (o ETF se abstém pela classe; a unit segue o escopo de STOCK e UNIT). O caso sem classe oficial traz `quote_type` `MUTUALFUND`, para provar também a saída do segundo ramo da heurística antiga. Esses 3 nasceram xfail estritos (`outputs/F4-A13/regressao-antes.txt`). O FII com classe oficial continua no motor de FII.
  - Suíte: 5352 passed, 1 skipped, 24 xfailed.
- **Mutação:** não se aplica, como no F4-A12. O `auditoria.py` está em `also_copy` e não é instrumentado pelo mutmut; os xfails acima mostram a falha da regra antiga.
- **Resíduos:** evidências em `outputs/F4-A13/`.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-A14 — refactor: reuse the technical engine in the audit script
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** achado 17 do Gemini, segunda parte. A partir de 30 pregões, `auditoria.auditar_tecnica` delega o momento do RSI e a tendência a `TechnicalEngine().calcular_indicadores`, o motor do app. Ele compara o RSI e as médias sem arredondar, pela mesma regra do script, e o rótulo do momento perde o complemento do motor (`split`), que tem "(Oportunidade)" e "(Alto Risco)". Abaixo de 30 pregões o motor devolve valores neutros, e o script mantém o próprio momento; a tendência fica "Indefinida", como já ficava sem média de 50 pregões. O RSI e as médias exibidos continuam calculados no script.
- **Dificuldades:** na revisão 1, a primeira versão delegava também o RSI e as médias. A revisão viu que o motor arredonda pelo NumPy (`round` sobre `np.float64`), que diverge do arredondamento do texto: a média de uma série constante em 16,055 sai 16,06 no motor e 16,05 no script, como conferido. Além disso, o motor devolve 0 no lugar de média indisponível. A delegação só vale onde a saída é idêntica (aceite), então ela ficou restrita ao momento e à tendência.
- **Testes:**
  - Caracterização nova, `tests/test_auditoria_tecnica.py`, escrita e verde no código anterior (`outputs/F4-A14/caracterizacao-antes.txt`, 18 passed). Ela fixa o registro (em JSON, que preserva `NaN`) e o SHA-256 do texto sem cores para séries de 0, 1, 14, 29, 30, 31, 49, 50, 199, 200 e 260 pregões, preços constantes (40 e 260), queda (RSI 0), média em empate decimal (16,055 × 60) e `NaN` no último fechamento. Depois da delegação, passa sem mudar.
  - Um teste amarra o limiar `PREGOES_MOTOR_TECNICO` ao do motor (neutro abaixo, calculado a partir dele).
  - Nenhum teste existente mudou. Suíte: 5370 passed, 1 skipped, 24 xfailed.
- **Mutação:** não se aplica, como no F4-A12. O `auditoria.py` está em `also_copy` e não é instrumentado.
- **Resíduos:** gerador e saídas da caracterização em `outputs/F4-A14/`.
- **Decisões que ficaram para o Marcos:** nenhuma. Fica a ressalva de vocabulário: o motor técnico ainda emite "Sobrevendido (Oportunidade)" e "Sobrecomprado (Alto Risco)" (`technical_engine.py`), fora deste item (linha em `pendencias.md`).

### F4-A15 — docs: align agent and project instructions with the code after phase 3
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** achado 16 (parte confirmada), pedido do Marcos de 23/11 e F4-H11. Cada frase foi conferida contra o código:
  - **Camadas:** o `app.py` analisa por `AnalysisService.analisar(ticker, as_of)` desde o F3-6b (`app.py:262-272`), e o serviço devolve o `AnalysisResult` de `domain/models.py`. `AnalysisService.analyze` é só a compatibilidade da API antiga. Só `sentinela/repositories/` segue sem leitor de produção (busca por import: só testes e `vulture_whitelist.py`). Corrigido no `CLAUDE.md` e no `AGENTS.md`.
  - **`BRAPI_TOKEN`:** sai a frase de que ele falta no `.env.example` (conferido pelo Marcos em 23/11; o loop não lê `.env*`). Fica só a leitura em `brapi_provider.py:64`, conferida.
  - **Passo 10 do fluxo de dados:** sem o "cache SQLite (7d)", que saiu no F3-9b (`market_engine.py:636`). O passo agora é só `fundamentos_incompletos`.
  - **`data_quality.py`:** a docstring do módulo dizia que o `market_engine` não preserva valores pré-merge. Ele os guarda em `valores_por_fonte` (`market_engine.py:331`), e os checks 2 e 3 só rodam entre fontes diferentes (`_mesma_fonte`). A docstring agora descreve isso e a origem do LPA e do VPA da CVM (controladores e Composição do Capital do mesmo documento, LPA divulgado nos métodos). A docstring de `validacao_cruzada` foi ajustada. Nenhum código mudou.
  - **`tests/test_contratos_import.py`:** só a docstring, sem a frase de que o `config` faz rede no import (não faz desde o F3-1a).
  - **Contagem da suíte:** 5370 passed, 1 skipped, 24 xfailed, na seção "Estado da fase" do `CLAUDE.md` (data de 25/11), no comando da suíte e no cabeçalho do `AGENTS.md`, fora da "Fase atual". O `AGENTS.md` ainda trazia a contagem de 09/11 e contradizia o `CLAUDE.md`. A "Fase atual" não foi tocada.
- **Testes:** suíte com 5370 passed, 1 skipped, 24 xfailed; só docstrings e textos mudaram.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-A15b — docs: retire Jules from the work split
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** adendo do Marcos de 24/11, item 2 (o Jules sai em 31/12/2026). O Jules sai da divisão de trabalho, e os tickets triviais da D31 e o coletor do IPE (F5-1) passam ao Codex. Arquivos alterados:
  - `CLAUDE.md`: o cabeçalho cita "Codex e outros", e a seção "Divisão com o Jules" virou "Divisão de trabalho", com a coluna "Codex, por ticket" e a nota datada.
  - `AGENTS.md`: só o cabeçalho, fora da "Fase atual".
  - `docs/PLANO.md`: F5-1 com "Codex"; Fase 7 com "nunca por ticket externo"; seção 8 com nota datada, a coluna de tickets passando ao Codex e os arquivos travados valendo para ticket externo; linha de risco "ticket externo e loop no mesmo arquivo".
  - ADR 0003: só uma nota datada na D31.
  - `docs/loop/workflow-multiagente.md` e `docs/loop/ciclo-de-fase.md`: sai a linha do Jules como executor, entra a nota datada, e o Codex recebe os tickets da D31.
- **Dificuldades:** a busca por "Jules" fora dos históricos ainda acha menções sem data em arquivos fora da lista do item: `docs/loop/auditoria-externa.md` e a descrição da skill `verificar-entrega`.
- **Como resolvi:** respeitei a lista de arquivos e registrei as duas em `docs/loop/pendencias.md`, para item próprio. As linhas de itens concluídos do PLANO e as ADRs antigas são registro histórico e não mudaram. O `CLAUDE.md` e o `AGENTS.md` não se contradizem.
- **Testes:** suíte com 5370 passed, 1 skipped, 24 xfailed; só documentação.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-A16 — chore: drop the unused debt-to-equity indicator
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** achado 11 do Gemini. A busca por `divida_pl` nos `.py` confirma que nenhum código de produção a lê: o `market_engine` só a cita num comentário, dizendo que não a mapeia. A chave e o cálculo saíram de `CVMProvider.calcular_indicadores`, junto com a menção na docstring.
- **Asserções removidas, com o motivo:** as três afirmavam o valor ou a ausência da chave removida.
  - `tests/test_cvm_provider.py`: `divida_pl == (passivo − PL)/PL`.
  - `tests/test_contas_cvm_consumidores.py`: `divida_pl is None` no banco e o valor na Petrobras. As outras asserções dos dois testes, inclusive PL, ROE e margem, ficam.
- **O que não mudou:** `tests/test_market_engine.py` e `tests/test_market_engine_acoes_cvm.py` não têm asserção sobre a chave, só dublês que a carregam; ficam intactos. `tests/test_financeiro_pre_refactor.py` (seção B, `_CVM_TO_MARKET`) também não muda e continua verde.
- **Testes:** suíte com 5370 passed, 1 skipped, 24 xfailed. A contagem é igual porque nenhum teste saiu, só asserções. Golden igual.
- **Mutação:** não se aplica. O item só remove código, e não há linha nova a mutar.
- **Resíduos:** saídas do inventário em `outputs/F4-A16/`; entrada nova em `docs/limpeza/inventario.md`.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-A17 — chore: remove duplicated lens checks in FII engine tests
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** achado 13 do Gemini. Saíram as duas chamadas consecutivas idênticas de `verificar_lentes`, uma em `tests/test_fii_engine.py` e outra em `tests/test_fii_engine_rendimento.py`. Em `tests/test_fii_engine_pvp.py`, as chamadas seguidas recebem argumentos diferentes (`resultado`, `_analisar(pvp=1.0)`, `negativo`, `_analisar(pvp=0.8)`) e ficam. Nenhuma asserção distinta mudou.
- **Testes:** os três arquivos têm 27 passed antes e depois. Suíte com 5370 passed, 1 skipped, 24 xfailed.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-A18 — chore: drop retired manual maps from mutation and stale vulture exceptions
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** achado 18 do Gemini.
  - `cvm_fii_map.py` e `cvm_ticker_map.py` saem do `source_paths` do mutmut. Os testes ainda os importam, então entram no `also_copy`, copiados sem mutar. Uma rodada curta de mutação (`outputs/F4-A18/mutacao-sonda.txt`) roda limpa e repete os 38/39 do F4-A11b.
  - No `vulture_whitelist.py`, saem os comentários do F3-6 "ainda desconectada" e "sem chamador até o F3-6", trocados pelo estado atual: camada ligada desde o F3-6b, `with_warning` sem chamador de produção.
- **Dificuldades:** o aceite cita `max_age_days` como exceção sem alvo, mas ele ainda tem alvo: os dublês de `buscar_fundamentos_cache` em `tests/test_market_engine.py:77` e `:453`. Sem a exceção, o vulture acusa as duas linhas, e o aceite exige "sem achado novo".
- **Como resolvi:** a exceção fica, com o motivo aqui e no inventário.
- **Testes:** vulture e deptry rodados de novo, com saída igual à de antes (`outputs/F4-A18/`). Suíte com 5370 passed, 1 skipped, 24 xfailed.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-A19 — docs: plan quality coverage in the motor golden
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** levantamento do achado 12 em `docs/decisoes/golden-qualidade-4.md`, sem regenerar nada. A contagem sobre o golden (`1759c55f7e5995f5…`) corrige a leitura do achado:
  - 1924 dos 2003 casos de ações já têm cinco exercícios observados (identidade do `enriquecer_janelas`).
  - Os cinco indicadores estão vazios em todos os 9620 exercícios. O golden fixa só os motivos de abstenção, nenhum valor.
  - O documento lista os insumos que faltam (seis números por exercício, identidade e o `calendario_proventos_b3`) e as opções (A) enriquecer o apoio comum, (B) família nova de 12 casos e (C) lacuna declarada.
  - Para a (B), recomendada, traz os casos, os arquivos de uma futura regeneração e o predicado: as 2291 linhas antigas ficam idênticas e só entram as novas.
- **Decisões que ficaram para o Marcos:** P1, no checkpoint do bloco 0. Sem decisão, vale (c), a lacuna declarada.

### F4-A20 — chore: remove the author's local paths from tracked files
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** adendo 2, item 7.
  - Os caminhos pessoais do Windows e do WSL do autor viraram descrições genéricas (`<Downloads do Windows>`, `<pasta do usuário no Windows>`, `/home/<usuário>/`) em `docs/decisoes/ressalva-cotahist-fii-2c.md`, `docs/loop/pendencias.md`, `docs/loop/resumo-2c-a.md` e `docs/loop/historico/fase-2b/fila.md`. Nos dois comandos de `docs/loop/workflow-multiagente.md`, viraram `/mnt/c/Users/<usuário>/Downloads`.
  - O `git grep` também achou `docs/loop/diario.md`, nas entradas de negação de leitura do Claude Code e do Codex, e esse arquivo foi tratado igual. Só o caminho mudou, sem mudar o sentido.
  - Em `scripts/auditar.py`, a pasta fixa do Windows saiu. O destino é `--saida`; senão, a variável `SENTINELA_AUDITORIA_DESTINO`; senão, `outputs/auditorias/`. A frase sobre o destino em `docs/loop/ciclo-de-fase.md` acompanha.
  - Para manter a saída no Downloads, o Marcos define `SENTINELA_AUDITORIA_DESTINO=/mnt/c/Users/<usuário>/Downloads`.
- **Testes:** três casos novos em `tests/test_script_auditar.py`: o padrão, a variável com o `--saida` tendo precedência, e a variável vazia voltando ao padrão. Os 46 do arquivo passam. Ao fim, `git grep -n -I -i -E 'wsl[$]|/home/marco[s]|C:.Users.marco[s]|/mnt/c/Users/marco[s]'` não acha nada nos arquivos versionados. Suíte com 5373 passed, 1 skipped, 24 xfailed.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** definir a variável no ambiente, se quiser a saída no Downloads.

### [DECISÃO] Checkpoint do bloco 0 — pedido de auditoria R2
- **Executor:** claude-code (Opus 5.5)
- **Status:** parada no `[DECISÃO]`; a auditoria ainda não rodou
- **Intervalo:** `769e385..d5bf7de` (de `chore: activate phase 4 queue`, exclusivo, até o F4-A20). São 30 commits: 20 com `Executor: claude-code`, 10 com `Executor: codex` e nenhum sem a linha.
- **Auditoria cruzada (decisão 23; seleção por autoria), uma rodada por família:**
  - Commits do claude-code, auditados pelo Codex: `python scripts/auditar.py codex fase --fase 4 --desde 769e385`.
  - Commits do codex, auditados pelo Claude: `python scripts/auditar.py claude fase --fase 4 --desde 769e385`.
  - Cada família audita só os commits da outra. O claude-code não audita o próprio trabalho.
- **Saída:** `outputs/auditorias/`, ou a pasta de `SENTINELA_AUDITORIA_DESTINO` (F4-A20). O veredito e o caminho do relatório entram no diário por um commit `docs:` próprio, fora do intervalo auditado.
- **Decisões do Marcos neste checkpoint:**
  - P1, a regeneração da Qualidade no golden (`docs/decisoes/golden-qualidade-4.md`, recomendação (B); sem decisão, vale (c)).
  - Liberar o bloco 1, que começa a contar o prazo de 2 semanas.
  - A nota do F4-A18 sobre a exceção `max_age_days`.
- **Revisões cruzadas pendentes, pelo codex:** DD-97 (F4-A09) e DD-98 (F4-A11).

### Checkpoint do bloco 0 — resultado da R2 e fila curta
- **Executor:** claude-code (Opus 5.5)
- **Status:** registro
- **Auditoria R2:**
  - Codex: veredito "não pode seguir", com quatro bloqueadores (versão da DFP, download concorrente, ISIN inválido por espécie no Bazin e OHLC parcial na auditoria técnica) e ressalvas. Relatório salvo sem edição em `docs/loop/auditorias/bloco0-codex.md`.
  - Claude (chat), sobre os 10 commits do codex: sem bloqueador, com uma observação (provento sem `dateApproval` legível). Registro em `docs/loop/auditorias/bloco0-claude-chat.md`.
- **Decisões do Marcos (25/11):**
  - Fila curta F4-C01 a F4-C09, cada `fix:` com teste vermelho antes.
  - P1 = opção (B), no F4-C10, com o predicado aprovado.
  - `max_age_days` ratificado.
  - Depois da fila, a segunda rodada só do diff, pela outra família de quem corrigiu. Se limpa, o checkpoint é marcado e o bloco 1 liberado.
- **Nota:** o relatório do Codex tem links com o caminho local do autor, e o `git grep` do F4-A20 volta a achá-lo. Foi mantido sem edição, por instrução do Marcos (pendência registrada).

### F4-C01 — fix: carry the delivered DFP version into today's snapshot and series
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-15, bloqueador 1 da R2 do bloco 0.
  - `CVMProvider.exercicio_e_versao_mais_recente` devolve o exercício e a versão comprovados no corte: a maior `VERSAO` (com o `DT_REFER` mais recente) entre as linhas anuais encerradas com `DT_RECEB < D`, por corte diário, sem hora. Sem exercício do ano comprovado, devolve o ano anterior com versão `None`, e a leitura dele segue a regra antiga. O `exercicio_anual_mais_recente` delega e devolve só o ano.
  - `calcular_indicadores(..., versao_final=)` restringe o último exercício a essa versão antes de escolher, e `indicadores_da_serie` a repassa, só quando há versão, para os dublês antigos continuarem valendo.
  - Na análise de hoje, `MarketEngine._serie_cvm` usa o seletor novo e guarda a versão em `dados['_versao_dfp_final']`, que o snapshot de `_buscar_cvm` retira e consome. Numa data passada, o seletor antigo continua: o recorte por entrega (F3-3d) já tira as versões de D, e a regressão protegida BUG-3-50 substitui o seletor antigo.
- **Testes:** regressão BUG-4-15 (`tests/regressao/test_bug_4_15_versao_dfp_fora_do_corte.py`), com V1 (entregue em 15/06, lucro 100 mil) e V2 (entregue em D = 16/06, lucro 900 mil) no mesmo ZIP.
  - Três casos nasceram xfail estritos (`outputs/F4-C01/regressao-antes.txt`): o seletor devolve (2026, "1"); o snapshot e a série leem a V1; a cascata de hoje, com o relógio do motor em D, grava o lucro da V1. Antes da correção, a cascata lia 900 mil.
  - O controle confirma que, sem versão, a API antiga continua lendo a V2.
  - Suíte: 5377 passed, 1 skipped, 24 xfailed.
  - Mutação (`mutants/` apagado antes; `outputs/F4-C01/mutacao.txt`): `exercicio_e_versao_mais_recente` 99/102 = 97,1%; `exercicio_anual_mais_recente` 5/5; `calcular_indicadores` 498/545 = 91,4%; `indicadores_da_serie` 212/245 = 86,5%; `_serie_cvm` 210/239 = 87,9%. Os sobreviventes das linhas novas ou movidas são de código anterior: texto de exceção, `getattr` do 404, `fim >= referencia` equivalente no corte diário, inicializações.
- **Revisão 1 (PODE COMMITAR, com médios):** o médio 1 podia dar resultado errado e foi fechado antes do commit (decisão 48). Se a versão comprovada sumiu do arquivo, por exemplo num novo download entre o seletor e o snapshot (DD-34), `calcular_indicadores` levanta `ValueError` e o exercício se abstém, em vez de ler as outras versões. O mesmo vale sem a coluna `VERSAO`. Entraram dois testes: versão ausente abstém, e a cascata retira a chave interna. O ternário encadeado do `_serie_cvm` virou `extra_serie`. Suíte: 5379 passed, 1 skipped, 24 xfailed. Mutação refeita nas duas funções alteradas (`outputs/F4-C01/mutacao-r2.txt`): `calcular_indicadores` 501/549 = 91,3%; `_serie_cvm` 208/235 = 88,5%. A linha da BUG-4-15 foi acrescentada em `tests/regressao/README.md`. Limite conhecido, em `pendencias.md`: o TTM de hoje (`acumulados_ttm`) ainda agrupa todas as versões; a janela contábil casa pela versão da série e, sem ela, fica sem valor.
- **Resíduos:** evidências em `outputs/F4-C01/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma. A pergunta 1 do relatório (admitir entrega em D com hora oficial) ficou no padrão pedido: corte diário, sem hora.

### F4-C02 — fix: give each download its own temporary file and record its content hash
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-16, bloqueador 2 da R2 do bloco 0, que corrige a DD-97.
  - O download da CVM (`cvm_download.baixar_arquivo`) e o do IF.data (`IFDataProvider._buscar`) gravam num temporário próprio (`<destino>.<uuid>.tmp`).
  - `proveniencia.marcar_baixado(caminho, sha256)` registra o hash dos bytes que a própria execução escreveu, calculado durante a gravação, e não o `stat` depois de publicar.
  - `_lido_na_execucao` só dá a coleta da execução ao arquivo cujo hash atual é igual ao marcado. Se outra execução publicou o mesmo destino no intervalo, o registro volta à hora real.
  - Na falha (404 ou erro final), `_limpar_temporarios` remove o temporário do download e o de nome fixo deixado por versões anteriores. Isso mantém intacto `tests/test_cvm_download.py::test_404_preserva_cache_antigo_e_limpa_temporario`, que semeia esse resto.
- **Testes:** regressão BUG-4-16 (`tests/regressao/test_bug_4_16_download_concorrente_no_as_of.py`). A execução A roda dentro de `coleta_da_execucao`, e a B num contexto vazio, intercalada por dublês de `os.replace`/`Path.replace` e do corpo da resposta, com bytes distintos.
  - CVM: B publica entre a publicação e a marcação de A, e A não aceita o arquivo de B. Num download intercalado ao meio, A termina com os próprios bytes e sem temporário sobrando.
  - IF.data: a mesma interferência, e temporários distintos entre dois downloads.
  - Os 4 casos nasceram xfail estritos. Na primeira versão, o caso da CVM passava por um motivo errado (B achava o cache válido e não baixava). Corrigido, ele foi conferido vermelho no código anterior e verde no novo (`outputs/F4-C02/regressao-antes-final.txt`).
  - O controle confirma que o download sequencial da própria execução continua no as_of.
  - Suíte: 5384 passed, 1 skipped, 24 xfailed.
- **Mutação** (`mutants/` apagado antes; `outputs/F4-C02/mutacao.txt`):
  - `marcar_baixado` 5/5; `_lido_na_execucao` 24/25 (o sobrevivente é o fuso de formatação, equivalente); `_limpar_temporarios` 5/5.
  - `baixar_arquivo` 75/108, ou 75/86 = 87,2% sem os 22 mutantes de log.
  - `IFDataProvider._buscar` 50/69, ou 50/64 = 78,1% sem os 5 de log, e 50/56 = 89,3% sem os 8 equivalentes de codificação (`utf-8`/`UTF-8`/`None`, `ensure_ascii`), já que o hash é do que foi gravado. Os demais sobreviventes são de código anterior (`timeout`, `chunk_size`, `stream`, `parents`).
- **Revisão 1 (PODE COMMITAR):** o IF.data passa a remover o próprio temporário também na falha (`try/finally`), como a CVM. Saiu um dublê de relógio que nenhum teste usava. O limite da janela entre a conferência e a releitura do ZIP pelo consumidor foi declarado em `pendencias.md`. A mutação do `_buscar` não foi refeita depois do `try/finally`, que só limpa o temporário.
- **Resíduos:** evidências em `outputs/F4-C02/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C01 a F4-C03 — andamento da fila curta
- **F4-C01** (`5aebcf1`) e **F4-C02** (`b2785ad`) concluídos (seções acima).

### F4-C03 — fix: never discard a stock event by species from an unreadable ISIN
- **Executor:** claude-code (Opus 5.5)
- **Status:** [!] — parada da política §3 (teste protegido)
- **O que foi feito:**
  - A regressão BUG-4-17 foi escrita e conferida: com o alvo ON, um ISIN ilegível de aparência PNA ou PN, com ou sem conjunto do emissor, liberava o DY, e os 4 casos nasceram xfail estritos (`outputs/F4-C03/regressao-antes.txt`).
  - A correção é uma linha: a espécie só vem de ISIN legível. Ela foi aplicada, rodada e revertida.
- **Dificuldades:** com a correção, a suíte deu 7 failed. Seis são da regressão protegida BUG-4-03, que usa os ISINs sintéticos `BRTESTACNP{C..H}0`, com dígito verificador inválido, esperando o descarte por espécie. O sétimo é `tests/test_proventos_b3.py` (`BRXXXXACNPR1`).
- **Decisões que ficaram para o Marcos:** autorizar a troca só dos dígitos verificadores nesses literais, pelos válidos listados em `pendencias.md`, com as asserções iguais. Com a autorização, o item segue: a regressão volta de `outputs/F4-C03/` para `tests/regressao/`, aplica-se `outputs/F4-C03/correcao-tentativa.patch`, trocam-se os literais e seguem-se a mutação, o gate, a revisão e o commit.

### F4-C03 (retomada) — fix: never discard a stock event by species from an unreadable ISIN
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-17, bloqueador 3 da R2 do bloco 0, depois da autorização do Marcos de 25/11. Em `proventos_b3._evento_de_acoes_na_janela`, a espécie só vem de ISIN legível (`isin_legivel`). ISIN ilegível nunca descarta o evento por espécie e, dentro da janela, abstém com o motivo do evento.
- **Dificuldades:** as fixtures tinham **dígito verificador inválido**: os ISINs sintéticos `BRTESTACNP{C..H}0` da regressão protegida BUG-4-03 e `BRXXXXACNPR1` de `tests/test_proventos_b3.py`.
- **Como resolvi:** pela autorização, só os dígitos foram trocados, com as asserções iguais. No BUG-4-03, um mapa `DIGITO` dá C8, D6, E4, F1, G9 e H7 nos dois testes que montam o literal. Em `test_proventos_b3.py`, `BRXXXXACNPR0`.
- **Testes:**
  - Mutação manual (`outputs/F4-C03/mutacao-manual-especie.txt`): sem o descarte por espécie, falham os seis casos do BUG-4-03 e o de `test_proventos_b3.py`. Eles testam a espécie, e não o ISIN ilegível.
  - Regressão BUG-4-17 (`tests/regressao/test_bug_4_17_isin_invalido_outra_especie_bazin.py`): ISINs ilegíveis de aparência PNA e PN, com e sem conjunto do emissor, abstêm com o motivo do evento. Esses 4 nasceram xfail estritos (`outputs/F4-C03/regressao-antes.txt`). Os controles seguem: ISIN legível de PNA, sem conjunto do emissor, descartado pela espécie (corrigido na revisão 1, porque o arranjo do BUG-4-04 descartava pelo emissor), e ISIN do emissor da mesma espécie abstendo. A falha da mesma família nos fatores foi registrada em `pendencias.md`.
  - Suíte: 5390 passed, 1 skipped, 24 xfailed.
  - Mutação (`outputs/F4-C03/mutacao.txt`): `_evento_de_acoes_na_janela` 53/56 = 94,6%. Os três sobreviventes são do código anterior: dois `continue` → `break` e o `"XXXX"` equivalente.
- **Resíduos:** evidências em `outputs/F4-C03/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.

### Caminhos locais nos relatórios copiados (decisão 2 do Marcos de 25/11/2026)
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:**
  - Em `docs/loop/auditorias/bloco0-codex.md`, os 40 links com o caminho local do autor viraram caminhos relativos ao repositório. O topo ganhou a linha "Editado só para remover caminhos locais do autor (25/11/2026)", e nada mais mudou.
  - A regra entrou em `docs/loop/protocolo.md`: toda cópia versionada de relatório passa por essa limpeza.
  - `scripts/auditar.py` passa a anexar a todo prompt a instrução de citar arquivos por caminho relativo à raiz do repositório (`CAMINHOS_RELATIVOS`).
  - A pendência foi fechada, e o `git grep -n -I -i -E 'wsl[$]|/home/marco[s]|C:.Users.marco[s]|/mnt/c/Users/marco[s]'` voltou a zero.
- **Testes:** `tests/test_script_auditar.py` ganhou o caso do prompt das três famílias com a instrução. Suíte de 5390 para 5393 passed, 1 skipped, 24 xfailed. Os links relativos à raiz não navegam no GitHub a partir de `docs/loop/auditorias/`; a decisão pediu caminhos relativos à raiz, e a privacidade era o objetivo.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C04 — fix: keep the audit technical report when High or Low is invalid
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-18, bloqueador 4 da R2 do bloco 0. `auditoria.auditar_tecnica` passa ao `TechnicalEngine` só a coluna `Close`. O momento e a tendência que o script usa dependem só dela, e o relatório nunca usou `High` e `Low`. Assim o ATR do motor não roda, e um `High` ou `Low` inválido não quebra mais o relatório, que volta a ser o de antes do `e29ade6`.
- **Testes:**
  - Regressão BUG-4-18 (`tests/regressao/test_bug_4_18_auditoria_tecnica_ohlc_parcial.py`): com 60 fechamentos, `High` textual, e `High` e `Low` textuais, o relatório (registro e texto) é igual ao da mesma série só com `Close`. Esses 2 casos nasceram xfail estritos, com `TypeError` (`outputs/F4-C04/regressao-antes.txt`).
  - Os controles com `High` e `Low` válidos ou `Low` ausente, que já passavam, ficam.
  - A caracterização do F4-A14 segue verde.
  - Suíte: 5397 passed, 1 skipped, 24 xfailed.
- **Mutação:** não se aplica. O `auditoria.py` está em `also_copy` e não é instrumentado; os xfails acima mostram a falha anterior.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C05 — fix: store integral NumPy quantities as integers and reject non-finite average prices
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-19, ressalvas da R2 sobre o F4-A11. `database.py` foi tocado com a autorização do Marcos no checkpoint de 25/11.
  - Depois de validada, a entrada de `adicionar_posicao` vira `int` e `float` nativos do Python, e a quantidade do NumPy é gravada como `INTEGER`.
  - Em `_gravar_posicao`, uma média ponderada não finita levanta `ValueError` dentro da transação. A transação é desfeita e a posição anterior fica, e a aba Carteira já mostra o `ValueError`. A docstring cita os dois casos.
- **Testes:**
  - Regressão BUG-4-19 (`tests/regressao/test_bug_4_19_carteira_tipos_e_media.py`): `np.int64`, `np.int32` e `np.uint16` gravados como `integer`, com redução posterior funcionando; e duas compras de 2 a `1e308` rejeitadas na segunda, com a posição de 2 a `1e308` intacta. Esses 4 casos nasceram xfail estritos (`outputs/F4-C05/regressao-antes.txt`).
  - O controle com `np.float64` como preço segue aceito.
  - A fila previa dois arquivos de regressão. Juntei os dois achados num só (BUG-4-19), porque são do mesmo método e da mesma ressalva da R2.
  - Suíte: 5402 passed, 1 skipped, 24 xfailed.
- **Mutação** (`outputs/F4-C05/mutacao.txt`): `adicionar_posicao` 19/19; `_gravar_posicao` 45/58, com os mesmos 13 equivalentes do F4-A11 (8 de maiúsculas e minúsculas no SQL, 2 de chave do `sqlite3.Row`, 3 de `qtd == 0`). A guarda nova foi morta.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C06 — fix: keep the original download instant when the B3 relation comes from cache
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-20, ressalva da R2 sobre o F4-A10.
  - O `coletar` da relação de proventos (`b3_proventos`) e o do complemento do fundo (`b3_fundos`) registram `obtida_em`, o instante real da consulta à fonte, só quando de fato a consultam. O cache em memória devolve esse instante original. Na `Relacao` é um campo `compare=False`; no registro do fundo, uma chave que o motor retira antes de gravar `b3_fundo`.
  - O instante vem do relógio do motor (`relogio=`), passado por `MarketEngine._coletar_b3` só quando o provedor aceita o argumento. Os dublês antigos seguem valendo, e o teste do F4-A10 continua com o relógio do motor.
  - `_instantes_da_consulta` grava `baixado_em = obtida_em`. Sem ele, o fim da chamada, como antes.
  - `b3_fundos.py` ficou fora da lista literal do item, mas o aceite fala em "B3" e o fundo tinha o mesmo defeito. Na revisão 1, as docstrings dos dois provedores passaram a dizer que só `obtida_em` lê o relógio, e o teste passou a afirmar que a primeira análise consultou a fonte.
- **Testes:**
  - Regressão BUG-4-20 (`tests/regressao/test_bug_4_20_hora_download_b3_em_cache.py`), no arranjo do BUG-3-63: a mesma análise repetida com o relógio 30 s adiante não faz nova chamada à B3 e preserva `baixado_em` igual ao da primeira, na relação de proventos e no complemento do fundo. Os 2 casos nasceram xfail estritos (`outputs/F4-C06/regressao-antes.txt`).
  - Suíte: 5404 passed, 1 skipped, 24 xfailed.
- **Mutação** (`outputs/F4-C06/mutacao-resumo.txt`): `_coletar_b3` 11/13; `_instantes_da_consulta` 10/11; `b3_fundos.coletar` 37/38; `b3_proventos.coletar` 28/29. Os sobreviventes são `aceita = None` (equivalente), `aceita = True` no ramo de assinatura não introspectável e o fuso do relógio de reserva, `now(None)`, que os testes não alcançam porque o motor sempre passa o relógio.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C07 — fix: inspect the store read-only and hide analysed tickers in the audit by default
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-21, ressalva da R2 sobre o F4-A12 e pergunta 2 do relatório.
  - `auditoria.auditar_banco` deixa de chamar `unico.caminho_padrao()`, que cria e migra. Sem o `sentinela_store.db` no diretório corrente, registra o erro e não cria o arquivo. Com ele, abre só para leitura (`mode=ro`), sem migrar.
  - A seção "Análises salvas" sai só como contagem (`{"quantidade": N}` e "N análise(s)"). Com `--com-analises`, a lista detalhada (`itens`) aparece, como a carteira com `--com-carteira`. A docstring e o uso do script acompanham.
- **Decisão delegada:** DD-99. O caso `test_carteira_vazia_registra_contagem_zero`, do F4-A12, passa a criar o banco antes, com a asserção igual (`docs/loop/pendencias.md`).
- **Testes:**
  - Regressão BUG-4-21 (`tests/regressao/test_bug_4_21_auditoria_inspecao_sem_migrar.py`): sem banco, nada é criado; num banco sem as tabelas das migrações, o esquema não muda; sem a opção, nenhum ticker de análise no relatório; com ela, a lista aparece. Os 4 casos nasceram xfail estritos (`outputs/F4-C07/regressao-antes.txt`).
  - A regressão BUG-4-13 e os casos novos do F4-A12 seguem verdes.
  - Revisão 1 (PODE COMMITAR, com médios fechados antes do commit):
    - Um banco existente sem as tabelas `carteira_real` e `analises` vira erro no relatório, sem migrar e sem cair.
    - O relatório registra só o nome `sentinela_store.db`, sem o caminho local.
    - A docstring restringe a promessa à seção do banco: no modo completo, o `MarketEngine` ainda abre o banco do app.
    - Entraram três testes: abertura com `?mode=ro`, banco sem tabelas, e nome no relatório. O texto impresso sem ticker de análise também passou a ser conferido.
  - Suíte: 5411 passed, 1 skipped, 24 xfailed.
- **Mutação:** não se aplica (`auditoria.py` em `also_copy`).
- **Decisões que ficaram para o Marcos:** nenhuma. A DD-99 aguarda a revisão cruzada.

### F4-C08 — test: pin the abstention for dividends without a readable approval date
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso, sem mudança de código (DD-100)
- **O que foi feito:** a observação da auditoria do Claude (chat) não se reproduziu. Nos caminhos que somam proventos, o provento na janela sem `dateApproval` legível já leva à abstenção:
  - `serie_12_meses` e `entradas`, com `MOTIVO_DISPONIBILIDADE`;
  - `relacao_ate`, que só retira da relação os aprovados em D ou depois, de modo que o ilegível chega à série;
  - o backtest, pelo `sem_prova` do `proventos_ate`.

  O item vira um teste de caracterização que fixa a abstenção, e o título do commit passa de `fix:` a `test:`.
- **Testes:** `tests/test_provento_sem_aprovacao.py`, com 7 casos: aprovação vazia, nula, ausente, com data impossível, com texto e em formato ISO abstêm com o motivo; fora da janela, nada muda. Na mutação manual sem a guarda (`outputs/F4-C08/caracterizacao.txt`), os 6 casos de abstenção falham. Suíte: 5418 passed, 1 skipped, 24 xfailed. O teste fixa o caminho de `entradas`; `relacao_ate` e o backtest foram conferidos na leitura do código, sem trava própria neste item. A linha da fila guarda a definição original (`fix:`, arquivos previstos); o commit sai como `test:`.
- **Decisões que ficaram para o Marcos:** a DD-100 aguarda a revisão cruzada. Se o auditor tiver um caso concreto, ele vira item novo.

### F4-C09 — docs: distinguish missing provenance in data quality and test bank leverage fields
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** ressalvas da R2 sobre o F4-A15 e o F4-A16.
  - A docstring do módulo `data_quality.py` distingue os casos. Os checks de P/L e P/VP derivados deixam de rodar só quando se comprova a mesma fonte (identidade). Sem a proveniência registrada, a origem não está demonstrada e o check roda, como `_mesma_fonte` faz. Fontes distintas comprovadas também rodam.
  - `test_banco_sem_pl_na_2_03_nao_gera_patrimonio_nem_alavancagem` volta a conferir o que o nome promete: `divida_liq_ebitda` e `div_liq_patrimonio` ausentes no banco, cada um com seu motivo. Os valores foram conferidos antes de afirmar.
- **Testes:** suíte com 5418 passed, 1 skipped, 24 xfailed. Nenhum código de produção mudou.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C09 (complemento) — docs: rewrap the data quality module docstring
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** no `14029b7`, uma linha da docstring do módulo `data_quality.py` emendou no texto seguinte e passou de 110 caracteres. O parágrafo foi só requebrado, sem mudar o texto.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C10 — test: add a quality family to the motor golden
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** P1 = opção (B), pela decisão do Marcos de 25/11. O golden dos motores ganha a família de Qualidade de `docs/decisoes/golden-qualidade-4.md` (§4 e §5):
  - `tests/apoio_qualidade.py`: completa a `serie_cvm` do `enriquecer_janelas` (2021 a 2025) com os seis números por exercício, CNPJ, modelo e perímetro. Acrescenta à relação da B3 um provento por ano em 10/06, fora da janela de 12 meses do Bazin, e o calendário de pregões. As 12 variantes do §4 saem por parâmetro.
  - `tests/golden_motores.py`: `_acoes_qualidade()` depois de `_acoes_taxa_bazin()`, e um gancho em `executar` para os casos com a chave `qualidade`.
  - `tests/test_qualidade_golden_valores.py`: os valores dos dois casos completos (empresa e banco), calculados à mão e verdes antes da geração. ROE de 0,10 a 0,14, média 0,12, desvio √0,0002 = 1,4142 p.p.; margem de 0,12 a 0,16; alavancagem 0,5; proventos 1,1, 1,2, 1,3, 1,0 e 1,5. No banco, margem e alavancagem saem "não aplicável ao modelo banco".
  - Os outros 10 casos se comportam como o plano descreve:
    - unit com proventos 3× (1 ON + 2 PN);
    - abstenção só do indicador e do ano afetados (sem lucro, PL inicial zero, sem EBITDA, receita zero);
    - proventos de 2025 abstidos pelo calendário curto, e todos abstidos com a relação abstida;
    - cobertura 4/5 com a entrega depois do as_of;
    - 5/5 por publicação;
    - `comparavel = False` com o perímetro misto.
- **Conferência antes de gerar:** as saídas dos 10 casos foram lidas contra `qualidade._janela` e `_fonte`. A entrega em 21/10 é posterior ao dia de D (20/10), então o exercício sai da janela; a coleta por publicação vale mesmo depois do as_of. Na revisão 1, o teste do banco passou a afirmar também os lucros e a cobertura 5/5, e o provento de 2020 ganhou comentário. A coleta anterior à entrega na variante de entrega foi para `pendencias.md`.
- **Golden:** pelo predicado aprovado, as 2291 linhas antigas ficaram byte a byte iguais e na mesma ordem, e entraram só as 12 novas. O SHA passou de `1759c55f…` para `6ad83081…`, registrado em `docs/decisoes/predicados-golden-4.md`. Evidências em `outputs/F4-C10/`: o golden anterior e os dois SHAs.
- **Dificuldades:** `tests/test_analysis_service_as_of.py` (`_entrada_golden`) repete o montador de entradas do golden e passou a falhar no primeiro caso de Qualidade.
- **Como resolvi:** acrescentei o mesmo gancho, sem mudar nenhuma asserção. O arquivo não estava na lista do §5.
- **Testes:** suíte de 5418 para 5420 passed, 1 skipped, 24 xfailed. Os 12 casos novos rodam dentro dos testes existentes do golden.
- **Mutação:** não se aplica. O item só acrescenta casos de teste e apoio, sem código de produção.
- **Decisões que ficaram para o Marcos:** nenhuma.

### Checkpoint do bloco 0 — pedido da segunda rodada da R2
- **Executor:** claude-code (Opus 5.5)
- **Status:** parada no `[DECISÃO]` do checkpoint do bloco 0; a segunda rodada ainda não rodou
- **Fila curta concluída:** F4-C01 a F4-C10, mais a limpeza de caminhos dos relatórios (decisão 2 do Marcos de 25/11) e o requebro da docstring do F4-C09.
- **Segunda rodada (regra de rodadas: só o diff; só bloqueador reabre):** intervalo `2eac281..6a71281`, só commits do claude-code, auditados pela outra família, o codex: `python scripts/auditar.py codex fase --fase 4 --desde 2eac281`.
- **Revisão cruzada formal pedida ao codex nesta rodada** (decisão 3 do Marcos de 25/11): marcar "confere" ou "contesta" em `docs/loop/pendencias.md` para:
  - DD-97, já com a correção do F4-C02;
  - DD-98, o hash da renderização no F4-A11;
  - DD-99, o caso de contrato da auditoria no F4-C07;
  - DD-100, a caracterização sem mudança de código no F4-C08.
- **Depois:** se a rodada vier limpa, marcar o checkpoint do bloco 0 e liberar o bloco 1.

### F4-C11 — fix: never take a stock event species from an unreadable ISIN in the share factors
- **Executor:** claude-code (Opus 5.5)
- **Status:** [!] — parada da política §3 (teste protegido)
- **O que foi feito:** decisão do Marcos de 25/11, item entrado antes da segunda rodada. Em `fatores_acoes_b3._fator_do_par`, um ISIN ilegível fora do conjunto do emissor, dentro da janela de reconciliação, era descartado pela espécie ou pelo descarte legado do C3-03b. A correção de duas linhas o faz abster com "espécie do evento em ações não demonstrada", o mesmo motivo do C3-03b para ISIN não atribuível. Ela foi aplicada, rodada e revertida.
  - Regressão BUG-4-22: um evento próprio mais um alheio ilegível na janela (`BRALHEACNPA0` e `BRALHEACNOR0`). Os 2 casos nasceram xfail estritos (`outputs/F4-C11/regressao-antes.txt`) e passam com a correção. O controle mostra que o alheio legível continua descartado.
- **Dificuldades:** a leitura estrita (nenhum ISIN ilegível dá espécie) derruba 49 testes, pelas fixtures com ISINs próprios de dígito inválido, inclusive cinco regressões protegidas. Adotei a leitura restrita ao defeito da pendência: só o ISIN ilegível fora do conjunto do emissor. Mesmo assim, caem dois casos da regressão protegida BUG-3-60, cujo ISIN "do outro emissor", `BRLRENACNPR9`, tem dígito inválido.
- **Decisões que ficaram para o Marcos:**
  - Autorizar a troca só desse dígito (`BRLRENACNPR8`), com as asserções iguais.
  - Confirmar a leitura restrita da regra.
- **Nota de processo:** um patch com nome errado, que eu mesmo tinha acabado de criar em `outputs/`, foi apagado (`rm`). Era arquivo não rastreado; o correto fica em `outputs/F4-C11/`.

### Checkpoint do bloco 0 — pedido da segunda rodada da R2 (atualização)
- **Executor:** claude-code (Opus 5.5)
- **Status:** atualização do pedido de `57ef435`
- **O que mudou:** o F4-C11 entra antes da segunda rodada, por decisão do Marcos de 25/11, e está em `[!]`. A segunda rodada cobre o intervalo desde `2eac281` até o commit do F4-C11, quando ele sair: `python scripts/auditar.py codex fase --fase 4 --desde 2eac281`. A revisão cruzada formal pedida continua a mesma: DD-97, DD-98, DD-99 e DD-100. O Marcos aceitou o F4-C08 fechado por caracterização (DD-100), registrado em `pendencias.md`.

### F4-C11 (retomada) — segunda parada
- **Executor:** claude-code (Opus 5.5)
- **Status:** [!] — parada da política §3 (teste protegido)
- **O que foi feito:** com as decisões do Marcos de 25/11, a correção e a regressão BUG-4-22 foram aplicadas e o literal trocado por `BRLRENACNPR8`. Um dos dois casos do BUG-3-60 continuou falhando: `BRLRENACNPR8` é o ISIN real da PN da própria Lojas Renner (fixture oficial da B3). Todo ISIN legível com o corpo `BRLRENACNPR` tem esse dígito, então o "outro emissor" passa a ser o próprio emissor. Tudo foi revertido.
- **Alternativa conferida:** `BRLRE2ACNPR6`, legível, PN e com outro código de emissor. Com a correção, o BUG-3-60 passa inteiro; sem os dois descartes por emissor, os dois casos do outro emissor falham, como pede a condição de mutação manual do Marcos (`outputs/F4-C11/alternativa-BRLRE2ACNPR6.txt`).
- **Registros das decisões de 25/11:**
  - A leitura restrita foi confirmada. A diferença em relação ao Bazin e o motivo estão em `pendencias.md`: nos fatores, a pertença ao conjunto do emissor já prova a identidade; no Bazin, o conjunto pode faltar e a espécie decide o descarte.
  - A unificação dos dígitos das fixtures próprias ficou como pendência para o bloco 2.
  - O `rm` foi aceito como desvio.
- **Decisões que ficaram para o Marcos:** autorizar `BRLRE2ACNPR6` no lugar de `BRLRENACNPR8` como `ISIN_DO_OUTRO` do BUG-3-60, com as asserções iguais.

### F4-C11 (conclusão) — fix: never take a stock event species from an unreadable ISIN in the share factors
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-22, pelas decisões do Marcos de 25/11. Em `fatores_acoes_b3._fator_do_par`, um evento em ações na janela de reconciliação com ISIN ilegível **fora** do conjunto do emissor abstém com "espécie do evento em ações não demonstrada", pelo `pb.isin_legivel`, sem duplicar. O ISIN do conjunto do emissor tem a identidade provada pela pertença (leitura confirmada; a diferença em relação ao Bazin está em `pendencias.md`).
- **Fixture protegida:** `ISIN_DO_OUTRO` do BUG-3-60 passou de `BRLRENACNPR9` (dígito inválido) a `BRLRE2ACNPR6`, com as asserções iguais. O `BRLRENACNPR8`, autorizado antes, é o **ISIN real da PN da própria Renner** (fixture oficial da B3): todo ISIN legível com o corpo `BRLRENACNPR` tem esse dígito, e por isso ele não serve como "outro emissor".
- **Testes:**
  - Regressão BUG-4-22 (`tests/regressao/test_bug_4_22_isin_ilegivel_nos_fatores.py`): evento próprio mais um alheio ilegível na janela (`BRALHEACNPA0` e `BRALHEACNOR0`) abstém. Os 2 casos nasceram xfail estritos (`outputs/F4-C11/regressao-antes.txt`). O controle confirma que o alheio legível continua descartado.
  - Mutação manual (`outputs/F4-C11/alternativa-BRLRE2ACNPR6.txt`): com a correção, os 16 casos do BUG-3-60 passam; sem os dois descartes por emissor, os dois casos do outro emissor falham.
  - Suíte: 5423 passed, 1 skipped, 24 xfailed.
  - Mutação (`outputs/F4-C11/mutacao.txt`): `_fator_do_par` 130/154 = 84,4%. Os sobreviventes são do código anterior: chaves de deduplicação, textos de erro, guardas do fator acumulado e `continue` → `break`.
- **Resíduos:** evidências em `outputs/F4-C11/` e cache de mutação em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma. A segunda rodada da R2 (`python scripts/auditar.py codex fase --fase 4 --desde 2eac281`) passa a incluir este commit.

### Checkpoint do bloco 0 — resultado da segunda rodada da R2
- **Executor:** claude-code (Opus 5.5)
- **Status:** registro
- **Auditoria:** Codex, segunda rodada só do diff (`2eac281..f681c56`), com veredito "não pode seguir". O relatório está em `docs/loop/auditorias/bloco0-codex-2.md`, conferido para caminhos locais (nenhum, porque o auditor já citou caminhos relativos).
  - Bloqueios: (1) a versão da DFP se perde quando o seletor recua para o exercício anterior; (2) a CVM pode consumir o ZIP de outra execução depois da conferência do hash.
  - Os bloqueios do Bazin e do relatório técnico estão fechados.
- **Revisões cruzadas:** DD-97 contestada, com a regra atualizada pelo Marcos; DD-98 e DD-99 conferem; a DD-100 já tinha o aceite do Marcos.
- **Decisões do Marcos (25/11):** F4-C12 e F4-C13 na fila. As ressalvas vão para `pendencias.md`, para o bloco 2. Depois, a terceira rodada só sobre o diff dos dois itens, com o comando exato entregue ao Marcos antes de rodar.

### F4-C12 — fix: carry the proven DFP version when the selector falls back to the previous year
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-23, bloqueio 1 da segunda rodada da R2.
  - `CVMProvider.exercicio_e_versao_mais_recente` cobre também o recuo. Sem exercício do ano corrente comprovado, inclusive quando o ZIP do ano dá 404, procura no ZIP do exercício anterior a maior versão com `DT_RECEB < D`. Sem versão comprovada, levanta `ValueError` ("DFP do exercício anterior (...) sem versão entregue antes do corte"): a série se abstém e o snapshot fica sem CVM (`cvm_disponivel = False`).
  - A busca passou para `_versao_comprovada(arquivo, cd_cvm, referencia, ano)`, com o mesmo laço, agora parametrizado pelo ano, e o tratamento do 404 para `_dfp_do_ano`.
  - `exercicio_anual_mais_recente`, que devolve só o ano e serve às datas passadas (que leem pelo recorte do F3-3d), mantém a regra: sem exercício do ano comprovado, o anterior.
- **Testes:**
  - Regressão BUG-4-23 (`tests/regressao/test_bug_4_23_dfp_ano_anterior_fora_do_corte.py`), com corte em 16/06/2026 e o exercício 2025 com V1 entregue em 15/06 (R$ 100 mil) e V2 em 16/06 (R$ 900 mil). O seletor devolve (2025, "1"), e a cascata de hoje lê a V1 no snapshot e na série (antes, R$ 900 mil). Sem versão comprovada, abstém. Esses 3 casos nasceram xfail estritos (`outputs/F4-C12/regressao-antes.txt`).
  - O controle confirma que a API só do ano continua recuando.
  - Revisão 1: entraram dois testes, a cascata de hoje sem versão comprovada (`cvm_disponivel = False`, série abstida com o motivo, sem lucro) e o recuo com o ZIP do ano em 404. O efeito sazonal apontado pela revisão foi para decisão do Marcos em `pendencias.md`: de janeiro até a entrega da DFP do ano anterior, a análise de hoje fica sem CVM.
  - Suíte: 5429 passed, 1 skipped, 24 xfailed.
- **Mutação** (`outputs/F4-C12/mutacao-resumo.txt`): `exercicio_e_versao_mais_recente` 28/28; `exercicio_anual_mais_recente` 19/19; `_versao_comprovada` 79/80; `_dfp_do_ano` 15/17. Os sobreviventes, `getattr` sem padrão no 404 e `fim >= referencia`, que é equivalente no corte diário, são do código movido.
- **Decisões que ficaram para o Marcos:** uma, o efeito sazonal de janeiro a março na análise de hoje, em `pendencias.md`.

### F4-C13 — fix: only use the run's collection time for the bytes the consumer actually read
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** BUG-4-24, bloqueio 2 da segunda rodada da R2. O download da CVM mantém sob `.execucao` o ZIP privado da execução em um diretório por SHA-256, criado antes da troca atômica do destino compartilhado e associado ao destino após a publicação bem-sucedida. No caminho de cache válido, a execução continua usando sua cópia, quando existe. A cópia usa hardlink com fallback para cópia física, substitui a cópia privada anterior do mesmo conteúdo e remove diretórios com mais de 24 horas. O COTAHIST também pode receber a cópia privada porque usa o mesmo downloader; ele usa o hash do ZIP, sem coleta adiantada da proveniência. A data real continua no registro persistido.
- **IF.data:** o retorno recém-baixado já vinha da memória e a checagem do BUG-4-16 recusava a substituição no momento do download. A retomada reproduziu outro intercalamento, no cache fresco e no antigo: B é lido, A (marcado pela execução) é republicado antes do registro, e a coleta podia ser adiantada para B. O hash dos bytes lidos ou serializados segue até o registro no mesmo chamado. A proveniência devolvida por `capital` usa o registro produzido na leitura, em contexto próprio do chamado. Se esse registro tiver outro hash, o IF.data abstém com o motivo da troca.
- **DD-97 (decisão do Marcos de 25/11):** a coleta adiantada só vale para os bytes consumidos. O hash marcado deve bater com o registrado, o do arquivo e o consumido quando informado. Na divergência entre a marca e os bytes consumidos, vale a coleta real correspondente e a guarda normal decide, inclusive por abstenção.
- **Revisão cruzada:** DD-97 contestada no desenho anterior e atualizada pela decisão de 25/11; DD-98 confere (SHA do trecho renderizado no pai e em `c21306d`, com mudanças só na Carteira); DD-99 confere (banco vazio criado pelo teste, asserção preservada, e BUG-4-21 cobre o banco ausente). DD-100 já aceita pelo Marcos.
- **Regressão:** os três casos vermelhos originais constam de `outputs/F4-C13/regressao-antes.txt`. Os dois intercalamentos adicionais do IF.data ficaram xfail estritos contra o provedor anterior (`regressao-ifdata-antes.txt`). Os testes finais também verificam o controle sem troca, a remoção da cópia prévia no fallback, o limite estrito de 24 horas e a continuação da limpeza quando uma remoção falha.
- **Resíduos:** evidências locais em `outputs/F4-C13/` e cache do mutmut em `mutants/`.
- **Para o Marcos revisar:** a abstenção sazonal do F4-C12 e a vinculação por arquivo privado da CVM estão registradas para ratificação no checkpoint.
- decisão delegada DD-101: efeito sazonal na análise de hoje de companhia com exercício civil → manter a abstenção explícita da série e do snapshot CVM enquanto a DFP do exercício anterior não tiver versão com entrega comprovada antes do corte. A Qualidade perde essa série no período (classe 1, desempate 1; alternativa: recuar até o último exercício comprovado, o que muda a seleção). Provisória, para ratificação do Marcos no checkpoint.
- decisão delegada DD-102: identidade dos bytes consumidos da CVM → oferecer ao leitor o caminho privado por execução e SHA-256 do ZIP validado antes da publicação atômica. A proveniência confere o SHA-256 desse mesmo arquivo. Hardlink, com cópia quando indisponível; uma troca no destino compartilhado ou outro conteúdo baixado na mesma execução preserva os caminhos já entregues. Esta é a garantia por construção adotada no lugar de recalcular o hash em cada parser (classe 3, desempates 4 e 6; alternativas: passar os bytes e o hash por cada leitor ou abster diante de troca detectada). Revisão cruzada pela outra família e ratificação no checkpoint.
- **Revisão 1:** encontrou dois problemas. O caminho privado agora distingue conteúdos baixados na mesma execução, e o IF.data abstém quando os bytes lidos e os registrados divergem. Os três casos foram confirmados em xfail estrito contra o stage da primeira revisão (`outputs/F4-C13/regressao-revisao-antes.txt`).
- **Revisão 2:** confirmou os intercalamentos da primeira rodada e identificou que a coleta e o hash podiam vir de duas versões do caminho. O registro novo usa o mtime e o hash do mesmo descritor aberto. O teste intercala a troca na abertura e ficou xfail estrito contra o stage anterior (`outputs/F4-C13/regressao-revisao-2-antes.txt`). A limpeza por idade e a substituição de cópia do mesmo hash podem interromper a leitura; diante da indisponibilidade do ZIP, vale a abstenção permitida pelo aceite.
- **Revisão 3:** confirmou o vínculo entre mtime e hash e observou que uma publicação mal-sucedida podia deixar o caminho privado selecionado. O contexto agora só seleciona a cópia se a publicação terminar. Uma regressão confirma que, após a falha, a próxima chamada lê o cache público publicado pela outra execução. O teste ficou xfail estrito contra o stage anterior (`outputs/F4-C13/regressao-publicacao-antes.txt`).
- **Gate:** 5442 passaram, 1 pulado e 24 xfail esperados, incluindo o [e2e] de hoje e a equivalência. Ruff do CI e Ruff completo nos diretórios do protocolo passaram. Os arquivos alterados não acrescentam diagnósticos ao Ruff completo. Golden igual ao HEAD (SHA-256 `6ad8308191a7c971…`).
- **Triagem do mutmut:** em `baixar_arquivo` (82/115), os 33 sobreviventes são das linhas anteriores ao item. 22 alteram só logs; o 18 estende um laço que já encerra na tentativa final; o 53 muda só a mensagem de erro do ZIP; os demais exercitam timeout, streaming, tamanho dos blocos e validação CRC, fora da mudança da coleta. Em `_buscar` (71/92), cinco alteram só logs (51–55); o 5 muda o texto de erro legado e 20–21 mudam só o texto de erro novo. `UTF-8` e `utf-8` são equivalentes (34, 62, 81). Nos mutantes novos 11 e 13 a passagem do hash à proveniência é omitida, mas a checagem independente do hash que volta com o registro ainda valida o vínculo ou abstém. Timeout, diretório e escapamento JSON são legados (39, 42, 65, 67, 69, 76, 78, 79). O mutante 35 omitia o hash no cache válido e sobrevivia na rodada anterior. O controle sem troca entrou e matou esse mutante, que causava abstenção indevida (`outputs/F4-C13/mutante-buscar-35-controle.txt`).
- **Mutação:** os alvos da proveniência ficaram acima de 80%: `marcar_baixado` 36/36, `caminho_da_execucao` 8/8, `_limpar_copias_antigas` 8/8, `_lido_na_execucao` 28/31 (90,3%); `_registrar` do IF.data 28/30 (93,3%). Execução com dois filhos em `outputs/F4-C13/mutacao-codex-publicacao.txt`, com a edição de cada sobrevivente em `mutacao-triagem-codex.txt`.

### F4-C14 — fix: preserve the proven DFP reference and version in both readers
- **Executor:** claude-code
- **Status:** sucesso
- **O que foi feito:** BUG-4-25, bloqueio da terceira rodada da R2 do bloco 0. O seletor carrega exercício, versão e referência da DFP cuja entrega foi comprovada. Snapshot e série encaminham o mesmo par versão/referência para a leitura. A DRE deve conter o documento selecionado. Se ele estiver indisponível, o snapshot fica sem CVM e a série anual registra a abstenção. As interfaces anteriores de seleção por ano e por ano/versão continuam disponíveis.
- **Regressão [e2e]:** ZIPs sintéticos montados em memória, com parser e índice reais. No corte de 16/06/2026, ambos liam os R$ 900 mil de dezembro entregue em D e continuavam usando dezembro quando a DRE de setembro ficava indisponível. Os quatro xfails estritos foram confirmados antes da correção, inclusive com execução separada das asserções, em `outputs/F4-C14/`. Depois da correção, os quatro casos passam sem marca e verificam a referência de setembro, a versão 1, os R$ 100 mil e a abstenção quando a DRE comprovada some.
- **Complemento ao teste protegido BUG-4-23:** foi acrescentada apenas a asserção do lucro da linha de 2025 na série, preservando os literais e as asserções existentes.
- **Verificação:** gate, mutação com dois filhos e revisão do diff, com evidências em `outputs/F4-C14/`. Golden com SHA-256 `6ad8308191a7c971e6b9e609412c49aee799b57f0b4e5af2a51117b13f361007`.
- **Decisão delegada DD-101:** mantém a abstenção enquanto faltar prova de entrega anterior ao corte para a DFP do exercício anterior. A sonda do bloco 1 vai medir por data e companhia os quadros de Qualidade indisponíveis (`pendencias.md`).

### Checkpoint do bloco 0 — 26/11/2026
- **Executor:** codex
- **Status:** bloco 0 encerrado, sem bloqueador pendente na R2. O Gemini, de outra família que o executor registrado do F4-C14, deu «Pode seguir» na quarta rodada (`docs/loop/auditorias/bloco0-gemini-4.md`, intervalo `acebb0d..f110c5c`). A terceira rodada (`outputs/auditorias/auditoria-fase-4-codex-3-relatorio.md`) detectou a perda de referência corrigida no F4-C14. A revisão do Claude (chat) sobre o F4-C13 ficou sem bloqueador e recomendou a ratificação da DD-102.
- **Decisão do Marcos:** DD-97, DD-98, DD-99, DD-100, DD-101 e DD-102 ratificadas. Mantida a abstenção sazonal da DD-101. A sonda F4-D15 mede os quadros de Qualidade indisponíveis por data de análise e companhia, destacando essa causa. P1 já executado no F4-C10.
- **Bloco 1:** liberado em 26/11/2026 com duas semanas, até 10/12/2026. As três ressalvas do Gemini 4 ficam no bloco 2, em `pendencias.md`.

### F4-D01 — proposta da ficha FII 1.4
- **Executor:** codex
- **Status:** redação entregue. A fila para no [DECISÃO] do Marcos, antecipado conforme pedido de 26/11/2026.
- **Escopo:** proposta de continuidade histórica pelo Informe Mensal da CVM e COTAHIST, opções do P2 e P/VP descritivo. A ficha distingue a banda de VP medida no L2 da proposta de limiar de preço a validar.
- **Pendente:** preparar F4-D01b a F4-D01d quando o Marcos liberar a retomada, fazer a auditoria FICHA conjunta e obter aprovação escrita da ficha e do P2. Implementação na ordem já prevista na fila.

### F4-D01 — revisão da proposta FII 1.4 (26/11/2026)
- **Executor:** claude-code
- **Status:** proposta revisada a pedido do Marcos, após leitura do Claude (chat). P2 aberto.
- **Escopo:** o exemplo 5 para 4 demonstra a falha das duas bandas isoladas. A proposta exige aumento compatível do PL total para aceitar emissão, com motivo próprio de abstenção e calibração com os dados reais do L2 antes do F4-D02. O aceite fixa o trio do Informe no produtor e no consumidor, com versão entregue em D excluída. COTAHIST do fim da última competência até D e validação de preço incluindo março de 2020. P/VP mostra competência e idade do VP, limitada a três meses.

### F4-D01b — proposta da ficha de identidade dos proventos
- **Executor:** claude-code
- **Status:** redação entregue para auditoria FICHA e decisão escrita do Marcos.
- **Escopo:** centraliza a base da decisão 33 (com DD-06, DD-90, decisões 43 e 51), a guarda de código CVM na data, os controles de raiz reciclada e as exceções C1–C7. As fichas do Bazin e do backtest apontam para a regra comum.

### F4-D01c — proposta da ficha de Graham e Lynch com o FRE
- **Executor:** claude-code
- **Status:** redação entregue para auditoria FICHA e decisão escrita do Marcos.
- **Escopo:** conta f de 2010 a 2019, versão com entrega anterior a D, conferência da escala pelo LPA da DRE e proveniência dos dois documentos. A ficha registra os limites do total ex-tesouraria sem espécie e o piso de cobertura do F4-D12. Graham, Lynch e o levantamento apontam para a regra operacional por ação.

### F4-D01d — proposta da ficha de demonstrações individuais
- **Executor:** claude-code
- **Status:** redação entregue. As quatro propostas aguardam auditoria FICHA conjunta e as quatro decisões escritas do Marcos.
- **Escopo:** prova do zero de controladas no BPA individual da mesma DFP, com pares exatos para empresa e banco conferidos nos ZIPs da CVM. PL e lucro individuais com proveniência «individual, sem controladas». Exemplos BRAP3 e ABCB4, controles negativos e os 37 pares GA2b fora da exceção.
- **Parada solicitada:** após o F4-D01d. O script aceita um único `--arquivo`; a ficha FII é a entrada e o foco pede leitura cruzada e veredito separado para as quatro propostas. Auditoria a executar na retomada, antes de aprovar as fichas.

```bash
python scripts/auditar.py codex ficha --fase 4 --arquivo docs/metodologia/fii.md --foco 'Auditoria FICHA conjunta da Fase 4. Leia a proposta FII 1.4 em docs/metodologia/fii.md (§3d), F4-D01b em docs/decisoes/identidade-proventos-4.md e os vínculos em docs/metodologia/bazin.md e docs/metodologia/backtest.md, F4-D01c em docs/metodologia/por-acao.md, docs/metodologia/graham.md, docs/metodologia/lynch.md e docs/decisoes/acoes-por-exercicio-3.md, e F4-D01d em docs/metodologia/por-acao.md e docs/metodologia/bancos.md. Refaça as contas de exemplo, confronte fontes, cortes, proveniência, abstenções e aceites com as decisões 45, 52, 53 e 55 e dê um veredito por ficha.'
```

### F4-D01 — revisão após a primeira auditoria FICHA (26/11/2026)
- **Executor:** codex
- **Escopo:** D1/D2 fixam banda, monotonicidade de cotas, guarda calibrável de PL, cobertura de pregões e prova própria de base do P/VP. O exemplo histórico usa o fechamento de 16/10 no corte de 19/10. Corte do Informe e juntas D16 explicitados.
- **Independência:** a ficha FII 1.4 ainda requer leitura de família diferente da do Codex. A rodada 2 será conferida pelo Claude no chat e pelo Gemini, sobre o diff e com reabertura apenas por bloqueador.

### F4-D01b — revisão após a primeira auditoria FICHA (26/11/2026)
- **Executor:** codex
- **Escopo:** D3 define par CDAM, igualdade pela DD-06, controle de dupla contagem, retorno independente com fluxos da TAEE11 e preços sintéticos, prova histórica C4 e recuperação do código de deslistada. Juntas e fronteiras de disponibilidade registradas.

### F4-D01c — revisão após a primeira auditoria FICHA (26/11/2026)
- **Executor:** codex
- **Escopo:** D4 fixa o LPA de conferência, a convergência entre classes, a primazia da unidade documental e a independência da prova de base acionária. Junta e rastreabilidade D16 registradas. Ajustado também o arredondamento do oráculo de retorno do exemplo TAEE11 após reconferência em decimal.

### F4-D01d — revisão após a primeira auditoria FICHA (26/11/2026)
- **Executor:** codex
- **Escopo:** D5 fixa a precedência sobre tabela e matriz bancárias, a prova de perímetro de abertura e continuidade, a guarda de DVA e o aceite que separa roteamento de elegibilidade. Juntas D16 registradas.
- **Parada:** quatro decisões seguem abertas. Rodada 2 usa somente o diff desde 800dc4b, base final da rodada 1. Só bloqueador reabre uma ficha. FII 1.4 ainda requer leitura independente pelo Claude no chat e pelo Gemini. Auditoria pendente.

### F4-D01 — revisão após a rodada 2 do Claude no chat (03/12/2026)
- **Executor:** claude-code
- **Escopo:** o bloqueio da rodada 2 (o aceite pedia veto documental de bonificação com PL crescente, sem fonte de eventos no caminho histórico) vira limite conhecido do método na ficha FII 1.4 (§3d): passa pelos números, fica declarado, sem teste de veto, e o aceite é medir a ocorrência no F4-D15 com os eventos de cota da B3 conhecidos na data da sonda (só para medir). O veto por evento documentado vale só onde há fonte no corte (caminho de hoje, §3a). Ressalvas no mesmo commit: `q > 0` abstém até o Marcos aprovar o `k_PL`; calendário de pregões nomeado (`proventos_b3.calendario_do_banco` sobre o COTAHIST do banco único, regra de calendario-proventos-3.md §2); tolerância de zero pregões é padrão inicial e o F4-D02 reporta as abstenções que ela causa. Fila: F4-D03 exige fundo com 13 meses sem redução de cotas (HGLG11 abstém pela redução de 32 cotas em agosto/2026); F4-D15 mede o limite conhecido.
- **Revisão leve:** aprovada; ressalvas médias aplicadas no mesmo commit (teto de +192 e teste de emissão em abstenção enquanto o `k_PL` não for aprovado; contagem zero por construção no F4-D15, sem valer como ausência do risco; medição fora de análise, fixture e golden).
- **Gate:** Ruff, diff, golden (SHA-256 6ad8308191a7c971…) e escopo verdes; suíte com 4 falhas, 5442 passed, 1 skipped, 24 xfailed (`outputs/f4-d01-rodada2-claude-gate.txt`). As 4 falhas são do `tests/test_analise_de_hoje_e2e.py` (ABEV3, TAEE11 e HGLG11 da matriz e o FII sem DY da cascata) e se repetem no HEAD c0df8ef limpo, numa worktree temporária: o E2E usa `as_of=agora` e, em 03/12/2026, os motivos esperados da matriz mudaram com o relógio (Graham passa a «modelo da demonstração não demonstrado no BPP consolidado»; o FII sem DY passa a abster). Independe deste diff, que é só documentação. Achado para o Marcos decidir; nenhum código escrito.
- **Parada:** a ficha segue em `[DECISÃO]`; nenhuma auditoria rodada nesta sessão.

### F4-C15 — relógio do cache no cenário do E2E de hoje (03/12/2026)
- **Executor:** claude-code (GOAL escrito para o codex; o Marcos confirmou a execução pelo claude-code nesta sessão)
- **Sintoma:** o gate de 03/12/2026 falhou em 4 casos de `tests/test_analise_de_hoje_e2e.py`, também no c0df8ef; em 26/11 passavam.
- **Causa provada:** o `cascata` fixa o relógio do `market_engine` e do `config` no clique (20/11/2026 15:00 UTC) e semeia os ZIPs da CVM com `mtime` cinco minutos antes, mas `cvm_download.is_fresh` mede a validade de sete dias com o `datetime.now()` da máquina. Reproduzido sem rede e sem relógio real, fixando só o relógio do `cvm_download`: 4 passed em 27/11/2026 11:54 (horário local, −03:00) e 4 failed em 11:56, exatamente sete dias depois do `mtime`. Vencido o cache, a cascata tenta baixar, a borda do teste devolve 404 a todo `.zip` e as lentes se abstêm. Hipóteses (b), filtro do F4-C14, e (c), mudança de dados, descartadas: com o relógio do cache em 26/11, o HEAD atual (com F4-C13 e F4-C14) passa com os mesmos recortes. A hipótese (a) só em parte: o caminho de download do F4-C13 é exercitado, mas não é a origem da falha. Defeito do cenário de teste; produção sem mudança.
- **D27:** `tests/regressao/test_bug_4_26_e2e_de_hoje_cache_pelo_relogio_real.py` fixa o relógio da máquina oito dias depois do clique e reaproveita as asserções do E2E sem mudá-las; vermelho com xfail estrito em `outputs/F4-C15/vermelho.txt` (as mesmas 4 falhas), verde em `outputs/F4-C15/verde.txt` (8 passed com o E2E).
- **Correção:** a fixture `cascata` passa o mesmo `_Relogio` ao `cvm_download`. Asserções do E2E intactas.
- **Mutação:** nenhuma função de produção tocada; a mutação equivalente da correção (retirar a linha) é morta pela regressão, como mostra o vermelho.
- **Gate:** `python scripts/gate.py --item F4-C15` (`outputs/F4-C15/gate.txt`): 5450 passed, 1 skipped, 24 xfailed; Ruff CI e completo verdes; diff limpo; golden igual (SHA-256 6ad8308191a7c971…); nada fora da linha do item.
- **Testes:** antes, 4 failed, 5442 passed, 1 skipped, 24 xfailed; depois, 5450 passed (os 4 do E2E voltam e entram os 4 da regressão).
- **Resíduos:** o `I001` (ordem dos imports) de `tests/test_analise_de_hoje_e2e.py` já existia no HEAD e fica fora deste item. As leituras de `date.today()` em `market_engine.py`, `cvm_provider.py` e `cvm_fii_provider.py` só valem com `as_of` nulo, e o E2E passa `as_of`; o `time.time()` de `proveniencia._limpar_copias_antigas` compara com o `mtime` real das cópias da própria execução. Nenhum dos dois afeta o cenário hoje.


### Aprovações do Marcos de 03/12/2026 — docs: record the approval of the block 1 sheets
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** registradas em `docs/decisoes/decisoes-fase4.md` as decisões do Marcos de 03/12/2026: fichas F4-D01b, F4-D01c e F4-D01d aprovadas como estão em `c0df8ef` (auditoria FICHA do Codex, rodada 1, e do Claude no chat, rodada 2, sem bloqueador); ressalva do F4-D05 (antes do C4, dizer se há resposta histórica do GetDetail arquivada e datada; sem ela, C4 abstém sempre e ganho zero); F4-C15 aprovado (Codex rodada 4 sem achado); ficha FII 1.4 não aprovada, com a decisão sobre o corte do COTAHIST que fecha o bloqueio da rodada 4. Os três `[DECISÃO]` de ficha marcados `[x]` na fila; o da FII 1.4 segue aberto.
- **Dificuldades:** o `scripts/fila.py proximo` devolve 3 no `[DECISÃO]` da FII 1.4, que fica antes do F4-D04 na ordem do arquivo; pela fila, esse `[DECISÃO]` só condiciona F4-A07b, F4-D02 e F4-D03.
- **Como resolvi:** a ordem de execução segue a da fila a partir do F4-D04 (instrução do Marcos); a parada da FII 1.4 acontece ao chegar no F4-A07b.
- **Testes:** só documentação; gate do item.
- **Resíduos:** nenhum.
- **Decisões que ficaram para o Marcos:** ficha FII 1.4 (volta ao Codex só pelo diff); `k_PL`; tolerância de pregões.
- **Para o Marcos revisar:** a redação da decisão do corte do COTAHIST em decisoes-fase4.md.

### F4-D01 — docs: cut the FII 1.4 trading calendar at loads generated before the date
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso (ajuste da redação; o F4-D01 já estava `[x]` e o `[DECISÃO]` da ficha FII 1.4 segue aberto, à espera da rodada do Codex sobre este diff e da aprovação do Marcos)
- **O que foi feito:** aplicada à ficha FII 1.4 (§3d, D2) a decisão do Marcos de 03/12/2026 sobre o bloqueio da rodada 4 do Codex (`outputs/auditorias/auditoria-fase-4-codex-4-relatorio.md`): só carga do COTAHIST com geração anterior a D; filtro das cargas elegíveis antes de montar os pregões; intervalo até o último pregão anterior a D (D fora, como em `b3_cotahist.cotacoes_ate`; dia sem sessão não conta); carga em D ou depois nunca prova cobertura nem fornece pregão ou fechamento. Como `precos` é só de inserção e guarda o hash da carga que inseriu a linha, só vale linha com hash de carga elegível; a linha inserida antes por carga posterior não é usada (zero conflitos na elegível não prova que ela continha a linha), e o intervalo que dependa dela abstém. Intervalo explicitado: da âncora (último fechamento elegível até o fim da competência) ao último pregão anterior a D. Limite da decisão 44 herdado e declarado. O F4-D02 passa D ao produtor do calendário (`calendario_do_banco` não recebe o corte hoje). Aceite 1 com os três casos pelo produtor real (nas duas ordens de carga) e o relatório de abstenções por lacuna com a causa; aceite 4 com denominador, cobertura da fonte de eventos e regra de associação da bonificação à competência, e zero estrutural sem `k_PL`. Fila: aceites do F4-D02 (teto +192 sem `k_PL`, três casos, relatório) e do F4-D15 alinhados.
- **Dificuldades:** a regra "filtrar antes" esbarra no banco só de inserção: a linha repetida por uma carga anterior carregada depois não guarda o hash dela.
- **Como resolvi:** prova da linha só pelo hash da carga elegível, conferido no código (`b3_cotahist._gravar` grava o hash de quem inseriu; a repetição só conta no resumo). A revisão leve (rodada 1) recusou a versão com `total_conflitos = 0`: zero conflitos não prova que a elegível continha a linha.
- **Testes:** só documentação; gate do item.
- **Resíduos:** nenhum.
- **Decisões que ficaram para o Marcos:** aprovação da ficha FII 1.4 depois da rodada do Codex sobre este diff; `k_PL`; tolerância de pregões.
- **Para o Marcos revisar:** com a carga posterior carregada antes da anterior, a regra abstém o intervalo que dependa das linhas inseridas pela posterior (lado seguro; a ordem normal de carga, cronológica, passa). Limite da decisão 44 herdado: carga elegível que parou antes de um pregão real anterior a D não é detectável sem carga posterior.


### F4-D04 — fix: map unit ISINs and decompose units in historical returns
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-27 (decisão 53, causa C3; ficha F4-D01b aprovada em 03/12/2026, D3). `ESPECIE_DO_ISIN` ganha `CDAM` → UNT, lido por `proventos_b3.especie_do_isin` (posições 7 a 11 para ação; 7 a 10 para o certificado da unit, cujo quinto caractere é o número de emissão). `conferir_emissor` usa o mapeamento na regra (a) e, pela D3, aceita o provento CDAM do complemento sem linha UNT quando cada componente da composição documentada tem exatamente uma linha na mesma data com e natureza e a soma em decimal, arredondada a quatro casas para cima, é igual ao valor CDAM (`_unit_confere`). `b3_proventos.proventos_ate` recebe o código CVM do ativo (coleta de outro código abstém com «código CVM da coleta X diverge do ativo Y») e a composição para a D3; `relacao_ate` passa o código CVM que já recebia. No backtest, `_retornos` decompõe a unit pela composição do FCA mais recente entregue até T (`_composicao_unit`, sobre `_linha_fca`, extraído de `_estado_terminal` sem mudar o comportamento), soma componente × quantidade e ignora as linhas UNT (contadas uma vez); composição ausente ou ilegível abstém com «unit sem composição válida»; o código CVM vem do cadastro pelo CNPJ (`_codigo_cvm`).
- **Dificuldades:** (1) o mapeamento global mudaria `_cruzamento` e os eventos em ações (um ISIN CDAM viraria UNT e deixaria de contar para a ON e a PN); (2) a soma pela D3 exige a composição, que a coleta não tem; (3) o mutmut não roda na cópia sem `logging_config.py`, e copiá-lo à mão quebra a regressão BUG-4-01.
- **Como resolvi:** (1) `_cruzamento`, `_evento_de_acoes_na_janela` e `fatores_acoes_b3` continuam lendo as posições 7 a 11, sem efeito do `CDAM` (controle na regressão); (2) a composição entra pelo leitor (`proventos_ate` → `_identidade_com_o_pregao`), e só o retorno da unit no backtest a passa hoje; a cascata de hoje e o Bazin histórico seguem sem a soma pela D3 (sem linha UNT, abstêm como antes); nos dados reais a relação da Taesa, da Klabin e da Sanepar traz linhas UNT, e a identidade passa pelo mapeamento (simulação só de leitura no banco local: as três passam em 2021 e 2023); (3) script focado `outputs/F4-D04/mutar.py`, como no F4-C12.
- **Fora da linha do item:** `sentinela/data/providers/b3_proventos.py` (leitor com código CVM e composição) e `tests/test_backtest_pit_retornos.py` (dois testes antigos com a regra anterior: o ISIN CDAM como exemplo de espécie não mapeada passou a ACNPZ; o contrato da chamada ao leitor ganhou `cd_cvm` e `acoes_por_unit`). Nenhum teste enfraquecido.
- **Regressão (D27):** `tests/regressao/test_bug_4_27_unit_cdam_identidade_e_retorno.py`, pelos produtores reais (`coletar`, `gravar_proventos`, COTAHIST, FCA e `_retornos`). Vermelho: 13 xfail estritos, cada um pelo motivo certo (`outputs/F4-D04/vermelho.txt`). Verde: 26 passed (com os casos das revisões, inclusive o controle C8 do evento de outra raiz). Retorno da unit 6,61602628525% (oráculo da ficha) com e sem linha UNT; código CVM divergente abstém; raiz reciclada por outro código (coleta mais antiga) sem efeito; divergência de 0,0001, composição ausente, errada, componente ausente e distribuição ambígua abstêm; componentes com valores distintos e os dois empates do arredondamento.
- **Revisão 1 (`/review-diff`, PODE COMMITAR, ressalvas médias aplicadas no mesmo item):** (a) linha UNT no horizonte sem as linhas de todas as componentes na mesma data ex e natureza abstém (`MOTIVO_UNIT_SEM_COMPONENTES`; D3, componente ausente), em vez de o provento sumir do retorno; (b) evento em ações no ISIN de uma componente da unit (mesma raiz), no horizonte, abstém (`MOTIVO_EVENTO_DE_COMPONENTE`), em vez de ser descartado; (c) teste da divergência de código CVM também pelo `relacao_ate` (Bazin histórico). Vermelho de (a) e (b) contra o stage revisado em `outputs/F4-D04/vermelho-revisao.txt` (3 falhas; o caso (c) já passava). Os quatro casos de soma e arredondamento entraram depois do vermelho inicial, como reforço da mutação. Ficam registradas sem mudança: a composição é a do FCA mais recente entregue até T, aplicada a todo o horizonte (como diz a ficha); o código CVM vem do cadastro atual pelo CNPJ; e a soma pela D3 compara a relação, que em geral traz quatro casas, então tende a abster quando as parcelas já vêm arredondadas (lado seguro; os dados reais trazem a linha UNT).
- **Revisão 2 (`/review-diff`, PODE COMMITAR, ressalva média aplicada):** os laços de eventos sem prova e sem data ex também descartavam o evento no ISIN de uma componente da unit; agora o mesmo critério (`da_componente`: unit, mesma raiz, espécie da composição) os conta, e o retorno abstém com o motivo do leitor. Vermelho em `outputs/F4-D04/vermelho-revisao-2.txt` (2 falhas). Fica registrada a sugestão de conferir a soma das componentes contra a linha UNT da relação no retorno (abstenção se a composição do FCA em T não valer no horizonte): não aplicada, por ser regra nova fora da D3 (que só pede a soma pelas componentes); vai para o Marcos.
- **Mutação** (`outputs/F4-D04/mutacao.txt`, `mutacao-resultados.txt`): `_retornos` 557/580 depois das revisões (`outputs/F4-D04/mutacao-retornos.txt`; 504/524 antes; o mutante 397, sem a guarda da raiz, foi morto pelo controle C8 do evento), `proventos_ate` 135/160, `relacao_ate` 121/139, `_identidade_com_o_pregao` 60/71, `conferir_emissor` 95/97, `_unit_confere` 54/54 (depois dos casos novos; antes 49/54), `especie_do_isin` 10/11, `_linha_fca` 31/33, `_composicao_unit` 15/16, `_codigo_cvm` 24/25, `_estado_terminal` 61/63. Sobreviventes do código novo equivalentes (`outputs/F4-D04/sobreviventes-novos.txt`): `str(isin or "XXXX")`, `cnpj or True` (o `_linha_fca` sem CNPJ já devolve nada) e `<` em vez de `<=` nas colunas do cadastro.
- **Testes:** antes 5450 passed, 1 skipped, 24 xfailed; depois 5476 passed, 1 skipped, 24 xfailed (`outputs/F4-D04/gate.txt`); Ruff CI e completo verdes; golden igual (SHA-256 6ad8308191a7c971…).
- **Resíduos:** evidências em `outputs/F4-D04/`; cache do mutmut em `mutants/`.
- **Decisões que ficaram para o Marcos:** ligar a soma pela D3 também na cascata de hoje e no Bazin histórico (composição do índice no corte) fica para depois, por não ter ganho medido (os dados reais trazem as linhas UNT).
- **Para o Marcos revisar:** a conferência do código CVM da coleta passou a valer em todo retorno do backtest e no Bazin histórico quando o código do ativo é conhecido (regra da ficha F4-D01b, «Fontes, identidade e corte»); o levantamento mediu zero casos de código divergente (C8). Ressalva do F4-D05 respondida antes do item: as únicas respostas do GetDetail guardadas são as das coletas de 12, 16 e 19/11/2026 (543 coletas); não há resposta histórica arquivada e datada.


### F4-D05 — test: keep the C4 identity abstention without an archived B3 detail
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso (sem código de produção, por decisão do Marcos de 03/12/2026)
- **O que foi feito:** ressalva do Marcos ao aprovar a ficha F4-D01b: antes de codificar o C4, dizer se existe no projeto resposta histórica do GetDetail arquivada e datada. **Não existe.** As únicas respostas guardadas são as das coletas de 12, 16 e 19/11/2026 (543 linhas em `proventos_coletas` do banco local, consulta só de leitura), atuais e não históricas; não há arquivo do GetDetail em `data/`, `outputs/` nem nas fixtures. Pela ficha aprovada (D3, «C4, vínculo histórico»), o CODISI do pregão só prova a identidade com esse vínculo histórico; sem ele, o C4 abstém sempre. A linha da fila previa aceitar o ISIN do pregão com o código CVM igual, regra anterior à ficha aprovada; vale a ficha. Nenhum código de produção muda. Novo `tests/test_identidade_c4_sem_getdetail_historico.py` fixa a abstenção pelo leitor real (`coletar`, `gravar_proventos`, COTAHIST e `proventos_ate`): GetDetail sem ISIN com código CVM igual e CODISI da mesma raiz abstém com «GetDetail sem ISIN da companhia»; com código diferente, abstém pelo código; e o caso que a regra antiga da fila aceitaria (relação só com a ON, CODISI ON da mesma raiz, mesmo código) abstém (sugestão da revisão 1, aplicada).
- **Ganho esperado:** zero (o levantamento previa 135 retornos e +4 Bazin em 12 meses com a regra antiga). Vai como limitação ao F4-D16.
- **Dificuldades:** o título do commit da fila (`fix: prove identity by the CVM code...`) descreve a regra superada; o commit usa `test:` com o que de fato entrou.
- **Como resolvi:** sem bug a corrigir, não há vermelho (D27 não se aplica); o teste passa no código atual e falharia se a guarda fosse relaxada sem a fonte histórica (o caminho `novo` de `_identidade_com_o_pregao`).
- **Testes:** antes 5476 passed, 1 skipped, 24 xfailed; depois 5479 passed, 1 skipped, 24 xfailed (`outputs/F4-D05/gate.txt`); golden igual.
- **Resíduos:** nenhum.
- **Decisões que ficaram para o Marcos:** se quiser o ganho do C4, uma fonte histórica oficial do GetDetail (arquivo datado) precisa ser obtida; não há coleta nova autorizada no item.
- **Para o Marcos revisar:** nada além do ganho zero.


### F4-D06 — fix: require only the analysed species to have an ISIN in the issuer detail
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-28 (decisão 53, causa C2; ficha F4-D01b aprovada em 03/12/2026). `conferir_emissor` ganha `especies_exigidas`: com elas, a regra 33 (a) exige ISIN da companhia só para essas espécies (cada uma precisa de ISIN, senão «espécie X analisada sem ISIN da companhia no GetDetail»), e linha de espécie histórica alheia não bloqueia; espécie ilegível continua bloqueando. O leitor (`proventos_ate` → `_identidade_com_o_pregao`) só as passa com o código CVM da coleta conferido contra o do ativo (o `cd_cvm` do F4-D04) e com o ISIN do ticker no pregão comprovado da companhia (no GetDetail ou com a raiz demonstrada, decisão 43): a espécie desse ISIN e, na unit, as componentes da composição documentada (`_especies_exigidas`). Sem código conferido, sem ISIN do pregão comprovado ou, na unit, sem composição, vale a regra antiga. A identidade gravada na coleta (sem o ticker) não muda; a cascata de hoje segue a regra antiga. A espécie alheia não entra na soma: o Bazin (`serie_12_meses`) e o retorno (`_retornos`) já filtram pela espécie analisada.
- **Dificuldades:** a expectativa inicial do teste supunha a PN de 2008 entre os proventos; sem pregões guardados em volta da data com, ela fica em `sem_prova`, que o consumidor da ON descarta pela espécie.
- **Como resolvi:** a asserção passou a conferir as duas listas. O vermelho registrado (`outputs/F4-D06/vermelho.txt`) é anterior a esse ajuste e falha pela identidade («espécie PN da relação sem ISIN»), o motivo do bug.
- **Regressão (D27):** `tests/regressao/test_bug_4_28_especie_historica_sem_isin.py`, pelos produtores reais (`coletar`, `gravar_proventos`, COTAHIST, `proventos_ate`). Vermelho: 1 xfail estrito pelo motivo certo, 4 controles passando. Verde: 11 passed. Casos: ON com PN histórica e código conferido passa; código divergente abstém; sem código vale a regra antiga; ticker com CODISI de outra raiz e ticker sem CODISI antes de D seguem a regra antiga; unit com componentes com ISIN passa e com componente PN sem ISIN abstém (com uma PNB histórica alheia); espécie ilegível continua bloqueando.
- **Mutação** (`outputs/F4-D06/mutacao.txt`, `mutacao-resultados.txt`): `conferir_emissor` 120/122 depois da revisão (`outputs/F4-D06/mutacao-conferir.txt`; o 29 da primeira rodada foi morto pelo caso da espécie ilegível; sobreviventes `algum_na_relacao = None` e `continue` → `break`, de linhas anteriores), `_identidade_com_o_pregao` 71/83, `_especies_exigidas` 14/15 (sobrevivente equivalente: `isin or True`, porque `especie_do_isin(None)` devolve `None`), `proventos_ate` 138/163. Script focado `outputs/F4-D06/mutar.py`, como no F4-D04.
- **Testes:** antes 5479 passed, 1 skipped, 24 xfailed; depois 5490 passed, 1 skipped, 24 xfailed (`outputs/F4-D06/gate.txt`); Ruff CI e completo verdes; golden igual.
- **Resíduos:** evidências em `outputs/F4-D06/`; cache do mutmut em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Revisão 1 (`/review-diff`, PODE COMMITAR, ressalvas médias aplicadas):** espécie com espaço («ON », « PN») passa a bloquear com a regra restrita, em vez de ser tratada como alheia (antes bloqueava; o Bazin a normalizaria e o retorno a descartaria); laço usado como `if` trocado por `if`; teste renomeado (`test_codisi_de_outra_raiz_mantem_a_regra_antiga`). Registrado: no Bazin histórico, `relacao_ate` não passa a composição, então a unit segue a regra antiga por esse caminho (como no F4-D04); a regra nova vale para a unit só no retorno do backtest. Para ação que não é unit, o ramo «espécie X analisada sem ISIN» não é alcançável (a espécie exigida vem de um ISIN já comprovado); só a unit com componente sem ISIN chega nele.
- **Para o Marcos revisar:** a cascata de hoje (coleta pela análise corrente) mantém a regra antiga, porque a identidade é decidida na coleta, sem o ticker; LREN3 e as demais só ganham no caminho histórico, onde o levantamento mediu o ganho.


### F4-D07 — test: keep the analysed-species rule for PNA, PNB and PND history
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso (teste nascido verde, adendo 2, item 4; sem código de produção)
- **O que foi feito:** a causa C5 já está resolvida pelo F4-D06 (regra da espécie analisada) com o mapeamento do F4-A02 (`ACNPA`, `ACNPB`, `ACNPD`). Novo `tests/test_identidade_c5_preferenciais_historicas.py`, pelos produtores reais (`coletar`, `gravar_proventos`, COTAHIST, `proventos_ate`): ON com PNA e PNB históricas, PNB com PNA, PND e ON históricas, e PNA com PND histórica passam com o código CVM conferido, e só a espécie analisada entra nos proventos; código CVM divergente abstém; PNB analisada com CODISI PNB de outra raiz segue a regra antiga, e a própria linha PNB, sem ISIN da companhia, abstém (mensagem exata, que distingue a regra antiga da restrita).
- **Dificuldades:** nenhuma de código; os ISINs sintéticos precisaram do dígito verificador correto (ISO 6166) e o COTAHIST, de pregões em volta da data com para a data ex.
- **Como resolvi:** dígitos calculados por `proventos_b3.isin_legivel`; pregões de 13, 14 e 17/08/2026 (e 30/10/2026, o CODISI antes de D).
- **Testes:** antes 5490 passed, 1 skipped, 24 xfailed; depois 5495 passed, 1 skipped, 24 xfailed (`outputs/F4-D07/gate.txt`); golden igual.
- **Resíduos:** nenhum.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** o commit usa `test:` (a fila previa `fix:`), porque não houve código a corrigir.


### F4-D08 — test: keep closed ON rows from blocking the PN identity
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso (teste nascido verde, adendo 2, item 4; sem código de produção)
- **O que foi feito:** a causa C6 já está resolvida pelo F4-D06 (a regra da espécie analisada vale também do lado da PN). Novo `tests/test_identidade_c6_on_fechada.py`, pelos produtores reais e com o auxiliar do teste do C5: emissor com GetDetail só da PN e linha ON fechada na relação passa para a PN com o código CVM conferido, e só a PN entra nos proventos, com o mesmo valor; a coleta, sem o ticker, mantém a abstenção pela regra antiga; PN analisada com CODISI de outra raiz segue a regra antiga e abstém com a mensagem exata.
- **Dificuldades:** nenhuma.
- **Como resolvi:** —
- **Testes:** antes 5495 passed, 1 skipped, 24 xfailed; depois 5497 passed, 1 skipped, 24 xfailed (`outputs/F4-D08/gate.txt`); golden igual.
- **Resíduos:** nenhum.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** o commit usa `test:` (a fila previa `fix:`), porque não houve código a corrigir.


### F4-D09 — fix: accept an empty supplement when the CVM code matches
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-29 (decisão 53, causa C1; ficha F4-D01b). `conferir_emissor` ganha `complemento_vazio_aceito`: o complemento válido e vazio deixa de reprovar a regra 33 (c), e a regra (a) continua valendo. `_identidade_com_o_pregao` só o liga com o código CVM da coleta conferido (o do F4-D04) e o ISIN do ticker no próprio GetDetail (não basta a raiz do pregão). Complemento não vazio segue a DD-90; complemento não guardado continua com o motivo próprio; o homônimo da decisão 30 (coleta por outro código CVM) abstém pelo código. A identidade gravada na coleta não muda; a cascata de hoje segue a regra antiga.
- **Dificuldades:** nenhuma.
- **Como resolvi:** o auxiliar `_ler` do teste do C5 ganhou o parâmetro opcional `complemento` (os casos existentes não mudam).
- **Regressão (D27):** `tests/regressao/test_bug_4_29_complemento_vazio.py`, pelos produtores reais. Vermelho: 1 xfail estrito pelo motivo do bug («complemento sem proventos para conferir»), 4 controles passando (`outputs/F4-D09/vermelho.txt`). Verde: 5 passed. Casos: vazio com código e ISIN do GetDetail passa; homônimo por outro código abstém; sem código conferido e com o ISIN do ticker só pela raiz do pregão vale a regra antiga; complemento não vazio sem par segue a DD-90.
- **Mutação** (`outputs/F4-D09/mutacao.txt`, `mutacao-resultados.txt`): `conferir_emissor` 121/123; `_identidade_com_o_pregao` 77/89. Sobreviventes nas linhas novas equivalentes: o padrão `codigo_conferido=True` (o único chamador sempre passa o valor) e o SQL em caixa diferente.
- **Testes:** antes 5497 passed, 1 skipped, 24 xfailed; depois 5502 passed, 1 skipped, 24 xfailed (`outputs/F4-D09/gate.txt`); Ruff verde; golden igual.
- **Resíduos:** evidências em `outputs/F4-D09/`; cache do mutmut em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** como nos F4-D06 a D08, o ganho é só do caminho histórico; a coleta da análise de hoje decide a identidade sem o ticker.


### F4-D10 — fix: compare only supplement dividends dated before the cut
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-30 (decisão 53, causa C7; ficha F4-D01b). Em `conferir_emissor` com corte (decisão 51), o provento do complemento sem par e com data com no corte ou depois também sai da comparação (o corte do retorno é o dia seguinte a T, então data com em T ou antes continua exigida). O provento já pareado continua contando como evidência para a DD-90; o anúncio depois do corte continua fora; a guarda do código CVM (F4-D04) não muda. A mudança fica em `sentinela/data/proventos_b3.py`, onde a regra vive; a fila citava `b3_proventos.py`, que é o leitor que passa o corte.
- **Dificuldades:** dois testes do BUG-3-61 (`test_anuncio_no_dia_do_corte_fica_de_fora` e `test_anuncio_com_aprovacao_ilegivel_segue_comparado`) usavam data com posterior ao corte (05/04/2023) para testar a fronteira do anúncio; pela regra C7, esse provento sai pela data com.
- **Como resolvi:** a data com desses dois testes passou para 31/03/2023, antes do corte, para continuar isolando a regra do anúncio; as asserções não mudaram de força (mesmos cortes, mesmas expectativas de «ausente» e de `None`).
- **Regressão (D27):** `tests/regressao/test_bug_4_30_complemento_com_data_futura.py`, pelos produtores reais. Vermelho: 2 xfail estritos pelo motivo do bug, 4 controles passando (`outputs/F4-D10/vermelho.txt`). Verde: 9 passed. Casos: JCP com data com depois de T, anunciado antes, não bloqueia; data com no dia do corte também fica fora; data com em T e antes, sem par, continua exigida; anúncio depois do corte continua fora; código CVM divergente abstém; o provento futuro não encerra a conferência dos seguintes.
- **Revisão 1 (`/review-diff`, PODE COMMITAR, ressalvas médias aplicadas):** parágrafo F4-D10 na docstring de `conferir_emissor` (aprovação ilegível com data com no corte ou depois também fica fora); caso que fixa essa combinação; o aceite pedia «regressão BBDC», e o teste reproduz o mesmo caso (JCP mensal com data com depois de T, anunciado antes) com dados sintéticos sobre as fixtures da Taesa, pelo mesmo caminho real; o caso «o provento futuro não encerra a conferência dos seguintes» e o da aprovação ilegível entraram depois do vermelho (o primeiro para matar o mutante 119).
- **Mutação** (`outputs/F4-D10/mutacao.txt`, `mutacao-resultados.txt`): `conferir_emissor` 125/127 (o 119, `continue` → `break` na linha nova, foi morto pelo último caso); sobreviventes `algum_na_relacao = None` e o `continue` do anúncio, de linhas anteriores.
- **Testes:** antes 5502 passed, 1 skipped, 24 xfailed; depois 5511 passed, 1 skipped, 24 xfailed (`outputs/F4-D10/gate.txt`); Ruff verde; golden igual.
- **Resíduos:** evidências em `outputs/F4-D10/`; cache do mutmut em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** a mudança de data com nos dois testes do BUG-3-61.

### Decisões do Marcos de 03/12/2026 sobre a auditoria Codex 5 — docs: record the decisions on the fifth Codex audit
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** o GOAL do Marcos de 03/12/2026 veio escrito para o Codex; o Marcos confirmou a execução pelo claude-code. Registradas em `docs/decisoes/decisoes-fase4.md`, em `docs/loop/pendencias.md` e nas fichas as respostas às três perguntas da auditoria Codex 5 (`outputs/auditorias/auditoria-fase-4-codex-5-relatorio.md`, veredito "não pode seguir") e a ressalva do C4: (a) FII 1.4, último pregão anterior a D visto só por carga inelegível abstém por cobertura indeterminada (`docs/metodologia/fii.md`, D2 e aceite 1; aceite e lista de arquivos do F4-D02 com `sentinela/data/proventos_b3.py`); (b) C1 e C2 só no caminho histórico nesta fase, a análise de hoje no bloco 2; (c) a DD-90 exige um par com data com até T; (d) C4 abstém sempre, ganho zero, limitação no F4-D16; soma D3 na análise de hoje e conferência soma × UNT no retorno no bloco 2 (`docs/decisoes/identidade-proventos-4.md`). Na fila, os itens F4-C16 a F4-C23 (BUG-4-31 a BUG-4-38, na ordem do GOAL) antes do F4-D11.
- **Dificuldades:** a decisão (c) muda o comportamento entregue no F4-D10: hoje um par com data com no corte ou depois ainda conta para a DD-90 (o pareamento vem antes da guarda da data com em `conferir_emissor`). O GOAL não lista esse bug entre os oito da auditoria.
- **Como resolvi:** registrei o BUG-4-39 como item próprio, F4-C24, logo depois do F4-C23, com D27 como os demais; não mexi no código neste commit. A ficha FII 1.4 continua sem aprovação (parada antes do F4-A07b). As ressalvas baratas viraram os itens F4-C25 (`test:`) e F4-C26 (`docs:`), depois do F4-C24. Os testes de regressão dos BUG-4-31 a BUG-4-39 entram como xfail estrito no primeiro passo (D27) de cada item `fix:`, como o GOAL manda, e não neste commit de documentação; o registro no `tests/regressao/README.md` vai junto.
- **Testes:** só documentação; gate do item.
- **Resíduos:** nenhum.

### F4-C16 — fix: prove unit dividends only by the D3 sum
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-31 (auditoria Codex 5; ficha F4-D01b, D3). Em `conferir_emissor`, o provento `CDAM` do complemento deixou de passar pelo par genérico (qualquer linha com a mesma data com e valor). Agora ele se prova só pela linha UNT da mesma data com, natureza e valor, ou pela soma das componentes documentadas (`_unit_confere`). A regra fica no auxiliar novo `_unit_pareada`. Os proventos das outras espécies seguem a regra de antes.
- **Dificuldades:** a releitura em `proventos_ate` só refaz a conferência quando a coleta gravada foi reprovada. Uma coleta antiga já aprovada pelo par genérico continua aprovada no banco até ser coletada de novo ou até a releitura passar a valer sempre (BUG-4-38, F4-C21).
- **Como resolvi:** o [e2e] passa pelo produtor real (`coletar` → `gravar_proventos` → COTAHIST → `proventos_ate` com a composição). A conferência da coleta já aplica a regra nova. Com a composição documentada, a releitura abstém nos três contraexemplos e aceita a composição íntegra.
- **Regressão (D27):** `tests/regressao/test_bug_4_31_cdam_pareado_com_linha_errada.py`.
  - Vermelho: 6 xfail estritos (os três contraexemplos da auditoria na conferência e pelo produtor) e 5 controles passando (`outputs/F4-C16/vermelho.txt`).
  - Verde: 11 passed.
  - Controles: composição íntegra com e sem linha UNT, pela conferência e pelo produtor; linha UNT de mesma natureza continua par sem composição.
- **Mutação** (`outputs/F4-C16/mutacao.txt`, `mutacao-resultados.txt`, script focado `outputs/F4-C16/mutar.py`): `conferir_emissor` 125/127; `_unit_pareada` 30/30. Sobreviventes: `algum_na_relacao = None` (equivalente a `False`) e o `continue` → `break` do anúncio, os dois anteriores a este item.
- **Testes:** antes, 5511 passed, 1 skipped, 24 xfailed; depois, 5522 passed, 1 skipped, 24 xfailed (`outputs/F4-C16/gate.txt`). Ruff verde; golden igual (6ad8308191a7c971…).
- **Resíduos:** evidências em `outputs/F4-C16/`; cache do mutmut em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C17 — fix: count a unit distribution only with every component proved once
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-32 (auditoria Codex 5; ficha F4-D01b, D3), em `BacktestPIT._retornos`. Cada distribuição da unit no horizonte (data ex e natureza) agora precisa de todas as componentes da composição elegíveis em T, com uma linha por componente. Isso vale com linha UNT ou só com as componentes; sem isso, o retorno abstém.
  - Duas linhas da mesma componente: motivo novo `MOTIVO_UNIT_AMBIGUA`.
  - Componente ausente: o motivo de antes, `MOTIVO_UNIT_SEM_COMPONENTES`.
  - As duas representações (linha UNT e componentes) continuam contando uma vez.
  - A ação comum segue a regra antiga: duas linhas na mesma data entram as duas.
- **Dificuldades:** a primeira mutação deixou sete sobreviventes nas linhas novas: a coleta das linhas UNT (166 a 170) e as bordas do horizonte (257 e 259). Nenhum teste tinha distribuição só com a linha UNT.
- **Como resolvi:** entrou o caso da linha UNT de JCP sem nenhuma componente, em três datas ex: no meio do horizonte e em T (abstém); em D, fora do horizonte (sem efeito, com o retorno só do dividendo conferido à parte). Os sete mutantes morreram.
- **Regressão (D27):** `tests/regressao/test_bug_4_32_distribuicao_unit_sem_prova.py`, pelos produtores reais (`coletar`, `gravar_proventos`, COTAHIST, FCA e `_retornos`).
  - Vermelho: 3 xfail estritos e 3 controles passando (`outputs/F4-C17/vermelho.txt`).
  - Casos do vermelho: PN e UNT do dividendo aprovados depois de T, com e sem a linha UNT; duas linhas ON do dividendo.
  - Verde: 9 passed, com os casos de borda acrescentados depois do vermelho.
- **Mutação** (`outputs/F4-C17/mutacao.txt`, `mutacao-reforco.txt`, `mutacao-resultados.txt`, `sobreviventes.txt`): `_retornos` 565/586 (96,4%). Os sobreviventes restantes são anteriores a este item: SQL em caixa diferente, as bordas do fim ativo da deslistada, os `break` equivalentes e o `replace` do lote.
- **Testes:** antes, 5522 passed, 1 skipped, 24 xfailed; depois, 5531 passed, 1 skipped, 24 xfailed (`outputs/F4-C17/gate.txt`). Ruff verde; golden igual (6ad8308191a7c971…).
- **Resíduos:** evidências em `outputs/F4-C17/`; cache do mutmut em `mutants/`. A medição do F4-C18 já está em `outputs/F4-C18/` (fora deste commit).
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C18 — fix: take the return CVM code from the index in force at the horizon
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **Medição antes da correção (pedida pelo Marcos):** sobre os 1110 retornos com valor da sonda C3-SONDA, únicos por (ticker, D, T), a regra nova não tira nenhum (`outputs/F4-C18/medir.py`, `medicao.txt`, banco só para leitura).
  - Os 1110 passam: queda de 0%, abaixo do limite de 30%.
  - Entre eles há 5 deslistadas.
- **O que foi feito:** BUG-4-33 (auditoria Codex 5; ficha F4-D01b, «Fontes, identidade e corte» e «Deslistada antes de T»). O código CVM do retorno deixou de vir do cadastro atual pelo CNPJ e agora vem do FCA. `BacktestPIT._codigo_cvm` e `_codigo_no_fca` fazem a resolução assim:
  - A fonte é a entrega do FCA (`fca_entregas.cd_cvm`) da referência mais nova que traz o ticker para o CNPJ do ativo.
  - Essa entrega precisa ter chegado até o último pregão do ativo no horizonte: T, ou o último negócio da deslistada.
  - O código precisa ser o mesmo pelo vínculo de antes de D.
  - O retorno abstém, sem ler os proventos (`MOTIVO_CODIGO_CVM_SEM_VINCULO`), quando não há vínculo, quando o código da entrada difere, quando versões da referência têm códigos em conflito, quando o código está ilegível e quando o ticker aparece numa referência igual ou mais nova de outro CNPJ (raiz reutilizada).
  - A evidência do retorno passa a trazer o `codigo_cvm`.
- **Dificuldades:**
  - 93 testes antigos chamavam `_retornos` sem FCA, a maioria com banco falso. Pela regra nova, passaram a abster pelo código.
  - O `_fca_sintetico` gravava sempre o código 099999.
  - Rodei `ruff format` sem querer em `tests/` inteira.
- **Como resolvi:**
  - Testes antigos: os auxiliares (`_executar`, `_exec`, cenário do `executar`) e quatro regressões (3_36, 3_43, 3_45 e 4_03) passaram a substituir `_codigo_cvm` por um código fixo, como já faziam com `_estado_terminal`. As asserções não mudaram, salvo o contrato da chamada (`cd_cvm` agora é o do vínculo) e a evidência (campo `codigo_cvm`).
  - O caso «código divergente» do BUG-4-27 agora entrega o FCA com o código 99999, em vez de trocar o cadastro. O controle da ação comum do BUG-4-32 ganhou o vínculo do TAEE3.
  - O `_fca_sintetico` aceita o código da entrega como quinto campo opcional (padrão 099999).
  - A formatação foi revertida com `git checkout` nos 31 arquivos fora do item e refeita à mão nos dois do item em que mudou o leiaute (3_43 e integração).
  - A linha do item na fila lista todos os arquivos.
- **Regressão (D27):** `tests/regressao/test_bug_4_33_codigo_cvm_sem_vinculo_no_horizonte.py`, pelos produtores reais (`coletar`, `gravar_proventos`, COTAHIST, carga do FCA e `_retornos`).
  - Vermelho: 7 xfail estritos pelo motivo do bug, conferido com `--runxfail` (`outputs/F4-C18/vermelho.txt`).
  - Casos do vermelho: o código do FCA em T vale contra o cadastro atual; o código do FCA diferente da coleta abstém; sem FCA, outro CNPJ, código da entrada diferente e raiz reutilizada abstêm; a deslistada recupera o código do último pregão.
  - Verde: 17 passed. O controle da ON com vínculo, as bordas e a deslistada com o ticker reaproveitado depois do último pregão (pedido da revisão; mata o mutante `fim_ativo` → `fim`) entraram depois do vermelho: entrega na véspera de D e em D, entrega em T, outro CNPJ na mesma referência, versões em conflito, versão em T+1, código vazio e zero à esquerda.
- **Mutação** (`outputs/F4-C18/mutacao.txt`, `mutacao-reforco.txt`, `mutacao-resultados.txt`):
  - `_codigo_cvm`: 18/18.
  - `_codigo_no_fca`: 48/58 (82,8%). Os 10 sobreviventes são equivalentes: SQL em caixa diferente; o padrão do `get` inalcançável, porque o ticker sempre está no índice quando há registro; textos não numéricos tratados como vazios; `lstrip` que o `int()` normaliza.
  - `_retornos`: 580/601 (96,5%).
- **Testes:** antes, 5531 passed, 1 skipped, 24 xfailed; depois, 5548 passed, 1 skipped, 24 xfailed (`outputs/F4-C18/gate.txt`). Ruff verde; golden igual.
- **Resíduos:** evidências e medição em `outputs/F4-C18/`; cache do mutmut em `mutants/`.
- **Decisões que ficaram para o Marcos:** decisão provisória registrada em `docs/loop/pendencias.md`: o vínculo usa a referência mais nova do FCA com o ticker (como `_linha_fca`), e não o índice montado em T (que recusa referência sem linhas pelo BUG-3-24, aplica a tabela de correções e tira o código do cadastro atual); efeito medido zero na sonda C3.
- **Para o Marcos revisar:**
  - O código vem da entrega do FCA, a fonte datada, e não do cadastro atual (que é o que o índice em D usa hoje).
  - A cobertura medida é a dos retornos da sonda C3. A sonda do F4-D15 mede a da fase.

### F4-C19 — fix: read the unit composition only from the FCA in force at the horizon
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-34 (auditoria Codex 5; ficha F4-D01b, D3). `BacktestPIT._composicao_unit` passou a ler a composição da unit só no FCA vigente em T:
  - entram as referências do CNPJ entregues até T, inclusive;
  - vale a mais nova que traz o ticker;
  - se a referência mais nova de todas está sem valores mobiliários guardados, abstém (`MOTIVO_UNIT`), sem recuar para uma composição antiga;
  - se a referência escolhida traz o ticker com composições diferentes, também abstém.
  - A evidência do retorno ganhou `fca_composicao` (CNPJ, referência, versão e entrega). Para ação comum, o campo é `None`.
  - O estado terminal e o código CVM continuam pelo `_linha_fca`.
- **Dificuldades:** o teste da evidência completa em `tests/test_backtest_pit_retornos.py` compara o dicionário inteiro.
- **Como resolvi:** acrescentei o campo novo (`None`) à evidência esperada e listei o arquivo na linha do item. A asserção não perdeu força.
- **Regressão (D27):** `tests/regressao/test_bug_4_34_composicao_unit_fca_nao_vigente.py`, pelos produtores reais (`coletar`, `gravar_proventos`, COTAHIST, carga do FCA e `_retornos`).
  - Vermelho: 4 xfail estritos, motivos conferidos com `--runxfail` (`outputs/F4-C19/vermelho.txt`).
  - Casos do vermelho: entrega em T vale; entrega em T+1 não vale (fica a antiga, 1 ON + 1 PN, com o valor conferido à parte); vigente sem valores mobiliários abstém; composição conflitante abstém. Os dois primeiros falhavam só pela falta do FCA na evidência.
  - Verde: 4 passed.
- **Mutação** (`outputs/F4-C19/mutacao.txt`, `mutacao-retornos.txt`, `mutacao-resultados.txt`):
  - `_composicao_unit`: 67/73 (91,8%). Os sobreviventes são equivalentes: SQL em caixa diferente, texto padrão de código vazio e a entrega sempre encontrada para a versão escolhida.
  - `_retornos`: 582/603 (96,5%).
- **Testes:** antes, 5548 passed, 1 skipped, 24 xfailed; depois, 5552 passed, 1 skipped, 24 xfailed (`outputs/F4-C19/gate.txt`). Ruff verde; golden igual.
- **Resíduos:** evidências em `outputs/F4-C19/`; cache do mutmut em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** a referência mais nova que tem valores mobiliários mas omite o ticker continua levando à referência anterior com o ticker. É o que o GOAL diz ("referência mais nova com o ticker"); a auditoria citou o caso como risco.

### F4-C20 — fix: match component events by the issuer CVM code
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-35 (auditoria Codex 5; ficha F4-D01b, C8).
  - `eventos_ate` passou a devolver em cada evento o código CVM da coleta que o declarou (`cd_cvm`, sem zeros à esquerda).
  - No `_retornos`, o predicado `da_componente` agora recebe o evento inteiro e só reconhece evento de componente da unit com o código CVM do ativo (o do F4-C18). Vale para os três laços de eventos.
  - Evento de outro código com a mesma raiz não afeta o retorno.
  - Evento da componente do próprio emissor continua abstendo.
- **Dificuldades:** nenhuma; os testes antigos de eventos comparam campos, não o dicionário inteiro.
- **Regressão (D27):** `tests/regressao/test_bug_4_35_evento_alheio_na_componente_unit.py`, pelos produtores reais (`coletar`, `gravar_proventos`, `gravar_eventos`, COTAHIST, FCA e `_retornos`).
  - Vermelho: 2 xfail estritos, motivos conferidos com `--runxfail` (`outputs/F4-C20/vermelho.txt`): a bonificação do outro emissor no ISIN PN da raiz TAEE fazia a unit abster; o evento lido não trazia o código CVM.
  - Controle passando: a mesma bonificação declarada pelo próprio emissor abstém.
  - Verde: 3 passed.
- **Mutação** (`outputs/F4-C20/mutacao.txt`, `mutacao-resultados.txt`):
  - `eventos_ate`: 94/105 (89,5%). Sobreviventes: SQL em caixa diferente; normalização do código com zero à esquerda ou final zero, que os dados de teste não exercitam e que dá o mesmo resultado; o `break` anterior.
  - `_retornos`: 589/610 (96,6%).
- **Testes:** antes, 5552 passed, 1 skipped, 24 xfailed; depois, 5555 passed, 1 skipped, 24 xfailed (`outputs/F4-C20/gate.txt`). Ruff verde; golden igual.
- **Resíduos:** evidências em `outputs/F4-C20/`; cache do mutmut em `mutants/`.
- **Revisão 1 (`/review-diff`, PODE COMMITAR):** a comparação do código ficou simétrica (os dois lados sem zeros à esquerda); a docstring de `eventos_ate` diz "primeira coleta que o gravou".
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** `eventos_societarios` deduplica pelo hash do JSON do evento dentro da raiz. Se dois emissores da mesma raiz devolvem o mesmo evento, fica o código CVM da primeira coleta, e a guarda pode deixar de abster para o emissor que coletou depois. Está registrado em `pendencias.md` como candidato a bug; a correção pede esquema novo.

### F4-C21 — fix: require the analysed species ISIN even when the collection passed
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-38 (auditoria Codex 5; ficha F4-D01b, C2). Com o código CVM do ativo conferido e o ticker informado, `proventos_ate` agora refaz a conferência também sobre a coleta gravada como válida (`coleta_valida` em `_identidade_com_o_pregao`).
  - O ISIN do ticker no último pregão antes de D precisa ser da companhia: estar no GetDetail ou ter a raiz demonstrada pela decisão 43. Sem isso, abstém com «ISIN do ticker X não demonstrado da companhia antes de D».
  - A espécie analisada e as componentes exigidas da unit passam pela regra do F4-D06 (`especies_exigidas`).
  - Sem o código CVM, a coleta válida segue como antes.
  - Pela decisão (b) do Marcos, isso continua só no caminho histórico.
- **Dificuldades:** a releitura também aplica o corte da decisão 51 e a D3 às coletas válidas. Era possível que testes antigos de coletas válidas mudassem.
- **Como resolvi:** a suíte inteira passou sem ajuste. Nenhum teste antigo lê coleta válida com código e ticker sem o CODISI da companhia.
- **Regressão (D27):** `tests/regressao/test_bug_4_38_especie_analisada_sem_isin_em_coleta_valida.py`, pelos produtores reais (`coletar`, `gravar_proventos`, COTAHIST e `proventos_ate`).
  - Vermelho: 3 xfail estritos, motivos conferidos com `--runxfail` (`outputs/F4-C21/vermelho.txt`). Casos: ON sem CODISI antes de D; ON com CODISI de outra raiz, sobre coleta válida só da PN; unit TAEE11 com a PN fora da relação e do GetDetail.
  - Controles passando: PN do GetDetail; ON pela raiz do pregão; sem código CVM, a coleta válida segue.
  - Verde: 6 passed.
- **Mutação** (`outputs/F4-C21/mutacao.txt`, `mutacao-resultados.txt`):
  - `proventos_ate`: 149/172 (86,6%).
  - `_identidade_com_o_pregao`: 86/99 (86,9%).
  - Nas linhas novas sobrou só o padrão `coleta_valida=True`, equivalente (o único chamador passa o valor).
- **Testes:** antes, 5555 passed, 1 skipped, 24 xfailed; depois, 5561 passed, 1 skipped, 24 xfailed (`outputs/F4-C21/gate.txt`). Ruff verde; golden igual.
- **Resíduos:** evidências em `outputs/F4-C21/`; cache do mutmut em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Revisão 1 (`/review-diff`, PODE COMMITAR):** a docstring de `proventos_ate` cita a releitura da coleta válida. Ficaram registrados em `pendencias.md` dois efeitos para o Marcos:
  - Na coleta válida antiga, sem complemento guardado (anterior à migração 011), a função volta antes da conferência das espécies, e a unit com componente sem ISIN ainda passa.
  - A coleta válida sem complemento guardado, com o ISIN do ticker demonstrado só pela raiz, ou sem CODISI do ticker antes de D, passa a abster.
- **Para o Marcos revisar:** com a releitura também na coleta válida, o par genérico do CDAM recusado no F4-C16 passa a valer também para coletas antigas já gravadas, sempre que o retorno ou o Bazin histórico passa o código e o ticker.

### F4-C22 — fix: reject unit dividends with an invalid share lot
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-37 (auditoria Codex 5; ficha F4-D01b, D3).
  - Na conferência, a linha lida da relação passou a levar o lote (`quotedPerShares`).
  - Na D3 (`_unit_confere`), cada componente entra pelo valor por ação: o valor dividido pelo lote, que precisa ser finito e positivo. Lote nulo, negativo, ilegível ou não finito impede a prova.
  - O par genérico das outras espécies e o par UNT do CDAM continuam comparando o valor como antes.
  - No retorno (`_retornos`), lote ou valor não finito abstém com «provento bruto ou unidade inválidos». Antes, o lote infinito zerava a parcela, e o `NaN` só caía mais tarde, por outro motivo.
- **Dificuldades:** nenhuma; a tupla lida ganhou um quinto campo, e os desempacotamentos foram ajustados.
- **Regressão (D27):** `tests/regressao/test_bug_4_37_lote_invalido_no_provento_de_unit.py`.
  - Vermelho: 10 xfail estritos, motivos conferidos com `--runxfail` (`outputs/F4-C22/vermelho.txt`):
    - PN por lote de mil (R$ 600,00 por mil = R$ 0,60 por ação) não provava a soma de R$ 2,20;
    - lotes 0, −1, vazio, nulo, NaN, Infinity e ilegível na PN não impediam a D3;
    - pelo produtor real (`coletar`, `gravar_proventos`, COTAHIST, FCA e `_retornos`), lote Infinity passava e lote NaN abstinha por outro motivo.
  - Controle: lote unitário continua passando.
  - Verde: 12 passed, com o caso de valor não finito no retorno acrescentado na revisão 1 (PODE COMMITAR).
  - Formato do lote no banco: só "1" e "1000" (sem ponto de milhar), então o retorno e a D3 leem o lote do mesmo jeito.
- **Mutação** (`outputs/F4-C22/mutacao.txt`, `mutacao-resultados.txt`):
  - `_unit_confere`: 64/64.
  - `_unit_pareada`: 30/30.
  - `conferir_emissor`: 129/131 (os dois sobreviventes de antes).
  - `_retornos`: 594/618 (96,1%).
- **Testes:** antes, 5561 passed, 1 skipped, 24 xfailed; depois, 5573 passed, 1 skipped, 24 xfailed (`outputs/F4-C22/gate.txt`). Ruff verde; golden igual.
- **Resíduos:** evidências em `outputs/F4-C22/`; cache do mutmut em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** o par genérico (DD-06) segue comparando o `valueCash` com o `rate` do complemento sem o lote, como antes. Linhas antigas cotadas por mil ações (2703 no banco) só pareiam pela D3.

### F4-C23 — fix: pass the unit composition to the historical Bazin
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-4-36 (auditoria Codex 5; ficha F4-D01b, D3). `relacao_ate` aceita `acoes_por_unit` e o repassa a `proventos_ate`. `MotorHistorico._buscar_proventos_b3` passa a composição do índice em D (`dados["acoes_por_unit"]`). Pelo motor histórico, o CDAM sem linha UNT reconcilia pela soma: 1 ON a R$ 1,00 + 2 PN a R$ 0,60 = R$ 2,20 por unit no D bruto de 12 meses, e o DY é 2,20 ÷ 42. Sem composição, abstém.
- **Dificuldades:**
  - A série de 12 meses exige um provento antes da janela para provar a cobertura. O primeiro cenário abstinha por isso, e não pelo bug.
  - O `ruff format` reformatou trechos alheios do `historico.py`.
  - A mutação do bloco do Bazin deu 63/101: os ramos antigos de escopo e preço não tinham teste.
- **Como resolvi:**
  - O cenário ganhou um dividendo de 2025, fora da soma. Confirmei de novo o vermelho sem a correção (`outputs/F4-C23/vermelho.txt`).
  - Reverti `historico.py` e reapliquei só a mudança do item.
  - Entraram controles do bloco: modelo banco e não demonstrado; fonte do preço, fechamentos vazios ou fora do formato; fechamento só em D; FII sem bloco; argumentos da chamada e chaves do bloco montado. O bloco foi a 101/101.
  - O contrato da chamada em `tests/test_historico_unidades.py` ganhou `acoes_por_unit` (`None` para ação), e a linha do item lista o arquivo.
- **Regressão (D27):** `tests/regressao/test_bug_4_36_cdam_sem_unt_no_bazin_historico.py`, pelos produtores reais (`coletar`, `gravar_proventos`, COTAHIST, `MotorHistorico._buscar_proventos_b3` e `proventos_b3.entradas`).
  - Vermelho: 1 xfail estrito pelo motivo do bug.
  - Controles passando: sem composição, abstém; o dia do motor.
  - Verde: 11 passed, com os controles do bloco.
- **Mutação** (`outputs/F4-C23/mutacao.txt`, `mutacao-reforco.txt`, `mutacao-resultados.txt`; script focado com `historico.py`): `relacao_ate` 125/141 (88,7%); `_buscar_proventos_b3` 101/101.
- **Testes:** antes, 5573 passed, 1 skipped, 24 xfailed; depois, 5584 passed, 1 skipped, 24 xfailed (`outputs/F4-C23/gate.txt`). Ruff verde; golden igual.
- **Resíduos:** evidências em `outputs/F4-C23/`; cache do mutmut em `mutants/`.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C24 — fix: require a dividend pair dated before the cut — [!]
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[!]` (política §3, itens 1 e 2).
- **O que foi feito:**
  - D27 do BUG-4-39: regressão com xfail estrito. Vermelho: 4 xfail pelo motivo do bug, com os controles passando (`outputs/F4-C24/vermelho.txt`).
  - A correção pela decisão (c) (com corte, só o par com data com antes do corte vale para a DD-90) quebrou 4 testes antigos:
    - `test_bug_3_61_identidade_ate_o_corte.py` (2 casos);
    - `test_bug_3_52_evento_em_acoes_futuro_no_historico.py::test_evento_aprovado_no_dia_de_d_fica_de_fora`;
    - `test_backtest_pit_e2e.py::test_fontes_reais_servico_lente_retorno_e_recalculo_imutavel`.
  - Nesses cenários, o complemento da B3 só traz proventos recentes, todos depois do corte.
- **Medição** (`outputs/F4-C24/medir.py`, `medicao.txt`, banco só para leitura):
  - O complemento guardado (`GetListedSupplementCompany`) é a resposta de hoje. A data com mais antiga dele vai de 19/11/2025 a 21/10/2026, conforme o emissor.
  - Dos 1110 retornos com valor da sonda C3-SONDA, 903 (81,4%) não têm no complemento nenhum provento com data com até T. Pela decisão (c), todos passariam a abster.
  - Por ano de T: 2019, 31; 2020, 69; 2021, 109; 2022, 125; 2023, 156; 2024, 193; 2025, 216; 2026, 4.
  - Ficariam só 207.
- **Por que parei:**
  - A regra, aplicada como está escrita, tira o retorno histórico de quase todo o backtest. Isso é uma mudança de escopo da ficha F4-D01b aprovada (C7 e DD-90 no retorno), e não um efeito colateral pequeno: política §3, item 1.
  - As regressões protegidas do BUG-3-61 e o e2e do backtest só passariam com outro cenário ou outra expectativa: item 2.
  - O próprio GOAL pôs um limite de 30% de queda de cobertura no BUG-4-33; aqui a queda é de 81%.
- **Estado:** a correção foi desfeita (produção igual ao HEAD). A regressão ficou fora do repositório, em `outputs/F4-C24/test_bug_4_39_par_so_futuro.rascunho.py`, até a decisão.
- **Opções para o Marcos:**
  - (a) manter (c) e aceitar a perda de 81% dos retornos históricos;
  - (b) restringir (c) aos casos em que o complemento tem algum provento com data com até T, e manter a regra vigente quando o complemento inteiro é posterior a T (sem fluxo conhecido até T para comparar);
  - (c) aplicar a regra só à análise de hoje e ao Bazin, não ao retorno;
  - (d) outra.
- **Resíduos:** evidências em `outputs/F4-C24/`.

### Registro — decisões do Marcos de 03/12/2026 sobre a auditoria Codex 6

- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** registro (`docs:`), sem item da fila.
- **O que foi feito:**
  - Decisões (1) a (6) da auditoria Codex 6 em `docs/decisoes/decisoes-fase4.md`: F4-C18 ratificado (código CVM pelo FCA datado), BUG-4-40 a BUG-4-43 e os quatro casos de carga do F4-D02.
  - Fila: F4-C27 (reforço do teste do BUG-4-33), F4-C28 a F4-C31 (BUG-4-40 a BUG-4-43) e F4-C32 (BUG-4-39 versionado como xfail estrita, com o F4-C24 em `[!]`), antes do F4-C25; nota de ratificação no F4-C18; aceite do F4-D02 com os casos (i) a (iv).
  - Pendências: os 259 tickers ausentes do índice no corte comparado vão para o bloco 2; as notas de revisão do F4-C18 a F4-C22 recebem o destino.
- **Ordem a seguir:** F4-C27 a F4-C32, F4-C25, F4-C26, F4-D11, F4-D17, F4-D12, F4-D13 e F4-D14; prazo em 10/12/2026.

### F4-C27 — test: cover a reused ISIN between the last trading day and the horizon
- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - Reforço de `tests/regressao/test_bug_4_33_codigo_cvm_sem_vinculo_no_horizonte.py` (decisão (1) do Marcos de 03/12/2026, auditoria Codex 6). Cenário: a TAEE11 deslistada na data ex (17/08), com o último pregão no CODISI antigo, e o código reaproveitado por outro CNPJ (FCA entregue em 15/09). Um pregão com CODISI novo (`BRNOVACDAM18`) em 15/10, e em outro caso também em T.
  - O código CVM continua o do último pregão (20257). O leitor busca o CODISI do pregão mais recente antes de T+1, que é o novo. Por isso a leitura abstém com motivo explícito ("ISIN do ticker TAEE11 não demonstrado da companhia antes de D", BUG-4-38), e o retorno fica sem valor. Nunca usa a identidade nova.
  - O primeiro rascunho reaproveitava o COTAHIST do cenário base, que tem o pregão de T no ISIN antigo. Ali a leitura passava pela identidade antiga. O teste final usa um COTAHIST próprio, com o ISIN antigo até a data ex.
  - Produção sem mudança. Não apareceu defeito, então o item fica `test:`.
- **Gate** (`outputs/F4-C27/gate.txt`): 5586 passed, 1 skipped, 24 xfailed; Ruff do CI e completo verdes; golden `6ad8308191a7c971…` igual.

### F4-C28 — fix: never fall back to a superseded FCA version for the unit composition
- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - D27 do BUG-4-40 (decisão (2) do Marcos de 03/12/2026, auditoria Codex 6). A regressão `tests/regressao/test_bug_4_40_composicao_de_versao_superada.py` começou com xfail estrito. Vermelho (`outputs/F4-C28/vermelho.txt`): 3 xfail, e o retorno saía calculado com a composição 1 ON + 1 PN da versão ou referência superada; os 3 controles passavam.
  - Correção em `BacktestPIT._composicao_unit`: vale só a referência mais nova do CNPJ entregue até T. A versão das linhas precisa ser a maior versão entregue até T dessa referência (`_ultimas_versoes_fca`, com a mesma exclusão da DD-58 de `_fca_por_referencia`). A v2 sem linhas guardadas abstém. A referência nova sem o ticker também abstém. `universo._fca_por_referencia` não mudou, e o índice também não.
  - Casos: v2 sem linhas antes de T e em T, v2 carregada antes da v1, e referência nova sem o ticker abstêm. A v2 em T+1 usa a v1. A v2 com linhas e a referência nova com o ticker passam, e a evidência traz a versão usada.
- **Medição** (`outputs/F4-C28/medir.py`, `medicao.txt`, banco só para leitura): dos 1110 retornos com valor da sonda C3, nenhum é de unit. O efeito na sonda é zero.
- **Mutação** (`_composicao_unit`, `_ultimas_versoes_fca`; `outputs/F4-C28/mutacao.log` e `mutacao-2.log`): **86 mortos de 95 = 90,5%**. O caso "v2 carregada antes da v1" entrou para matar o `max` das versões. Dos 9 sobreviventes, 8 são equivalentes: 6 de caixa do SQL, o padrão `"XXXX"` do código vazio e a entrega sempre presente. O nono não é equivalente: o conflito da DD-58 entre as versões não é exercitado no cenário (pendência registrada). O caso "v2 carregada antes da v1" entrou depois da correção e não teve vermelho próprio; pelo código antigo também falharia.
- **Gate** (`outputs/F4-C28/gate.txt`): 5593 passed, 1 skipped, 24 xfailed; Ruff do CI e completo verdes; golden `6ad8308191a7c971…` igual.

### F4-C29 — fix: keep each issuer's declaration of a shared stock event
- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - D27 do BUG-4-41 (decisão (3) do Marcos de 03/12/2026, auditoria Codex 6). A regressão `tests/regressao/test_bug_4_41_evento_de_componente_perde_emissor.py` começou com xfail estrito. Vermelho (`outputs/F4-C29/vermelho.txt`): com o alheio gravando primeiro o mesmo JSON, o retorno saía sem abstenção. Os casos de leitura falhavam sem o campo `cd_cvms`. Os controles passavam: emissor gravando antes, declaração só alheia e regravação pelo mesmo código.
  - Migração `013_eventos_por_codigo_cvm.sql`: a tabela `eventos_societarios` é refeita com a chave `(emissor, cd_cvm, linha_sha256)`. As linhas são copiadas sem mudança, e o índice e os gatilhos de só inserção são recriados, com a sobrescrita checada pelo código CVM.
  - `gravar_eventos` deduplica pelo código CVM. `eventos_ate` mantém um evento por grupo (rótulo, ISIN, ativo emitido, data com), com `cd_cvms`, a lista dos códigos que o declararam. Assim o fator não entra duas vezes na série ajustada nem no retorno. A guarda `da_componente` do retorno procura o código do ativo em `cd_cvms`.
  - Foi a saída pela chave, e não a conservadora, porque coube no prazo. Antes, medi no banco real (`outputs/F4-C29/medicao-raizes.txt`, só leitura): nenhuma das 329 raízes com coleta tem mais de um código CVM. Os 831 eventos guardados não perderam nenhuma declaração, e nada precisa ser coletado de novo.
  - Testes novos: as duas ordens de gravação, um evento só com os dois códigos, a declaração só alheia, a regravação pelo mesmo código, a migração 013 (linhas iguais, chave, índice e gatilhos) e o código `020250`. `tests/test_store_unico.py` ganhou a versão 13 nas duas listas do `schema_version`.
- **Mutação** (`gravar_eventos`, `eventos_ate`, `_retornos`; `outputs/F4-C29/mutacao.log` e `mutacao-2.log`): **817 mortos de 868 = 94,1%**. O caso do código `020250` entrou para matar os `rstrip`. Nas linhas novas, os sobreviventes são equivalentes: caixa do SQL e `lstrip(None)` ou `lstrip("XX0XX")` sobre código inteiro.
- **Gate** (`outputs/F4-C29/gate.txt`): 5601 passed, 1 skipped, 24 xfailed; Ruff do CI e completo verdes; golden `6ad8308191a7c971…` igual.
- **Banco real (política §3), com desvio:**
  - Backup verificado em `outputs/f4-c29-backup/20261204T012357268541Z/`: cópia e restauração iguais, SHA-256 `f5d8b5de07de…`, `schema_version` em 12.
  - **Desvio:** a migração não foi aplicada pelo `outputs/F4-C29/migrar.py`, depois da revisão, como planejado. Ela entrou numa rodada da suíte do próprio item, logo depois de o backup copiar o estado 12. O `migrar.py` recusou rodar porque as contagens diferiam do backup só em `schema_version` (12 → 13).
  - **Causa:** 13 testes em 3 arquivos abrem o `sentinela_store.db` do diretório corrente, e o `caminho_padrao` aplica as migrações pendentes: `test_bug_3_58_relogio_abaixo_do_servico_historico.py` (1), `test_bug_4_10_download_da_execucao_no_as_of.py` (8) e `test_proveniencia_dois_instantes.py` (4). A lista está em `outputs/F4-C29/testes-que-abrem-o-banco-real.txt`, medida com um gancho de auditoria do `sqlite3.connect`. Até a 012 isso não aparecia, porque o banco já estava migrado. Vira o BUG-4-44 (F4-C33).
  - **Estado conferido:** a versão 13 no `schema_version` tem o SHA-256 do arquivo do repositório. A chave nova `(emissor, cd_cvm, linha_sha256)`, o índice e os três gatilhos estão lá, com 831 eventos. As contagens de todas as tabelas são as do backup, salvo `schema_version` (`outputs/F4-C29/migracao-013.json`). Nada mais foi gravado. A comparação linha a linha dos eventos contra o backup e o `quick_check` estão em `outputs/F4-C29/conferencia-pos-migracao.txt`.

### F4-C30 — fix: require component ISINs in legacy unit collections
- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - D27 do BUG-4-42 (decisão (4) do Marcos de 03/12/2026, auditoria Codex 6). A regressão `tests/regressao/test_bug_4_42_unit_legada_sem_isin_da_componente.py` começou com xfail estrito. Vermelho (`outputs/F4-C30/vermelho.txt`): na coleta legada, a unit 1 ON + 2 PN sem ISIN da PN no GetDetail devolvia os proventos. Com complemento guardado, abstinha. Os controles passavam.
  - A coleta legada é simulada sobre os produtores reais: uma conexão de teste apaga o complemento logo depois da gravação, retirando antes o gatilho de só inserção dessa tabela no banco em memória do teste.
  - Correção em `_identidade_com_o_pregao`: sem complemento guardado e com a coleta válida conferida, a espécie analisada e as componentes exigidas da unit (`_especies_exigidas`) precisam de ISIN da companhia no GetDetail. Sem isso, abstém com o mesmo motivo da coleta com complemento ("espécie PN analisada sem ISIN da companhia no GetDetail"). Com o ISIN novo pela raiz, continua o `MOTIVO_COMPLEMENTO_NAO_GUARDADO`. A coleta reprovada mantém o motivo gravado.
  - Casos: unit legada e com complemento sem a PN abstêm; com as componentes provadas passam nos dois tipos de coleta; sem composição vale a regra de base; a legada reprovada mantém o motivo gravado (este caso entrou para matar o mutante `coleta_valida or True`).
- **Mutação** (`_identidade_com_o_pregao`; `outputs/F4-C30/mutacao.log` e `mutacao-2.log`): **100 mortos de 113 = 88,5%**. Os 13 sobreviventes são equivalentes: caixa do SQL, padrões dos parâmetros que o chamador sempre informa e `ticker or True` (sem ticker, o `isin_no_pregao` não acha código).
- **Gate** (`outputs/F4-C30/gate.txt`): 5607 passed, 1 skipped, 24 xfailed; Ruff do CI e completo verdes; golden `6ad8308191a7c971…` igual.

### F4-C31 — fix: abstain when the share lot breaks the D3 arithmetic
- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - D27 do BUG-4-43 (decisão (5) do Marcos de 03/12/2026, auditoria Codex 6). A regressão `tests/regressao/test_bug_4_43_lote_finito_interrompe_conferencia_d3.py` começou com xfail estrito. Vermelho (`outputs/F4-C31/vermelho.txt`): `decimal.InvalidOperation` na conferência D3 com os lotes `1e-100`, `1E-30` e `0,0000000000000000000000000000001`, e também pela leitura `proventos_ate` (relação só com as componentes, CDAM provado só pela D3). O controle de R$ 600,00 por mil ações passava.
  - Correção em `proventos_b3._unit_confere`: as parcelas (valor ÷ lote × quantidade) são somadas e arredondadas dentro de uma guarda de `DecimalException`. Lote que leva a aritmética além da precisão ou do expoente decimal impede a prova, e a leitura abstém com "provento do complemento ... ausente da relação". O caso `1E-1000000`, que estoura (`Overflow`) no produto valor ÷ lote × quantidade dentro da soma, e não no arredondamento, entrou junto com a correção.
  - O retorno total não lança exceção com esses lotes, porque calcula em `float`. Na D3 o CDAM fica sem prova, e a leitura abstém antes do retorno quando não há linha UNT. Nos dados reais, `quotedPerShares` só vale `1` (16.693 linhas) ou `1000` (2.703) (`outputs/F4-C31/lotes.txt`).
- **Mutação** (`_unit_confere`; `outputs/F4-C31/mutacao.log`): **67 mortos de 69 = 97,1%**. Os 2 sobreviventes são equivalentes: `lote < 0` (com lote zero, a divisão lança `DivisionByZero`, que a guarda captura) e `sum` sem o `Decimal(0)` inicial.
- **Gate** (`outputs/F4-C31/gate.txt`): 5613 passed, 1 skipped, 24 xfailed; Ruff do CI e completo verdes; golden `6ad8308191a7c971…` igual.

### F4-C32 — test: register the future-only dividend pair as a strict xfail
- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - A regressão do BUG-4-39 sai do rascunho do F4-C24 e entra versionada em `tests/regressao/test_bug_4_39_par_so_futuro.py` (auditoria Codex 6; decisão (c) do Marcos de 03/12/2026 segue vigente).
  - Os 4 casos do bug ficam xfail estritos: par só no corte, depois do corte ou os dois, pela conferência, e o par só futuro pelos produtores reais (`coletar`, `gravar_proventos`, COTAHIST, `proventos_ate`). Os 3 controles passam: futuro com anterior, só anterior e sem corte.
  - Estado em `outputs/F4-C32/estado.txt`. O README de regressões registra o BUG-4-39 como aberto, com o F4-C24 em `[!]`. Produção sem mudança.
- **Gate** (`outputs/F4-C32/gate.txt`): 5616 passed, 1 skipped, **28 xfailed** (24 + os 4 do BUG-4-39); Ruff do CI e completo verdes; golden `6ad8308191a7c971…` igual.

### F4-C33 — fix: keep the test suite away from the real database
- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - D27 do BUG-4-44 (achado no F4-C29). A regressão `tests/regressao/test_bug_4_44_suite_abre_o_banco_real.py` começou com xfail estrito (`outputs/F4-C33/vermelho.txt`): 9 xfail. Ela abre, só para leitura, os três bancos de `backup.PADRAO` na raiz do repositório, por caminho absoluto, relativo e URI. Sem a guarda, a abertura do `sentinela_store.db` e do `sentinela_v6.db` funcionava. No `sentinela.db`, que não existe, a falha vinha do `mode=ro`. O controle com banco temporário e `:memory:` passava. Depois da revisão, entraram dois casos pelo caminho simples, como na produção (`Path` e texto, sem URI), só no `sentinela_store.db`, que existe.
  - Guarda em `tests/conftest.py`, no modelo da guarda de rede: um gancho de auditoria (`sys.addaudithook`) no `sqlite3.connect` recusa com `PermissionError` qualquer caminho que resolva para um banco da raiz do repositório. A tentativa fica registrada, derruba o teste (fixture autouse `_sem_banco_real`) e a sessão (`pytest_sessionfinish`). A própria regressão é a única exceção, porque abre o banco de propósito.
  - Com a guarda, os 13 testes do diário do F4-C29 falharam. A correção foi `monkeypatch.chdir(tmp_path)` antes de criar o `MarketEngine`, na fixture `motor` do BUG-4-10 (que `test_proveniencia_dois_instantes.py` reaproveita, por isso esse arquivo não mudou) e no teste do BUG-3-58. Nenhuma asserção mudou.
  - Produção sem mudança, sem mutação a medir (só testes). O `sentinela_store.db` não foi tocado pelo gate: a data de modificação continua 2026-12-03 22:28:32 (a da migração 013).
- **Gate** (`outputs/F4-C33/gate.txt`, antes dos dois casos da revisão): 5626 passed, 1 skipped, 28 xfailed; Ruff do CI e completo verdes; golden `6ad8308191a7c971…` igual.

### F4-C25 — test: add recycled-root controls to the analysed-species and supplement cases
- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - Ressalva da auditoria Codex 5, decidida pelo Marcos em 03/12/2026. Os cenários do F4-D07, D08, D09 e D10 ganham um segundo emissor com a mesma raiz TAEE, o mesmo nome de pregão (TAESA) e um ISIN legível da mesma raiz com outro corpo (`BRTAEEBCNOR7`), mas com outro código CVM (99999) e outro valor (R$ 9,99). Ele é gravado pelos produtores reais (`_gravar_alheia` em `tests/test_identidade_c5_preferenciais_historicas.py`, reaproveitado nos outros três arquivos).
  - Com a coleta alheia anterior à do ativo, a identidade e os valores não mudam: PNB R$ 0,50 (C5), PN R$ 0,50 (C6), ON com complemento vazio aceito (C1, BUG-4-29) e JCP de 02/03/2026 com o futuro fora da comparação (C7, BUG-4-30).
  - **BUG-4-45, achado na revisão:** com a coleta alheia posterior à do ativo, `proventos_ate` toma a coleta mais recente da raiz e abstém por código CVM divergente. A coleta válida do ativo é ignorada, e o alheio muda o resultado, contra a ficha F4-D01b (C8). Fica como regressão xfail estrita nos quatro cenários (`tests/regressao/test_bug_4_45_coleta_alheia_mais_recente.py`, vermelho em `outputs/F4-C25/vermelho-bug-4-45.txt`). A correção vai para o F4-C34, na fila antes do F4-C26. A primeira versão do item fixava a abstenção como comportamento correto. A revisão recusou, com razão, e a versão foi refeita.
  - Produção sem mudança. Só testes, sem mutação a medir.
- **Gate** (`outputs/F4-C25/gate.txt`, versão final): 5632 passed, 1 skipped, 32 xfailed (28 + os 4 do BUG-4-45); Ruff do CI e completo verdes; golden `6ad8308191a7c971…` igual.

### F4-C34 — fix: read the collection of the asset CVM code when the root is recycled
- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - D27 do BUG-4-45, achado na revisão do F4-C25 (ficha F4-D01b, C8). A regressão `tests/regressao/test_bug_4_45_coleta_alheia_mais_recente.py` entrou xfail estrita no F4-C25. O vermelho dos quatro cenários está em `outputs/F4-C25/vermelho-bug-4-45.txt`: abstenção por "código CVM da coleta 99999 diverge do ativo 20257".
  - Correção em `proventos_ate`, que também vale para o `relacao_ate` (o Bazin histórico), porque ele delega a escolha: com o código CVM do ativo informado e uma coleta desse código gravada, vale a mais recente dele. A coleta de outro código da mesma raiz não muda o resultado. Só com coletas de outro código, fica a mais recente da raiz e o motivo do código divergente (homônimo da decisão 30). Sem código informado, nada muda.
  - Casos novos, sugeridos pela revisão do F4-C25:
    - no C7, a linha alheia tem data com e aprovação antes do corte e não vaza o valor de R$ 9,99;
    - uma linha alheia com o mesmo JSON da linha do ativo;
    - só com coletas de outros códigos (duas), continua o motivo divergente;
    - entre duas coletas do ativo e a alheia mais recente, vale a mais recente do ativo;
    - o código gravado `020250` é reconhecido como o ativo `20250`;
    - nos quatro cenários, a coleta lida é a do ativo.
  - Efeito no banco real: nenhum. Nenhuma das 329 raízes com coleta tem mais de um código CVM (`outputs/F4-C29/medicao-raizes.txt`).
- **Mutação** (`proventos_ate`; `outputs/F4-C34/mutacao.log` e `mutacao-2.log`): **161 mortos de 186 = 86,6%**. Os sobreviventes são caixa do SQL, `lstrip(None)` e `lstrip("XX0XX")` sobre o código inteiro do ativo (equivalentes) e o fuso no ramo sem `por_publicacao`.
- **Gate** (`outputs/F4-C34/gate.txt`, antes dos dois casos da revisão): 5640 passed, 1 skipped, 28 xfailed (os 4 do BUG-4-45 passaram a PASS); Ruff do CI e completo verdes; golden `6ad8308191a7c971…` igual.

### F4-C26 — docs: align the block 1 file lists with what was delivered
- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:** ressalva da auditoria Codex 5, decidida pelo Marcos em 03/12/2026.
  - **F4-D04** (`acdbeb5`): a lista passa a incluir `sentinela/data/providers/b3_proventos.py`, o nome da regressão (`test_bug_4_27_unit_cdam_identidade_e_retorno.py`) e `tests/test_backtest_pit_retornos.py`.
  - **F4-D09** (`9a81679`): entram `sentinela/data/providers/b3_proventos.py`, `test_bug_4_29_complemento_vazio.py` e `tests/test_identidade_c5_preferenciais_historicas.py`.
  - **F4-D10** (`504317b`): a regra mudou em `proventos_b3.conferir_emissor`, não no provedor. A lista troca `b3_proventos.py` por `sentinela/data/proventos_b3.py` e inclui `test_bug_4_30_complemento_com_data_futura.py` e `test_bug_3_61_identidade_ate_o_corte.py`.
  - O aceite do F4-D10 registra que a regressão usou uma fixture sintética da Taesa no formato do JCP mensal, e não o recorte do BBDC.
  - Listas conferidas com `git show --stat` de cada commit.

### F4-D11 — feat: link renamed tickers to stored dividend collections by CVM code
- **Data:** 2026-12-03
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - Decisão 54 (L6-A). Novo `b3_proventos._emissor_da_coleta`: quando a raiz do ticker não tem coleta, e o código CVM e o CNPJ do ativo foram informados, vale a outra raiz com coleta do mesmo código. A ligação exige uma única raiz com esse código, e as entregas do FCA anteriores a D com esse código precisam ser todas do CNPJ do ativo. Sem isso, nada é ligado, e não há coleta nova.
  - `proventos_ate`, `relacao_ate` e `eventos_ate` recebem `cnpj` (e o `eventos_ate`, também `cd_cvm`) e leem a raiz ligada. Na releitura da identidade (`_identidade_com_o_pregao`, `raiz_ligada`), o ISIN do pregão com a raiz antiga (`BRCCROACNOR2`) é aceito como do mesmo emissor que o do GetDetail com a raiz nova (`BRMOTVACNOR7`).
  - O retorno (`BacktestPIT._retornos`) passa o CNPJ do ativo à leitura dos proventos e dos eventos. O Bazin histórico (`MotorHistorico._buscar_proventos_b3`) passa o CNPJ do índice em D. `sentinela/data/proventos_b3.py` não precisou mudar.
  - Testes (`tests/test_raiz_ligada_por_codigo_cvm.py`, pelos produtores reais), com a CCRO3 e a coleta gravada sob MOTV (código 18821):
    - a leitura liga e devolve o provento;
    - código diferente, CNPJ diferente, sem CNPJ e sem código abstêm como "sem coleta";
    - o código do FCA em dois CNPJs, o FCA entregue em D e duas raízes com o mesmo código também abstêm;
    - com coleta sob a raiz do ticker, ela vale;
    - a relação, o complemento e os eventos vêm da raiz ligada;
    - o e2e é o bloco Bazin do motor histórico;
    - o código `018820` é normalizado só nos zeros à esquerda.
  - A raiz do ticker com coleta de outro código (raiz reciclada) não liga: abstém pelo código divergente (caso da revisão). A série ajustada (`serie_ajustada.serie_do_banco`) não recebe a ligação (pendência).
  - Três asserções de contrato da chamada ganharam o `cnpj`, sem outra mudança: `tests/test_backtest_pit_retornos.py`, `tests/test_historico_unidades.py` e o teste do BUG-4-36.
- **Medição** (`outputs/F4-D11/medir.py`, `medicao.txt`, banco só para leitura): das observações da sonda C3 abstidas por "sem coleta", a raiz ligada alcança **295, 285 e 275 linhas de lentes**, que são **59, 57 e 55 janelas distintas de retorno** (12, 24 e 36 meses; corrigido em 04/12/2026 pela auditoria Codex 7) e **51, 50 e 49 Bazin**, exatamente o ganho esperado do levantamento. A conta é da ligação; o valor final ainda passa pela identidade e pelas outras regras (a sonda final, F4-D15, mede).
- **Mutação** (`outputs/F4-D11/mutacao.log` e `mutacao-2.log`): **394 mortos de 444 = 88,7%** no conjunto. Por função: `_emissor_da_coleta` 38/49 (os 11 sobreviventes são equivalentes: 6 de caixa do SQL, `lstrip("XX0XX")` e `"XXXX"` sobre código numérico, e `and not cnpj`, que sem código também não liga), `_identidade_com_o_pregao` 102/116, `eventos_ate` 116/125 e `relacao_ate` 138/154.
- **Gate** (`outputs/F4-D11/gate.txt`): 5653 passed, 1 skipped, 28 xfailed; Ruff do CI e completo verdes; golden `6ad8308191a7c971…` igual. O aviso de arquivos fora da linha foi resolvido nomeando os testes na linha do item.
- **Limitação, para o F4-D16:** com a raiz ligada, o retorno ignora os eventos em ações declarados no ISIN da raiz nova, porque o ticker tem o ISIN antigo e os eventos de outro ISIN são pulados. Na janela, a ação negocia com a raiz antiga.

### F4-D17 — feat: collect B3 dividends for active companies without a collection
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`, sem ganho (limitação para o F4-D16).
- **O que foi feito:**
  - Comando `scripts/coletar_proventos_b3.py` (L6-B, coleta autorizada pelo Marcos em 23/11/2026, adendo 1, A3).
    - O código CVM de cada ticker é o da entrega do FCA da referência mais nova que traz o ticker. Quatro dos cinco tickers já saíram do índice atual; só a OIBR3 está nele, com o mesmo código.
    - A coleta usa o produtor existente (`coletar`, `gravar_eventos`, `gravar_proventos`), com proveniência, sem regra nova de identidade. Um pedido de cada vez, com pausa, só nos endpoints da B3 já usados.
    - Falha por ticker vai para o resultado, sem interromper os outros. Não sobrescreve um resultado anterior. Com dados no banco, exige o backup verificado (a conferência do `backfill_fase3`).
  - Testes sem rede (`tests/test_coletar_proventos_b3.py`, 7): vínculo pela referência mais nova do FCA; referência com dois códigos e código não numérico não vinculam; gravação com proveniência, falha da B3 registrada e pausa entre pedidos; o `main` recusa banco com dados sem backup e não sobrescreve o resultado.
  - Depois da revisão, as duas gravações de cada ticker passaram para uma transação explícita, desfeita na falha. O `RELEASE` do savepoint de `gravar_eventos`, fora de transação, já confirmava os eventos, e uma falha em `gravar_proventos` os deixava gravados para um ticker com erro. Teste: falha simulada entre as gravações não deixa eventos. Na execução real não houve efeito, porque as cinco falhas aconteceram antes de gravar.
- **Execução real** (04/12/2026): backup verificado em `outputs/f4-d17-backup/20261204T024428524193Z/` (cópia e restauração iguais, SHA-256 `ee64c2caaab7…`, `schema_version` 13). Resultado em `outputs/F4-D17/coleta.json`:
  - AESB3 (código 25640, FCA 2024), ENBR3 (19763, FCA 2022), JBSS3 (20575, FCA 2025) e OIBR3 (11312, FCA 2026): "cadastro da B3 sem nome de pregão ou código do emissor". A B3 não devolve o emissor.
  - CESP6 (2577, FCA 2021): "complemento da B3 sem eventos em ações ou em dinheiro".
  - Nada foi gravado: as contagens do banco continuam as do backup.
- **Ganho:** zero, contra até 70 retornos e 10 Bazin esperados. As cinco companhias não têm relação de proventos na B3 hoje e ficam como limitação declarada no F4-D16. O levantamento previa isso para AESB3, CESP6 e ENBR3 (incorporadas). JBSS3 saiu da B3 em 2025. A OIBR3 continua no índice, mas o cadastro da B3 vem vazio.
- **Gate** (`outputs/F4-D17/gate.txt`): 5659 passed, 1 skipped, 28 xfailed; Ruff do CI e completo verdes; golden `6ad8308191a7c971…` igual.

### Registro — decisões do Marcos de 04/12/2026 sobre a auditoria Codex 7

- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** registro
- **O que foi feito:**
  - Decisões registradas em `docs/decisoes/decisoes-fase4.md` (seção de 04/12/2026).
  - Fila F4-C35 a F4-C39 antes do F4-D12.
  - Ressalvas do relatório nas pendências do bloco 2.
  - O ganho do F4-D11 foi corrigido no diário e na fila: são 59, 57 e 55 janelas distintas, não 295 linhas por lente.
  - O F4-C24 segue pela opção (b), depois da fila curta.

### F4-C35 — fix: never let the linked root waive the trading-code root proof
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:** decisão (1) do Marcos de 04/12/2026 (auditoria Codex 7, bloqueio do F4-D11). Em `b3_proventos._identidade_com_o_pregao`, com a raiz ligada (decisão 54), o ISIN do pregão só conta como da companhia se a raiz dele estiver entre as dos ISINs do GetDetail ou for a raiz antiga do próprio ticker. Antes, `raiz_ligada=True` aceitava a raiz de qualquer CODISI vindo do pregão, inclusive a de um terceiro.
- **Testes:**
  - A regressão do BUG-4-33 foi ampliada (`tests/regressao/test_bug_4_33_codigo_cvm_sem_vinculo_no_horizonte.py`), no cenário da CCRO3 ligada à coleta de MOTV (código 18821). Com um pregão da CCRO3 antes de D com o CODISI válido de um terceiro (`BRTRCEACNOR7`), a leitura abstém com o motivo de identidade, em vez de aceitar o provento. O caso nasceu xfail estrito (`outputs/F4-C35/vermelho.txt`).
  - O controle confirma que o CODISI com a raiz antiga do próprio ticker continua ligando.
  - Suíte: 5663 passed, 1 skipped, 28 xfailed.
- **Mutação** (`outputs/F4-C35/mutacao.log`): `_identidade_com_o_pregao` 105/119 = 88,2%. As linhas novas foram mortas; os sobreviventes são do código anterior (o padrão `raiz_ligada=True` e o `if ticker`).
- **Decisões que ficaram para o Marcos:** nenhuma. A saída de segurança não foi necessária: o F4-C35 e o F4-C36 couberam bem antes de meio dia.

### F4-C36 — fix: abstain on stock events under the new ISIN without an official link
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:** BUG-4-46, decisão (2) do Marcos de 04/12/2026 (auditoria Codex 7, bloqueio do F4-D11). No consumidor do retorno (`BacktestPIT._retornos`), um evento em ações sob um ISIN diferente do ISIN do ticker, mas da mesma espécie, abstém com `MOTIVO_EVENTO_SOB_OUTRO_ISIN` ("evento em ações sob outro ISIN da mesma espécie sem vínculo oficial com o ISIN do ticker"), em vez de ser descartado. Não há fonte com o vínculo oficial entre os ISINs (vigência e espécie na data ex), então o retorno não reconcilia. Os eventos de outra espécie continuam como antes.
- **Testes:**
  - Regressão BUG-4-46 (`tests/regressao/test_bug_4_46_evento_da_raiz_ligada_no_retorno.py`), pelos produtores reais: coleta de MOTV com a bonificação de 10% sob `BRMOTVACNOR7` e data com em 14/04/2025; COTAHIST da CCRO3 com `BRCCROACNOR2` de 09/04 a 30/04/2025; FCA com o código 18821. Antes, o retorno saía −3,68%, sem a bonificação (`outputs/F4-C36/vermelho.txt`, 1 xfail). Agora abstém com o motivo.
  - Controle: a mesma janela sem o evento tem retorno.
  - Suíte: 5665 passed, 1 skipped, 28 xfailed.
- **Revisão 1 (NÃO PODE COMMITAR):** a regra só cobria os eventos com data ex no horizonte. Os eventos sem prova e os sem data ex sob outro ISIN ainda eram pulados com `continue`. Agora os três caminhos usam o mesmo auxiliar, `sob_outro_isin` (mesma espécie, ISIN diferente). Nos dois laços, o evento deixa de ser pulado e cai na abstenção que o laço já tinha para o horizonte ("evento em ações sem prova no horizonte" e "evento em ações sem data ex demonstrada no horizonte").
  - Dois casos novos na regressão, com o `b3_proventos` real e só o `eventos_ate` trocado. Sem a regra nos laços, os dois falham (`outputs/F4-C36/vermelho-revisao.txt`).
  - Suíte: 5669 passed, 1 skipped, 28 xfailed (inclui os 2 do F4-C37, fora deste commit). Golden igual (`tests/test_equivalencia_motores.py` na suíte; gate abaixo).
- **Mutação** (`outputs/F4-C36/mutacao.log`; refeita na revisão, `mutacao-r2.log`): `_retornos` 623/646 = 96,4% na primeira versão e 635/660 = 96,2% depois da revisão. Nas linhas novas sobram dois mutantes. O padrão `"XXXX"` é equivalente. O `len(outro) == 12 or True` não é: `especie_do_isin` não confere o tamanho, e um ISIN malformado da mesma espécie seria pulado pelo código e abstido pelo mutante (pendência do bloco 2).
- **Decisões que ficaram para o Marcos:** nenhuma. O ganho do F4-D11 no retorno cai onde houver evento sob o ISIN novo; a medição é do F4-D15.

### F4-C37 — fix: refuse a ticker with more than one CNPJ in the FCA reference
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:** BUG-4-47, decisão (3) do Marcos de 04/12/2026 (auditoria Codex 7, bloqueio do F4-D17). `scripts/coletar_proventos_b3.vinculo_pelo_fca` junta todos os CNPJs que trazem o ticker em cada referência do FCA. Com mais de um na referência mais nova, devolve `None`. A coleta registra "sem vínculo único no FCA" para o ticker, sem chamar a B3 e sem gravar.
- **Testes:**
  - Regressão BUG-4-47 (`tests/regressao/test_bug_4_47_ticker_ambiguo_no_fca.py`), com o banco das migrações e a carga real do FCA. Dois CNPJs trazem a ENBR3 na referência 2022, com os códigos 123 e 456, nas duas ordens de gravação. Antes, o vínculo saía 123 ou 456 conforme a ordem (`outputs/F4-C37/vermelho.txt`, 2 xfail). Agora sai `None`, o resultado é o erro por ticker, nenhuma chamada à B3 é feita e as cinco tabelas de coleta e eventos ficam vazias.
  - Os 7 testes do F4-D17 seguem verdes.
  - Revisão 1: entrou o caso da ambiguidade só numa referência antiga (dois CNPJs em 2021 e um em 2022), que vincula pela 2022, porque só a referência mais nova conta.
  - Suíte: 5670 passed, 1 skipped, 28 xfailed, com o golden igual (`tests/test_equivalencia_motores.py` na suíte e o gate). A contagem do F4-C36 (5669) já incluía os dois casos do F4-C37 passando, sem marca xfail; por isso os xfailed ficam em 28.
- **Mutação:** o mutmut não instrumenta `scripts/` (está em `also_copy`). Fiz mutação manual (`outputs/F4-C37/mutacao-manual.txt`): sem a checagem de ambiguidade, os dois casos da regressão falham; com `max` trocado por `min` na referência, o teste da referência mais nova falha.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C39 — test: prove that two declarations of one event yield one factor
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:** decisão (6) do Marcos de 04/12/2026 (auditoria Codex 7, ressalva do F4-C29). Teste integrado (`tests/test_fator_declaracoes_por_codigo_cvm.py`) pelos produtores reais: a mesma bonificação de 10% é gravada pelos dois códigos CVM da raiz TAEE, nas duas ordens. O `relacao_ate` devolve duas linhas, uma por declaração (migração 013). O `fatores_da_relacao` dá um único fator, 1,1 e não 1,21, com um só evento na evidência do par 2025→2026. Os documentos da DFP são sintéticos (100 ações até 2025 e 110 em 2026).
- **Testes:** 2 passed; suíte com 5672 passed, 1 skipped, 28 xfailed; golden igual.
- **Decisões que ficaram para o Marcos:** nenhuma. A deduplicação no consumidor de fatores fica provada; a normalização `020250`/`20250` na gravação segue nas pendências do bloco 2.

### F4-C38 — movido para o bloco 2
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** registro (decisão (5) do Marcos de 04/12/2026)
- **O que foi feito:** o item não cabe no dia. A fonte e o hash certos de um provento de raiz reciclada são os da página da coleta escolhida, e essa página não fica gravada: a linha guarda a da primeira coleta que a viu, e `proventos_vistos` não tem fonte nem hash. A correção pede uma migração com backup verificado. Pela própria decisão, o item vira pendência do bloco 2 (`pendencias.md`). Na fila ele fica fechado com essa anotação.

### F4-C24 — opção (b) — [!]
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[!]` (política §3, teste protegido)
- **O que foi feito:**
  - A regressão BUG-4-39 foi reescrita para a opção (b) só em rascunho, fora do git (`outputs/F4-C24b/test_bug_4_39_opcao_b.rascunho.py`); `tests/regressao/` não mudou. No rascunho, os casos de complemento inteiro posterior ao corte ficaram verdes (regra vigente). Entraram casos de par só futuro com um provento do complemento de data com anterior ao corte e sem par; os 4 nasceram xfail estritos (`outputs/F4-C24b/vermelho.txt`).
  - Correção aplicada em `conferir_emissor` e depois revertida.
- **Dificuldades:** a suíte deu 2 falhas.
  - A primeira é da regressão protegida BUG-3-61 (`test_anuncio_no_dia_do_corte_fica_de_fora`), cujo anúncio com data com antes do corte e aprovado no dia do corte passa a exigir um par antes do corte.
  - A segunda é do caso pelo produtor da própria regressão nova, a investigar se a (b) seguir.
- **Medição** (`outputs/F4-C24b/medir_b.py`, `medicao.txt`, banco só leitura): a (b) não tira retorno nenhum da sonda C3. Dos 1110 retornos, 903 têm o complemento inteiro depois de T e 207 têm par até T.
- **Decisões que ficaram para o Marcos:** (i) a (b) literal, com autorização para ajustar o caso do BUG-3-61; ou (ii) a leitura "conhecido até T", que coincide com a regra vigente e fecha o BUG-4-39 só com casos verdes, sem mudança de código. Detalhe em `pendencias.md`.

### BUG-4-48 — test: regressão da proveniência em raiz reciclada
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** registro (regra de bugs, item 1: o bug confirmado vira teste no mesmo dia; revisão do registro do F4-C38)
- **O que foi feito:** regressão xfail estrita `tests/regressao/test_bug_4_48_proveniencia_de_provento_em_raiz_reciclada.py`.
  - Cenário: o outro código CVM da raiz grava antes a mesma linha, numa página de hash próprio. A leitura escolhe a coleta do ativo, mas o provento sai com o hash da página alheia. O teste também exige o código CVM da declaração no provento.
  - Vermelho em `outputs/F4-C38/vermelho.txt`.
  - A correção é do bloco 2 (pendência do F4-C38). O registro do BUG-4-48 no README fica "aberto".
- **Testes:** suíte com 5672 passed, 1 skipped, 29 xfailed (antes, 28 xfailed). O teste grava só a ordem em que o hash sai errado (alheio antes); a ordem inversa entra com a correção do bloco 2.

### F4-D12a — feat: check FRE share counts against the DRE basic EPS
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - Divisão do F4-D12 em três itens (DD-103).
  - `sentinela/data/acoes_fre.py` implementa a ficha F4-D01c, aprovada em 03/12/2026, em funções puras ainda sem ligação:
    - `selecionar`: itens 1 e 2 da ficha. Mesmo CNPJ e exercício social; junta pelo `ID_Documento` com CNPJ, referência e versão; `DT_RECEB` antes de D; referência mais nova entregue (DD-104); só o perímetro consolidado; linhas conflitantes abstêm.
    - `conferir`: itens 3 a 5. Quantidade positiva e finita; `Unidade` ou `Mil` declarados; `inferir_escala` em toda classe com LPA básico válido e único; escala inferida igual à declarada; unit abstém.
    - `acoes_do_fre`: item 6. Origem "ações do FRE (outro documento do lucro), conferidas pelo LPA", a proveniência dos dois lados (FRE com arquivo, documento, referência, versão, entrega e link; DFP como veio), as razões por classe e a etapa que impediu a ligação.
  - Fora de 2010 a 2019, a função devolve `None`.
- **Revisão 1 (diário sem a suíte; médios):**
  - `dia` passou a ser obrigatório em `selecionar` e `acoes_do_fre`, porque a ficha exige `DT_RECEB` < D sempre; a ligação do F4-D12c passa o dia da análise também no presente.
  - O conflito agora compara o valor como número (`2000000` e `2000000.00000000` não conflitam).
  - Ficam para o F4-D12c, como pendência do item: o arquivo do índice de entregas precisa de fonte e hash próprios; a montagem do dicionário de LPA pela espécie única (linha agregada); o lucro em tipos numéricos do pandas; e o ano igual ao do `fim`.
  - Ficam também para o F4-D12c: a linha consolidada sem prova não entra no conflito (a fonte aberta guarda só a última versão), e os nomes `Escala_Moeda` e `Informacao_Financeira` com o texto "Consolidado" foram conferidos nos ZIPs de 2011, 2016 e 2020. Na conta `f`, a escala é sempre "Unidade" e o perímetro é "Consolidado", "Individual" ou vazio.
- **Testes:** `tests/test_acoes_fre.py`, 68 casos.
  - Cobrem os do aceite da ficha: espécie única (o exemplo independente da ficha), classes convergentes, classe sem LPA, classes divergentes, Unidade contradita, entrega em D, versão sem prova, quantidade ou LPA inválidos, intervalo e perímetro divergentes e unit.
  - Cobrem também a referência mais nova, a mais nova sem prova, versões conflitantes, o mesmo valor escrito de outro jeito e as bordas de 2010 e 2019.
  - A prioridade da Composição do Capital e a falta de prova de base da unit no produtor real ficam no F4-D12c.
  - Suíte: 5672 → 5740 passed, 1 skipped, 29 xfailed (sem mudança); golden igual (SHA256 `6ad8308191a7c971…`).
- **Mutação** (`outputs/F4-D12a/mutar.py`, só `acoes_fre.py`): 95,9% (448 de 467) → 99,1% (463 de 467) com os casos novos → 98,3% (466 de 474) depois da revisão. As sobreviventes são equivalentes: defaults de texto que já tornam o valor ilegível, trocas de caixa entre valores normalizados e o texto de reserva do valor ilegível no conflito.
- **Resíduos:** `outputs/F4-D12a/` (o `mutar.py` e os logs de mutação), fora do git.
- **Para o Marcos revisar:** DD-103 (divisão) e DD-104 (referência mais nova entregue antes de D).
- **Decisões que ficaram para o Marcos:** nenhuma; DD-103 e DD-104 em `pendencias.md` para a revisão cruzada.

### Registro — decisões do Marcos de 04/12/2026 sobre a auditoria Codex 8
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** registro
- **O que foi feito:** as correções (a), (b) e (c) entraram na fila como F4-C40 (BUG-4-50), F4-C41 (BUG-4-51) e F4-C42 (BUG-4-49), antes do F4-D12b. A proveniência completa do FRE ficou como aceite do F4-D12c, e a normalização do código CVM com zero à esquerda foi para o bloco 2. Decisões em `docs/decisoes/decisoes-fase4.md`.

### F4-C40 — fix: abstain on an FRE line without document id or version
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:** BUG-4-50, decisão (a) do Marcos de 04/12/2026 (auditoria Codex 8). Em `acoes_fre._entrega`, a linha sem `ID_Documento`, `Versao` ou `Data_Referencia` (vazio, nulo ou só espaços) não tem prova no índice, nem quando o índice omite o mesmo campo; a seleção abstém com o motivo da versão sem prova. A referência entrou com o ID e a versão pela mesma razão (o vazio casava com o vazio), como decisão delegada da política §1.3 (conferência mais forte que a fonte permite), além do texto da decisão (a); o caso da referência entrou com a correção, sem passar pelo xfail antes.
- **Testes:** regressão `tests/regressao/test_bug_4_50_fre_documento_ou_versao_vazios.py`. Seis casos das duas fontes omitindo o mesmo campo, xfail estritos antes da correção (vermelho em `outputs/F4-C40/vermelho.txt`: `2000000.0 is None`); o sexto, da referência, entrou com a correção. Mais dois casos de um lado só e um controle. Suíte: 5740 → 5749 passed, 1 skipped, 29 xfailed, mais os casos das regressões não rastreadas do F4-C41 e F4-C42 na execução do gate; golden igual.
- **Mutação** (`outputs/F4-C40/mutar.py`, `_entrega`): 92 de 92 (100%).
- **Resíduos:** `outputs/F4-C40/`, fora do git.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C41 — fix: abstain on FRE share counts outside the arithmetic range
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:** BUG-4-51, decisão (b) do Marcos de 04/12/2026 (auditoria Codex 8).
  - `acoes_fre._quantidade` só aceita a quantidade cujo `float` é positivo e finito e cujo produto pela maior escala (mil) é finito; senão abstém com `MOTIVO_QUANTIDADE`, na conferência.
  - Em `conferir`, a razão não representável (`ValueError`, `ZeroDivisionError` ou `OverflowError` do `inferir_escala`) abstém com o motivo da escala não conferida, sem exceção.
- **Testes:** regressão `tests/regressao/test_bug_4_51_fre_aritmetica_fora_da_faixa.py`.
  - `1e309`, `1e306` e `1e-400`, com lucro de R$ 4 milhões e LPA de R$ 2, eram xfail estritos antes da correção. Vermelho em `outputs/F4-C41/vermelho.txt`: `ValueError` nos dois primeiros e motivo errado no terceiro.
  - A razão que chega a zero (`f = 1e20` e LPA `1e308`) foi verificada vermelha (`ValueError`) no código anterior e entrou com a correção.
  - Há ainda um controle com quantidade grande e representável.
  - Suíte: 5749 → 5754 passed, 1 skipped, 29 xfailed (sem contar a regressão não rastreada do F4-C42); golden igual.
- **Mutação** (`outputs/F4-C41/mutar.py`): `_quantidade` 14 de 16 (87,5%) e `conferir` 68 de 70 (97,1%). As 4 sobreviventes são equivalentes: `<= inf` é barrado pelo produto finito, `< 0` pelo `0 <` seguinte, e há dois defaults de texto ilegível.
- **Resíduos:** `outputs/F4-C41/`, fora do git (inclui `correcao.patch`, que guardou a correção enquanto o gate do F4-C40 rodava).
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-C42 — fix: keep the return when a same-class event belongs only to another emitter
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:** BUG-4-49, decisão (c) do Marcos de 04/12/2026 (auditoria Codex 8, ressalva do F4-C36).
  - Em `BacktestPIT._retornos`, `sob_outro_isin` agora exige que o evento não seja exclusivamente de outro emissor.
  - Os declarantes vêm de `cd_cvms`, ou do `cd_cvm` quando não há `cd_cvms`, comparados sem zeros à esquerda. Se há declarantes e o código CVM do ativo não está entre eles, o evento é de outro emissor da raiz: é ignorado, e o retorno sai como o do controle sem evento.
  - A declaração da própria companhia (também com zero à esquerda ou entre vários declarantes) continua abstendo pelo BUG-4-46. Sem declarante, nada prova que o evento é alheio, e ele também continua abstendo.
  - Vale nos três caminhos: data ex, sem data ex e sem prova.
- **Testes:** regressão `tests/regressao/test_bug_4_49_evento_alheio_da_mesma_especie.py`.
  - Quatro casos do evento só de outro emissor eram xfail estritos antes da correção: data ex, `cd_cvms` com dois alheios, sem data ex e sem prova. Vermelho em `outputs/F4-C42/vermelho.txt`: abstenção por outro ISIN ou por falta de data ex.
  - O retorno é comparado com o do controle sem evento, calculado num banco próprio.
  - Quatro controles da própria companhia ou sem declarante continuam abstendo. O BUG-4-46 segue verde.
  - Suíte: 5754 → 5762 passed, 1 skipped, 29 xfailed; golden igual.
- **Mutação** (`outputs/F4-C42/mutar.py`, `_retornos`): 657 de 687 (95,6%). As sobreviventes no código novo são trocas no `lstrip("0")` (`lstrip(None)`, `lstrip("XX0XX")`, `rstrip("0")`), equivalentes com o código CVM inteiro do teste, sem zeros nas pontas.
- **Pendências:** as ressalvas médias da revisão do F4-C41 foram para `pendencias.md`, destino F4-D12c.
- **Resíduos:** `outputs/F4-C42/`, fora do git.
- **Decisões que ficaram para o Marcos:** nenhuma.

### Registro — auditoria Codex 9 e F4-C43
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)

### F4-C43 — fix: ignore a same-class event only when every declarant is shown to be another emitter
- **Status:** `[x]`
- **O que foi feito:** bloqueio da auditoria Codex 9 no F4-C42 (BUG-4-49), pela instrução do Marcos de 04/12/2026.
  - O mesmo evento declarado por um código CVM vazio e pelo alheio `99999` saía do `eventos_ate` com `cd_cvms=['99999']`: o desconhecido sumia na agregação, e a guarda do F4-C42 liberava o retorno.
  - Correção no produtor: `eventos_ate` marca `declarante_indeterminado` quando alguma declaração do evento tem código ilegível.
  - Correção no consumidor: em `_retornos`, `sob_outro_isin` só trata o evento como de outro emissor com a exclusividade demonstrada. Os declarantes vêm de `cd_cvms`, se a chave existe, senão de `cd_cvm`; precisam estar todos presentes e legíveis, sem a marca de indeterminado e sem o código da companhia. Ausente, vazio, ambíguo ou misto abstém.
  - A decisão do Marcos, a regra de auditorias futuras (achado novo da família "evento em raiz reciclada" vira limitação no F4-D16) e as ressalvas foram para `decisoes-fase4.md` e `pendencias.md`. Entre as ressalvas está a DD-105, a referência no F4-C40, a ratificar.
  - A linha do item-pai F4-D12 deixa explícito que o aceite segue aberto, e a do F4-D12c explicita a proveniência completa do FRE.
- **Testes:** regressão do BUG-4-49 ampliada.
  - Casos pela leitura real do SQLite (`gravar_eventos` → `eventos_ate` → `_retornos`): alheio mais desconhecido, com e sem data ex, nas duas ordens das declarações. Eram 4 xfail estritos.
  - Na entrada: lista com código vazio e evento marcado indeterminado. Eram mais 2 xfail estritos.
  - Vermelho em `outputs/F4-C43/vermelho.txt`: o retorno saía com valor ou sem abstenção.
  - Controles pelo banco: um alheio ou dois alheios preservam o retorno do controle sem evento; misto com a própria companhia e só desconhecido abstêm, com e sem data ex.
  - Sem data ex, a abstenção sai pelo motivo do produtor (`MOTIVO_SEM_CALENDARIO`).
  - Suíte: 5762 → 5779 passed, 1 skipped, 29 xfailed; golden igual.
- **Mutação** (`outputs/F4-C43/mutar.py`): `_retornos` 670 de 699 (95,9%) e `eventos_ate` 126 de 134 (94,0%). As sobreviventes no código novo são trocas do `lstrip("0")`, equivalentes com o código inteiro do teste.
- **Revisão 1 (médios):**
  - Uma lista de declarantes nula ou em texto agora abstém, com dois casos novos. O caso em texto falhava no código do F4-C42, que iterava os caracteres; o caso nulo já abstinha. A mutação não foi refeita para essa guarda.
  - O motivo passou a ser exigido por caso: com data ex, `MOTIVO_EVENTO_SOB_OUTRO_ISIN`; sem data ex, `MOTIVO_SEM_CALENDARIO`.
  - A pendência do F4-D12 foi marcada como atendida.
  - O `da_componente` com declarante indeterminado vai para o F4-D16 como limitação, pela regra do Marcos.
  - A linha do BUG-4-49 no README da regressão foi atualizada.
- **Resíduos:** `outputs/F4-C43/`, fora do git.
- **Decisões que ficaram para o Marcos:** ratificar a DD-105.

### F4-C24 — fechado pela opção (ii)
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - Decisão do Marcos de 04/12/2026 sobre o `[!]`: opção (ii). O "conhecido até T" vale para o provento do complemento que dispara a exigência, não para o próprio par: sem nada conhecido até T, um par futuro prova, mesmo anunciado depois de T. Registrada em `decisoes-fase4.md`.
  - A regressão `tests/regressao/test_bug_4_39_par_so_futuro.py` foi regravada para essa leitura, sem marca xfail:
    - o par só futuro prova quando nada do complemento é conhecido até T;
    - ainda prova com um anúncio no dia do corte, que não era conhecido até T (BUG-3-61);
    - o provento conhecido até T sem par abstém como "ausente da relação", mesmo com par futuro;
    - o único par anunciado depois do corte (o caso da sonda C3) prova;
    - pelos produtores reais, o par só futuro não abstém e devolve os proventos;
    - os controles de par antes do corte e sem corte continuam.
  - Sem código novo, e o teste protegido do BUG-3-61 não foi tocado. No README da regressão, o BUG-4-39 fica fechado sem mudança de código.
- **Revisão 1:** a decisão e o docstring foram reescritos para não sugerir que o par precisa ser conhecido até T; entrou o caso do único par anunciado depois do corte; o commit é `test:`, porque não há código de produção.
- **Testes:** BUG-4-39 com 14 passed, BUG-3-61 verde. Suíte: 5779 → 5790 passed, 1 skipped, 29 → 25 xfailed (os quatro xfail do BUG-4-39 viraram casos verdes da regra vigente); golden igual.
- **Mutação:** não se aplica (sem código de produção alterado).
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-D12b — carga do FRE no banco ponto-no-tempo
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - Migração `014_cargas_fre.sql`:
    - `fre_entregas`: índice do FRE com todas as versões, `DT_RECEB` e `LINK_DOC`;
    - `fre_linhas`: linhas do item 3.1 (`informacao_financeira`) em JSON, com o código da conta;
    - as duas com fonte, coleta e SHA-256 do arquivo, e com gatilhos de só inserção;
    - `cargas_arquivo` refeita para aceitar o tipo `FRE`, com as mesmas colunas e gatilhos e as linhas copiadas.
  - `carga_cvm.carregar(..., tipo="FRE")` segue as regras do FCA: idempotência pelo hash, só inserção, conflito registrado, linha ilegível recusada com o motivo e a marca do L1. As outras seções do FRE ficam em `ignorados`.
  - O `backfill_fase3` ganhou a etapa `FRE:<ano>`, com a URL dos dados abertos, e a releitura.
  - Dois testes listam as migrações à mão (`tests/test_store_unico.py`) e ganharam a 014, como no F4-C29. A regressão do BUG-4-41 passou a aplicar só até a 013 o que ela mede da 013. As asserções não mudaram.
- **Banco real:**
  - Backup verificado em `outputs/f4-d12b-backup/20261204T212204110565Z/` (cópia e restauração iguais, SHA-256 `ee64c2caaab7…`, igual ao do F4-D17). `conferir_backup` foi checado antes da migração.
  - Uma primeira tentativa, sem `TMPDIR`, falhou na restauração de teste no `/tmp`, com "database or disk is full". A pasta `20261204T211525916352Z/` ficou: é arquivo não rastreado, e a remoção cabe ao Marcos.
  - Carga dos FRE guardados de 2011 a 2021 (`outputs/f3-8k/fre/`), com o SHA-256 conferido contra `sha256.txt` e a coleta de 16/11/2026. Resultado em `outputs/F4-D12b/carga.json`:
    - linhas por ano (2011→2021): 10953, 12625, 12669, 12464, 12107, 12191, 12412, 12566, 12656, 14069, 15778;
    - entregas por ano: 4110, 4239, 4456, 4119, 4209, 4304, 4324, 4435, 4498, 4237, 5050;
    - total: 140490 linhas, 16285 da conta `f`, 47981 entregas;
    - 0 recusadas, 0 sem entrega, `DT_RECEB` sempre no formato AAAA-MM-DD.
  - Reexecução sem duplicar: a segunda carga de cada arquivo deu `ja_carregado`; a releitura de 2016 só contou repetidas; 0 chaves duplicadas.
  - Seis conflitos no índice (1 em 2015, 4 em 2016, 1 em 2020). A mesma chave `(cnpj, dt_refer, versao)` aparece como "FRE" e "FRE NOVO", com outro documento. Fica a primeira, e o caso vai para `conflitos_carga`. As linhas dos dois documentos ficam. Reserva em `pendencias.md`.
- **Testes:** `tests/test_carga_fre.py` com 15 casos (índice e linhas, idempotência, conflito, recusas com arquivo, linha e motivo, versão ilegível, marca da última versão, só inserção, migração 014 sobre a 013, ZIP de outro tipo e etapa do backfill). Suíte: 5790 → 5805 passed, 1 skipped, 25 xfailed; golden igual.
- **Mutação** (`outputs/F4-D12b/mutar.py`):
  - `carga_cvm` inteiro: 1025 de 1075 (95,3%);
  - depois dos casos novos, `_carregar_fre`: 116 de 116;
  - os 34 sobreviventes restantes estão em funções anteriores ao item.
- **Resíduos:** `outputs/F4-D12b/` e `outputs/f4-d12b-backup/`, fora do git.
- **Decisões que ficaram para o Marcos:** nenhuma nova.

### F4-C44 — LPA divulgado mantido sem Composição do Capital (BUG-4-52)
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[x]`
- **O que foi feito:**
  - Achado no F4-D12c pelo produtor real. A DFP aberta de 2019 da fixture `tests/fixtures/pit_cvm` foi carregada no banco e lida pelo `CVMProviderEm`. O exercício saía com `lpa_basico_por_classe` vazio, embora a DRE da versão 2 traga 3.99.01.01 ON = −0,6794.
  - A causa: `_dados_por_acao` lia a DRE e a Composição do Capital no mesmo `try`, e a falta do CSV da composição descartava também as linhas 3.99.
  - O banco real, lido só para leitura, tem composição só desde 2020 (DFP 2020 a 2026, ITR 2020 a 2026). Logo, todo exercício de 2010 a 2019 do backtest perdia o LPA divulgado. Sem a correção, a ligação do FRE (F4-D12c) abstinha sempre por falta de LPA.
  - D27: `tests/regressao/test_bug_4_52_lpa_perdido_sem_composicao.py` com xfail estrito, 2 xfailed. Sem a marca, falhava com `KeyError: 'CD_CONTA'` e LPA `{}` (`outputs/F4-C44/vermelho.txt`).
  - A correção põe só a leitura da composição num `try` próprio. A falta dela vira quadro vazio, e o motivo segue `MOTIVO_SEM_COMPOSICAO`. A DRE ilegível continua devolvendo os dois vazios, como fixa `test_dre_sem_as_colunas_esperadas_devolve_vazio`, sem mudança de teste existente.
  - Trabalho do F4-D12c parado num patch em `outputs/F4-D12c/ligacao.patch`, reaplicável, para este item entrar antes.
- **Testes:** regressão com 2 passed: o ZIP oficial e o `[e2e]` pelo banco e `CVMProviderEm`. Suíte: 5805 → 5807 passed, 1 skipped, 25 xfailed; golden igual.
- **Efeito visível:** no backtest, uma janela com exercício de 2010 a 2019 parava antes por falta de LPA. Agora para em `fatores_da_base` com "ações do exercício X: sem Composição do Capital no documento do lucro", até a ligação do FRE (F4-D12c). Nenhum valor novo aparece sem base acionária.
- **Mutação** (`outputs/F4-C44/mutar.py`): `_dados_por_acao` com 54 de 57 (94,7%). As três sobreviventes estão em linhas anteriores ao item: a chave do cache e o `drop` do `reset_index`.
- **Resíduos:** `outputs/F4-C44/` e `outputs/F4-D12c/ligacao.patch`, fora do git.
- **Decisões que ficaram para o Marcos:** nenhuma.

### F4-D12c — ligação do FRE: parada `[!]` no critério da metade
- **Data:** 2026-12-04
- **Executor:** claude-code (Opus 5.5)
- **Status:** `[!]` (política §3.8: aceite escrito cujo cumprimento depende de uma leitura que não cabe ao executor)
- **O que foi feito (não commitado; `stash@{0}` e `outputs/F4-D12c/ligacao-completa.patch`):**
  - A ligação pelo produtor real:
    - `CVMProviderEm.fre_do_cnpj` lê `fre_linhas` e `fre_entregas`, com arquivo, fonte, coleta e SHA-256;
    - `indicadores_da_serie` anexa o FRE só ao exercício de 2010 a 2019 sem Composição do Capital;
    - `series_cvm._ligacao_fre` chama `acoes_fre.acoes_do_fre`, que dá ações e VPA, enquanto o LPA continua o divulgado (item 5 da ficha);
    - as linhas 3.99.01.xx entram na proveniência do lado da DFP.
  - `tests/test_ligacao_fre.py`, com 25 casos: o `[e2e]` com a DFP aberta de 2019 e um FRE sintético pelo banco; entrega em D; Unidade contradita; intervalo; unidade ausente; unit; precedência da composição; anos fora da janela; leitura falha; PL.
  - Suíte: 5832 passed, 1 skipped, 25 xfailed, sem o gate.
  - Mutação: `_ligacao_fre` 92/92; `_por_acao` 182/188; `fre_do_cnpj` 43/58, e as 15 sobreviventes são equivalentes (caixa do SQL e `strict` do `zip`); `selecionar` 242/247.
  - No caminho, o BUG-4-52 (F4-C44, `230b99a`): sem a correção, a ligação abstinha sempre por falta de LPA.
- **Sonda no banco real** (só leitura, D = 01/01/2021, 985 códigos do índice de entregas da DFP de 2010 a 2019; `outputs/F4-D12c/sonda.json`, `detalhe.json` e `denominador.json`):
  - Exercícios: 1971 ligados de 2869 com LPA. Cada exercício tem um só estado: 6316 sem DFP com números no ano, 1971 ligados e 1563 abstidos.
  - As abstenções abaixo somam os 1563. A seleção do FRE roda antes da conferência do LPA, por isso elas incluem exercícios sem LPA; os 454 "sem LPA" ficam fora dos 2869.
  - Abstenções principais:
    - 454 sem LPA;
    - 328 sem conta `f`;
    - 273 com o FRE entregue em D ou depois (o FRE aberto só guarda a última versão);
    - 263 com perímetro só individual;
    - 203 com escala não conferida ou contradita.
  - Companhias com algum exercício ligado: 370.
  - Janelas com os cinco exercícios com ações: 99 até 2014 e 28 até 2019.
  - O critério da metade depende do denominador:
    - 553 companhias têm DRE consolidada na DFP de 2010 a 2019: 370 passam (66,9%), e a ligação fica;
    - 969 têm qualquer DRE, inclusive só individual: 370 passam (38,2%), e a ligação para.
    - As 416 só individuais não passam por construção enquanto a exceção individual (F4-D14) não existir.
- **Próximo passo:** decisão do Marcos sobre o denominador. Com a leitura consolidada, o código volta do stash e o item segue para gate, revisão e commit. Com a outra, a limitação é declarada no F4-D16 e o stash vira resíduo.
- **Resíduos:** `outputs/F4-D12c/` (patch, sonda e ZIPs remontados em `pit/`, 69 MB+), fora do git; `stash@{0}`.

## 2026-12-05 · decisões do Marcos de 04/12 (noite) · docs · claude-code
- **Registro:** `decisoes-fase4.md` recebe a leitura (i) do critério da metade do F4-D12c (370/553, 66,9%; a ligação fica; o F4-D15 refaz a conta com as duas populações depois do F4-D14) e a ratificação da DD-105. A fila volta o F4-D12c de `[!]` para `[ ]`; `pendencias.md` marca as duas perguntas como resolvidas.
- **Próximo passo:** ressalvas da auditoria Codex 10 em `pendencias.md` e o F4-D12c pelo código do `stash@{0}`.

## 2026-12-05 · auditoria Codex 10 · docs · claude-code
- **Veredito:** "pode seguir com ressalvas" nos cinco commits até `5d9fce1` (`outputs/auditorias/auditoria-fase-4-codex-10-relatorio.md`), sem bloqueio.
- **Registro (decisão do Marcos de 04/12, noite: sem nova rodada de correção):** as ressalvas foram para `pendencias.md`, com destino. Vão para o F4-D16 o código CVM ilegível na família "raiz reciclada" e a cobertura pela leitura (ii). Vão para o bloco 2 o texto antigo do C24 na fila e no adendo C7, o tipo FCA nos conflitos do FRE e o total da mutação do `carga_cvm`. A descrição correta das seis colisões do FRE também foi registrada.
- **Próximo passo:** F4-D12c pelo código do `stash@{0}`.

## 2026-12-05 · F4-D12c · feat · claude-code
- **Feito:** o código da ligação do FRE (entrada de 04/12 do F4-D12c) voltou do `stash@{0}`. Pela leitura (i) do Marcos, 370 de 553 companhias com DRE consolidada têm exercício ligado (66,9% ≥ 50%), e a ligação fica. Pela leitura (ii), seriam 38,2% (370/969). A recontagem com as duas populações fica para o F4-D15, depois do F4-D14, e a declaração para o F4-D16.
- **Mudança na revisão (crítico 1 do `/review-diff`):** a entrega do índice do FRE, que prova o `DT_RECEB < D`, passa a trazer a própria proveniência.
  - `CVMProviderEm.fre_do_cnpj` lê `fre_entregas` junto de `cargas_arquivo`, com arquivo, fonte, coleta e SHA-256.
  - `acoes_fre._entrega` leva esses campos, e `selecionar` devolve `entrega_arquivo`, `entrega_fonte`, `entrega_coleta` e `entrega_sha256`.
  - Duas entregas iguais com proveniência diferente deixam de provar a versão. No banco isso não ocorre, porque a chave de `fre_entregas` é única.
- **Aceite do F4-D12, fechado no conjunto D12a a D12c:**
  - conta `f` de 2010 a 2019, só sem Composição do Capital;
  - `DT_RECEB < D`;
  - escala pelo LPA divulgado;
  - abstenção sem conferência;
  - proveniência completa: linhas e entrega do FRE com arquivo, fonte, coleta e SHA-256, e as linhas 3.99 da DFP;
  - `[e2e]` pelo banco;
  - sonda.
- **Testes:**
  - `tests/test_ligacao_fre.py`, com 27 casos. Inclui o `[e2e]` com a proveniência da entrega e o caso novo pelo `CVMProviderEm`: fora de 2010 a 2019, o provedor não consulta o FRE nem anexa `fre`.
  - `tests/test_acoes_fre.py`: a seleção traz fonte, coleta e SHA-256 das linhas e os campos `entrega_*`. No teste puro, a entrega não tem proveniência e esses campos são `None`.
- **Gate** (`python scripts/gate.py --item F4-D12c`, 05/12):
  - suíte 5834 passed, 1 skipped, 25 xfailed (são 27 casos em `test_ligacao_fre.py`);
  - Ruff limpo;
  - golden igual (SHA-256 `6ad8308191a7c971…`);
  - nada proibido no stage.
- **Mutação** (rodada final, `outputs/F4-D12c/mutacao2-resumo.txt`):
  - `_ligacao_fre`: 92/92;
  - `selecionar`: 246/251;
  - `_entrega`: 97/100, com 3 equivalentes (`strict` do `zip`);
  - `lpa_basico_linhas`: 26/29, com 3 equivalentes (`strict`);
  - `indicadores_da_serie`: 237/274 (86,5%);
  - `fre_do_cnpj`: 45/63. As 18 sobreviventes são equivalentes: caixa do SQL (14) e `strict` (4). Nos não equivalentes, 45/45.
- **Conflitos do FRE:** pela auditoria Codex 10, só dois dos seis pares repetidos têm linhas do item 3.1, todas do documento retido. Não há linha órfã, e a cobertura da sonda não muda.
- **Ressalvas** (`pendencias.md`, 05/12):
  - para o F4-D16: a escala do FRE reapresentado depois de desdobramento;
  - para o bloco 2: as ressalvas do F4-D12a e do F4-C41 que a ligação não cobriu e as médias desta revisão.

## 2026-12-05 · F4-D13 · fix · claude-code
- **Bug:** BUG-4-53. A agenda estruturada do IBGE começa na referência 12/2016, divulgada em 11/01/2017. Como `gravar_series` só gravava do SIDRA os meses com data na agenda, e `indices_ipca` recusava o mês sem data guardada, Graham e Lynch abstinham em toda janela com exercício anterior a 2016.
- **D27:** `tests/regressao/test_bug_4_53_ipca_antes_da_agenda.py` em xfail estrito: 5 casos falhando (`outputs/F4-D13/vermelho.txt`): quatro pelo motivo do bug e `test_sem_agenda_nenhum_mes_tem_prova`, teste da função nova, por `AttributeError`. Depois da correção, as marcas saíram, e os 11 casos passam.
- **Correção** (`sentinela/data/providers/macro.py`):
  - `divulgacao_provada(mes, publicacoes)` dá o dia da agenda. Para o mês anterior à primeira referência dela, dá o dia dessa primeira referência (DD-39, como `macro_por_data.ipca_publicado`), e `None` no resto.
  - `indices_ipca` usa essa prova.
  - `ipca_serie` e `ipca_serie_do_banco` informam a data provada de cada encerramento.
  - `gravar_series` grava os meses do SIDRA com prova anterior à coleta, desde o início da janela pedida.
  - `indices_ipca` lê só os meses da janela dos encerramentos: o SIDRA pode devolver meses antigos sem valor (`"..."`, 12/1979), que antes ficavam fora pela agenda. O e2e do backtest (`test_backtest_pit_e2e`) acusou isso na primeira rodada.
  - D anterior a 12/01/2017, ou no próprio dia, continua abstendo.
  - `indices_ipca` ficou menos rígida fora da janela: linha fora dela, com unidade inválida ou valor conflitante, é pulada em vez de levantar erro.
- **`[e2e]`:** `gravar_series` → `series_macro` → `ipca_serie_do_banco`, comparado com o caminho do SIDRA.
- **Mutação** (`outputs/F4-D13/mutacao-resumo.txt`):
  - `divulgacao_provada`: 7/8, com 1 sobrevivente equivalente;
  - `indices_ipca`: 118/123;
  - `ipca_serie`: 64/64;
  - `ipca_serie_do_banco`: 95/98;
  - `gravar_series`: 372/408.
- **Gate** (`python scripts/gate.py --item F4-D13`): 5834 → 5845 passed, 1 skipped, 25 xfailed; Ruff limpo; golden igual (`6ad8308191a7c971…`).
- **Recarga do banco único:**
  - Backup verificado antes: cópia e restauração de teste iguais, conferido por `conferir_backup`, em `/mnt/e/sentinela-backups/2026-12-05-f4-d13/20261205T130502844448Z/`.
  - O script `outputs/F4-D13/recarga.py` roda `gravar_series` com rede só no SIDRA 1737. A agenda vem do próprio banco, e as outras famílias ficam abstidas no resumo.
  - `ipca_sidra` passou de 119 meses (12/2016 a 10/2026) para 322 (12/2009 a 10/2026). `ipca_divulgacao` passou de 242 para 363, com a mesma agenda numa coleta nova. Nenhuma tabela perdeu linhas (`outputs/F4-D13/carga.json`).
  - Conferência pelo banco: os exercícios de 2010 a 2014, com D em 01/06/2018, têm índices (2011: 1,0650; 2012: 1,1272, iguais ao IPCA oficial). Com D em 01/06/2016, a leitura continua abstendo.
- **Resíduo da revisão final do F4-D12c** (`b9c45e0`), registrado em `pendencias.md` (bloco 2) neste commit: `MOTIVO_VERSAO` sem teste com entregas duplicadas de proveniência distinta, `MOTIVO_AUSENTE` quando a janela da DFP falha e o literal de `series_cvm._por_acao`.
- **Fora do aceite** (`pendencias.md`): `ipca_da_janela` (IPCA de 12 meses da janela contábil) ainda exige a data do próprio mês na agenda.

## 2026-12-05 · F4-D14 · feat · claude-code
- **Regra:** decisão 55 (L4), ficha por ação F4-D01d e D5 da ficha de bancos, aprovadas pelo Marcos em 03/12/2026. Na DFP sem nenhuma linha consolidada da companhia, o BPP e a DRE individuais do mesmo documento valem para o modelo e para as contas quando o BPA individual prova a ausência de controladas.
- **Prova** (`sentinela/data/individuais.py`, módulo novo e puro):
  - `sem_controladas` exige ao menos um par aplicável do modelo (empresa `1.02.02.01.02`; banco `1.03.01.02` e `1.05.03`) numérico, finito e zero. Uma linha aplicável não nula, inválida ou conflitante impede a prova, mesmo ao lado de uma zerada. Conta ausente abstém. Coligadas não contam.
  - `abertura` aplica a mesma regra ao BPA comparativo e dá «perímetro de abertura incompatível» (controlada na abertura) ou «perímetro de abertura não demonstrado».
- **Pares** (`contas_cvm.csv`): PL e lucro individuais de empresa (`2.03` e `3.11`, BRAP3 DFP 2024) e de banco (`2.07` e `3.11`, ABCB4 DFP 2025), mais os pares de controladas.
  - `contas_cvm.tabela_do_perimetro` impede que o consolidado leia os pares `_ind_`, e o golden fica igual.
  - O teste de evidência da tabela passou a aceitar arquivos `_ind_`.
  - `ler_conta` não repete mais o mesmo código divergente no detalhe.
- **Leitura** (`cvm_provider.py`):
  - A seleção do documento (`_versao_comprovada`) usa a DRE individual só sem nenhuma linha da DRE consolidada da companhia no arquivo.
  - `calcular_indicadores` lê BPA, BPP e DRE individuais e prova: modelo pela estrutura do BPP individual, DRE do exercício (12 meses até a referência) e o BPA. Sem prova, os campos ficam `None`, como antes, com `individual_motivo`.
  - Com prova: lucro e PL são do próprio emissor (`controladores.do_emissor`, sem reserva D20); as linhas 3.99, a DVA da D&A e as contas da dívida vêm das individuais; `ind["individual"]` registra perímetro, modelo, conta de controladas zerada e pares de PL e lucro; a proveniência ganha `perimetro`.
  - `modelo_do_documento`, `indicadores_da_serie` (perímetro `…/individual, sem controladas`), `pl_inicial_do_documento`, `proventos_do_documento` e `gordon_do_documento` leem o escopo do documento.
  - O PL inicial e o Gordon exigem a prova também na abertura (D5).
  - O BPP consolidado entregue sem números (GA2b) não aciona a exceção.
- **`data_quality.py`:** sem mudança. A completude lê o `modelo_bpp` gravado pela cascata (F2B-63), que agora vem do documento individual.
- **Testes:** `tests/test_demonstracoes_individuais.py`, 31 casos. O vermelho antes do código está em `outputs/F4-D14/vermelho.txt`: 9 casos `[e2e]` falhando porque a seleção só lia a DRE consolidada.
  - **Prova pura:** zero; coligadas; dois pares de banco; só `1.05.03`; não nula; negativa; NaN; vazia; conflito; um par de banco zerado com outro não nulo; outra descrição zerada; mesmo código com outra descrição e valor; banco e seguradora sem par; lista vazia.
  - **Perímetro da tabela:** o consolidado não lê os pares individuais.
  - **`[e2e]`** (ZIP oficial → `carga_cvm` → banco → `CVMProviderEm`):
    - BRAP3 da ficha: PL R$ 8.483.367 mil, lucro R$ 1.192.208 mil, modelo empresa, proveniência, série, PL inicial, proventos e Gordon;
    - ABCB4 da ficha: rota de banco, a 2.03 (Provisões) recusada como PL, Gordon do banco;
    - controlada na abertura e abertura sem prova;
    - banco sem DVA;
    - com controladas, conta ausente, valor inválido, DRE fora do exercício e PL de empresa e de banco juntos (abstêm como antes);
    - consolidado entregue sem números;
    - entrega em D;
    - lucro e PL de abertura do emissor ausentes ou inválidos.
- **Banco único** (só leitura, `outputs/F4-D14/sonda.py` → `sonda.json`):
  - BRAP3 (DFP 2024 V1, D = 02/06/2025): PL 8.483.367.000, lucro 1.192.208.000, ROE 14,1%, modelo empresa, LPA ON 2,848 e PN 3,133. Gordon lê o PL inicial de 7.834.019.000.
  - ABCB4 (DFP 2025 V1, D = 01/06/2026): modelo banco, PL 6.758.948.000 (2.07), lucro 1.002.000.000. Gordon abstém porque a estrutura da DVA não permite atribuir os proventos; a ficha não pressupõe lente numérica.
- **Mutação** (`outputs/F4-D14/mutacao-resumo.txt`), todas as funções tocadas ≥ 80%:
  - `calcular_indicadores`: 607/659 (92,1%);
  - `gordon_do_documento`: 419/478 (87,7%);
  - `indicadores_da_serie`: 254/283;
  - `pl_inicial_do_documento`: 171/198;
  - `_prova_comparabilidade`: 76/89;
  - `_abertura_individual`: 49/51;
  - `proventos_do_documento`: 71/77;
  - `_dva_do_documento`: 25/29;
  - `_prova_individual`: 62/64;
  - `sem_controladas`: 31/32;
  - `abertura`, `do_emissor` e `par_individual`: 100%.
  - O cache de `tabela_do_perimetro` saiu: com ele, os mutantes de `par_individual` não eram exercitados. A tabela tem 63 linhas.
- **Gate** (`python scripts/gate.py --item F4-D14`): 5845 → 5876 passed, 1 skipped, 25 xfailed; Ruff limpo; golden igual (`6ad8308191a7c971…`).
  - O aviso "fora da linha do item" aponta `contas_cvm.py`, o módulo novo `individuais.py` e os testes.
  - A fila lista `contas_cvm.csv` e "testes". O leitor da tabela, o módulo puro da prova e o teste da evidência da tabela são parte desse mesmo aceite.
- **Revisão** (`/review-diff`, rodada 1: pode commitar, sem crítico). Ajustes feitos antes do commit:
  - o ROE da cascata também exige a prova de abertura (D5);
  - sem prova, a identidade do documento não fica preenchida (como antes);
  - a evidência de comparabilidade individual ganhou texto próprio, sem citar reserva D20;
  - o mesmo código com outra descrição e valor não nulo conta como linha conflitante;
  - testes para `MOTIVO_EXERCICIO` e `MOTIVO_MODELO` e a asserção do documento no caso GA2b (31 casos no total).
- **Decisão delegada DD-106** (`pendencias.md`, para ratificar): a continuidade no exercício (D5) é a prova no fechamento e na abertura da mesma DFP, sem os ITRs.
- **Ressalvas:**
  - vão para o F4-D15 e o F4-D16: TTM, segunda fonte de abertura, janela que junta perímetros e o ganho em 12 meses;
  - vão para o bloco 2: as médias das rodadas 1 e 2 da revisão (rodada 2: pode commitar, sem crítico).

## 2026-12-05 · decisões do Marcos (DD-106, auditoria Codex 11) · docs · claude-code
- **DD-106 ratificada**, com limitação declarada no F4-D16. A abertura sem BPA comparativo continua abstendo, e o F4-D15 mede a segunda fonte. Registro em `decisoes-fase4.md`.
- **Auditoria Codex 11:** "não pode seguir", com dois bloqueadores no F4-D14. Eles entram na fila como F4-C45 (BUG-4-54, FRE consolidado com DRE individual) e F4-C46 (BUG-4-55, BPA de abertura de outra data), antes do F4-A07b. As ressalvas do relatório vão para o F4-D16 em `pendencias.md`.

## 2026-12-05 · F4-C45 · fix · claude-code
- **Bug:** BUG-4-54 (auditoria Codex 11, bloqueador do F4-D14). O F4-D14 tornou o exercício lido pela DRE individual elegível à ligação do FRE (F4-D12c), mas `acoes_fre.selecionar` continuava fixo na conta `f` do perímetro `Consolidado`. O FRE consolidado conferia o LPA da DRE individual e virava ações e VPA, e a conta `f` individual era recusada.
- **D27:** `tests/regressao/test_bug_4_54_fre_perimetro_da_dre.py` em xfail estrito, pelo produtor histórico (ZIPs oficiais → `carga_cvm` → banco → `CVMProviderEm` → `series_cvm.serie_anual`). Três casos falhavam pelo motivo do bug (`outputs/F4-C45/vermelho.txt`):
  - com DRE individual, o FRE consolidado dava 2.000.000 ações, nos casos "só" e "repetido";
  - com as duas linhas, o seletor escolhia `Consolidado`.
  - Os três casos da combinação consolidada já passavam e continuam passando. As marcas saíram, e os 6 casos passam.
- **Correção:**
  - `selecionar` e `acoes_do_fre` recebem o `perimetro` da DRE (`Consolidado` por padrão) e, sem a linha desse perímetro, abstêm com `MOTIVO_PERIMETRO` ou com o novo `MOTIVO_PERIMETRO_INDIVIDUAL`;
  - `series_cvm._ligacao_fre` pede `Individual` quando o exercício tem a prova do F4-D14 (`ind["individual"]`);
  - a proveniência do FRE registra o perímetro usado.
- **Valores da auditoria:** lucro de R$ 4 milhões, LPA de R$ 2, PL de R$ 10 milhões e conta `f` de 2 milhões. Com o FRE individual, ações 2.000.000 e VPA de R$ 5; com o FRE só consolidado, o LPA de R$ 2 fica, e ações e VPA abstêm.
- **Mutação** (`outputs/F4-C45/mutacao-resumo.txt`): `acoes_do_fre` 78/78, `selecionar` 249/254 e `_ligacao_fre` 99/99.
- **Gate** (`python scripts/gate.py --item F4-C45`): 5876 → 5882 passed, 1 skipped, 25 xfailed; Ruff limpo; golden igual (`6ad8308191a7c971…`).

## 2026-12-05 · F4-C46 · fix · claude-code
- **Bug:** BUG-4-55 (auditoria Codex 11, bloqueador do F4-D14). `_abertura_individual`, a prova de abertura do ROE da cascata (D5), filtrava o BPA individual pelo documento e pelo `PENÚLTIMO`, mas aceitava qualquer `DT_FIM_EXERC`. Um zero no saldo de 31/12/2022 provava a abertura da DFP de 31/12/2024, cuja abertura é 31/12/2023. O Gordon e o PL inicial já exigiam a data.
- **D27:** `tests/regressao/test_bug_4_55_roe_bpa_abertura_fora_da_data.py`, pelo produtor histórico com as linhas da BRAP3 da ficha. Em xfail estrito, o caso da data errada falhava porque o ROE saía 14,05% (`outputs/F4-C46/vermelho.txt`); o caso da data certa já passava. A marca saiu, e os 2 casos passam.
- **Correção:** `_abertura_individual` recebe o início do exercício (da DRE individual provada) e exige `DT_FIM_EXERC` = início − 1 dia, como o Gordon e o PL inicial. Com a data errada, lucro e PL de fechamento ficam, e o ROE abstém com «perímetro de abertura não demonstrado».
- **Ressalva resolvida:** o filtro inteiro agora fica dentro do `try`. Coluna faltando no BPA individual abstém só o ROE, não mais o exercício (ressalva da rodada 2 da revisão do F4-D14).
- **Mutação** (`outputs/F4-C46/mutacao-resumo.txt`): `_abertura_individual` 59/61 e `calcular_indicadores` 613/665 (92,2%).
- **Gate** (`python scripts/gate.py --item F4-C46`): 5882 → 5884 passed, 1 skipped, 25 xfailed; Ruff limpo; golden igual (`6ad8308191a7c971…`).

## 2026-12-05 · aprovação da ficha FII 1.4 · docs · claude-code
- O Marcos aprovou por escrito a ficha FII 1.4 (fii.md §3d, texto do `31bd28c`) e os parâmetros do P2:
  - banda de VP de ±25%, inclusiva;
  - redução de cotas abstém;
  - emissão abstém até haver um k_PL aprovado;
  - tolerância zero de pregões;
  - banda de preço de ±25%;
  - P/VP só descritivo.
- O `[DECISÃO]` foi marcado `[x]`, e a ordem segue com F4-A07b, F4-D02 e F4-D03. O F4-D02 entrega a calibração do k_PL e o relatório da tolerância de pregões, para o Marcos decidir.

## 2026-12-05 · F4-A07b · limpeza · claude-code
- **Feito:** a faixa de P/VP do FII foi aposentada, conforme a ficha FII 1.4 aprovada.
  - O `FiiNav` 1.3.0 devolve o P/VP sem faixa nem alertas.
  - Saíram as constantes `FAIXA_*`, a premissa da faixa e os três limites de `FiiNavParams`, agora vazio.
  - `FIIEngine._faixa_pvp` deu lugar a `_lente_pvp`, sem parâmetros, para a rastreabilidade continuar registrando a lente.
  - A exceção do "P/VP do FII" na rastreabilidade saiu.
  - O CHANGELOG ganhou a 1.3.0.
  - O P/VP continua na saída como contexto (`pvp`), também com a lente de rendimento abstida (F4-A07).
- **Testes:**
  - As asserções da faixa viraram a asserção de que não há alerta, nos antigos limites e nos vizinhos.
  - Os parâmetros da regressão BUG-2A-17 viraram `FiiNavParams()`; o caso P/VP ≤ 0 e a abstenção ficam iguais.
  - Fora da lista de arquivos do item, `tests/test_rastreabilidade.py` mudou por consequência do aceite: a versão exibida passou de 1.2.0 para 1.3.0. Ganhou também um teste direto de `_bloco_metodo`, que verifica alertas, escopo, premissas e parâmetros de qualquer método.
- **Mutação** (`outputs/F4-A07b/mutacao-resumo.txt`): `_calcular` 17/17, `_lente_pvp` 20/21, `analisar` 32/33 e `_bloco_metodo` 37/37. A primeira rodada deu 29/37 em `_bloco_metodo`, porque os alertas não tinham teste; o teste novo resolveu.
- **Inventário:** `docs/limpeza/inventario.md`. As constantes `FII_PVP_*` do `config.py` ficam porque a grade do golden as usa como fronteiras.
- **Gate** (`python scripts/gate.py --item F4-A07b`): 5884 → 5886 passed, 1 skipped, 25 xfailed; Ruff limpo; golden igual (`6ad8308191a7c971…`). O aviso "fora da linha" aponta `tests/test_rastreabilidade.py`, explicado acima.

## 2026-12-05 · `[!]` F4-A07c · claude-code
- O aceite 2 da ficha FII 1.4 tem duas partes. A retirada da faixa foi feita no F4-A07b (`21421ca`). A outra parte (competência e idade do VP visíveis, abstenção do P/VP com VP inválido, ausente, com mais de três meses ou com base indeterminada) não estava na linha do F4-A07b e virou o item F4-A07c.
- Ele fica `[!]` pela política §3, itens 2 e 8: o golden grava a saída inteira do FII, e a regra muda todos os casos FII. A ficha só traz o predicado "golden igual" para a retirada da faixa. A pergunta, com as opções (a) aprovar o predicado e (b) aplicar a regra só no histórico, está em `pendencias.md`.
- Segue o F4-D02, que não depende do F4-A07c.

## 2026-12-05 · F4-D02a · feat · claude-code
- **Decisão delegada DD-107:** o F4-D02 foi dividido em F4-D02a (corte das cargas no calendário), F4-D02b (continuidade D1, cobertura D2 e ligação no `MotorHistorico`) e F4-D02c (calibração do `k_PL` e relatório da tolerância, pedidos por escrito pelo Marcos em 05/12/2026). Classe 4, desempates 4 e 6. Alternativa: um só commit. A decisão está em `pendencias.md`, "Para ratificar".
- **Feito:** `proventos_b3.calendario_do_banco(conn, inicio, fim, dia=D)` (ficha FII 1.4, D2). O corte vem antes dos pregões:
  - só valem as cargas geradas antes de D (`cargas_elegiveis`, `{hash: geração}`; carga sem geração legível não vale) e as linhas de `precos` que elas inseriram, em datas até a geração;
  - o intervalo termina no último pregão anterior a D provado pelas cargas elegíveis (limite herdado da decisão 44: sem carga posterior, a carga que parou antes não se distingue);
  - uma data do intervalo vista só em carga não elegível abstém com «calendário anual B3: pregão de … só em carga do COTAHIST não elegível no corte; cobertura indeterminada» (gerada em D ou depois, sem geração legível ou fora de `cargas_cotahist`), também quando é o último pregão (o intervalo não encurta);
  - a escolha anual de `calendario_anual` corre só entre as elegíveis;
  - a saída traz `cargas`, para o F4-D02b filtrar os fechamentos.

  Sem `dia`, o calendário não muda: os chamadores de hoje e o golden ficam iguais.
- **Testes** (`tests/test_calendario_corte_cargas.py`, 13 casos), pelo produtor real (ZIPs anuais no leiaute oficial → `b3_cotahist.carregar` → banco único):
  - (i) carga gerada antes de D passa;
  - (ii) a gerada em D ou depois, como única prova, abstém;
  - (iii) as duas coexistindo usam só a anterior; com a posterior carregada primeiro, as linhas ficam com o hash dela, e o intervalo abstém;
  - (iv) só a posterior mostra o último pregão (ou os dois últimos), nas duas ordens: abstém sem encurtar;
  - também D fora do intervalo, carga sem geração, intervalo sem pregão, linha depois da geração da carga, linha de carga fora de `cargas_cotahist` e o caminho sem corte.
- **Mutação** (`outputs/F4-D02a/mutacao-resumo.txt`): `calendario_do_banco` 83/95. Os 12 sobreviventes só mudam a caixa do SQL, que o SQLite não distingue. `cargas_elegiveis` 13/14; o sobrevivente (`[:11]`) é equivalente para a data ISO.
- **Gate** (`python scripts/gate.py --item F4-D02a`): 5886 → 5899 passed, 1 skipped, 25 xfailed; Ruff limpo; golden igual (`6ad8308191a7c971…`).

## 2026-12-05 · F4-D02b · feat · claude-code
- **Feito:** a continuidade histórica do FII sem a B3 (ficha FII 1.4, §3d, aprovada em 05/12/2026).
  - **D1** (`fii_elegibilidade.continuidade_de_cotas`, pura), sobre os pares de meses adjacentes da janela de 13 VPs:
    - VP fora da banda inclusiva de ±25% abstém;
    - `q < 0` abstém;
    - `q > 0` com `p ≤ 0` abstém por «suspeita de desdobramento ou bonificação: PL sem aumento compatível»;
    - `q > 0` com `p > 0` abstém por evento inexplicado enquanto `K_PL_APROVADO` for `None`. Com um limiar, exige `p/q ≥ k_PL`, e a igualdade passa.
    - Cada par registra cotas, VP e PL dos dois meses e `q`, `v` e `p`.
  - **D2** (`fii_elegibilidade.cobertura_de_precos`, pura, que recebe a âncora escolhida pelo `MotorHistorico`: o último fechamento elegível e válido do fundo no mês final do Informe): cada pregão esperado até o último anterior a D, pelo calendário cortado do F4-D02a, com negociação e fechamento válido (tolerância zero, com contagem e causa no motivo); salto de no máximo ±25% entre pregões consecutivos; o preço de análise tem de ser o fechamento do último pregão do intervalo.
  - **`MotorHistorico._continuidade_fii`:** lê do banco só as linhas do fundo com o mesmo ISIN do Informe, inseridas por cargas elegíveis, e grava `dados["continuidade_fii"]` (mês final e cobertura, ou o motivo).
  - **`rendimento_fii.avaliar`:** sem resposta válida da B3 e com a continuidade, aplica a D1 e a D2 no lugar dos eventos da B3, e o resultado traz `continuidade_historica`.
  - O caminho de hoje (B3 válida) não lê a continuidade, e sem ela nada muda.
- **Tolerância numérica de 1e-12** em `p`, só para arredondamento: um 5 para 4 tem `p = 0` na conta, mas o produto em ponto flutuante deixa resíduo da ordem de 1e-16. Não é parâmetro econômico.
- **Testes** (`tests/test_fii_continuidade_historica.py`, 50 casos), pelo produtor real (Informe oficial de 2023 → `carga_cvm`; COTAHIST anual no leiaute oficial → `b3_cotahist.carregar`; `MotorHistorico`):
  - o fundo com cotas constantes passa: 12 pares com `q = 0`, âncora em 29/12/2023, fim em 19/01/2024;
  - emissão sem `k_PL`, desdobramento de 5 para 4, salto de VP e redução de 32 cotas abstêm com os motivos da ficha;
  - pregão sem negócio abstém pela tolerância zero; salto de preço abstém; COTAHIST gerado em D abstém;
  - sem âncora abstém;
  - os limites da banda de VP são inclusivos, e o limiar mede `p/q`;
  - com a B3 válida, a continuidade não é lida;
  - versão entregue em D: o produtor e o consumidor a deixam de fora, e o trio é `(2023-12, 1, 2024-01-15)`;
  - ISIN ausente e cobertura de outro mês final abstêm.
  - pelo produtor, Informe sem ISIN, pregão com zero negócios (preço inválido) e fator de cotação 10;
  - D2 pura: proveniência, motivo do calendário, âncora inválida, preço inválido contado com as faltas, limites inclusivos da banda de preço e preço de análise fora do último pregão.
- **Teste existente** `tests/test_dy_fii_historico.py::test_motor_de_fii_passa_do_dy_para_a_lente`: sem COTAHIST do fundo, o motivo passou de «fonte de eventos de cota indisponível» para o da âncora. É a mudança pretendida.
- **Mutação** (`outputs/F4-D02b/mutacao-resumo.txt`): `continuidade_de_cotas` 52/55, `cobertura_de_precos` 88/90, `positivo` (antes `_positivo`) 5/5, `avaliar` 220/237, `_continuidade_historica` 25/25, `mes_final` 9/10, `entradas` 105/119, `_continuidade_fii` 121/134 (depois da âncora só entre fechamentos válidos) e `_buscar_rendimento_fii` 24/24. A primeira rodada deu 72/90, 1/5 e 103/128 nas três primeiras de D2; os testes diretos da D2 e os casos pelo produtor resolveram.
- **Gate** (`python scripts/gate.py --item F4-D02b`): 5899 → 5949 passed, 1 skipped, 25 xfailed; Ruff limpo; golden igual (`6ad8308191a7c971…`). O aviso "fora da linha" aponta os dois arquivos de teste, cobertos pelo "testes" da linha do item.
- **Revisão (rodada 1, aprovada):**
  - médio 2: a âncora passou a ser escolhida só entre fechamentos válidos. Um último dia do mês sem negócio vira lacuna contada com a causa, em vez de «sem âncora», e tem teste próprio;
  - médio 1: a validação da banda de preço com os pregões reais de março de 2020 foi para o aceite do F4-D02c;
  - menores: a pré-condição da D1 foi para a docstring, e o diário foi corrigido sobre quem escolhe a âncora. A tolerância de 1e-12 só garante o motivo próprio do 5 para 4 nos dados idealizados; num 5 para 4 real, o resíduo do arredondamento do VP pode dar o motivo de evento inexplicado. A abstenção acontece de qualquer forma, e o F4-D02c mede isso.

## 2026-12-05 · F4-D02c · docs: report the k_PL calibration and the zero-gap tolerance

Executor: claude-code. A medição foi só de leitura no banco real (`mode=ro`), pelo script `outputs/F4-D02c/calibrar.py`, com o código de produção do F4-D02b. O relatório está em `outputs/F4-D02c/relatorio.md`, com os JSONs ao lado. Nada daqui é lido por caminho de análise.

- **Tolerância zero (D2):** rodei `MotorHistorico._continuidade_fii` em cada FII com ISIN e negócio antes de D, nas 8 datas do C3-SONDA. Dos 2.297 pares fundo-data, 2.200 abstêm por «sem fechamento elegível do fundo no mês final do Informe», 97 pelo calendário e nenhum passa. A causa é o corte das cargas: o banco só tem COTAHIST anuais, cada um gerado no último pregão do ano, e para D no meio do ano a anual de D não é elegível. Não houve abstenção por lacuna a reportar. A pergunta ao Marcos, com três opções, está em `pendencias.md`.
- **k_PL (D1):** pares de meses adjacentes com cotas diferentes, na maior versão de cada mês. Há 11.683 com q > 0, 1.205 com q < 0 e 3 reorganizações nomeadas no L2 (FFCI11, FLMA11 e VINO11; o RBVA11 não foi achado pelo ISIN). As três reorganizações caem fora da banda de VP, e a falsa aceitação é 0 em todos os limiares. Nas 9.390 emissões com q ≥ 0,1% dentro da banda, a falsa abstenção é de 11,3% com k = 0, 16,3% com 0,25, 21,5% com 0,5, 29,2% com 0,75, 38,1% com 0,9, 44,4% com 0,95 e 60,6% com 1,0. A mediana de p/q é 0,978. Os rótulos de emissão não têm prova independente, porque `eventos_societarios` não tem ISIN de fundo; por isso a falsa abstenção é um teto.
- **Cotas fracionárias:** 428 pares com 0 < q < 1e-6, 1.042 com 1e-6 ≤ q < 1e-3 e 407 reduções na banda com |q| < 1e-6. Pela D1 literal, todos abstêm.
- **Março de 2020 (aceite 1 da ficha, vindo do F4-D02b):** 204 FII com negócio e 3.852 pares de pregões consecutivos; 27 pares (14 fundos) ficam fora de ±25%, entre eles DOMC11 +31,6%, MALL11 −33,1% e DRIT11B −35,8%.
- **Decisões delegadas:** nenhuma. Os dois números (k_PL e tolerância) e a questão do corte ficam com o Marcos.

## 2026-12-05 · F4-D03 · test: prove the FII lens through real producers at a past date

Executor: claude-code. Não houve mudança de código de produção.

- **Escolha do fundo e da data:**
  - **Data:** o corte das cargas da ficha 1.4 (F4-D02c) só aceita o COTAHIST anual gerado antes de D, por isso D = 02/01/2026. A `COTAHIST_A2025` foi gerada em 30/12/2025, que é o último pregão antes de D.
  - **Fundo:** PVBI11. É tijolo pela composição de novembro de 2025, tem cotas constantes de 11/2024 a 11/2025 e negociou em todos os pregões do quarto trimestre. Não tem reapresentação do Informe entregue depois de D em 2024 e 2025.
  - **Descartados:** o VISC11 abstém pela versão vigente em D, porque dezembro de 2025 foi reapresentado em 22/05/2026. O KNRI11 tem composição com valor negativo e fica com classificação desconhecida. Os dois motivos são guardas vigentes, não defeitos.
- **Recortes públicos** (`tests/fixtures/contratos/fii_pvbi11/`, com `proveniencia.json` trazendo fonte, SHA-256 do original e do recorte e a regra de cada arquivo): foram gerados por `outputs/F4-D03/recortar.py` a partir dos arquivos oficiais já baixados no backfill, sem rede.
  - COTAHIST_A2025: cabeçalho e os 250 registros do fundo;
  - Informe de 2024 e 2025: cabeçalho e as linhas do CNPJ;
  - macro_2026.zip: instantâneos ANBIMA, Focus, IBGE e SIDRA sem alteração, Tesouro recortado à cesta de 15/12/2025 a 01/01/2026 e SGS 432 de 01/01/2025 a 02/01/2026, com fonte, coleta e hash no `catalogo.json` interno.
- **Testes** (`tests/test_servico_historico.py`):
  - o xfail estrito `test_fii_nao_distressed_tem_lente_numerica_pelo_servico` perdeu a marca e passou ao PVBI11. Ele passa pelos produtores reais (`carga_cvm`, `b3_cotahist`, `macro.gravar_series`) e pelo `MotorHistorico`. As etapas intermediárias conferidas são:
    - o preço de 30/12 lido pelo leiaute;
    - a cobertura D2, de 28/11 a 30/12, com 20 pregões;
    - a D1, com q = 0 nos 12 pares;
    - o tipo, o mês final e os meses da janela.
  - O valor foi conferido por conta independente sobre as linhas dos recortes. R = Σ DY do mês × VP do mês anterior = 5,92677372207; a NTN-B é a média das 10 taxas de compra com vencimento a partir de 2035, em 30/12/2025, igual a 7,14%. O resultado é R ÷ (NTN-B + 0,0350584) = 55,6722, e a distância ao preço confere;
  - `test_recortes_do_fii_com_fontes_e_hashes_verificaveis` confere os hashes;
  - barreira restante: `test_fii_antes_da_geracao_do_cotahist_abstem_pelo_corte_das_cargas` usa o mesmo recorte em 30/12/2025 e abstém com `MOTIVO_SEM_ANCORA` de novembro.
- **Revisão (rodada 1, aprovada):** os médios foram corrigidos antes do commit.
  - A conta da NTN-B no teste passou a filtrar também os tipos da cesta.
  - O complemento do recorte exige uma linha por mês.
  - O teste de hashes confere os instantâneos do `catalogo.json`.
  - O SIDRA servido para qualquer período tem comentário.
- **Gate:** 5949 → 5952 passed, 25 → 24 xfailed, golden igual. Os números 5,92677372207 e 7,14% vêm da conta independente do teste; a asserção é sobre o valor final, 55,6722.
- **Registro:** `tests/regressao/README.md` ganhou a seção que retira a limitação do F3-AUD-E2E.
- **Mutação:** não se aplica, porque o item não toca função de produção.
- **Decisões delegadas:** nenhuma. Os recortes ficaram numa subpasta de `tests/fixtures/contratos/`, o caminho da linha do item, porque o teste de contratos só percorre os `*.json` do topo.

## 2026-12-05 · docs: record Marcos decisions on the F4-D02c report

Executor: claude-code. As decisões do Marcos de 05/12/2026 (noite) foram registradas em `decisoes-fase4.md` e na ficha FII 1.4 (§3d: D1 e D2).
- Corte do COTAHIST pela data do pregão (opção c), que substitui o corte por geração de 03/12.
- k_PL = 0,5.
- De minimis de 1e-6 nos dois sentidos.
- Banda de preço de ±25% mantida e tolerância zero de pregões até a sonda medir.
- DD-107 ratificada.

Entraram na fila o F4-D02d (regressões xfail) e o F4-D02e (implementação, depois da sonda). A sonda do F4-D15 (PID 143845) segue rodando, e nada de produção nem do banco foi tocado.

## 2026-12-05 · F4-D02d · test: pin the publication-date cut, k_PL and the share de minimis as strict xfails

Executor: claude-code. Só testes, enquanto a sonda do F4-D15 (PID 143845) roda. Não houve mudança de produção nem do banco.

- **Regressões novas (D27, xfail estrito com `raises=AssertionError`)**, pelo produtor real (Informe oficial, COTAHIST no leiaute B3 no banco único, `MotorHistorico`) e pela D1 pura:
  - **BUG-4-56** (`test_bug_4_56_…`): COTAHIST de 2024 gerado em D ou depois prova os pregões de janeiro, com a geração na proveniência.
  - **BUG-4-57** (`test_bug_4_57_…`): `K_PL_APROVADO == 0,5`. A emissão passa com `p/q` em 1 e em 0,5 exato (100 → 125 cotas e VP 10 → 9, exatos em binário) e abstém pela suspeita com 0,375. Pelo produtor, a emissão de 10% passa pela regra, com o VP de julho do Informe (v ≈ −0,11%).
  - **BUG-4-58** (`test_bug_4_58_…`): `|q|` de 5e-7 e 9,9e-7, nos dois sentidos, conta como cotas constantes, mesmo sem limiar de emissão. Pelo produtor, uma cota a mais ou a menos em 2.800.149 também. Os controles de 2e-6 seguem emissão e redução e passam já.
- **Casos do corte reescritos para a regra nova** (xfail estrito pelo BUG-4-56):
  - os quatro de `tests/test_calendario_corte_cargas.py` (ii, iii com a posterior carregada primeiro e iv nas duas ordens) e o de `cargas_elegiveis` (a carga gerada em D passa a valer, e a ilegível continua fora);
  - em `tests/test_servico_historico.py`, a barreira do F4-D03 virou `test_fii_antes_da_geracao_do_cotahist_tem_lente_pelos_pregoes_publicados`, que exige número no PVBI11 em 30/12/2025, com a cobertura de 28/11 a 29/12.
- **Casos antigos que afirmavam as regras substituídas** (`tests/test_fii_continuidade_historica.py`):
  - o parâmetro «emissão sem k_PL» e o «COTAHIST gerado em D não prova» saíram, substituídos pelas regressões 4-57 e 4-56, e um comentário aponta para elas;
  - o teste do limiar explícito passou a fixar `k_pl=None` onde conferia o padrão antigo.
- **Motivo das falhas conferido com `--runxfail`:**
  - corte: «pregão … só em carga do COTAHIST não elegível no corte; cobertura indeterminada» e, no serviço, «sem fechamento elegível do fundo no mês final do Informe (2025-11)»;
  - k_PL: «evento de cotas inexplicado … sem k_PL aprovado» e `None == 0.5`;
  - de minimis: «evento de cotas inexplicado» e «redução de cotas», além da suspeita no caso de +1 cota pelo produtor.
- **Testes rodados (só os do item, para não competir com a sonda):** os três arquivos tocados e as três regressões. 70 passed e 19 xfailed nos arquivos do item. Pela conta, sem rodar a suíte inteira: 5952 → 5946 passed (−2 casos antigos, −6 que viraram xfail e +2 controles do de minimis) e 24 → 43 xfailed. A suíte inteira e o gate ficam para o F4-D02e, depois da sonda.
- `tests/regressao/README.md` ganhou as linhas dos BUG-4-56 a 4-58 e a nota na seção do F4-D03.
- **Revisão (rodada 1, bloqueada; corrigida):**
  - crítico: a regressão do k_PL pelo produtor esperava `p ≈ 0,1`, mas o VP de julho do Informe dá `p ≈ 0,0988`. Ela passou a conferir a regra (`p = (1+q)(1+v) − 1` e `p/q ≥ 0,5`);
  - médios:
    - a fronteira de 0,5 passou a usar valores exatos em binário;
    - o teste de `cargas_elegiveis` foi reescrito para a regra nova;
    - a regressão do corte confere o hash na proveniência;
    - o comentário de seção foi atualizado.
  - Duas leituras viraram a DD-108 em `pendencias.md`.

## 2026-12-05 · F4-D16 (rascunho) · docs: draft the data gaps left after block 1

Executor: claude-code. O item foi pedido pelo Marcos em 05/12/2026 (noite) como rascunho, sem os números da sonda, e fica `[ ]` até o fechamento.
- `docs/metodologia/backtest.md` ganhou a §13 com as limitações marcadas para o F4-D16 em `pendencias.md` e nas decisões:
  - L6-C, L7, C4 e L6-B (F4-D17);
  - o corte do COTAHIST pela data do pregão (correções posteriores no arquivo anual), a continuidade só numérica do FII (bonificação com PL crescente) e a tolerância zero;
  - a cobertura do FRE pelas leituras (i) e (ii) e a cobertura por companhia, diferente da cobertura por janela;
  - a razão FRE × DRE em [0,1; 10];
  - os limites do F4-D14 e da DD-106;
  - a raiz ligada (F4-D11) e a família «evento em raiz reciclada»;
  - a data de evidência do IPCA antes da agenda;
  - o F4-A07c parado.
  Os lugares que dependem da sonda estão marcados com «sonda F4-D15».
- O `README.md` ganhou, em Status, uma frase com o link para a §13.
- Na fila, a linha do F4-D14 passou a listar `sentinela/data/contas_cvm.py` e `sentinela/data/individuais.py` (ressalva da auditoria Codex 11).

## 2026-12-06 · F4-D02e · feat: apply the publication-date cut, k_PL and the share de minimis

Executor: claude-code. Começou depois que a sonda do F4-D15 terminou (PID 143845, `FIM_EXECUCAO codigo=0` às 00:00 de 06/12). O log não foi lido.

- **Corte pela data do pregão:**
  - `proventos_b3.cargas_elegiveis(cargas)` perdeu o parâmetro `dia`: toda carga registrada com geração legível vale. A geração só limita as datas que o próprio arquivo prova (DD-108a).
  - `calendario_do_banco(..., dia=D)` termina no último pregão anterior a D. Ele devolve em `cargas` só as cargas que provaram pregões do intervalo, e passa a `calendario_anual` só essas. O hash de cada arquivo que provou linhas chega à proveniência por `cargas`; o campo `fonte` continua citando só a carga mais nova de cada ano (limitação no F4-D16).
  - Em `MotorHistorico._continuidade_fii`, a chamada e o docstring foram atualizados.
- **D1:** `K_PL_APROVADO = 0.5` e `DE_MINIMIS_COTAS = 1e-6`. Com `|q| < 1e-6`, o par conta como cotas constantes nos dois sentidos (`q ≤ −1e-6` é redução e `q ≥ 1e-6` é aumento, DD-108b).
- **Regressões:** as 19 marcas do F4-D02d saíram (mais o docstring do módulo de corte atualizado e uma variável não usada do BUG-4-56 trocada por `_`), e os BUG-4-56, 4-57 e 4-58 ficaram corrigidos no README. O PVBI11 em 30/12/2025 passou a ter número pelos pregões publicados até 29/12.
- **Mutação** (`outputs/F4-D02e/mutacao-resumo.txt`): `continuidade_de_cotas` 49/54, `calendario_do_banco` 82/94, `cargas_elegiveis` 12/13 e `_continuidade_fii` 117/131.
- **Gate:** 5946 → 5965 passed (os 19 ex-xfails), 1 skipped e 24 xfailed; Ruff limpo; golden igual (`6ad8308191a7c971…`). O aviso «fora da linha» aponta os testes do F4-D02d, que a linha do item lista.
- **Revisão:** `/review-diff` aprovou sem crítico. As ressalvas médias (`fonte` com duas cargas usadas; fronteira exata de 1e-6 sem teste) foram para `pendencias.md`.

## 2026-12-06 · docs: decisão do Marcos sobre o F4-A07c

Executor: claude-code.
- **Registro:** a opção (b) foi registrada em `decisoes-fase4.md`. A regra do aceite 2 da ficha FII 1.4 vale só no `MotorHistorico`, com o golden igual.
- **Fila:**
  - o F4-A07c volta de `[!]` para `[ ]` e será feito depois do F4-D15 e do F4-D16;
  - os assuntos do bloco 2 ganham o item de aplicar o aceite 2 à análise de hoje, com predicado do golden;
  - a pergunta em `pendencias.md` foi marcada como decidida;
  - o aceite do F4-D16 ganha a limitação do P/VP de hoje sem VP datado (ressalva da revisão leve).

## 2026-12-06 · F4-D15 · docs: measure the data gains of block 1 on the final probe

Executor: claude-code.
- **Sonda:**
  - Rodou uma vez nas 8 datas do C3-SONDA, em segundo plano, com espera pelo PID 143845 (`FIM_EXECUCAO codigo=0` em 06/12, 00:00; o log não foi lido). A saída está em `outputs/f4-sonda/sonda/`.
  - A parte de FII foi refeita depois do F4-D02e, com `k_PL = 0,5`. A saída está em `outputs/f4-sonda/fii/`, e a combinação em `outputs/f4-sonda/observacoes-combinadas.json`.
  - Nenhuma escrita no banco real: o banco foi anexado só para leitura.
- **Ganho agregado contra o C3-SONDA**, por observação de lente (ticker, lente, D, horizonte), com as 15.292 observações em comum. A tabela por lente, data e horizonte está em `outputs/f4-sonda/analise.txt` (ações) e `outputs/f4-sonda/fii/analise.txt` (FII). O ganho não foi atribuído a itens.

  | Lente | 12 meses | 24 meses | 36 meses |
  |---|---|---|---|
  | Graham | 43 → 164 (+121) | 0 → 116 (+116) | 0 → 80 (+80) |
  | Bazin | 83 → 148 (+65) | 63 → 116 (+53) | 46 → 88 (+42) |
  | Lynch | 1 → 7 (+6) | 0 → 5 (+5) | 0 → 5 (+5) |
  | Gordon | 189 → 189 | 150 → 150 | 110 → 110 |
  | Bancos | 7 → 7 | 4 → 4 | 3 → 3 |
  | Rendimento do FII | 0 → 276 de 896 (+276) | 0 → 236 de 746 (+236) | 0 → 198 de 590 (+198) |

  - **Perdas:** nenhuma perda de valor nem de retorno, em todas as lentes e horizontes.
  - **Retorno das ações:** passou a existir em +339, +270 e +214 janelas (ticker, D), ou seja +1695, +1350 e +1070 linhas de lentes. O FII continua sem retorno total, que é a herança F4-H14 do bloco 2.
- **Comparação com o esperado do levantamento**, só no total e em 12 meses:
  - *Retornos:* a soma dos itens dá cerca de 2.075 linhas de lentes. Esse total vem de F4-D04 a F4-D10 (sem o F4-D05, fechado com ganho zero), mais os 295 do F4-D11 e os 70 do F4-D17. O observado foi 1.695 linhas.
    - A unidade dos esperados de F4-D04 a F4-D10 não está escrita na fila. Li como linhas de lentes, como no F4-D11; é leitura minha, não confirmada, e a pendência do F4-D17 continua aberta.
  - *Bazin:* 65 avaliações adicionais sobre o C3-SONDA pós-C3-02 (83 → 148). Os 129 do levantamento vêm de uma base pré-C3-02 (206 avaliações) e somam estimativas com sobreposição. As duas contagens usam bases diferentes.
  - *Graham:* 130 esperados (F4-D12 mais F4-D14) contra 121 observados.
  - *FII:* o teto do levantamento era +192 só com cotas constantes e +301 com emissões. Foram observados 276.
- **Qualidade** (`outputs/f4-sonda/qualidade.py` refaz STOCK/UNIT pelo `MotorHistorico`; saída em `outputs/f4-sonda/qualidade/`):
  - *Totais:* dos 1.016 pares (ticker, D) de 251 companhias, 709 quadros são comparáveis. Outros 229 de 105 companhias saem com «comparabilidade dos cinco exercícios não demonstrada». Os 78 restantes saem com «quadro não aplicável».
  - *Indisponíveis por data:* 8, 15, 24, 28, 52, 53, 29 e 20, de 2018 a 2025.
  - *Exercícios observados* entre os 229: cinco em 88 casos (quebra de CNPJ, modelo ou contiguidade), quatro em 64, três em 46, dois em 27, um em 3 e nenhum em 1.
  - **DD-101 (abstenção sazonal):** nenhum caso. Nos 229, a DFP do exercício anterior tinha versão entregue até D (`entregas`, só leitura; `qualidade/sazonal.txt`). Era o esperado, porque as datas da sonda são de junho, depois do prazo da DFP. A DD-101 afeta a análise de hoje entre janeiro e a entrega, e essa janela a sonda não cobre.
  - Só 5 pares «não aplicável» têm DFP entregue depois de D.
- **Limite da ficha FII 1.4 (bonificação, aceite 4)**, medido em `outputs/f4-sonda/bonificacao.txt` com as capturas dos eventos de cota da B3 (fonte posterior ao corte, só para medir):
  - *Regra de associação:* fundo pelo CNPJ e competência = mês da data do evento.
  - *Cobertura da fonte:* 83 de 1.312 fundos.
  - *Denominador:* 432 continuidades aceitas com `q ≥ 1e-6` nesses fundos.
  - *Eventos:* 21 `stockDividends` (13 desdobramentos, 3 grupamentos, 4 «RESG TOTAL RV» e 1 bonificação). Desses, 13 têm par no Informe.
  - *Resultado:* nenhum desdobramento, grupamento ou bonificação real foi aceito.
    - 11 pares abstêm.
    - O GGRC11 de 2024-04 é o mês seguinte ao desdobramento.
    - O XPLG11 de 2020-03 é o recibo de subscrição.
    - A única bonificação (FLMA11, 2006) é anterior aos Informes do banco.
- **FII, tolerância de pregões e banda de preço:**
  - Em 12 meses, os primeiros motivos registrados somaram zero lacunas de pregão e zero saltos de preço fora de ±25%. A D1 é avaliada primeiro e pode ocultar ocorrências da D2.
  - Continuidade: VP fora da banda em 13, suspeita de desdobramento ou bonificação em 10 e redução de cotas em 8.
- **Conta da metade do F4-D12c, refeita depois do F4-D14** (`outputs/f4-sonda/metade/`):
  - *População total:* 546/985 = 55,4% em `metade/saida.txt`. *Recorte sem Composição do Capital* (`metade/leitura.txt`): DRE consolidada, 365/525 = 69,5%; qualquer DRE, 544/967 = 56,3%.
  - *Denominadores:* mudaram em relação aos 553/969 do F4-D12c. A causa não foi investigada.
  - *Ligadas:* 546 companhias, 479 com consolidado e 67 só com individual.
  - *Razões do FRE:* 565 de 3.837 classes ficam fora de 1 ± 0,1, em 234 companhias. Delas, 23 classes de 14 companhias estão perto de 10 ou de 0,1, um fator inteiro de escala suspeito (armadilha 11). Vai para o F4-D16 como limitação.
  - *Abertura individual:* 25 abstenções (17 incompatíveis e 8 não demonstradas). Das 8, só 1 teria BPA anterior do mesmo CNPJ na data exata.

## 2026-12-06 · F4-D16 · docs: declare the data gaps left after block 1

Executor: claude-code.
- **`docs/metodologia/backtest.md` §13:** o rascunho de 05/12 (commit `16a9165`) foi fechado com os números da sonda do F4-D15. Nenhum marcador «sonda F4-D15» ficou no texto.
- **L6-C:** a sonda final dá 11, 10 e 9 observações com valor de lente sem retorno (no levantamento eram 7, 7 e 6).
- **FII:**
  - a medida da bonificação, com a cobertura e o denominador;
  - zero registros de lacuna de pregão e de salto de preço como primeiro motivo;
  - o campo `fonte` com duas cargas (F4-D02e);
  - o P/VP da análise de hoje sem VP datado (decisão do Marcos de 06/12/2026, opção b).
- **Ações:**
  - a conta da metade com as duas populações (69,5% e 56,3%) e o aviso de que os denominadores mudaram;
  - as razões do FRE fora de 1 ± 0,1, com as 23 classes de 14 companhias perto de 10 ou de 0,1;
  - a segunda fonte da abertura cobriria 1 de 8 casos.
- **IPCA antes da agenda:** a prova citada é a primeira linha da agenda do IBGE (referência 12/2016, divulgada em 11/01/2017; DD-39).
- **Itens parados:** o F4-A07c foi reaberto e nenhum item ficou `[!]` pelo prazo até aqui.
- **README:** o link para a §13 perdeu a marca de rascunho.

## 2026-12-06 · F4-A07c · feat: show the FII book value month and age and abstain on stale or unproven bases

Executor: claude-code. Decisão do Marcos de 06/12/2026, opção (b): só no `MotorHistorico`, com o golden igual.
- **Código:**
  - O `MotorHistorico._pvp_fii` roda depois da continuidade D2. Ele grava em `dados["vp_fii"]` a competência do VP (`AAAA-MM`), a idade em meses civis (mês de D menos o mês de referência), o valor da cota e o motivo da abstenção do P/VP.
  - O P/VP abstém em três casos:
    - VP ausente ou inválido (`MOTIVO_PVP_VP_INVALIDO`);
    - VP com mais de três meses civis (`MOTIVO_PVP_IDADE`, com a competência e a idade; `rendimento_fii.IDADE_MAXIMA_MESES`);
    - «base entre VP e preço indeterminada» (`MOTIVO_PVP_BASE`), quando a cobertura D2 não está provada, ou começa em outro mês que não o do próprio VP, ou o P/VP não é positivo.
  - Na abstenção, saem o `pvp` e a fonte dele em `_field_sources`, e a proveniência montada no fim da cascata não o atribui à CVM.
  - A abstenção da lente de rendimento não tira o P/VP.
  - Arquivos: `fii_engine.py` e `market_engine.py`, previstos na linha, não mudaram, e a linha da fila foi ajustada.
- **Testes:** `tests/test_fii_pvp_historico.py`, com 18 casos.
  - *D27:* os 9 de ponta a ponta nasceram em xfail estrito e falharam pelo motivo certo (`KeyError: 'vp_fii'`) antes do código.
  - *Pelo produtor real:* o Informe oficial de 2023 entra por `carga_cvm` e o COTAHIST por `b3_cotahist.carregar`. Os casos cobrem:
    - base comprovada;
    - idade 3, que passa, e idade 4, que abstém;
    - lacuna de pregão e Informe sem ISIN, os dois com base indeterminada;
    - VP zerado e fundo sem CNPJ, os dois como VP inválido;
    - salto de VP, em que a lente abstém e o P/VP fica.
  - *[e2e] pelo serviço:* PVBI11 em 02/01/2026, pelos recortes públicos, com competência 2025-11, idade 2 e P/VP = 82 ÷ VP de novembro.
  - *Diretos de `_pvp_fii`:* 9 casos, acrescentados pela mutação.
- **Mutação** (`outputs/F4-A07c/mutacao-resumo.txt`): `_pvp_fii` 86/86 e `_competencia` 6/6.
  - Na primeira rodada deu 83/92. O `pop` em `field_provenance` não tinha efeito, porque esse campo só é montado no fim da cascata, e foi trocado por `_field_sources`. Os testes diretos cobriram os outros sobreviventes.
- **Gate:** 5965 → 5983 passed, 1 skipped e 24 xfailed; Ruff limpo; golden igual (`6ad8308191a7c971…`).
  - Só o teste novo foi formatado. O `historico.py` já estava fora do `ruff format` antes do item e não foi reformatado inteiro.
- **Revisão:** o `/review-diff` aprovou sem crítico. As ressalvas médias foram para `pendencias.md` (bloco 2):
  - o `pvp` residual em `valores_por_fonte`;
  - a abstenção vira campo faltante, e o motivo fica só em `vp_fii`;
  - falta o caso literal de fundo de papel;
  - o e2e cobre só o P/VP que passa.

### F4-C47 — fix: cut the B3 cash supplement at the historical analysis date
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** BUG-4-63. Filtra o complemento por aprovação antes de D e ignora anúncio futuro sem data com na validação de identidade. A prova por par da DD-90 segue a opção (ii).
- **Testes:** D27 em `tests/regressao/test_bug_4_63_complemento_b3_fora_do_corte.py`. Três vermelhos no produtor real (dois de retificação com data com anterior e um de anúncio sem data com) → três PASS. Evidência em `outputs/bug-4-63-vermelho-retificacao.txt`. Suíte da cópia exata do stage com 5986 passed, 1 skipped e 24 xfailed. Mutação relacao_ate 148/164 (90,24%) e conferir_emissor 131/133 (98,50%). Golden igual (SHA256 6ad8308191a7c971…).

### F4-C48 — fix: require valid EPS for all documented classes in the FRE link
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** BUG-4-64. A série passa as espécies do emissor e as classes preferenciais do índice oficial à ligação. A conferência exige LPA básico válido das classes documentadas, inclusive se a DRE omitiu ou zerou a linha.
- **Testes:** D27 em `tests/regressao/test_bug_4_64_fre_classe_sem_lpa.py`. Os ZIPs de DFP, FRE e FCA passam pelos produtores históricos. Quatro casos vermelhos (PN ausente, PN zerada, PN sem sigla pelo motor e PNA identificada pelo motor sem LPA) ficaram verdes. Os dois controles com as classes válidas passam, inclusive PNA sem exigir um LPA genérico de PN. Evidências em `outputs/bug-4-64-vermelho-fca.txt` e `outputs/bug-4-64-vermelho-fca.txt.estrito`. Suíte do item registrada no gate final. Mutação conferir 72/74, acoes_do_fre 80/80, _ligacao_fre 101/101, _por_acao 187/196, exercicio 122/144 e MarketEngine._serie_cvm 214/238. Golden igual (SHA256 6ad8308191a7c971…).

### F4-C49 — fix: require annual trading coverage through the historical cut
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** BUG-4-65. Exige geração até o corte do calendário histórico e trata fins de semana, feriados nacionais fixos e móveis do mercado listado, véspera de Natal e o último dia útil do ano como dias sem sessão. 20/11 só entra a partir de 2024. A quarta-feira de Cinzas e 09/07 no calendário recente exigem cobertura. Fechamentos extraordinários, sem prova de calendário, continuam sujeitos à guarda conservadora de geração. [Calendário B3 2026](https://www.b3.com.br/pt_br/noticias/calendario-de-negociacao-da-b3-confira-o-funcionamento-da-bolsa-em-2026.htm) · [Ofício B3 de 20/11 a partir de 2024](https://www.b3.com.br/data/files/39/05/97/98/A339C8103152D4C8AC094EA8/OC%20215-2023%20PRE%20Calendario%20de%20Feriados%202024%20-%20Feriado%2020.11%28PT%29.pdf)
- **Testes:** D27 em `tests/regressao/test_bug_4_65_fim_do_calendario_historico.py`. Dois vermelhos com ZIP anual: A2026 gerado em 12/11 para D=01/12/2026 e só A2025 para D=15/02/2026 → dois PASS pelos motivos próprios. A revisão acrescentou a carga suficiente até 23/12 e a carga insuficiente até 29/12 na virada. Os dois casos passaram após conferir as datas de fechamento da B3. A terceira rodada acrescentou os fechamentos de Carnaval, Sexta-feira Santa, Corpus Christi, Consciência Negra e o fim de 2023, com controles para os dias em que houve pregão. Evidências em `outputs/bug-4-65-vermelho.txt`, `outputs/bug-4-65-vermelho-virada.txt` e `outputs/bug-4-65-vermelho-feriados.txt`. Suíte do item registrada no gate final. Mutação indicada por função em `outputs/r2-calendario-scores-feriados.txt`, com o F4-C52 nas mesmas consultas. Golden igual (SHA256 6ad8308191a7c971…).

### F4-C50 — fix: abstain on non-finite implied FII net assets
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** BUG-4-59. Valida os dois PLs implícitos e a variação antes de aceitar o par. A lente histórica se abstém com motivo próprio.
- **Testes:** D27 em `tests/regressao/test_bug_4_59_pl_implicito_nao_finito.py`. Três vermelhos → PASS: PL infinito pelo produtor do Informe, razão indeterminada entre dois PLs infinitos pela D1 e variação infinita entre dois PLs finitos. A emissão com PL finito é o controle positivo. Evidências em `outputs/bug-4-59-vermelho.txt` e `outputs/bug-4-59-vermelho-variacao.txt`. Suíte do item registrada no gate final. Mutação continuidade_de_cotas 67/71 (medição conjunta com F4-C51). Golden igual (SHA256 6ad8308191a7c971…).

### F4-C51 — fix: compare the FII issuance threshold exactly
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** BUG-4-60. Compara em forma algébrica exata com Fraction sobre as representações decimais das cotas, do VP e do limiar. Mantém as demais guardas da D1.
- **Testes:** D27 em `tests/regressao/test_bug_4_60_emissao_no_limiar_kpl.py`. A D1 recusava 300.000 → 500.000 cotas e VP de 10 → 8 no limiar. O caso passa, com abstenção no controle imediatamente abaixo. Evidência em `outputs/bug-4-60-vermelho.txt`. Suíte do item registrada no gate final. Mutação continuidade_de_cotas 67/71 e _aporte_abaixo_do_limiar 14/14. Golden igual (SHA256 6ad8308191a7c971…).

### F4-C52 — fix: require a spot trade to count a COTAHIST session
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** BUG-4-61. Exige TOTNEG positivo nas consultas do calendário anual. Um negócio de outro ativo prova a data e continua exigindo cobertura do fundo.
- **Testes:** D27 em `tests/regressao/test_bug_4_61_pregao_sem_negocios.py`. Dois vermelhos com ZIPs reais pelo leiaute B3 → PASS. Controles com negociação validam o calendário e a causa da lacuna do fundo. Evidência em `outputs/bug-4-61-vermelho.txt`. Suíte do item registrada no gate final. Mutação calendario_do_banco 83/95 (medição reexecutada com F4-C49). Golden igual (SHA256 6ad8308191a7c971…).

### F4-C53 — fix: exclude de minimis share changes from historical issuances
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** BUG-4-62. Aplica na saída histórica o de minimis bilateral já usado pela D1. A seção 3a da ficha governa a análise de hoje.
- **Testes:** D27 em `tests/regressao/test_bug_4_62_residuo_listado_como_emissao.py`. Dois vermelhos (uma cota a mais ou a menos no Informe) → PASS, com emissão material como controle. Evidência em `outputs/bug-4-62-vermelho.txt`. Suíte do item registrada no gate final. Mutação rendimento_fii.avaliar 231/245. Golden igual (SHA256 6ad8308191a7c971…).

### F4-C54 — docs: reconcile block one audit notes and carry follow-ups
- **Executor:** codex (GPT-6)
- **Status:** sucesso
- **O que foi feito:** versão local do relatório Gemini em `docs/loop/auditorias/bloco1-gemini.md`; o relatório Codex 12 está em `outputs/auditorias/auditoria-fase-4-codex-12-relatorio.md`, com dois bloqueadores na continuidade de FII. Corrigidos o §13 do backtest, a descrição da DD-90 na opção (ii), o registro de E2E e a documentação da sonda. As ressalvas foram registradas no bloco 2 de `docs/loop/pendencias.md`.
- **Evidência:** a análise combinada foi reconstruída substituindo pelo recorte de FII refeito as observações só nos pares (ticker, lente, D, horizonte) correspondentes. Em 15.292 observações comuns, em 12/24/36 meses, +468/+410/+325 valores e +1.695/+1.350/+1.070 retornos, com zero perdas. O arquivo recomposto `outputs/f4-sonda/analise-combinada.txt` fica fora do Git.
- **Para o Marcos revisar:** nova rodada externa limitada ao diff desde `9cf62a5`, com reabertura apenas por bloqueador, depois o checkpoint do bloco 1.

### Checkpoint do bloco 1 — docs: close the phase four block one checkpoint
- **Executor:** codex
- **Decisão de 06/12/2026:** Marcos encerrou a R2 sem bloqueador pendente. Gemini e Codex 12 tiveram as correções em `1402f30` a `3d41fa1`, inclusive. A [verificação do diff pelo Claude chat](auditorias/bloco1-claude-chat.md) deu «pode seguir», conforme comunicado pelo Marcos.
- **DD-109:** validação de `_FERIADOS_FIXOS_LISTADO` no `sentinela_store.db` em modo somente leitura (`mode=ro` e `PRAGMA query_only=ON`). Consulta parametrizada em `precos` sobre 144 datas (nove por ano, de 2010 a 2025), com `tipo_mercado = '010'` e `negocios > 0`: zero datas com linhas conflitantes. Há pregões com negócio nos 16 anos consultados. Evidência local em `outputs/dd-109-validacao.txt`. A validação cobre o conteúdo do banco e a lista fixa, sem extrapolar para outros feriados ou para a completude de cada data. A lista segue para ratificação.
- **Fila:** checkpoint do bloco 1 fechado. A proposta do bloco 2 segue para auditoria DOCUMENTO e decisão do Marcos.

### Ativação do bloco 2 — docs: activate phase four block two
- **Executor:** codex
- **Decisão do Marcos de 07/12/2026:** nível A da proposta `88b8103` ativo após parecer DOCUMENTO do Claude chat sem bloqueio. Nível B sem compromisso e com prioridade H09b → F4-12 → F4-13 caso haja folga. Nível C destinado à Fase 5.
- **Gate e operação:** dez pregões seguidos sem falha silenciosa, dias sem pregão com log e estado. Backup local verificado em `/mnt/e/sentinela-backups/`, com retenção das três cópias mais recentes do fechamento. Nuvem na Fase 5. Digest em `outputs/`; incidentes registrados para o Marcos, sem correção automática.
- **Aprovações:** DD-108/DD-109 ratificadas e predicado do F4-10 aprovado. A ficha de risco abre o bloco para auditoria FICHA. Cadências, janela e histerese serão propostas na ficha do F4-2, com paradas explícitas antes do código correspondente.

### F4-7a — docs: propose the portfolio risk methodology
- **Executor:** codex
- **Status:** entregue para auditoria FICHA e decisão do Marcos.
- **O que foi feito:** minuta em `docs/metodologia/risco.md` com escopo, concentração, identidade e grupos, benchmarks, retorno e métricas históricas, modelo de sensibilidade a juros, limites propostos e contraprovas sintéticas.
- **Verificação:** conferência aritmética dos exemplos e das regras de abstenção. A ficha não autoriza código de risco. A fila para na decisão antes da implementação.

### F4-H13 — docs: classify clocks used by the close job
- **Executor:** codex
- **Status:** levantamento concluído.
- **O que foi feito:** inventário das sete superfícies em `docs/decisoes/relogios-fechamento-f4.md`. Classificados relógios de referência, coleta, TTL e metadados.
- **Encaminhamento:** pares correntes e CLI legada de rastreabilidade ficam fora do job datado. Um fix com D27 precede qualquer ligação desses consumidores ao fechamento. A integração exige corte único no F4-2/F4-4.

### Aprovação F4-7a — docs: approve the phase four portfolio risk methodology
- **Executor:** codex
- **Decisão de 07/12/2026:** Marcos aprovou a ficha após conferência matemática do Claude chat e incorporação dos ajustes. Limites de 15%, 70%, 35% e 25%, com alerta estritamente acima. Janelas, mínimos, modelo de juros e abstenção aprovados.
- **Escopo:** FII usa retorno de preço sem proventos, com rótulo também na carteira hipotética quando aplicável. Grupo comprovado por emissor, por CNPJ. Controlador comum fica para a Fase 5. Ibovespa pela fonte existente e IFIX apenas se integrado, com abstenção da comparação quando faltar a série.
- **Fila:** decisão marcada como aprovada. O F4-7 continua na ordem de dependência do bloco 2.

### F4-1 — feat: add the command line and offline analysis
- **Executor:** codex (GPT-6) e claude-code (Opus 5.5). O codex escreveu a CLI, o modo offline e os 11 primeiros testes e parou na mutação; o claude-code retomou (skill `retomar`), reforçou os testes, saneou a saída JSON, mediu a mutação e fechou o item.
- **Status:** sucesso
- **O que foi feito:** `sentinela/cli.py` com `analisar` (`--as-of` com fuso obrigatório, `--offline`, `--banco` só com `--offline`), `backfill` (delega a `scripts.backfill_fase3.main` com os argumentos intactos), `fechamento` e `relatorio` (saída 2, "integração ainda pendente", até F4-2/F4-4, sem simular sucesso). `pyproject.toml` ganhou `[build-system]` (setuptools), `[project]` com o script `sentinela`, `[dependency-groups] dev` e `[tool.setuptools]` (módulos da raiz, pacotes e dados das CSVs e migrations); o `uv.lock` acompanha. `AnalysisService.analisar(..., offline=True, banco_offline=...)` lê o banco único em modo somente leitura pelo produtor histórico, inclusive em D de hoje, sem IA, sem pares, sem persistir; banco ausente, vazio ou sem pregão devolvem motivo; ticker fora do formato da B3 recebe motivo próprio antes de abrir o banco (revisão 1). A saída JSON da CLI é estrita: número não finito sai como `null` (`allow_nan=False`).
- **Dificuldades:** a mutação do codex (760 mutantes, arquivos inteiros) parou em 364; os sobreviventes eram flags de `_executar`, fuso do corte, caminho online e textos de ajuda.
- **Como resolvi:** mutação refeita só nas funções do item; 15 testes novos em `tests/test_cli.py` (mais 3 casos do ticker inválido na revisão 1; 18 no total do claude-code) (espião do serviço para fonte corrente só no dia de hoje em São Paulo, com o fuso local da máquina em UTC; flags `use_ai`/`persist`/`pares` do caminho offline; banco padrão; motivo preservado; não gravação; ajuda; mensagens exatas; JSON sem `NaN`).
- **Testes:** 6025 → 6054 passed, 1 skipped, 24 xfailed (gate). Mutação (`outputs/F4-1-mutacao-claude.txt`, medida antes da guarda do ticker inválido da revisão 1, coberta pelo teste próprio): `_instante` 10/10, `_sem_nao_finitos` 5/5, `_analisar` 48/52 (92,3%), `main` 104/112 (92,9%), `_analisar_offline` 59/59, `analisar` 113/135 (83,7%; os sobreviventes são dos ramos anteriores ao item). Sobreviventes da CLI equivalentes: `allow_nan`/`ensure_ascii=None` (a saída já vem saneada), textos de ajuda envoltos em `XX` (conferência por trecho) e o nome do subcomando `backfill` (interceptado antes do parser). Golden igual.
- **Resíduos:** nenhum no repositório. Fora dele: `outputs/F4-1-*` (codex e claude) e as cópias de mutação em `~/.cache/sentinela-testes-codex/f4-1-mutacao-*` e `~/.cache/sentinela-testes-claude/f4-1-mut`.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** a revisão 1 apontou que o offline sem `--banco` e o produtor histórico usam caminhos relativos à pasta corrente (`sentinela_store.db`, `data/fontes/`, `data/cache/historico`): fora da raiz do repositório o comando se abstém por banco ausente e grava o cache remontado na pasta atual (registrado em pendências, para a ligação do F4-2/F4-3); número não finito vira `null` na saída da CLI (o JSON com `NaN` não é JSON válido); `fechamento` e `relatorio` saem com código 2 até F4-2/F4-4.

### F4-H01 — fix: select the CVM period by its latest delivery
- **Executor:** claude-code (Opus 5.5)
- **Status:** sucesso
- **O que foi feito:** BUG-3-50 (GA2b). Vigência pela última `DT_RECEB` antes de D (no mesmo dia, a maior versão), mesmo com versão numérica menor, em três lugares que agora concordam na regra da última entrega legível (a entrega ilegível ainda diverge: o leitor bloqueia, o recorte e o seletor a descartam; pendência): o recorte dos ZIPs (`_Recorte._escrever`), o leitor PIT estrito (`leitura._escolher`; `remontagem.py`, listado no item, não muda: ele consome esse leitor) e a seleção dos consumidores (`versoes_vigentes`, por CD_CVM e, sem ele, pelo CNPJ da companhia nas DREs). Exceção `VigenteSemNumeros` (subclasse de `OSError`): o último período entregue no ano sem números da versão vigente bloqueia o seletor anual e os indicadores do exercício final no recorte; no TTM, bloqueia período entregue sem números nos doze meses que terminam no último período entregue. Revisão 1: `_periodos_com_numeros` soma a DRE consolidada e a individual; código `NaN` maiúsculo vale pelo CNPJ e código não finito fica de fora; o teste de entrega do `calcular_indicadores` usa o mesmo caminho pelo CNPJ; textos da regra antiga corrigidos. O CNPJ sai em `versoes_vigentes`, mas a guarda compara por `CD_CVM`, período e versão (dois CNPJs no mesmo código se fundiriam; risco baixo, registrado). O índice é lido linha a linha (linha ilegível de outra companhia não anula a abstenção) e o arquivo do ano sem entrega da companhia não decide o exercício (DRE ausente de outra companhia não apaga a série). No leitor, entrega ilegível de qualquer outra versão vira motivo (pode ser a última antes de D) e "entrega posterior" exige versão maior entregue em D ou depois.
- **Dificuldades:** (1) duas fixtures do arquivo de regressão tinham artefatos alheios ao bug: `test_zip_corrente_sem_dre_de_outra_companhia...` devolvia o ZIP de 2023 para todos os anos, e `test_erro_depois_dos_csvs_lidos...` montava, sem querer, o mesmo período bloqueado que `test_indicadores_nao_usam_referencia_anterior_do_mesmo_ano` exige que se abstenha; (2) `tests/test_servico_historico.py::test_outro_dia_com_a_mesma_memoria_remonta_o_seu` contava as remontagens do recuo; (3) índice de entregas sem `CD_CVM` em `tests/test_cvm_corte_explicito.py`.
- **Como resolvi:** (1) fixtures corrigidas com as asserções intactas: a primeira só serve 2023 e 2024; a segunda entrega a versão 2 antes de D; (2) a contagem exata vira a lista exata das remontagens de cada dia (02/03: DFP 2015–2020 e ITR 2018–2020; 21/02: DFP e ITR 2018–2020, sem o recuo a 2015–2017), e o teste prova a abstenção da série ("vigente em D sem números") em 21/02; (3) sem código, a linha vale pelo CNPJ da companhia nas DREs. Ressalva C01/C14 (referência sem versão): conferida; o caminho de hoje já filtra por `dt_refer_final` e `versao_final` no `calcular_indicadores` desde o F4-C14, sem mudança.
- **Verificação dos pares do L4 (banco real, somente leitura, pela CLI offline do F4-1):** a sonda C3 tinha 76 pares (D, ticker) com "modelo da demonstração não demonstrado no BPP consolidado" em 12 meses: 37 com BPP consolidado (este bug) e 39 só individuais. Depois do bloco 1 restam 43 na sonda F4-D15, todos entre os 76: os 37 e os 6 de banco individual (BIDI3/4/11 em 2020 e 2021). Dos 43, 29 agora param em "DFP vigente em D sem números legíveis" em vez de recuar; dos 37 do bug, ficam 8 com outra causa a investigar (SHOW3 em 2018, 2020 e 2022, CVCB3 2020, IGBR3 e INEP3 2021, SGPS3 2023, AMER3 2024; pendência). O motivo exibido nas lentes continua o do modelo BPP, porque o erro da CVM vai para o log e para `serie_cvm`, não para a lente (pendência registrada, fora dos arquivos do item). Script e saída em `outputs/levantamento/verificar_h01_l4.*`.
- **Testes:** 6054 → 6081 passed, 1 skipped, 24 → 9 xfailed (os 15 casos do BUG-3-50 passam; 12 casos novos de leitor, limites, TTM e DRE individual). Mutação: `_bloqueio_do_periodo` 21/21, `exercicio_anual_mais_recente` 48/51, `_escolher` 44/45, `_periodos_com_numeros` 42/47, `_Recorte._escrever` 79/92, `_cnpjs_da_companhia` 19/23; depois do reforço (`outputs/F4-H01-mutacao-2.txt`), `_menos_um_ano` 10/10, `versoes_vigentes` 52/57 (91,2%), `_vigentes_do_arquivo` 25/29 (86,2%), `acumulados_ttm` 76/94 (80,9%; os sobreviventes são rótulos de log e da lista de fontes, a ordem só da mensagem e a guarda redundante de `fim_mais_recente`). Sobreviventes equivalentes: rótulos `DFP`/`ITR` em mensagens não conferidas literalmente, `strict` do `zip`, `[:11]` em datas ISO, `ensure`/`latin-1` em maiúsculas. Golden igual.
- **Resíduos:** nenhum no repositório. `ruff format` não foi aplicado a `cvm_provider.py`, `leitura.py` e ao arquivo de regressão: os três já estavam fora do formato antes do item (500+ linhas de diferença), e formatá-los misturaria refactor e correção.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** a mudança de motivo do leitor (entrega ilegível de versão menor agora bloqueia); o motivo da lente nos 29 pares (pendência).

### F4-H02 — fix: abstain on a malformed current FII monthly report
- **Executor:** claude-code (Opus 5.5). A sessão anterior deixou o diff na árvore sem passagem. Retomei pela skill `retomar` (classificação B), conferi o vermelho e fechei o item.
- **Status:** sucesso
- **O que foi feito:** BUG-3-49 (GA1b). `InformeIlegivel` (subclasse de `OSError`) em `cvm_fii_provider.py`:
  - a seção `complemento` ou `geral` do Informe do ano, presente e ilegível (vazia ou malformada), impede VP, P/VP e DY;
  - o motivo traz a seção, o ano e o erro;
  - vale no VP com e sem `as_of` (`obter_dados_fii`, também no caminho de hoje) e no rendimento (`_linhas_do_fundo` → `obter_rendimentos_fii`, com `abstencao` e `lacunas`);
  - o arquivo ausente (Informe do ano ainda não publicado) preserva o recuo ao ano anterior.
  - *Revisão 1:* a leitura das duas seções passou a um só ponto (`_ler_secao`); o caminho de hoje também confere o `geral` do ano, e o ZIP do ano corrompido (`BadZipFile`) é seção ilegível, não ausência. Vermelho dos casos novos em `outputs/F4-H02/vermelho-3.txt`.
  - *Revisão 2:* com o complemento do ano só com cabeçalho, `_linhas_do_fundo` devolvia a lista vazia antes de ler o `geral`. O `geral` ilegível então recuava ao ano anterior no VP com `as_of` e estourava com `ParserError` no DY. Agora o `geral` é lido antes desse retorno (vermelho em `outputs/F4-H02/vermelho-4.txt`).
- **Testes:**
  - *D27:* os 8 xfails estritos do BUG-3-49, mais 2 casos novos do caminho de hoje, falharam no código anterior (`outputs/F4-H02/vermelho-2.txt`):
    - VP e VPA lidos do ano anterior;
    - DY sem o motivo do documento ilegível.
  - *Fixture corrigida:* os 4 casos de DY só chegavam ao vermelho por `AttributeError: conn`, porque a continuidade D2 do F4-D02b lê o banco. Com isso, a primeira prova de vermelho (`vermelho.txt`) não mostrava o bug pela asserção. A fixture ganhou um banco vazio com as migrações, e as asserções não mudaram.
  - *Casos novos:* o recuo com o arquivo ausente e o motivo exato pelas duas seções, no VP e no rendimento.
  - *`tests/test_fii_rendimentos.py`:* o `_zip` sem linhas passou a gravar o cabeçalho, porque o CSV de zero bytes agora é seção ilegível e não ano vazio. As asserções não mudaram.
- **Mutação** (depois da revisão 1; `outputs/F4-H02/mutacao-linhas.txt` e `mutacao-2-linhas.txt`):
  - `obter_dados_fii` 204/248 (82,3%), `_linhas_do_fundo` 122/140 (87,1%, igual depois da revisão 2, `mutacao-3-linhas.txt`), `obter_rendimentos_fii` 162/202 (80,2%, mais 2 timeouts), `_ler_secao` 20/22 (90,9%) e `InformeIlegivel.__init__` 1/1.
  - `_ler_secao` começou em 16/22. Dois testes fecharam 4 sobreviventes: o `NaN` declarado no caminho de hoje não vira valor (leitura com `na_values`) e, com outro complemento legível no mesmo ZIP, vale a seção do próprio ano.
  - Sobreviventes equivalentes de `_ler_secao`: `literal=None` e a omissão de `literal` no `geral` (o `geral` só difere com células como `NA`; `Data_Entrega` vazia falha igual nos dois modos). Os demais sobreviventes são de código anterior ao item: rótulos de log, chaves `avisos` e mensagens de outras abstenções.
  - Duas rodadas morreram com a sessão. A causa provável não é sinal: o `dmesg` registra três OOM do mutmut (cerca de 20 GB de RSS na listagem de testes) e a rodada completa mediu 20,1 GB de pico (`/usr/bin/time -v`). A mutação agora roda em sessão própria (`setsid`), com `--max-children 2`.
- **Gate:** 6081 → 6102 passed, 1 skipped, 9 → 1 xfailed, na árvore só com o item (o trabalho do F4-H09a ficou num stash). Ruff CI limpo; golden igual (`6ad8308191a7c971…`).
  - O aviso «fora da linha» aponta os testes. A linha diz «regressão BUG-3-49», e a fixture de `test_fii_rendimentos.py` foi ajustada pelo motivo acima.
  - Os 3 avisos do Ruff completo em `cvm_fii_provider.py` (DTZ011 duas vezes e BLE001) já existiam no `HEAD`.
- **Resíduos:** nenhum no repositório.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:**
  - O CSV de zero bytes era "ano vazio" e recuava; agora é seção ilegível e abstém. A premissa é que a CVM não publica membro de zero bytes no começo do ano (o ano ainda sem Informe chega sem arquivo). Não foi conferida num arquivo real.
  - A abstenção por `InformeIlegivel` no `obter_dados_fii` sai sem a chave `avisos`, ao contrário das outras abstenções com `as_of`.
  - Anterior ao item: `zlib.error` (fluxo deflate corrompido) não está nas exceções de `_ler_secao` nem de `_linhas_do_fundo`.
  - O ZIP corrompido que falha já no download (`cvm_download.baixar_arquivo` confere o arquivo dentro de `baixar_informe`) ainda recua: no VP pelo `except Exception`, no DY sem lacuna do ano corrente. O teste cobre só o arquivo corrompido já no cache. Separar o 404 (ausência) das demais falhas de download fica como pendência.
  - Com `as_of` no passado e o ZIP daquele ano malformado hoje, a lente abstém mesmo que em D não houvesse Informe do ano publicado. É conservador: sem a seção legível não há como datar a entrega.
  - Revisão 3: docstrings de `obter_dados_fii`, `_linhas_do_fundo` e `obter_rendimentos_fii` atualizadas para a abstenção nova, sem mudança de comportamento.

### F4-H09a — fix: read the FII context Selic from the database until D
- **Executor:** claude-code (Opus 5.5). A regressão BUG-4-66 (não rastreada) veio da sessão anterior; conferi o vermelho e implementei.
- **Status:** `[!]` caso (b), arquivo fora das permissões. O aceite ("sem rede nem cache corrente") exige mudar `fii_engine.py`, travado na Fase 4 (exceções só para F4-A01, F4-A07 e F4-A07b). No caminho da lente calculada, `_contexto_descritivo` chama `MacroContext(as_of=D)`, e `config.MacroContext` também está travado. A revisão 1 reprovou por isso.
- **O que foi feito (guardado, não commitado):** patch em `outputs/F4-H09a.patch` e stash `wip F4-H09a claude-code ([!] fii_engine.py travado)`.
  - `macro.selic_do_banco(conn, instante)`: meta Selic (`sgs_432`) vigente no dia local, pela última observação com data até D na coleta mais recente; nulo, não finito ou ausente abstém com motivo.
  - `MotorHistorico._selic_contexto`: grava `dados["selic_contexto"]`; erro do SQLite vira motivo.
  - `FIIEngine._contexto_descritivo`: com `selic_contexto`, a Selic líquida sai dele nos dois caminhos, sem `MacroContext` (as 7 linhas no arquivo travado).
- **Evidência:** vermelho dos 3 xfails do BUG-4-66 em `outputs/F4-H09a/vermelho.txt`; com o patch, gate verde (6111 passed, 1 skipped, 1 xfailed; golden igual) e mutação `selic_do_banco` 38/41, `_selic_contexto` 12/12 (`outputs/F4-H09a/`).
- **Ao retomar, com a exceção autorizada**, corrigir os médios da revisão 1:
  - o espião `consultas` da regressão olha `config.MacroContext.registro_por_data`, mas o `conftest` troca `fii_engine.MacroContext` por fábrica com `selic=` injetada: `"selic" not in consultas` passaria antes da correção. Espionar `fii_engine.MacroContext`;
  - `_selic_contexto` deve usar `self.as_of` (o `as_of` de `_buscar_rendimento_fii` tem padrão `None`);
  - `selic_do_banco` sem o padrão de erro do módulo (`FALHAS_DA_FONTE`/`ERROS_DO_CODIGO`): instante sem fuso sobe `ValueError`.
- **Decisões que ficaram para o Marcos:** exceção para `fii_engine.py` no F4-H09a (a "Fase atual" do `AGENTS.md` é dele), ou outro desenho do aceite.

### F4-2a — docs: propose the daily close operating contract
- **Executor:** claude-code (Opus 5.5). Independente do `[!]` do F4-H09a pela `fila.py independentes`.
- **Status:** entregue para decisão do Marcos (os dois `[DECISÃO]` do F4-2).
- **O que foi feito:** minuta em `docs/metodologia/fechamento.md`:
  - etapas do job (coleta, análise pelo produtor histórico, gravação, saídas);
  - cadência por fonte, com o atraso tolerado antes de incidente. As frequências de publicação estão marcadas «a conferir no F4-6»: são leitura do executor, não verificadas na fonte;
  - corte pelo `as_of` capturado na borda, janela de 06h00 a 09h00, dias sem pregão, execução atrasada, dia perdido sem retroativo automático, trava e idempotência;
  - estado do job, relatório de saúde, definição de falha silenciosa e incidentes em três níveis no digest local, sem correção automática;
  - digest em `outputs/digest/`;
  - histerese: como a banda por lente nunca foi calibrada (F3-8d), a minuta não cria sinal por distância ao preço. Propõe seis eventos (abstenção, volta, motivo, documento novo, critério do Bazin com 0,25 pp e concentração com 1 pp de saída), persistência de 2 fechamentos, seis exemplos e três alternativas.
- **Revisão leve 1:** pode commitar. Os nomes das cargas foram conferidos no código e corrigidos na tabela; os eventos de cota de FII da B3 e o IF.data não têm carga no banco (só consulta corrente), e gravá-los fica como item próprio.
- **Decisões que ficaram para o Marcos:** as três da seção 8 da ficha, mais a carga nova dos eventos de cota de FII e do IF.data.
- **Para o Marcos revisar:** a janela de 06h00 a 09h00 supõe o COTAHIST, o Ibovespa e o Tesouro do dia anterior já publicados às 06h00 (a conferir no F4-6).

### [DECISÃO] F4-2 — docs: record the daily close decisions
- **Executor:** claude-code (Opus 5.5), registro das decisões do Marcos de 07/12/2026.
- **O que foi feito:** decisões na ficha `docs/metodologia/fechamento.md` (estado, seções 2, 3, 6.4, 7 e 8) e em `docs/decisoes/decisoes-fase4.md`; os dois `[DECISÃO]` do F4-2 marcados `[x]`.
  - cadência e janela aprovadas; eventos de cota de FII e IF.data sem carga nesta fase (Fase 5), com o motor histórico abstendo por `MOTIVO_FONTE_CORRENTE`;
  - gate: atraso no mesmo dia conta; pregão sem fechamento (`nao_executado`) reinicia a contagem; sem retroativo automático;
  - saúde, incidentes e três níveis aprovados;
  - histerese (b) mais E5: E1, E2, E3, E5 e E6 na Fase 4; E4 na Fase 5. O exemplo 3 da ficha (E4) sai do aceite do F4-2.
- **Ordem dada:** F4-H09a (`fii_engine.py` autorizado só para a Selic do contexto, `AGENTS.md` em `5b063ab`), F4-10, F4-2 e os demais itens A. O F4-H09a volta de `[!]` para `[ ]`, com `fii_engine.py` na lista de arquivos; a linha do F4-2 ganha o recorte da histerese.
- **Revisão leve 1:** pode commitar; os dois médios (fila do F4-H09a e do F4-2) e os dois menores (posição da decisão na 6.4 e «Fase 5» nas linhas da tabela) foram incorporados.

### F4-H09a — fix: read the FII context Selic from the database up to D
- **Executor:** claude-code (Opus 5.5). Retomado do `[!]` com a exceção do Marcos de 07/12/2026 (`fii_engine.py` só para a Selic do contexto; `AGENTS.md` em `5b063ab`). O código do stash foi aplicado, com os três médios da revisão 1 corrigidos.
- **O que foi feito:**
  - `macro.selic_do_banco(conn, instante)`: a meta Selic (`sgs_432`) da última data até o dia local de D, na coleta mais recente; ausência ou valor não finito abstém com motivo; agora com o padrão de erro do módulo (`FALHAS_DA_FONTE` e `ERROS_DO_CODIGO`; instante sem fuso abstém em vez de subir), e o erro do SQLite sobe para quem chama;
  - `MotorHistorico._selic_contexto(dados)`: lê o `self.as_of` do motor (a cascata chama `_buscar_rendimento_fii` sem `as_of` quando ele é `None`), e o erro do SQLite vira motivo só do contexto;
  - `FIIEngine._contexto_descritivo`: com `selic_contexto` nos dados, a Selic líquida sai dele, sem `MacroContext`; sem a chave, o caminho de hoje fica igual. A lente e o rendimento não mudam.
- **Regressão BUG-4-66** (`tests/regressao/test_bug_4_66_selic_historica_do_banco.py`): o espião agora embrulha `fii_engine.MacroContext` (a fábrica que o motor chama) e é a primeira asserção depois da lente. Vermelho em `outputs/F4-H09a/vermelho.txt` (código anterior) e `outputs/F4-H09a/vermelho-espiao.txt`: com só o `fii_engine.py` revertido, o espião falha sozinho (`[date(2026, 1, 2)] == []`).
- **Testes novos em `tests/test_servico_historico.py`:** `selic_do_banco` até D (4 casos), sem fuso, erro do código, `_selic_contexto` pelo `as_of` do motor e com banco fechado. O teste do BUG-3-49 que monta o motor por `__new__` ganhou `motor.as_of = D`.
- **Mutação** (isolada com `setsid`, `--max-children 2`): `selic_do_banco` 40/43 (equivalentes: `and` minúsculo no SQL e `max` sem `key`, com a série igual na primeira coluna); `_selic_contexto` 12/12; `FIIEngine._contexto_descritivo` 43/46 (sobreviventes em linhas anteriores ao item: `pvp` não numérico e o fuso do caminho corrente). Saídas em `outputs/F4-H09a/mutacao-3*.txt` e `mutacao-fii*.txt`.
- **Gate:** 6114 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual (6ad8308191a7c971…).
- **Revisão 2 (review-diff):** pode commitar, sem médios. Menores registrados, sem mudança: `selic_do_banco` usa a coleta mais recente sem filtrar `coleta <= as_of`, como os outros leitores do módulo; «até D» inclui o próprio D, conforme o aceite; o valor só é exigido finito, sem faixa; o motivo da abstenção do contexto não aparece na rastreabilidade (fica para o F4-10 ou item próprio).

### F4-10 — fix: apply the FII P/VP rule to today's analysis
- **Executor:** claude-code (Opus 5.5).
- **O que foi feito:**
  - a regra do aceite 2 da ficha FII 1.4 (§3d) saiu do `MotorHistorico._pvp_fii` para `MarketEngine._pvp_fii(dados, dia)`, chamada pela cascata depois do rendimento, para todo FII, nos dois caminhos: competência e idade do VP em `vp_fii`; VP ausente ou inválido (inclusive o P/VP do yfinance ou da brapi sem VP datado do Informe), com mais de três meses civis, P/VP não positivo ou base indeterminada tiram o P/VP do resultado e da proveniência do campo, com motivo próprio;
  - a prova da base é um gancho, `_base_pvp_fii`: hoje, a resposta válida do complemento da B3 do próprio fundo sem desdobramento ou grupamento do primeiro dia do mês do VP até D (a mesma `evento_de_cota` da lente); no `MotorHistorico`, a cobertura D2 com o mês final igual ao do VP, como antes. Os motivos e `_competencia` passaram ao `market_engine`, e o `historico` reexporta os motivos;
  - o bruto de cada fonte continua em `valores_por_fonte`; a rastreabilidade mostra no insumo P/VP do FII a competência, a idade, o motivo e o P/VP bruto de cada fonte, antes da regra (`_texto_pvp_fii`);
  - a lente de rendimento abstida não tira o P/VP de base provada (prova pelo serviço de hoje).
- **Nota sobre refactor × comportamento:** mover a regra para o `MarketEngine` é a própria correção (o caminho de hoje passa a usá-la). O comportamento do histórico não muda: os testes do `test_fii_pvp_historico.py` mudaram só na chamada (`_pvp_fii(dados, dia)` e a etapa da cascata no auxiliar `_dados`), com as mesmas asserções, e o e2e do serviço histórico passa igual.
- **Regressão BUG-4-67** (`tests/regressao/test_bug_4_67_pvp_fii_de_hoje.py`), pela cascata e pelo serviço de hoje, com o relógio em 15/09/2026: 10 casos, os 9 originais vermelhos no código do HEAD (`outputs/F4-10/vermelho.txt`); o décimo (evento no dia 1º do mês do VP) veio da mutação.
- **Testes que afirmavam o comportamento antigo**, atualizados ao aceite (só P/VP, `vp_fii` e incompletude de FII): `test_market_engine.py` (dois, um renomeado para `..._lacks_only_the_pvp_without_dated_vp`, agora com `campos_faltantes == ["pvp"]`), `test_market_engine_fii_cvm.py` (três: o P/VP do Informe sem o complemento da B3 fica só no bruto da CVM; o do yfinance sem Informe fica só no bruto) e `test_market_engine_referencia.py` (um). Novos em `test_rastreabilidade.py`.
- **Predicado do golden:** o golden dos motores ficou igual (6ad8308191a7c971…); nenhuma regeneração. As mudanças de resultado são só de FII no caminho da cascata: P/VP, `vp_fii`, `campos_faltantes`/`fundamentos_incompletos` e a proveniência do campo.
- **Mutação** (isolada, `--max-children 2`): `MarketEngine._pvp_fii` 80/80, `_competencia` 6/6, `MarketEngine._base_pvp_fii` 48/49 (equivalente: código padrão `"XXXX"` com ticker ausente), `MotorHistorico._base_pvp_fii` 13/13, `_texto_pvp_fii` 52/53 (equivalente: `=` no lugar de `+=` sobre o texto ainda vazio). As cópias velhas em `mutants/` impediam a geração; foram regeneradas tocando o mtime dos fontes. A chamada nova em `buscar_dados_ticker` (função grande) não foi mutada; remover a chamada derruba os 10 casos da regressão.
- **Revisão 1 (review-diff):** pode commitar, sem médios. Ajustados: a frase sobre a reexportação e a concordância da idade na rastreabilidade («idade no corte: N (meses civis)»). Menores sem mudança: `_hoje_sp(as_of)` sem `as_of` lê o relógio na etapa, não no `_instante_coleta` (só chamadores antigos; o serviço sempre passa `as_of`); idade negativa (competência posterior ao mês de D) não tem guarda nem teste; o texto antigo «não pontua (F2A-11)» continua quando não há `vp_fii`; a chamada em `buscar_dados_ticker` não foi mutada.
- **Para o Marcos revisar:** um FII sem o Informe da CVM passa a ter `fundamentos_incompletos` (o P/VP do provedor não vale sem VP datado); sem o complemento da B3, o P/VP de hoje também sai (base indeterminada). O motivo da abstenção da Selic do contexto (menor da revisão do F4-H09a) não entrou na rastreabilidade.

### F4-2 — feat: run the daily close and write the digest
- **Executor:** claude-code (Opus 5.5). Pela ficha `docs/metodologia/fechamento.md` com as decisões do Marcos de 07/12/2026.
- **O que foi feito:**
  - migração `015_fechamentos.sql`: `fechamentos` (uma linha por dia civil D, estado `iniciado | concluido | concluido_com_falhas | falhou | nao_executado`, `as_of`, início e fim reais, janela, retroativo, versão do código, contagens e saúde) e `fechamento_tentativas` (só de inserção, por gatilho), para a tentativa barrada pela trava;
  - `resultados.gravar_do_fechamento` (execução `fechamento:<…>`; resultado já gravado para a chave, original ou recálculo, vira `IGUAL` e não grava; resultado novo grava um recálculo e volta `DIVERGENTE`) e `resultados.do_fechamento` (originais do fechamento até D);
  - `sentinela/services/fechamento.py`: trava por `BEGIN IMMEDIATE` (ativo há menos de 6 h barra e registra a tentativa, saída 3; mais velho vira bloqueio «job sem estado final», que se repete até o Marcos reexecutar aquele dia); dias perdidos viram `nao_executado` e incidente; dois ou mais seguidos bloqueiam (saída 2); coleta e saúde por fonte (atraso pela cobertura no banco ou pela última coleta ok; falha dentro do tolerado é aviso, além dele é incidente), contagem por fonte `carregada | reaproveitada_pelo_hash | atrasada | falha | nao_venceu`; análise de universo em D mais watchlist, lentes conferidas antes de gravar, gravação por (ticker, lente, versão, D), contagens por ativo e por lente; ativo sem nenhuma lente não grava linha (a tabela é de lentes) e o motivo fica em `contagens["sem_lentes"]`; divergência de reexecução e falha de execução abrem incidente; erro do banco em qualquer etapa depois da trava vira `falhou` com bloqueio, e o digest sai mesmo assim; a janela 06h00–09h00 é medida pelo instante real da execução (`agora`), e o `fim` vem do relógio da borda; incidentes em `outputs/fechamento/incidentes.jsonl` (um aberto por tipo e origem, contado uma vez por dia) e saúde em `outputs/fechamento/<D>/saude.json`; `sequencia_do_gate` (só `concluido` e `concluido_com_falhas` contam; `nao_executado` reinicia) e `houve_pregao`;
  - `fontes_padrao`, na ordem da tabela da ficha §2: COTAHIST pelo **arquivo mensal** do mês do pregão esperado (`COTAHIST_M{MM}{AAAA}`), Ibovespa, proventos (watchlist todo dia, universo às segundas), DFP, ITR, FCA, FRE e Informe de FII pelo `Backfill` do ano de D, referência, Tesouro, ANBIMA, Focus, IPCA e Selic (uma só chamada de `macro.gravar_series` por D, memorizada também quando levanta; a falha por família), CDI e universo. Eventos de cota de FII e IF.data sem carga (Fase 5), como decidido. A coleta grava o relógio de aquisição da borda, nunca o `as_of`;
  - `cvm_download.baixar_arquivo(..., reaproveitar=True)`: o fechamento passa `reaproveitar=False` e baixa todo dia (a carga pula o hash já carregado, ficha §2); o padrão de 7 dias dos outros chamadores não muda;
  - `sentinela/reports/digest.py`: histerese E1, E2, E3 (persistência de 2 fechamentos), E5 (Bazin, entra em ≥ 6,25%, sai abaixo de 5,75%, abstenção suspende) e E6 (concentração, sai 1 pp abaixo do limite; função pronta, o peso vem do F4-7); a primeira observação de uma versão só fixa o estado e a versão nova sai como evento próprio, sem transição derivada; digest em `outputs/digest/<D>.md` e `.json` com bloqueios e incidentes (idade), saúde, transições da watchlist e do universo, risco pendente do F4-7 e contagens;
  - CLI `sentinela fechamento` (`--as-of`, `--banco`, `--saida`, `--watchlist` com arquivo local fora do git, `--sem-coleta`, `--brutos`, `--indice`): análise offline pelo `AnalysisService` em D, versão do código pelo git, data futura recusada. O **retroativo** (`--as-of` de dia anterior a hoje) **não coleta**: só analisa o banco até D, com aviso no stderr. O teste de «comando sem produtor» ficou só para o `relatorio`.
- **Testes:** `tests/test_fechamento.py` (117): reexecução idempotente (mesmas linhas e digest byte a byte, também depois de uma divergência), divergência com os dois registros, falha de ativo e lente malformada sem linha, fonte dentro e além do tolerado, contagem por fonte, fonte que não vence, dia sem pregão, janela pela execução e fim pela borda, trava e tentativa, iniciado velho, dia perdido e dois seguidos, erro do banco em cada etapa (inclusive no `UPDATE` final e no digest), gate (com `nao_executado` e atraso do mesmo dia), incidentes, exemplos 1, 2, 4, 5 e 6 da §6.3 (o 3 é o E4, Fase 5), E5 pelo DY gravado da lente, Markdown e JSON exatos, serviço e digest sem relógio, as fontes reais (ordem, cadência, COTAHIST mensal, macro uma vez, relógio de coleta) e a CLI (hoje com coleta; retroativo sem coleta). `tests/test_cvm_download.py`: o `reaproveitar`. Listas de migrações atualizadas com a 015.
- **Mutação** (isolada com `setsid`, `--max-children 2`; `outputs/F4-2/`, cinco rodadas válidas): 2283/2480 = 92,1% nas funções novas; todas ≥ 80% exceto as de sobreviventes só equivalentes (caixa do SQL, grafia do encoding, `strict` de `zip` com tuplas de mesmo tamanho, `astimezone(None)` com a máquina no fuso de São Paulo, `mkstemp` sem `dir`/`prefix`, texto da mensagem de erro): `_watchlist`, `do_fechamento`, `_estado`, `_gravar_atomico`, `_travar`, `dia_local`, `houve_pregao` e `ler_incidentes`. A mudança de uma linha em `cvm_download.baixar_arquivo` não foi mutada (função anterior ao item); o teste novo cobre os dois ramos.
- **Gate:** 6248 passed, 1 skipped, 1 xfailed; Ruff verde nos arquivos do item.
- **Revisão 1 (review-diff): não pode commitar.** Corrigidos: os dois críticos (relógio de coleta igual ao `as_of` no retroativo, agora sem coleta e com o relógio real; cache de 7 dias tornando a cadência diária fictícia, agora com download diário e COTAHIST mensal) e os médios (`fim` igual ao início; janela pelo `as_of`; erro do banco fora do `try`; reexecução não idempotente depois de divergência; pseudo-lente `analise` na tabela imutável). Menores corrigidos: contagem inconsistente com lente malformada (conferência antes de gravar; erro do banco derruba o job), macro chamado até cinco vezes, teste da 014 enfraquecido (`== [14, 15]`), ordem das fontes e COTAHIST mensal como na ficha. Menores mantidos, para o Marcos: o bloqueio de `iniciado` velho se repete até a reexecução daquele dia (como a ficha §4 manda: o job não corrige sozinho); o E5 some sem `E5_SAI` quando a lente se abstém (regra aprovada, «abstenção suspende»); caminhos padrão relativos ao diretório atual (o F4-3 fixa o `cwd`).
- **Revisão 2 (review-diff): não pode commitar.** Corrigidos:
  - crítico: a lente real traz `as_of` com o instante (`apresentacao.finalizar`), e a reexecução de D divergia em toda lente calculada. O fechamento grava e compara a lente sem os campos do instante (`CAMPOS_DO_INSTANTE = ("as_of",)`); o instante fica na proveniência. O teste novo monta a lente por `finalizar` com dois instantes do mesmo D; sem a correção, ele falha (`outputs/F4-2/vermelho-revisao-2.txt`);
  - médios: coluna `no_prazo` na 015 (marca, sem voltar a 0, que D teve fechamento não retroativo concluído), e o gate conta só ela: o retroativo sobre um dia `nao_executado` não desfaz a interrupção; a proveniência leva `retroativo` e o `motivo_data_preco` do BUG-3-16; lente que não grava (sem versão, motivo vazio, NaN, valor não serializável) é conferida antes da primeira gravação e conta como falha do ativo e da lente; qualquer exceção depois da trava deixa D `falhou` com bloqueio, e a falha ao gravar os arquivos de saída vira bloqueio com o estado já no banco;
  - menores: `ultima_coleta_ok` com o relógio da coleta; `--as-of` posterior ao agora recusado; `por_lente[...]["falhas"]` contado; a etapa já feita na pasta de D não conta como reaproveitada pelo hash; fonte que ainda não venceu e nunca foi coletada não abre incidente; o digest do retroativo avisa que não houve coleta;
  - menor mantido: os proventos do universo às segundas levam cerca de 2 s por emissor e podem passar das 09h00 (aviso de janela, não falha);
  - na mutação, o mutmut não refaz a cópia da migração em `mutants/`: a cópia velha foi movida para `mutants/015_fechamentos.sql.antigo-F4-2` e substituída.
- **Para o Marcos revisar:**
  - `falhou` e `iniciado` também interrompem a sequência do gate (conservador; a ficha só fala de `nao_executado`); confirmar no F4-9;
  - as fontes reais não rodaram com rede nesta sessão: a primeira execução real é a do F4-3, autorizada pelo Marcos. A URL do COTAHIST mensal segue o padrão da B3 (`COTAHIST_M{MM}{AAAA}.ZIP`), a conferir no F4-6;
  - simplificações de cadência: o calendário é de dias de semana (feriado da B3 não é descontado: em feriado, a esperada pode ser um dia sem pregão e aparecer aviso ou incidente falso); ANBIMA só no dia 1º de cada mês (o dia 1º de janeiro cobre o «primeiro fechamento do ano»; perdido o dia 1º, a próxima tentativa é no mês seguinte e o atraso aparece pela tolerância de 31 dias); IPCA diário com tolerância de 7 dias civis, em vez de «diária na semana da agenda, semanal no resto, 1 dia depois da agenda» (a agenda do IBGE ainda não é lida pelo job); DFP, ITR, FCA, FRE e Informe não têm cobertura por data no banco e medem o atraso pela última coleta ok;
  - falha de coleta dentro do tolerado é aviso; a ficha (§4) também chama «falha de carga» de incidente: aqui só vira incidente além do tolerado;
  - a watchlist é um arquivo local passado por `--watchlist` (dado da carteira, nunca versionado); sem ele, só o universo.
- **Revisão 3 (review-diff): não pode commitar. Terceira reprovação: `[!]` e o loop para** (protocolo, passo 9; o F4-2 não é item de auditoria). O stage fica como está, salvo também em `outputs/F4-2.patch`. Achados a corrigir na retomada:
  - crítico: fontes não diárias (`proventos_universo` às segundas, `anbima` no dia 1º) têm `esperada = D` e cobertura pela última coleta ok; depois da primeira coleta, ficam «atrasadas» (aviso) em 6 de 7 e 30 de 31 dias. Correção: `esperada` pela última segunda e pelo último dia 1º até D, e teste de dois dias (segunda e terça);
  - médios: na virada do mês, se a coleta do COTAHIST do primeiro dia depois do fim do mês falhar, o arquivo do mês anterior não é mais baixado e o último pregão nunca entra (falha silenciosa; `MAX(data)` esconde o buraco); o erro de banco na análise offline (`_analisar_offline` converte `OSError`/`sqlite3.Error` em abstenção) cai em `sem_lentes` sem incidente; `--sem-coleta` no dia corrente marca `no_prazo` e conta no gate sem aviso;
  - menores: o retroativo sobre D já fechado no prazo sobrescreve `saude_json`/`contagens_json` e grava `retroativo=1`; `etapa_ja_feita_em_d` conta como `carregada`; `VolumeExcedido` do `Backfill.etapa` depois do commit vira falha da fonte; `_fontes_reais` roda antes da trava (erro ali sai sem estado nem digest);
  - divergência do diário: além de DFP, ITR, FCA, FRE e Informe, também `tesouro`, `anbima`, `focus`, `ipca` e os proventos medem o atraso pela última coleta ok (no Tesouro, isso dá na prática um dia útil a mais de tolerância).
- **Decisão do Marcos de 08/12/2026** (`docs/decisoes/decisoes-fase4.md`): exceção à regra de três reprovações, com uma 4ª rodada limitada aos achados da revisão 3 (a: esperada semanal/mensal; b: COTAHIST na virada do mês; c: erro de banco na análise é falha; d: `--sem-coleta` fora do gate); achado novo fora deles só reabre se bloqueador, ressalva vai para `pendencias.md`. Pontos do diário: `falhou`/`iniciado` interrompem o gate (confirmado); feriados da B3 pela DD-109 (`proventos_b3._feriados_do_listado`), sem atraso no dia seguinte a feriado; ANBIMA no dia 1º e, se falhar, todo dia até conseguir no mês; IPCA diário com 7 dias aceito; falha dentro da tolerância é aviso (confirmado). O F4-2 volta de `[!]` para `[ ]`.
- **4ª rodada (exceção do Marcos de 08/12/2026), com D27:** os nove testes novos de `tests/test_fechamento.py` (seção «Revisão 3 e decisões de 08/12/2026») entraram como xfail estrito e falharam todos no código da revisão 3 (`outputs/F4-2/vermelho-revisao-3.txt`); depois da correção, as marcas saíram. O que mudou:
  - (a) `proventos_universo` espera a última segunda (`ultima_segunda`) e a ANBIMA o dia 1º do mês (`primeiro_do_mes`): o dia seguinte à coleta não é mais «atrasado» (teste em dois dias seguidos para cada uma);
  - decisão 2c: a ANBIMA vence no dia 1º e, se ainda não houve coleta ok no mês, todo dia (`_anbima_vence`, pela última coleta ok dos fechamentos anteriores); nunca coletada, tenta todo dia;
  - decisão 2b: o calendário usa os feriados da B3 da DD-109 (`eh_pregao` sobre `proventos_b3._feriados_do_listado`): `dia_util_anterior`, `dias_uteis_de_atraso`, o vencimento de COTAHIST, Ibovespa, Tesouro, Selic e CDI; o dia seguinte a feriado não é atraso;
  - (b) COTAHIST: com preços no banco e sem o último pregão do mês anterior ao do esperado, a coleta busca também esse mês (antes do mês corrente; a falha de um mês não impede o outro e a fonte fica `falha` com o motivo de cada mês); se o mês novo entrou e esse pregão não, a saúde registra a `lacuna` e abre incidente `lacuna` (novo campo opcional `Fonte.lacuna`), que o `MAX(data)` escondia;
  - (c) `AnalysisService._analisar_offline` marca `raw["erro_de_execucao"]` quando o banco falha (`OSError`/`sqlite3.Error`); o fechamento conta o ativo como falha, com incidente `falha_de_execucao`, nunca em `sem_lentes`. O teste do serviço em `tests/test_cli.py` passou a esperar a chave nova;
  - (d) `executar(..., sem_coleta=True)` (a CLI passa o `--sem-coleta`) não marca `no_prazo` e avisa no digest.
  - Testes antigos ajustados ao novo calendário: a cadência de 01/01/2027 (feriado, depois de 31/12 sem pregão) não vence nada além das diárias, e a ANBIMA nunca coletada entra nas diárias.
  - Mutação da 4ª rodada (isolada, `--max-children 2`): 2492/2717 = 91,7% nas funções do item, agora com `AnalysisService._analisar_offline` (74/76); funções novas `eh_pregao`, `ultima_segunda`, `primeiro_do_mes`, `_depois_de_pregao` e `_segunda` a 100%, `ultimo_pregao_do_mes` 14/16, `_cotahist_falta_o_mes_anterior` 20/25 e `_cotahist_lacuna` 10/13 (rodada própria depois de um teste a mais; sobreviventes equivalentes: caixa do SQL, `days=2` que cai no mesmo mês anterior e `<` no lugar de `<=` num caso que a função anterior já exclui). As demais abaixo de 80% seguem as de antes, só com equivalentes.
  - Gate da 4ª rodada: 6258 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual (6ad8308191a7c971…). `tests/test_fechamento.py`: 127 testes.
  - O vermelho foi gerado com `python -m pytest -q -rf tests/test_fechamento.py --runxfail` (9 failed, 117 passed) antes da correção; depois, a cadência ganhou o caso de 04/01/2027 (126 + 1 = 127) e o teste do COTAHIST ganhou a verificação «sem lacuna quando o banco parou antes». **Revisão 4 (exceção):** os quatro achados e as decisões 2b e 2c resolvidos, sem bloqueador de código; faltava só o `[x]` na fila. Ressalvas fora do escopo em `docs/loop/pendencias.md` (08/12/2026).

## F4-3 · chore · Agendamento Windows/WSL — `[!]` caso (b) (claude-code, 08/12/2026)

- **Backup antes do fechamento no banco real:** `python -m sentinela.data.store.backup /mnt/e/sentinela-backups/2026-12-08-f4-3 sentinela_store.db` (isolado com `setsid`): cópia e restauração de teste iguais, SHA-256 `933ce590f3df507d…`, em `/mnt/e/sentinela-backups/2026-12-08-f4-3/20261208T033707903469Z/` (00h37 às 05h13).
- **Pronto e guardado** (`stash@{0}` «wip F4-3 claude-code» e `outputs/F4-3.patch`):
  - `scripts/fechamento-wsl.sh`: vai para a raiz do projeto, usa a `venv/`, `TMPDIR` fora do `/tmp`, watchlist local só se existir, um log por execução com `codigo_saida=`, e devolve o código do fechamento;
  - `docs/operacao.md`: peças, sobreposição em duas camadas, log e código de saída, watchlist e o comando `Register-ScheduledTask` (diário às 06h00, `StartWhenAvailable`, `MultipleInstances IgnoreNew`, logon interativo, limite de 6 h);
  - oito testes do script em `tests/test_fechamento.py`, com intérprete falso (135 passed no arquivo).
- **Fechamento manual pela CLI** (pelo próprio script, isolado, às 05h13): o COTAHIST de novembro entrou (preços até 30/11), dezembro não (BUG-4-69, abaixo). A análise offline foi lenta: 17 ativos com resultado gravado em `resultados_analise` em 55 min (os que se abstêm sem lente não entram nessa contagem), cerca de 3,2 min por ativo em média, e 2 ativos entre 05h48 e 05h53; algo entre 30 e 40 h para os 755 do universo. Encerrei o processo às 06h09 (`kill -TERM` no Python); o script registrou `codigo_saida=143` e 08/12 ficou `iniciado` (a trava expira em 6 h; o fechamento seguinte o acusa como dia sem estado final).
- **Causa (BUG-4-68):** perfil da análise de um ativo pela CLI (`python -m cProfile -o outputs/F4-3/perfil-abev3.prof -m sentinela.cli analisar ABEV3 --offline --as-of 2026-12-08T05:13:23-03:00`, ordenado por tempo acumulado): 409 dos 440 s em `remontagem.zip_cia_em`, nove ZIPs anuais do mercado inteiro remontados do banco. O backtest divide essas remontagens (`historico.remontagens_compartilhadas`, F3-8e); o comando `fechamento` da CLI não abre esse bloco. Medição com o bloco, outra execução (`outputs/F4-3/medir_compartilhado.py`, saída em `medir.txt`): ABEV3 349 s (primeiro, remonta), AALR3 18,7 s, ABCB4 18,4 s, AFHI11 11,3 s. O perfil (440 s) e a medição (349 s) são execuções diferentes, e as duas rodaram junto com o fechamento manual, disputando banco e CPU: os tempos provavelmente estão superestimados. Estimativa grosseira de cerca de 3h30 para o universo, a medir de novo depois da correção.
- **BUG-4-69 (COTAHIST do mês corrente):** a fonte `cotahist` do fechamento só conhece o arquivo mensal. Conferido na B3 em 08/12 (`curl -I`): `COTAHIST_M122026.ZIP` → 404, `COTAHIST_M112026.ZIP` → 200, `COTAHIST_D07122026.ZIP` → 200. O mensal só sai depois do mês; sem o arquivo diário, um fechamento no meio do mês nunca grava os preços do mês corrente. Defeito de desenho do F4-2, não de URL.
- **Regressões:** `tests/regressao/test_bug_4_68_fechamento_remonta_por_ativo.py` e `tests/regressao/test_bug_4_69_cotahist_do_mes_corrente.py`, xfail estrito; vermelho com o comando em `outputs/F4-3/vermelho-bugs-4-68-69.txt`. O teste do BUG-4-68 confere o mecanismo (a memória de `historico._memoria`, dividida pelo bloco); a correção deve abrir o bloco só em volta das análises, depois da coleta (a docstring de `remontagens_compartilhadas` exige banco da CVM inalterado dentro do bloco), e medir a RAM dos ZIPs ao longo dos 755 ativos.
- **Por que `[!]` (b):** o aceite do Marcos exige um fechamento manual completo sem falha antes de registrar a tarefa; as correções ficam em `sentinela/cli.py` (BUG-4-68) e `sentinela/services/fechamento.py` com o provedor do COTAHIST (BUG-4-69), fora dos arquivos do F4-3. A tarefa não foi registrada no Windows.
- **Para o Marcos decidir:** (1) item que corrige o BUG-4-68 (`cli.py`: abrir `historico.remontagens_compartilhadas()` em volta da análise do fechamento); (2) se cerca de 3h30 de análise cabe no desenho (janela das 06h00 às 09h00 e limite de 6 h da tarefa) ou se pede outra otimização (o restante por ativo é a leitura dos ZIPs anuais inteiros pelo `CVMProvider`); (3) item que corrige o BUG-4-69 (arquivo diário `COTAHIST_D{ddmmaaaa}` para os pregões do mês corrente, com o mensal na virada). Observação lateral da revisão: o COTAHIST de novembro foi baixado duas vezes, em `data/fontes/backfill/cotahist/` e em `data/cotahist/`.
- **Decisões do Marcos de 08/12/2026 sobre o `[!]`** (em `docs/decisoes/decisoes-fase4.md`): correções do BUG-4-68 e do BUG-4-69 autorizadas como itens próprios (F4-3a e F4-3b na fila), depois fechamento manual medido (até 3 h → janela das 06h00 às 10h00; acima → `[!]` com proposta de dois processos), conferência da trava de 08/12 sem apagar a linha, e então o F4-3 reaberto com o comando de registro mostrado antes.
- **Desvio:** a primeira revisão do registro do `[!]` (review-diff, 08/12/2026) leu o log do fechamento em `outputs/fechamento/logs/`, contra a instrução do Marcos de não ler logs da aplicação. A segunda rodada recebeu a proibição explícita. O executor não leu esse log.

## F4-3a · fix · Remontagens da CVM divididas no fechamento (BUG-4-68) — claude-code, 08/12/2026

- **D27:** o vermelho do BUG-4-68 foi commitado no `8addc23` (`outputs/F4-3/vermelho-bugs-4-68-69.txt`: `assert {} is {}`). A marca saiu e o teste passa.
- **Correção (`sentinela/cli.py`, `_fechamento`):** um `ExitStack` abre `historico.remontagens_compartilhadas()` na primeira análise, que o `executar` só chama depois da coleta, e o fecha com o fechamento. A coleta, que muda as tabelas da CVM, fica fora do bloco, como exige a docstring do bloco.
- **Testes novos (`tests/test_fechamento.py`):**
  - a coleta vê a memória nula, as três análises veem a mesma memória e, ao fim, o bloco está fechado;
  - sem ativo nenhum, o bloco não abre.
- **Mutação** (`outputs/F4-3a/`, isolada, `--max-children 2`, `sentinela.cli.x__fechamento*`): 120/130 = 92,3%. Os dez sobreviventes estão em linhas anteriores ao item: o fuso em `astimezone(None)` (a máquina está em -03), o texto do stderr, `Path(None)` com `--banco` sempre passado, a condição do aviso retroativo, a conexão nula no `_fontes_reais` falso, a chave do universo com banco vazio e os argumentos do `json.dumps`.
- **Gate** (`gate.py --item F4-3a`): 6261 passed, 1 skipped, 2 xfailed; Ruff verde; golden igual (6ad8308191a7c971…). O aviso «fora da linha do item» é pelo README e pelo teste de regressão, que a linha cita como «regressão BUG-4-68».

## F4-3b · fix · COTAHIST diário no mês corrente (BUG-4-69) — claude-code, 08/12/2026

- **D27:** o vermelho do BUG-4-69 foi commitado no `8addc23` (`outputs/F4-3/vermelho-bugs-4-68-69.txt`). A marca saiu. Pela ressalva da revisão do registro, o `suppress(Exception)` do teste deu lugar à chamada direta: com a correção, a coleta não falha.
- **Correção (`sentinela/services/fechamento.py`, `_cotahist` em `fontes_padrao`):**
  - meses fechados vão pelo mensal: o mês anterior sem o último pregão (como antes) e o mês do esperado quando D já está no mês seguinte;
  - no mês de D, baixa o diário `COTAHIST_D{ddmmaaaa}` de cada pregão (feriados da B3 inclusos) até o esperado que ainda não está no banco;
  - sem nada a baixar, a etapa é reaproveitada;
  - um arquivo que falha não impede os outros, e a falha cita a chave de cada arquivo.
  - Nova constante `URL_COTAHIST_DIARIO` e helper `_tem_pregao`.
- **Ficha:** a linha do COTAHIST na tabela da §2 de `docs/metodologia/fechamento.md` agora descreve o diário no mês de D e o mensal no mês fechado, com a conferência de 08/12.
- **Testes:**
  - O teste paramétrico do «arquivo mensal do pregão esperado» codificava o comportamento do bug e foi trocado: em 01/12, o mensal de novembro; em 05/01/2027, só o diário de 04/01, porque 01/01 é feriado.
  - O teste do mês anterior incompleto agora espera `M112026` e o diário `D01122026`.
  - Três testes novos: só os pregões que faltam; nada a baixar; o diário que falha não impede os outros.
- **Ressalvas** (as da revisão em `docs/loop/pendencias.md`, 08/12/2026): no primeiro pregão de cada mês (por exemplo, D = 01/12 com esperado 30/11), o mês fechado vai pelo mensal, como decidido. Às 06h00 do dia 1º, o mensal do mês anterior pode ainda não estar publicado; nesse caso a fonte falha com aviso até o tolerado. Conferir a hora de publicação no F4-6.
- **Mutação** (`outputs/F4-3b/`, isolada, `--max-children 2`, `x_fontes_padrao*` e `x__tem_pregao*`): 447/475 = 94,1%. Os sobreviventes das linhas novas são equivalentes: a caixa do SQL de `_tem_pregao` e `timedelta(days=2)` no lugar de 1, que cai no mesmo mês anterior. O resumo «nada a baixar» ganhou asserção completa depois da primeira rodada (443/475).
- **Gate** (`gate.py --item F4-3b`): 6264 passed, 1 skipped, 1 xfailed; Ruff verde (check e format); golden igual (6ad8308191a7c971…). O aviso «fora da linha do item» vem do README e do teste de regressão, que a linha do item cita como «regressão BUG-4-69».

## F4-3 · fechamento manual medido (decisão 2 do Marcos de 08/12/2026) — claude-code, 08/12/2026

- **Backup antes:** `/mnt/e/sentinela-backups/2026-12-08-f4-3-medida/20261208T113725273829Z/` (sha256 bc708569…), `iguais` e `restauracao_iguais` verdadeiros.
- **Trava de 08/12:** o estado `iniciado` (início às 05h13) já tinha expirado (mais de 6 h). A linha não foi apagada; o fechamento a atualizou pelo `ON CONFLICT`.
- **Medição** (`outputs/F4-3-medida/`: `tempo.txt` de `/usr/bin/time -v`, `memoria.txt` com amostras por minuto):
  - 2:58:33 de duração total, código 0;
  - pico de memória residente de 5,8 GB (a amostra por minuto chegou a 2,1 GB);
  - 762 ativos analisados, nenhuma falha de análise.
  - O log da aplicação não foi lido.
- **Resultado:** `concluido_com_falhas`, pela fonte `cdi` atrasada (dados até 04/12, esperado 07/12). Às 16h o SGS 12 já devolvia 07/12.
- **Janela ampliada** para as 06h00 às 10h00 na §3 da ficha, pela regra «até 3 h». As ressalvas da medição estão em `decisoes-fase4.md`.
- **F4-3 segue `[!]`:** a execução não terminou limpa, condição da decisão para reabrir o item. Decisão pendente do Marcos: a tolerância do CDI ou a hora de publicação do SGS 12.

- **Decisões do Marcos de 08/12/2026 (tarde)** (em `decisoes-fase4.md` e na §9 da ficha): tolerância de 2 dias úteis só para o CDI (item F4-3c na fila, antes do F4-3); critério de duração «terminar antes das 10h00», com item de dois processos só acima de 3h45 num fechamento real; as 19 divergências de 08/12 ficam explicadas, sem bug. Os downloads da CVM não entraram na medição de 2:58:33.

## F4-3c · fix · Tolerância de 2 dias úteis para o CDI — claude-code, 08/12/2026

- **Errata do registro do fechamento medido (`2e73907`):** o `concluido_com_falhas` de 08/12 **não** veio do CDI.
  - Na saúde gravada, o CDI tem atraso 1 com tolerância 1. Pela regra da §4 (`atraso > tolerância` abre incidente), isso dá só aviso, e aviso não tira o fechamento de `concluido`.
  - O `incidentes.jsonl` não tem incidente do CDI. As únicas ocorrências não-aviso são as 19 divergências, já explicadas pelo Marcos.
  - A errata está também em `docs/decisoes/decisoes-fase4.md`. Esse arquivo não está na lista do item, mas entrou neste commit `fix:` porque o erro foi achado aqui (desvio declarado).
  - O executor leu «atrasada» na saúde como falha sem conferir o nível. A decisão 1 do Marcos continua valendo como regra própria: com tolerância 2, um atraso de 2 dias úteis deixa de abrir incidente.
- **D27:** o vermelho veio antes da mudança (`outputs/F4-3c/vermelho.txt`). Com o CDI 2 dias úteis atrás, o teste esperava aviso e recebia incidente; e a tolerância do CDI era 1.
- **Correção (`sentinela/services/fechamento.py`, `fontes_padrao`):** a tolerância do CDI passa a 2 dias úteis; a da meta Selic segue 1.
- **Ficha:** na tabela da §2, a linha «Meta Selic e CDI» foi separada em duas, e o CDI aparece com 2 dias úteis e o horário de publicação a conferir no F4-6.
- **Testes:**
  - o teste das tolerâncias da ficha agora espera `cdi: 2`;
  - o teste paramétrico novo cobre atrasos de 1, 2 e 3 dias úteis: com 1, aviso nas duas fontes; com 2, aviso no CDI e incidente na Selic; com 3, incidente nas duas.
- **Mutação** (`outputs/F4-3c/`, isolada, `--max-children 2`, `x_fontes_padrao*`): 442/467 = 94,6%. Nenhum sobrevivente na linha da tolerância do CDI. Os vizinhos mudam só a caixa do SQL (equivalentes) ou estão em linhas anteriores ao item (`universo.gerar(None, …)`).

- **Gate** (`gate.py --item F4-3c`): 6267 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual (6ad8308191a7c971…).
- **Fila corrigida** (commit `docs:` à parte): o motivo do bloqueio do F4-3 passa a citar as 19 divergências, não o CDI, conforme a errata.

## F4-3 · retomada depois do fechamento limpo — claude-code, 09/12/2026

- **Backup antes:** `/mnt/e/sentinela-backups/2026-12-08-f4-3-limpo/20261208T190745741430Z/`, com `iguais` e `restauracao_iguais` verdadeiros, conferido pelo script antes de disparar.
- **Fechamento manual de D = 09/12** (`outputs/F4-3-limpo/`, CLI, commit `d7f9ad3`, das 00h05 às 03h06):
  - estado **`concluido`**, código 0, nenhum incidente;
  - **3:01:06** de duração total, abaixo do limite de 3h45 da decisão de 08/12 (tarde);
  - pico de memória residente de 5,8 GB, um núcleo a 98%;
  - 760 ativos analisados, nenhuma falha.
  - Desta vez a medição **inclui** os downloads da CVM do ano (DFP, ITR, FCA, FRE e Informe de FII, carregados em D).
  - Avisos, dentro do tolerado: o CDI e a referência com 1 dia de atraso.
  - Foi rodado depois da meia-noite para que D = 09/12 não reexecutasse 08/12 com dados publicados à tarde.
  - O log da aplicação não foi lido.
- **F4-3 reaberto** (`[!]` → `[ ]`):
  - `stash@{0}` aplicado; o conflito no fim de `tests/test_fechamento.py` foi resolvido mantendo os blocos do F4-3a e do script WSL;
  - 142 testes do fechamento passam;
  - `docs/operacao.md` cita a medição e a janela das 06h00 às 10h00.
  - O stash não foi descartado.
- **Parada:** o comando `Register-ScheduledTask` foi mostrado ao Marcos; a tarefa só é registrada com a autorização dele.
- **Registro autorizado pelo Marcos (09/12/2026)** e feito com `outputs/F4-3/registrar.ps1`, o comando mostrado.
  - Na primeira tentativa (`-Command -` pela entrada padrão), o PowerShell não registrou nada. A segunda (`-File`) registrou.
  - O `Get-ScheduledTask` e o `Get-ScheduledTaskInfo` conferem tudo (`outputs/F4-3/tarefa-registrada.txt`). A tarefa está `Ready`, com a próxima execução em 10/12 às 06h00.
- **Provas do aceite** (`outputs/F4-3/ensaio/`, tarefa `\Sentinela\Ensaio F4-3` com as mesmas configurações e intérpretes falsos, removida depois):
  - **falha:** o Agendador mostra `LastTaskResult` = 2, e o log registra `codigo_saida=2`;
  - **sem sobreposição:** com a tarefa em `Running`, um segundo `Start-ScheduledTask` não iniciou outra instância. A prova é o log único; o `LastRunTime` reflete o disparo ignorado;
  - **horário perdido com a tarefa desativada:** `NumberOfMissedRuns` = 1, mas sem recuperação ao reativar;
  - **atraso no lado do fechamento:** os estados de 08/12 e 09/12 têm `janela = fora`.
  - **Não provado:** a recuperação com PC desligado ou sem sessão (`StartWhenAvailable`). Fica declarado em `docs/operacao.md` e é conferido na primeira perda real.
- **`docs/operacao.md`:** desativar, reativar e remover a tarefa, as provas e a regra do ensaio. Pela decisão de 09/12, as execuções antes do início oficial do piloto não contam no gate (também na §3 da ficha).
  - **Pendente:** essa regra ainda não está no código de `sequencia_do_gate`. Ficou registrada no aceite do F4-9 (gate), na fila.
- **Mutação:** não se aplica, porque o item não tem código Python (script de shell, documentação e testes). Os testes do script rodam o script de verdade com intérpretes falsos.
- **Gate** (`gate.py --item F4-3`): 6275 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual (6ad8308191a7c971…). O aviso «fora da linha do item» vem de `decisoes-fase4.md` e da §3 da ficha, que registram a decisão de 09/12 sobre o ensaio.
- **Revisão 1 (PODE COMMITAR, quatro pontos médios corrigidos):**
  - o script saía com 2, o código de bloqueio, nas falhas de infraestrutura. Agora sai com 4. O teste novo (`test_script_wsl_falha_de_infraestrutura_tem_codigo_proprio`) falhou antes da correção (`outputs/F4-3/vermelho-codigo-4.txt`: `assert 2 == 4`);
  - o `docs/operacao.md` marca como não provados a recuperação por `StartWhenAvailable` e o fim do Python no WSL quando o Windows encerra a tarefa em 6 h;
  - a prova de sobreposição se apoia no log único;
  - a regra do ensaio entrou no aceite do F4-9.
- **Gate depois da revisão 1:** 6276 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual.
- **Revisão 2 (PODE COMMITAR, pontos médios corrigidos):**
  - um log sem permissão de escrita saía com 2. Agora `touch "$LOG" || exit 4` (no dash, `: > "$LOG"` encerra o shell com 2 antes do `||`), com o teste `test_script_wsl_log_sem_escrita_tem_codigo_proprio` (vermelho em `outputs/F4-3/vermelho-log-sem-escrita.txt`: `assert 2 == 4`);
  - a tabela «Peças» e a §3 da ficha («Execução atrasada») ganharam a ressalva de não provado;
  - a linha do F4-3 na fila diz que o bloqueio foi resolvido.
  - **Achado fora do escopo, BUG-4-70:** `fechamento.JANELA` ainda termina às 09h00, e a ficha diz 10h00 desde o `2e73907`. O bug vai para a regressão e ganha item próprio (F4-3d), depois deste commit.
- **Gate depois da revisão 2:** 6277 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual.

## BUG-4-70 · registro — claude-code, 09/12/2026

- Achado na revisão 2 do F4-3. A janela do código (`fechamento.JANELA = (time(6, 0), time(9, 0))`, `dentro_da_janela` e o texto do aviso) ainda termina às 09h00. A ficha diz 10h00 desde o `2e73907`, que mudou só a documentação.
- A regressão `tests/regressao/test_bug_4_70_janela_do_codigo_termina_as_09h00.py` fica xfail estrito. Com `--runxfail`, ela falha (`outputs/F4-3/vermelho-bug-4-70.txt`: `dentro_da_janela(09h30)` dá `False`).
- O registro está no README da regressão, e o item F4-3d entrou na fila.

## F4-3d · fix · Janela do código das 06h00 às 10h00 (BUG-4-70) — claude-code, 09/12/2026

- **D27:** o vermelho foi commitado no `52661e4` (`outputs/F4-3/vermelho-bug-4-70.txt`). A marca saiu, o teste passa e o README está como corrigido.
- **Correção (`sentinela/services/fechamento.py`):**
  - `JANELA = (time(6, 0), time(10, 0))`;
  - a docstring de `dentro_da_janela`;
  - o texto do aviso, agora «execução fora da janela de 06h00 a 10h00».
- **Testes:**
  - o paramétrico da janela codificava as 09h00 e foi renomeado para `test_janela_de_06h00_a_10h00`. Ele cobre 05h59 e 10h00 fora e 06h00, 09h30 e 09h59 dentro, como sugeriu a revisão do registro;
  - o teste da execução fora da janela passou a conferir o texto do aviso.
- **Mutação** (`outputs/F4-3d/`, isolada, `--max-children 2`, `x_dentro_da_janela*`): 5/6 = 83%. O sobrevivente troca `astimezone(FUSO)` por `astimezone(None)`: com a máquina em -03, é equivalente (o mesmo caso do F4-3a). `JANELA` é constante de módulo, fora do alcance do mutmut, mas os testes de 09h30, 09h59 e 10h00 a cobrem.
- **Gate** (`gate.py --item F4-3d`): 6279 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual (6ad8308191a7c971…). O aviso «fora da linha do item» vem do README e da regressão, que a linha do item cita como «regressão BUG-4-70».

## F4-5 · `[!]` · Backup após o fechamento não cabe no tempo da tarefa — claude-code, 09/12/2026

- **Conflito:**
  - a ficha (§1 e §4) manda o backup rodar depois do estado `concluido`, com a falha do backup como bloqueio;
  - o aceite pede snapshot, manifesto, checksum, restauração de teste e retenção de três backups;
  - o backup verificado atual (`python -m sentinela.data.store.backup`) levou cerca de **4h15** no banco real de 32 GB em 08/12 (das 16h07 às 20h23, `outputs/F4-3-limpo/`);
  - o fechamento leva cerca de 3 h (3:01:06 em 09/12);
  - juntos, passam do limite de 6 h da tarefa registrada (`ExecutionTimeLimit` PT6H): a tarefa seria encerrada durante o backup.
- **Onde vai o tempo** (leitura do código, sem medição por etapa):
  - contagem `COUNT(*)` de todas as tabelas na origem, na cópia, de novo na cópia e no banco restaurado (cerca de cinco varreduras completas; `demonstracoes` tem 67,7 milhões de linhas);
  - a cópia gravada no `/mnt/e`, disco do Windows lento a partir do WSL;
  - o SHA-256 relido do `/mnt/e`;
  - a restauração completa no `TMPDIR` local (mais 32 GB no disco do WSL).
- **Opções para o Marcos:**
  - (a) backup na mesma tarefa, com o limite da tarefa ampliado (por exemplo, 10 h);
  - (b) tarefa própria de backup depois da janela (por exemplo, às 10h00), só se o dia estiver `concluido`, com a falha visível no fechamento seguinte;
  - (c) backup diário mais leve: snapshot, checksum e `quick_check`, com a restauração completa de teste noutra cadência (por exemplo, semanal).
  - **Recomendação do executor:** (b), mais as otimizações técnicas que não mudam a prova (contar uma vez por banco e gravar o snapshot no disco local antes de copiar). O fechamento fica independente do backup, e cada um tem o próprio limite de tempo.
- **Independentes:** `fila.py independentes F4-5` devolve lista vazia. A linha do F4-5 cita um caminho fora do repositório (`/mnt/e/...`), que o script não sabe comparar, e por precaução ele não libera nenhum item. Pela política (Item bloqueado), o loop para aqui. O F4-6 e o F4-4 esperam a decisão sobre o F4-5 ou a liberação explícita do Marcos.

- **Decisões do Marcos de 09/12/2026 sobre o `[!]`** (em `decisoes-fase4.md`): opção (2) com (3), com tarefa própria às 10h00, backup diário leve, restauração completa aos domingos, retenção de 3 e falha como Bloqueio. O F4-5 foi reaberto com esse desenho, e o F4-6, o F4-4 e o F4-7 foram liberados. As escolhas técnicas do executor estão registradas na mesma seção das decisões.

## F4-5 · feat · Backup verificável após fechamento — claude-code, 09/12/2026

- **Desenho do Marcos de 09/12/2026:** tarefa própria às 10h00, backup diário leve, restauração completa aos domingos, retenção de 3 e falha como Bloqueio. As escolhas técnicas estão em `decisoes-fase4.md`.
- **`sentinela/data/store/backup.py`:** peças novas:
  - `instantaneo`: snapshot pela API de backup, sem contagens, com as guardas de origem e destino;
  - `integridade`: `PRAGMA quick_check`, com o erro do SQLite como texto num banco ilegível;
  - `esquema`;
  - `copiar_arquivo`: cópia sem sobrescrever, que devolve o SHA-256 lido e apaga o destino na falha;
  - `sha256`.
  - O backup manual (`main`) não mudou.
- **`sentinela/services/backup_diario.py`, novo,** `executar(banco, raiz, estados, agora)`:
  - com o fechamento de D diferente de `concluido`, grava `nao_executado` com aviso, sem backup;
  - o dia já `concluido` não se repete;
  - grava `iniciado` antes de começar;
  - apaga as pastas incompletas anteriores (marcador `.em_andamento`);
  - faz o snapshot na pasta local (`--local`, padrão `~/.cache/sentinela-backup`, nunca o `/tmp`; revisão 2, abaixo), com `quick_check`, esquema e contagens;
  - copia para `<raiz>/diario/<carimbo>/`, com o SHA-256 lido e relido;
  - aos domingos (ou com `restauracao_completa`), restaura a cópia num banco novo local e confere integridade, esquema e contagens;
  - grava o manifesto por último e aplica a retenção de 3, só em pastas com manifesto do backup diário;
  - na falha, grava `falhou` com o motivo e sai com 2.
  - O estado de D fica em `<saida>/backup/<D>.json`; um arquivo ilegível conta como falha.
- **`fechamento.backup_anterior`:** no fechamento de D, olha o backup do último dia `concluido` antes de D:
  - `falhou` ou `iniciado` viram Bloqueio, com a saída 2;
  - o backup ausente vira aviso;
  - só `concluido` não gera ocorrência; o `nao_executado` num dia `concluido` vira aviso (revisão 1, abaixo).
  - O import do `backup_diario` fica dentro da função, para evitar import circular.
- **CLI:** comando `backup` (`--banco`, `--destino`, padrão `/mnt/e/sentinela-backups`, `--saida`, `--local`, padrão `~/.cache/sentinela-backup`, `--restauracao-completa`).
- **Script:** `scripts/backup-wsl.sh`, no molde do `fechamento-wsl.sh` (log por execução em `outputs/backup/logs/`, códigos 0, 2, 3 e 4).
- **Documentação:** «Backup diário» no `docs/operacao.md` e a §1 da ficha atualizada.
- **Testes:**
  - `tests/test_backup_diario.py`, novo, cobre:
    - o aviso sem fechamento;
    - o backup verificado, com manifesto, checksum, contagens e o snapshot local apagado;
    - o domingo e a restauração forçada;
    - restauração divergente, integridade, checksum divergente e retomada no mesmo dia;
    - a idempotência e o estado `iniciado` antes da cópia;
    - a retenção, que poupa backups manuais e pastas alheias, e a limpeza de incompletas;
    - o estado ilegível;
    - o `backup_anterior` no fechamento e o fechamento que sai com Bloqueio;
    - a CLI e o script.
  - `tests/test_store_backup.py` cobre as peças novas, inclusive o destino apagado na falha e o banco corrompido.
  - Em `tests/test_fechamento.py`:
    - dois testes de cadência passaram a ignorar o aviso de backup, que é novo;
    - o `test_comando_de_fechamento_no_banco_vazio` ainda fixava 09h00 como fim da janela. Ele falhou às 09h03, na mutação, porque o F4-3d deixou passar: o gate rodou às 08h. Agora usa `dentro_da_janela`.
- **Mutação** (`outputs/F4-5/`, isolada, `--max-children 2`; `backup_diario.*`, as peças novas do `backup.py` e `fechamento.x_backup_anterior*`):
  - **1ª rodada:** 429/488 = 87,9%. Ela mostrou três lacunas: o estado `falhou` gravado não era conferido, nem as chaves `dia`, `inicio`, `fim` e `pasta`, nem o manifesto que é JSON mas não é objeto. As asserções foram acrescentadas.
  - **2ª rodada:** falhou na coleta pelo teste da janela fixa.
  - **3ª rodada:** **448/488 = 91,8%**. Os 40 sobreviventes são equivalentes: caixa do SQL, `encoding` UTF-8, indentação e escape do JSON, prefixo da pasta temporária, tamanho do bloco de leitura, `missing_ok` com destino sempre criado.
- **Desvio:** entre a 2ª e a 3ª rodada, o executor apagou com `rm -f` o `mutants/mutmut-stats.json`, arquivo não rastreado gerado pela rodada que falhou, contra a regra de nunca apagar não rastreados. O arquivo é recriado pelo mutmut a cada rodada; o procedimento correto é renomeá-lo, como nas outras rodadas.
- **Medição real** (`outputs/F4-5/`, `python -m sentinela.cli backup --restauracao-completa` no banco real, D = 09/12 com o fechamento `concluido`, `/usr/bin/time -v`):
  - código 0, **1:44:31** de duração, pico de memória de 124 MB;
  - cópia de 33.439.117.312 bytes em `/mnt/e/sentinela-backups/diario/20261209T113951256880Z/`, com manifesto;
  - restauração completa igual (integridade `ok`, esquema e contagens iguais);
  - a cópia ficou pronta em cerca de 25 min; o resto foi a releitura do SHA-256 e a restauração.
  - Rodou junto com a mutação. O estado de 09/12 ficou em `outputs/backup/2026-12-09.json`.
- **Limite da tarefa:** 4 h (`docs/operacao.md`), mais de duas vezes o pior caso. O comando `Register-ScheduledTask` foi mostrado ao Marcos; o registro espera a autorização dele.
- **Gate** (`gate.py --item F4-5`): 6314 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual (6ad8308191a7c971…). O aviso «fora da linha do item» vem de `tests/test_fechamento.py`: o filtro do aviso de backup nos dois testes de cadência e o teste da janela fixa.
- **Revisão 1 (NÃO PODE COMMITAR), corrigida:**
  - **Bloqueio que se repetia para sempre:**
    - um backup que falhava virava Bloqueio no fechamento seguinte, o Bloqueio deixava D `concluido_com_falhas`, o backup de D não rodava e o fechamento de D+1 voltava ao mesmo backup que falhou;
    - agora o Bloqueio do backup é visível (digest e saída 2), mas não tira D de `concluido`;
    - o teste `test_backup_falho_bloqueia_sem_tirar_o_fechamento_de_concluido` falhou antes (`outputs/F4-5/vermelho-revisao-1.txt`).
  - **Dia `concluido` sem backup e sem aviso:**
    - o backup dispensado às 10h00 (`nao_executado`) num dia que depois ficou `concluido` não gerava ocorrência; agora gera aviso;
    - o teste falhou antes; a parametrização antiga que aceitava `nao_executado` codificava o problema e saiu.
  - **Pontos médios:**
    - trava `fcntl` em `outputs/backup/.trava` contra a tarefa e uma execução manual ao mesmo tempo: o segundo backup sai com 3 sem tocar em nada, com teste;
    - o `docs/operacao.md` declara o disco local (cerca de 33 GB, e 67 GB aos domingos) e o limite da releitura do SHA-256 pelo drvfs (pode vir do cache do Windows);
    - o teste da CLI com restauração não depende mais da virada do dia;
    - o comentário do teste da janela foi corrigido.
  - A correção do teste da janela, resíduo do F4-3d, fica neste commit, declarada acima. Separá-la exigiria stage parcial de `tests/test_fechamento.py`, que o ambiente não oferece (sem `git add -p`).

- **Mutação depois da revisão 1** (4ª rodada, mesma seleção mais `_executar_travado`): **504/544 = 92,6%**. Os 40 sobreviventes são os equivalentes já listados.
- **Gate depois da revisão 1:** 6316 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual.
- **Revisão 2 (NÃO PODE COMMITAR), corrigida:**
  - **Snapshot no `/tmp`, crítico:**
    - o diretório temporário seguia o `TMPDIR`, que só o script definia; rodado à mão pela CLI, o snapshot de 33 GB iria para o `/tmp` (tmpfs, DD-46);
    - agora `executar` recebe `local`, a CLI tem `--local` com padrão `~/.cache/sentinela-backup`, e uma pasta local dentro do `/tmp` faz o backup falhar sem copiar nada;
    - testes: a recusa do `/tmp`, o snapshot na pasta local e o padrão da CLI.
  - **Diário contraditório, crítico:** o tópico do `backup_anterior` foi corrigido.
  - **Pontos médios:**
    - as escolhas «Bloqueio do backup não tira D de `concluido`», «`nao_executado` em dia `concluido` vira aviso» e «saída 3» foram para o `decisoes-fase4.md`, para confirmação no checkpoint;
    - o Bloqueio que se repete até haver um dia `concluido` ficou documentado e testado (`test_bloqueio_se_repete_ate_haver_dia_concluido`);
    - o aviso sem backup agora roda sob a trava e depois da guarda do dia já concluído: um backup verificado nunca é sobrescrito (teste);
    - banco ilegível vira estado `falhou` com «banco ilegível», sem traceback (teste); a tabela ausente continua dando «sem registro».
  - **Pontos menores:**
    - a pasta vazia com nome de carimbo (queda antes do marcador) é limpa, e a pasta alheia fica (teste);
    - o script repassa o código 3 (teste);
    - a ficha §1 cita o dispensado às 10h00;
    - o `fcntl` prende o módulo ao Linux, como o resto da operação (WSL e CI ubuntu): fica registrado.

- **Mutação depois da revisão 2** (5ª rodada): **590/604 = 97,7%**; sobreviventes equivalentes.
- **Gate depois da revisão 2:** a primeira tentativa falhou em `test_pasta_local_no_tmp_e_recusada`: um mutante da 5ª rodada criou a pasta vazia `/tmp/sentinela-teste-nao-criar`, e o teste dependia de ela não existir. O teste passou a usar nome único e a falhar se algo for copiado; a pasta vazia, criada pelo próprio mutante, saiu com `rmdir`. Segunda tentativa: 6323 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual.
- **Revisão 3 (NÃO PODE COMMITAR) → `[!]`** (terceira reprovação; o loop para):
  - **Crítico:** a guarda que recusa o `/tmp` acerta o `tmp_path` dos próprios testes no CI (`ubuntu-latest`, sem `--basetemp` nem `TMPDIR`; o `conftest` só muda o `basetemp` no Windows). Os testes que esperam backup `concluido` recebem `falhou`. O gate local passou porque o executor roda com `--basetemp` em `~/.cache`. Correção proposta pela revisão: a raiz proibida vira constante do módulo, apontada por fixture para uma subpasta do `tmp_path`.
  - **Médios:**
    - o ramo «tabela ausente» de `_estado_do_fechamento` não tem teste, e os mutantes dele sobrevivem: «sobreviventes equivalentes» está errado para eles;
    - em `backup_anterior`, um estado JSON válido e desconhecido (`{}`, `{"estado": "xyz"}`) não gera ocorrência; a lógica deveria ser: só `concluido` passa, `nao_executado` avisa, o resto bloqueia;
    - `copiar_arquivo` apaga um destino preexistente quando a falha é na origem;
    - a restauração de teste abre a cópia verificada do `/mnt/e` em leitura e escrita (pode criar `-wal`/`-shm` ao lado);
    - a trava fica em `<saida>/backup/` e não cobre o destino: execuções com `--saida` diferentes, ou rodadas fora da raiz, não se excluem.
  - **Menores:** comentário do `TMPDIR` no script e tópicos do script e da CLI no diário desatualizados.
  - **Trabalho guardado:** `stash@{0}` («wip F4-5 claude-code (3 revisões reprovadas)») e `outputs/F4-5.patch`. A tarefa `\Sentinela\Backup diario` não foi registrada.
  - **Efeito colateral já no ar:** a medição real deixou um backup verificado em `/mnt/e/sentinela-backups/diario/20261209T113951256880Z/` e o estado em `outputs/backup/2026-12-09.json`; nenhum código commitado lê esse estado.
  - O `stash@{1}` (wip F4-3) já foi aplicado e commitado no `4616cb9`; pode ser descartado pelo Marcos.

## F4-5 · 4ª rodada (decisões do Marcos de 09/12/2026, manhã) — claude-code, 09/12/2026

- **Decisões registradas** em `decisoes-fase4.md`:
  - 4ª rodada limitada aos achados (a) a (f) da revisão 3;
  - desenho confirmado;
  - destino do `stash@{1}`;
  - F4-6, F4-4 e F4-7 liberados depois do registro da tarefa.
- **`stash@{1}` (wip F4-3) descartado:**
  - a parte rastreada (`tests/test_fechamento.py`, 102 linhas) e a não rastreada (`docs/operacao.md`, `scripts/fechamento-wsl.sh`) estão no `4616cb9`;
  - os sete testes do script estão lá pelo nome;
  - as diferenças são só revisões posteriores do mesmo conteúdo: código 4 de infraestrutura, `touch` do log e o texto «não provado» da recuperação;
  - descartado com `git stash drop`; o antigo `stash@{2}` (F3-2a-fix, da Fase 3) não foi tocado.
- **`stash@{0}` aplicado.** O conflito no diário e na fila foi resolvido com as versões do HEAD, que já traziam o registro do `[!]`.
- **Vermelho antes** (`outputs/F4-5/vermelho-revisao-3.txt`): 9 testes:
  - (a) `test_pasta_proibida_padrao_e_o_tmp` e `test_pasta_local_na_pasta_proibida_e_recusada`;
  - (c) `test_estado_de_backup_desconhecido_bloqueia`, com 3 casos;
  - (e) `test_restauracao_abre_a_copia_so_para_leitura` e `test_instantaneo_somente_leitura_nao_escreve_ao_lado_da_origem`;
  - (f) `test_trava_cobre_o_destino`;
  - (d) `test_copiar_arquivo_nao_apaga_destino_preexistente_se_a_origem_falha`.

  Dois testes novos já passavam, porque cobrem comportamento correto ainda sem teste: (b) `test_banco_sem_tabela_do_fechamento_avisa_sem_registro` e `test_copiar_arquivo_apaga_o_destino_que_criou_se_a_leitura_falha`.
- **Correções:**
  - (a) `backup_diario.PASTA_PROIBIDA` (padrão `PASTA_PROIBIDA_PADRAO = /tmp`); um fixture autouse do `tests/test_backup_diario.py` a aponta para `tmp_path/proibida`. No CI, o `tmp_path` no `/tmp` deixa de ser recusado; em produção a guarda segue no `/tmp`.
  - (c) `fechamento.backup_anterior`: só `concluido` passa, `nao_executado` avisa, `falhou` e `iniciado` bloqueiam como antes, e qualquer outro estado vira Bloqueio «em estado desconhecido».
  - (d) `backup.copiar_arquivo` abre a origem antes de criar o destino e só apaga o destino que ela mesma criou.
  - (e) `backup.instantaneo(..., somente_leitura=True)` abre a origem com `mode=ro&immutable=1`; a restauração de teste usa esse modo sobre a cópia do `/mnt/e`. O teste prova com a pasta e o arquivo sem permissão de escrita.
  - (f) segunda trava em `<destino>/diario/.trava`; as duas são tomadas antes de tudo, e qualquer uma ocupada sai com 3.
  - Menores: o comentário do `TMPDIR` no script e os tópicos «CLI» e «Script» acima foram atualizados.

- **Mutação** (6ª rodada, isolada, `--max-children 2`): 594/647. Sete sobreviventes eram reais: o `tipo` da ocorrência de estado desconhecido e o `parents=True` da pasta local. Os testes ganharam a asserção da ocorrência inteira e `test_pasta_local_aninhada_e_criada`, e a reexecução só desses sete os matou (`outputs/F4-5/mutacao-alvos.txt`): **601/647 = 92,9%**. Os 46 restantes são equivalentes: caixa do SQL, codificação e formato do JSON, prefixo da pasta temporária, tamanho do bloco de leitura, `missing_ok` num destino que sempre existe.
- **Gate:** 6334 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual. A primeira tentativa falhou só no `--check` (linha em branco no fim do `decisoes-fase4.md`), corrigido. O cenário do CI (o `tmp_path` no `/tmp`) não foi reproduzido aqui, porque a regra proíbe rodar o pytest no `/tmp`: a prova é o fixture autouse, que tira a guarda real do caminho dos testes, e o teste que fixa o padrão em `/tmp`.
- **Revisão da 4ª rodada (NÃO PODE COMMITAR):** bloqueador criado pela própria correção (f), dentro do escopo:
  - **Problema:** o `mkdir` do destino, o `open` e o `flock` da trava do destino rodavam fora da proteção. Disco E ausente ou trava sem suporte saíam com traceback e código 1, sem estado gravado, e o fechamento seguinte só avisava.
  - **Correção:**
    - a trava local de `estados` é tomada primeiro;
    - criar o destino e travá-lo convertem `OSError` em `falhou` com nível Bloqueio («destino indisponível: …»), sob a trava local;
    - `BlockingIOError` continua dando 3.
  - **Testes:** `test_destino_indisponivel_falha_com_estado` (`mkdir` e `flock`) falhou antes (`outputs/F4-5/vermelho-revisao-4.txt`).
  - **Médios corrigidos de passagem, por serem baratos:**
    - o fixture sem a guarda `hasattr`, que deixava de agir sem aviso se a constante fosse renomeada;
    - o teste da CLI com `--local` no `tmp_path`, que antes escrevia no `~/.cache` real.
  - **Prova real no drvfs:**
    - `python -m sentinela.cli backup` às 11h32 tomou as duas travas e devolveu o backup `concluido` de 09/12 sem copiar (código 0, `outputs/F4-5/trava-drvfs.*`);
    - um segundo processo foi bloqueado na trava de `/mnt/e/sentinela-backups/diario/.trava` (`outputs/F4-5/trava-drvfs-exclusao.txt`).
  - **Médios para as pendências** (não reabrem):
    - com saída 3, o `.trava` e a pasta `diario/` podem ser criados, então «sem tocar em nada» quer dizer sem estado nem cópia;
    - um `/mnt/e` existente sem o disco montado gravaria a cópia no vhdx do WSL; falta conferir o ponto de montagem.

- **Mutação depois da correção** (7ª rodada): 626/674. Os dois sobreviventes reais, o nome do tipo do erro no motivo «destino indisponível», morreram com a asserção exata (`outputs/F4-5/mutacao-alvos-2.txt`): **628/674 = 93,2%**; os demais são equivalentes, já listados.
- **Gate depois da correção:** 6336 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual.
- **Revisão seguinte (NÃO PODE COMMITAR):** nova regressão da correção, dentro do escopo:
  - **Problema:** com o disco E ausente, uma nova execução gravava `falhou` por cima do backup `concluido` do dia. A guarda do dia verificado só rodava depois do destino.
  - **Correção:** `_preliminar`, sob a trava local e antes de tocar no destino, devolve o dia já verificado, falha com o banco ilegível e grava `nao_executado` com o fechamento não concluído; só depois o destino é criado e travado.
  - **Efeito:** resolve também o médio, em que o disco ausente num dia sem fechamento `concluido` virava Bloqueio em vez de aviso.
  - **Testes:** `test_destino_indisponivel_nao_sobrescreve_backup_concluido` e `test_destino_indisponivel_sem_fechamento_concluido_so_avisa` falharam antes (`outputs/F4-5/vermelho-revisao-5.txt`).
  - **Médio 2, registrado:** um `OSError` que não seja `BlockingIOError` na trava local (disco do WSL) sai com traceback e código 1, porque não há onde gravar o estado.

- **Mutação** (8ª rodada): **640/686 = 93,3%**, sem sobrevivente em `executar` nem em `_preliminar`; os 46 restantes são os equivalentes já listados.
- **Gate:** 6338 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual.

## F4-5 · registro da tarefa de backup — claude-code, 09/12/2026

- **Autorização do Marcos (09/12/2026):** registrar exatamente como mostrado (`\Sentinela\Backup diario`, diário às 10h00, `Interactive`, limite de 4 h), conferir, documentar como desativar e remover, descartar o `stash@{0}` depois de conferir, levar as ressalvas médias e o caso do PC ligado depois das 10h00 às pendências, e seguir com F4-6, F4-4 e F4-7.
- **`stash@{0}` (wip F4-5) descartado:**
  - conferido linha a linha contra o `c5a4d2c`;
  - as únicas linhas do stash que não aparecem literalmente no commit são as versões que a 4ª rodada reescreveu de propósito: `instantaneo` sem `somente_leitura`, `copiar_arquivo` antigo, trava única, `/tmp` fixo, teste antigo do `/tmp`, tópicos «CLI» e «Script» do diário e frases da operação;
  - nada se perdeu. O `stash@{0}` atual é o `wip F3-2a-fix` da Fase 3, não tocado.
- **Registro:** `outputs/F4-5/registrar.ps1`, pelo `powershell.exe -File` a partir de `/mnt/c`.
- **Conferência** (`outputs/F4-5/conferir.ps1`, saída em `outputs/F4-5/tarefa-registrada.txt`):
  - `Get-ScheduledTask`:
    - estado `Ready`, `wsl.exe` com `-d Ubuntu -u marcos -- …/scripts/backup-wsl.sh`;
    - gatilho diário a partir de 09/12/2026 às 10h00;
    - `StartWhenAvailable` verdadeiro, `IgnoreNew`, `PT4H`, `Interactive`.
  - `Get-ScheduledTaskInfo`: próxima execução em 10/12/2026 às 10h00, `LastTaskResult` 267011 (ainda não rodou), nenhuma execução perdida.
  - As duas tarefas em `\Sentinela\` estão `Ready`.
- **`docs/operacao.md`:** registro e conferência, comandos de conferir, rodar à mão, desativar e reativar (`Disable-ScheduledTask`/`Enable-ScheduledTask`) e remover (`Unregister-ScheduledTask`) da tarefa de backup, e o caso do PC ligado depois das 10h00.
- **Pendências:** as quatro ressalvas médias da revisão que aprovou o `c5a4d2c`, inclusive o `OSError` da trava local, que o diário dava como registrado, e o caso do PC ligado depois das 10h00.

## F4-4 · feat · Rastreabilidade v1 do universo — claude-code, 09/12/2026

- **`resultados.historico_do_fechamento(conn, ate)`:**
  - devolve todos os registros dos fechamentos até D, originais e recálculos, em ordem de ticker, lente, dia, versão e gravação;
  - lê só linhas com `execucao_id` do fechamento: análises avulsas e backtest ficam de fora;
  - `ate` precisa ser um `date`.
- **`rastreabilidade`, relatório do universo:**
  - `construir_universo`, `renderizar_universo` e `gravar_universo` (`outputs/rastreabilidade/universo-<D>.html`);
  - funções puras sobre os registros: nenhum motor é chamado e nada é recalculado.
  - **Por ativo e por registro:** dia (`as_of` = D, marcado quando retroativo), lente, versão, tipo (original ou recálculo), valor e distância ao preço ou o motivo da abstenção, fonte e data do preço (ou o motivo sem data), hash curto e `execucao_id`.
  - **Resumo:** ativos, registros, calculados, abstenções, recálculos, dias e lentes.
  - **Sem agregado:** nenhuma nota, valor ou rótulo agregado; aviso de revisão metodológica; autoescape do Jinja.
- **Motivo próprio do P/VP:**
  - o fechamento passa a gravar `raw["vp_fii"]` (competência, idade, VP por cota e `abstencao_pvp`, do F4-10) na proveniência de cada lente do ativo;
  - a proveniência não entra no hash, então a idempotência e as divergências do F4-2 não mudam;
  - o relatório mostra, por dia, a competência, o VP e o motivo (ou «P/VP com VP provado»);
  - FII sem esse registro (os fechamentos de 08/12 e 09/12, anteriores a esta mudança) aparece como «P/VP do FII não registrado neste fechamento». O `fechamento.py` fica fora da linha do item: é a única forma de o relatório mostrar o P/VP sem recalcular.
- **Par e data da abertura individual:**
  - mostrados quando o resultado gravado traz `janela.abertura` com `par` e `data_saldo`;
  - com perímetro individual sem essa evidência, a linha declara que o produtor não registra a evidência (`backtest.md` §13, junta D16);
  - hoje nenhum registro do banco tem perímetro individual nem a evidência: expor o par e a data no produtor (`cvm_provider`) é trabalho do D16, fora deste item.
- **CLI:**
  - `relatorio` ligado, com `--banco`, `--ate` (padrão: hoje em São Paulo) e `--saida`;
  - abre o banco só para leitura (`mode=ro`); sem banco, sai com 1;
  - o ramo «indisponível: integração ainda pendente» ficou sem comando e saiu;
  - os dois testes que fixavam esse estado (`tests/test_cli.py`) passaram a provar o caso sem banco, e o teste da ajuda passou a ter a descrição nova.
- **Testes em `tests/test_rastreabilidade.py`:**
  - o fechamento grava o P/VP na proveniência;
  - o histórico traz originais e recálculos até D, só do fechamento;
  - o contexto completo: linhas, fonte sem data, retroativo, recálculo, P/VP abstido, provado e não registrado;
  - a abertura provada, sem prova e consolidada;
  - o escape do HTML e o universo vazio;
  - o comando `relatorio` com os motores proibidos e o arquivo do banco igual byte a byte depois da leitura.
- **Execução real** (banco do projeto, leitura): `relatorio --ate 2026-12-09`:
  - 758 ativos e 5173 registros (365 calculados, 4808 abstenções, 19 recálculos), dias 08/12 e 09/12, 6 lentes;
  - 0,66 s, 146 MB de pico, HTML de 2,1 MB em `outputs/`.
- **Mutação** (`outputs/F4-4/`, isolada, `--max-children 2`; as funções novas, `cli._relatorio`, `cli.main` e `fechamento.analisar_e_gravar`):
  - **1ª rodada: 707/845 = 83,7%.** Sobreviventes reais:
    - a troca entre calculados e abstenções, porque o cenário tinha 3 de cada; o cenário passou a ter 3 e 4;
    - os textos padrão sem fonte, sem data ou sem competência, a unidade e a distância ausentes, a janela que não é objeto, a regravação do arquivo do mesmo dia, o `--ate` e o banco padrão da CLI e a mensagem do `TypeError`.

    Duas condições redundantes de `construir_universo` saíram: o dia vinha de `proveniencia["fechamento"]`, e passou a ser o `as_of`, que já é D; havia ainda um `vp_fii is None` redundante.
  - **2ª rodada: 729/836.** O mutante «`--ate` ignorado» sobrevivia só porque o teste usava `--ate` igual a hoje; ganhou uma execução com `--ate 2026-12-08` e morreu na reexecução isolada (`outputs/F4-4/mutacao-alvos.txt`).
  - **Placar final: 730/836 = 87,3%.** Sem o `main` da CLI: 512/536 = 95,5%. Os 82 sobreviventes do `main` são textos de ajuda do argparse, na maior parte anteriores ao item.
  - **Restantes equivalentes:**
    - caixa do SQL;
    - `ensure_ascii` e `encoding` sobre textos ASCII ou num sistema UTF-8;
    - `datetime.now(None)` numa máquina já no fuso -03;
    - seis mutantes de `analisar_e_gravar` (contagens de falha), anteriores ao item e já aceitos no F4-2.
- **Gate** (`gate.py --item F4-4`): 6348 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual. A primeira tentativa falhou só no `--check` (linha em branco no fim do diário). Fora da linha do item: `sentinela/cli.py` (ligar o `relatorio`, pedido no próprio aceite), `sentinela/services/fechamento.py` (o P/VP na proveniência) e `tests/test_cli.py` (o estado «indisponível» que saiu).
- **Revisão:** PODE COMMITAR (commit do item). As sete ressalvas médias foram para `pendencias.md`. A primeira delas: o `vp_fii` de uma reexecução de D com lente igual é descartado (`IGUAL`), porque a proveniência fica fora do hash; isso mantém a idempotência do F4-2 e o relatório mostra o P/VP da primeira execução.

## F4-6 · test · Contratos essenciais dos provedores — 09/12/2026 — claude-code

- **Respostas públicas gravadas** (coleta em 09/12/2026 às 14h16 de Brasília; brutos e cabeçalhos HTTP em `outputs/F4-6/`, fora do git), recortadas no formato das fixtures existentes, com fonte, data de coleta, `sha256_original` e `sha256_membros`:
  - `cotahist_d08122026_petrobras.json`: cabeçalho, PETR3, PETR4 e trailer do COTAHIST diário de 08/12;
  - `bcb_sgs432_2026_12.json` e `bcb_sgs12_2026_12.json`: as respostas inteiras de 01/10 a 09/12;
  - `cvm_cad_cia_aberta_2026_12.json`: cabeçalho e as linhas da Petrobras e da Ambev;
  - `fre_2026_petrobras.json`: o índice de entregas (14 linhas da Petrobras) e uma seção que a carga ignora.
- **Contratos novos** em `tests/test_contratos_provedores.py`, pelos produtores reais e valores lidos à mão no arquivo:
  - COTAHIST diário pela `ler_zip` e pela carga `carregar` (o leiaute do diário é o do mensal, BUG-4-69); registro truncado recusado com motivo; arquivo sem registro aceito sem linha (só a cobertura de preços do fechamento o denuncia, anotado na docstring); ZIP vazio;
  - Ibovespa pela `b3_indices.ler` (fixture existente dos benchmarks), com ano vazio e três estruturas inválidas;
  - SGS 432 e 12 pela `ler_sgs` e o CDI pela `gravar_cdi` do fechamento, com lista vazia e quatro respostas inválidas;
  - cadastro pelo leitor da produção (`fontes._ler_csv`, latin-1) e pela `montagem` (CD_CVM, nome, setor e controle), e coluna ausente; o recorte guarda só as 17 primeiras colunas, sem endereço nem contatos do responsável;
  - FRE 2026 pela `carga_cvm`, com o índice e a seção ignorada, e um ZIP sem índice.
  - Tesouro, IPCA (IBGE), ANBIMA, Focus, DFP, ITR, FCA, Informe de FII e o COTAHIST mensal já tinham contrato e foram reusados.
- **Constatação:** o ZIP do FRE de 2026 não traz mais a seção 3.1 (`informacao_financeira`); no banco ela vai de 2011 a 2021. Não afeta nada hoje: a regra do F4-D12 só a lê de 2010 a 2019. A fixture guarda a lista dos 36 membros do ZIP original, e o contrato confere que nenhum é a seção 3.1.
- **Publicação conferida** (ficha do fechamento, nova §2.1; a tabela da §2 deixa de dizer «a conferir»):
  - o COTAHIST do pregão anterior sai às 20h25 do próprio dia; o de D ainda dava 404 às 14h16;
  - o cadastro da CVM é regravado de madrugada (01h19); DFP, ITR, FCA e FRE de 2026 foram alterados pela última vez no domingo 06/12, e o Informe de FII no sábado 05/12;
  - o CSV do Tesouro é regravado às 07h21 com a data-base do dia útil anterior: às 06h00 traz dois dias úteis antes, atraso 1 dentro da tolerância 1;
  - Ibovespa: às 14h32 de 09/12 o último fechamento era 08/12, e a coleta do fechamento às 00h05 de 09/12 já o tinha gravado (coluna `coleta` de `benchmarks`);
  - CDI: às 14h16 de 09/12 o último dado era 08/12; com as observações de 08/12 (12h57 → 04/12; 16h → 07/12), a publicação cai depois das 12h57 e até as 14h16. Às 06h00 o atraso é de 1 dia útil, dentro da tolerância de 2; nenhum ajuste proposto;
  - a meta Selic de 09/12 já estava publicada no próprio dia.
  - Limite: uma consulta só, num dia; os horários vêm do `Last-Modified` ou da última data da série. Proventos B3, ANBIMA, Focus e IPCA/agenda do IBGE não foram consultados e seguem «a conferir» na ficha. Tesouro e CDI aparecem como `atrasada` em todo fechamento das 06h00, dentro da tolerância: estado esperado.
- **Mutação** (`outputs/F4-6/`, isolada com `setsid`, `--max-children 2`, 5 min 16 s, 467 MB): `parsear_linha`, `data_de_geracao`, `b3_indices.ler`, `ler_sgs`, `_linhas_oficiais`, `cd_cvm_por_cnpj`, `atributos_por_cnpj` e `_carregar_fre`: **350/361 = 97,0%**. Os 11 sobreviventes são de código anterior ao item.
  - **2ª rodada** (depois da revisão 1), as funções que os contratos novos também exercitam: `registro_bruto` e `carregar` do COTAHIST, `gravar_cdi` e `MacroProvider.serie_sgs`: **296/327 = 90,5%** (8 min 31 s, 790 MB). Os 31 sobreviventes ficam em `carregar` (17) e `gravar_cdi` (14), código anterior ao item.
- **Gate** (`gate.py --item F4-6`): 6360 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual. A primeira tentativa falhou só no `--check` (linha em branco no fim do diário). Fora da linha do item: `docs/metodologia/fechamento.md`, porque a ficha mandava conferir a publicação no F4-6 e a decisão de 08/12 à tarde pedia o horário do CDI.
- **Revisão 1: NÃO PODE COMMITAR.** Crítico: a ficha dava como conferidas todas as fontes da §2, e a §3 tinha perdido o Ibovespa sem registro. Correções:
  - a ficha restringe a conferência às fontes da §2.1; o Ibovespa foi conferido (consulta às 14h32 e coleta do banco às 00h05) e volta à §3; as demais seguem «a conferir»;
  - médios: cadastro pelo leitor real; ausência da seção 3.1 provada pela lista de membros do original; proveniência do CDI conferida (URL da janela, coleta e hash); `cargas_cotahist` asserido para o arquivo sem registro, com a limitação em `pendencias.md`; mutação estendida às funções exercitadas; bancos de teste em pasta própria e conexões fechadas;
  - menores: sem contatos no recorte do cadastro; limite inferior do CDI «depois das 12h57»; a §2.1 diz quais observações não têm resposta gravada; `atrasada` esperado do Tesouro e do CDI registrado. O `arquivo_original` das fixtures do SGS («dataFinal=09/12/2026») ficou: é o fim da URL, como o teste paramétrico exige.

## F4-7 · feat · Risco descritivo da carteira — 09/12/2026 — claude-code

- **`sentinela/services/risco.py`** (ficha `docs/metodologia/risco.md`, aprovada em 07/12):
  - **Concentração** por ativo, classe, setor e grupo (emissor pelo mesmo CNPJ), com os limites 15/70/35/25% e alerta só estritamente acima. Lotes do mesmo ativo são somados, e lotes com corte divergente abstêm. Abstém sem denominador completo: cotação ausente, de outro pregão ou não representável. Categorias «não demonstradas» têm peso e nunca alertam. Instrumentos fora de ações, units e FIIs ficam fora do denominador, com motivo. A unit entra como instrumento, sem somar componentes.
  - **Séries:** volatilidade (`ddof=1` × √252, ≥ 504 retornos), drawdown (janela contínua do primeiro ao último retorno válido, ≥ 504, lacuna interna abstém), correlação de Pearson (≥ 504 pares, variância positiva), série hipotética da carteira com os pesos de D só nos pregões todos cobertos (sem renormalizar), cobertura e intervalo em cada quadro.
  - **Juros:** retorno semanal no último pregão de cada semana, sem atravessar lacuna; Δ da taxa NTN-B média da cesta da ficha 1.1 observada no próprio pregão, com a mesma cesta nos dois pontos; MQO com intercepto e o Ibovespa semanal como controle; ≤ 156 e ≥ 104 semanas; abstém sem variância da taxa ou com posto incompleto; coeficiente em pp por +1 pp, com N, R² e o aviso de associação descritiva.
  - **Leitura do banco:** pregões encerrados antes de D; `carteira_real`; preço do pregão do corte; identidade do índice em D (`universo.indice_em`); Ibovespa de `benchmarks`; taxa do `series_macro` pela mesma leitura do `registro_do_banco` (BUG-3-23); retorno total pela regra do backtest (`BacktestPIT._retornos`, sem reimplementação).
- **Digest e fechamento:**
  - `digest.secao_de_risco` grava o quadro de D em `<saida>/risco/<D>.json` e leva ao digest só os alertas de concentração, os eventos E6 de D e o motivo de indisponibilidade. O E6 sai do histórico dos quadros até D: quadro abstido suspende o alerta, categoria ausente num quadro válido pesa zero, e reexecutar o mesmo D substitui o quadro do dia, sem duplicar evento.
  - `fechamento.executar(risco=...)` chama o quadro de D. Uma falha da leitura vira motivo no digest; uma falha de escrita vira bloqueio «saída ilegível».
  - O marcador `RISCO_PENDENTE` virou `RISCO_NAO_AVALIADO`. Dois asserts de `tests/test_fechamento.py` que esperavam o texto antigo foram ajustados.
- **CLI:**
  - o `fechamento` passa a concentração da carteira do banco;
  - o novo comando `risco` (só leitura, `mode=ro`) grava o relatório completo em `outputs/risco/relatorio-<D>.json`.
- **Leituras do executor, a confirmar pelo Marcos:**
  - **FII:** volatilidade, drawdown, correlação e juros de FII abstêm. O banco não tem nenhum evento de cota de FII (a carga ficou para a Fase 5 pela decisão de 07/12/2026), então a «base de cotas comparável» da ficha não tem prova. A carteira com FII abstém a série da carteira, sem renormalizar.
  - **IFIX:** sem série integrada, a comparação de FII com benchmark e a sensibilidade da carteira mista abstêm com motivo.
  - **Fechamento:** leva só a concentração. O retorno total custa de 1 a 4 min por ativo, e as métricas de série ficam no comando local.
  - **Carteira:** a `carteira_real` do banco único está vazia hoje; o digest diz «carteira sem posição registrada no banco».
- **Execução real** (só leitura, carteira sintética de três ações e um FII públicos, `outputs/F4-7/`):
  - 756 pregões (28/11/2023 a 08/12/2026), 263 s e 2,2 GB;
  - o drawdown de uma das ações abstém por 4 dias com «natureza de provento não prevista na ficha» (regra do backtest);
  - uma correlação entre duas ações de 0,10, conferida contra o retorno de preço direto do banco (0,086): vem dos dados.
- **Mutação** (`outputs/F4-7/`, isolada, `--max-children 2`; todas as funções de `risco.py`, `digest.secao_de_risco`, `_quadros_ate`, `_linhas_de_risco`, `montar` e `cli._risco`; o `fechamento.executar` e o `cli.main` não entraram, por serem anteriores e longos):
  - **1ª rodada: 1143/1447 = 79,0%**, abaixo do mínimo. Sobreviventes: asserts parciais (chaves, motivos e coberturas sem igualdade completa), o `indice_do_banco` sem teste e três condições sem chamador. O cadastro passou a ser lido por `_cadastro()`, comum ao índice e ao backtest. Saíram a guarda `total <= 0` (inalcançável com quantidades e preços positivos), o `indice is not None`, o `get(t, {})` e o `linha[1]` (a CHECK da migração garante fator positivo). Os testes passaram a comparar quadros inteiros.
  - **2ª rodada: 1347/1405 = 95,9%** (5 min, 495 MB). Restam equivalentes: caixa do SQL, `encoding`/`ensure_ascii` sobre texto UTF-8, `zip(strict=...)`, `x + mx` na covariância (soma dos desvios nula), escala do intercepto e `rcond`.
- **Gate** (`gate.py --item F4-7`): 6427 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual. A primeira tentativa falhou só no `--check` (linha em branco no fim do diário). Fora da linha do item: `sentinela/cli.py` e `sentinela/services/fechamento.py` (a integração com o F4-2, dependência do item) e `tests/test_fechamento.py` (os dois asserts do marcador antigo).
- **Revisão 1: NÃO PODE COMMITAR.** Críticos:
  1. **Ativo sem vínculo no índice em D:** saía do denominador como «fora do escopo», contra a ficha §1 (resíduo com peso) e §2. Agora só a classe demonstrada fora do escopo (ETF, BDR) sai; classe ausente fica no denominador como «classe não demonstrada», com peso, e as métricas de série dela abstêm (`MOTIVO_CLASSE`).
  2. **Pendências:** as leituras provisórias não tinham linha em `pendencias.md`. Ganharam sete linhas: FII, setor de FII, só concentração no fechamento, retroativo, ruído do E6 depois de suspensão, calendário e última semana, e as regressões da §5 com o retorno real.

  Médios corrigidos:
  - **Posição vendida:** fica fora com motivo (`MOTIVO_VENDIDA`), sem abster o quadro.
  - **D passado:** como a `carteira_real` não tem histórico datado, abstém (`MOTIVO_RETROATIVO`) no fechamento retroativo e no `risco --ate` passado.
  - **Guarda do total:** a guarda `total <= 0` voltou, com teste de produto que zera.
  - **Posições:** são lidas uma vez só no `avaliar`.
  - **Testes novos:** corte em D (nenhum retorno usa o pregão de D) e a delegação do retorno ao `BacktestPIT._retornos`.

  A lista de ativos da execução real saiu do diário. O motivo do FII cita a decisão de 07/12 (carga dos eventos de cota na Fase 5).
  - **3ª rodada de mutação** (depois da revisão 1): **1376/1450 = 94,9%** (4 min 43 s, 511 MB).
- **Gate da rodada 2** (`gate.py --item F4-7`): 6431 passed, 1 skipped, 1 xfailed; Ruff verde; golden igual.
- **Revisão 2: PODE COMMITAR.** As cinco ressalvas médias foram para `pendencias.md`: o retroativo que regrava um quadro válido, as exceções não previstas do risco no fechamento, o vocabulário de posição vendida, o limite do E6 vindo do primeiro quadro e o bloqueio fora do `incidentes.jsonl`.

### F4-R2-C2 — fix: abstain FII price-to-book when quote date is missing

- **Executor:** codex
- **Status:** sucesso
- **O que foi feito:** com a cotação sem data, o P/VP de FII abstém por base indeterminada. O valor bruto da CVM permanece disponível.
- **Testes:** BUG-4-71 com xfail estrito reproduziu P/VP 0,9 onde a ficha exige abstenção. Após a correção, os 11 testes focados passaram e a suíte registrou 6432 passed, 1 skipped e 1 xfailed. Ruff CI e golden conferidos.
- **Mutação:** rodada isolada da função com `setsid` e 2 filhos. O relatório registrou 2 mutantes mortos entre 54 (3,7%), incluindo a inversão da guarda nova. A baixa detecção dos outros mutantes da função fica como ressalva da rodada.

### F4-R2-C1 — fix: reject incompatible FII monthly report headers

- **Executor:** codex
- **O que foi feito:** Cabeçalho inválido na seção presente do Informe impede recuo de VP, P/VP e DY.
- **Verificações:** Quatro casos vermelhos por ausência de abstenção documental, 98 testes focados verdes após ajuste das fixtures. Mutação isolada da leitura de seção, 18/47 mortos. Golden igual.

### F4-R2-C7 — fix: require the Windows E drive mount before backup

- **Executor:** codex
- **O que foi feito:** Backup para E exige montagem drvfs antes de criar o destino ou copiar.
- **Verificações:** Antes, a simulação de E desmontado retornava 0. Depois, grava falha, não copia e o fechamento seguinte mostra Bloqueio. Mutação isolada da verificação de montagem, 11/40 mortos. Golden igual.

### F4-R2-C3 — fix: publish daily close artifacts before confirming completion

- **Executor:** codex
- **O que foi feito:** Fechamento só confirma estado após publicar incidentes, saúde e digest.
- **Verificações:** Três pontos de falha reproduzidos, com estado final falhou e evidência após a correção. Exceções ordinárias no risco passam a gerar digest com abstenção. Suíte integrada com 6445 passed, 1 skipped e 1 xfailed. Mutação isolada da função executar, 149/498 mortos na rodada anterior ao ajuste do texto de risco. Golden igual.

### F4-R2-G3 — fix: retain backup block until a later verified backup

- **Executor:** codex
- **O que foi feito:** Bloqueio de backup persiste até uma cópia verificada posterior.
- **Verificações:** Os dois casos reproduziram aviso indevido no lugar de Bloqueio e passaram com a correção. Suíte integrada com 6445 passed, 1 skipped e 1 xfailed. Mutação isolada da consulta ao estado anterior, 32/72 mortos. Golden igual.

### F4-R2-C6 — fix: retain verified backups by distinct days

- **Executor:** codex
- **O que foi feito:** Retenção conta dias distintos com cópia presente e SHA-256 conferido.
- **Verificações:** A regressão reproduziu exclusão excessiva. Após a correção, somente o backup do dia mais antigo foi removido. Testes de backup e golden conferidos. Mutação isolada no relatório outputs/r2-rodada-restante-mutmut.txt.

### F4-R2-CLI — fix: reject tracked output directories in the operational CLI

- **Executor:** codex
- **O que foi feito:** A CLI recusa pasta de saída versionável dentro do repositório.
- **Verificações:** Regressão reproduzida com xfail estrito antes da correção e verificada depois com marca retirada. Golden igual. Mutação isolada desta rodada em outputs/r2-rodada-restante-mutmut.txt.

### F4-R2-C4 — fix: reset lens hysteresis persistence at observation gaps

- **Executor:** codex
- **O que foi feito:** Fechamento sem observação válida interrompe a confirmação da histerese.
- **Verificações:** Regressão reproduzida com xfail estrito antes da correção e verificada depois com marca retirada. Golden igual. Mutação isolada desta rodada em outputs/r2-rodada-restante-mutmut.txt.

### F4-R2-C5 — fix: reject invalid or empty COTAHIST close loads

- **Executor:** codex
- **O que foi feito:** COTAHIST inválido ou sem cotação válida não prova cobertura.
- **Verificações:** Regressão reproduzida com xfail estrito antes da correção e verificada depois com marca retirada. Golden igual. Mutação isolada desta rodada em outputs/r2-rodada-restante-mutmut.txt.

### F4-R2-C8 — fix: preserve missing official sessions in risk series

- **Executor:** codex
- **O que foi feito:** Calendário oficial preserva pregões sem carga e o drawdown abstém com lacuna.
- **Verificações:** Regressão reproduzida com xfail estrito antes da correção e verificada depois com marca retirada. Golden igual. Mutação isolada desta rodada em outputs/r2-rodada-restante-mutmut.txt.

### F4-R2-C9 — fix: preserve official risk history during retroactive runs

- **Executor:** codex
- **O que foi feito:** O fechamento retroativo preserva o quadro de risco e suprime E6.
- **Verificações:** Regressão reproduzida com xfail estrito antes da correção e verificada depois com marca retirada. Golden igual. Mutação isolada desta rodada em outputs/r2-rodada-restante-mutmut.txt.

### F4-R2-G5 — fix: interrupt the gate on failed final close states

- **Executor:** codex
- **O que foi feito:** O gate considera o estado final e a lacuna deixada por falha sem pregão.
- **Verificações:** Regressão reproduzida com xfail estrito antes da correção e verificada depois com marca retirada. Golden igual. Mutação isolada desta rodada em outputs/r2-rodada-restante-mutmut.txt.

### F4-R2-G1 — fix: collect and measure monthly IPCA in the daily close

- **Executor:** codex
- **O que foi feito:** Fechamento carrega índices mensais do SIDRA e mede a competência publicada.
- **Verificações:** Regressão reproduzida com xfail estrito antes da correção e verificada depois com marca retirada. Golden igual. Mutação isolada desta rodada em outputs/r2-rodada-restante-mutmut.txt.

### F4-R2-G4 — fix: apply publication cutoffs to macro series

- **Executor:** codex
- **O que foi feito:** Corte das séries macro usa a publicação por fonte.
- **Verificações:** Regressão reproduzida com xfail estrito antes da correção e verificada depois com marca retirada. Golden igual. Mutação isolada desta rodada em outputs/r2-rodada-restante-mutmut.txt.

### F4-R2-C10 — fix: gate operational streaks on the official pilot record

- **Executor:** codex
- **O que foi feito:** Gate exclui ensaios e exige registro versionado do início do piloto.
- **Verificações:** Regressão reproduzida com xfail estrito antes da correção e verificada depois com marca retirada. Golden igual. Mutação isolada desta rodada em outputs/r2-rodada-restante-mutmut.txt.

### F4-R2-G2 — fix: report source refresh failures and actual coverage

- **Executor:** codex
- **O que foi feito:** Saúde do fechamento usa datas dos dados e sinaliza falha nas consultas estritas.
- **Verificações:** Regressão reproduzida com xfail estrito antes da correção e verificada depois com marca retirada. Golden igual. Mutação isolada desta rodada em outputs/r2-rodada-restante-mutmut.txt.

### R2 do bloco 2 — verificações integradas

- **Executor:** codex
- As correções G1–G5 e C1–C10, a guarda de saída e as ressalvas documentais foram
  tratadas em commits locais. O relatório Codex 13 está em
  `outputs/auditorias/auditoria-fase-4-codex-13-relatorio.md`. O arquivo Gemini
  indicado não estava disponível. Os achados G1–G5 vieram do pedido do Marcos.
- Suíte integrada: 6465 passed, 1 skipped, 1 xfailed. Golden sem alteração.
  Ruff CI e dados/métodos verdes. A comparação do Ruff completo com `d16e603`
  manteve 154 apontamentos preexistentes e zero novos.
- Mutação isolada com dois filhos. Exemplos na última bateria: CLI 31/38;
  seleção e retenção do backup 49/60; histerese 215/223; calendário e retornos
  de risco 56/64; gate 82/99 na soma das três rotinas. Há sobreviventes em
  funções grandes de fechamento e coleta e mutantes de `obter_indice` sem
  seleção automática de testes. Os resultados brutos estão em
  `outputs/r2-rodada-restante-mutmut.txt` e nos arquivos de cada rodada.
- A reauditoria do diff a partir de `d16e603` e o primeiro fechamento automático
  após o commit de aceite precedem o preenchimento do registro do piloto.

### Ensaio de 10/12/2026 — reauditoria independente de BUG-4-87 e BUG-4-88

- **Executor:** codex (registro)
- **Parecer:** Antigravity aprovou funcionalmente `1d87e41..be860c7` e
  `be860c7..bd597c9`, com 15 testes dirigidos aprovados conforme comunicado
  pelo Marcos. [Registro do parecer](auditorias/ensaio-2026-12-10-antigravity.md).
- **Verificações do registro:** diffs conferidos e 15 testes de saúde aprovados
  em reexecução dirigida. A mutação original foi confirmada para `bd597c9`:
  169/185 em `coletar_e_medir` e 2/2 mutantes selecionados em `fontes_padrao`.
  [Evidência de mutação](auditorias/ensaio-2026-12-10-mutacao.md).
- **Pendências:** causa operacional de 07/12 indeterminada, triagem dos mutantes
  sobreviventes e acesso à íntegra do parecer, registrados em
  [pendencias.md](pendencias.md). O checkpoint e o início do piloto seguem
  pendentes.

### R2 do bloco 2 — correções para nova reauditoria

- **Executor:** codex
- C3 e C10 foram reproduzidos e corrigidos em commits separados. C1 e G2
  ganharam testes que falham antes das correções originais e passam no código
  atual. Os commits de saúde CVM e proventos continuam no histórico.
- Intervalo de código e testes `4eb277d..006d3da`. Suíte 6486 aprovados,
  1 pulado, 1 xfail e 1 aviso preexistente. Ruff sem apontamentos novos e
  golden idêntico. Comandos, SHAs, mutação dirigida e sondas em
  [retorno aos bloqueios](auditorias/bloco2-r2-correcao-bloqueios.md).
- A íntegra do parecer bloqueante ficou sem localização local. O checkpoint
  e o registro do piloto continuam pendentes.

### R2 do bloco 2 — mutação e calendário G4

- **Executor:** codex
- O parecer Antigravity auditou `56648c5`. As regressões de C10, C3, G2 e
  C1 foram preservadas. Os quatro alvos bloqueados de mutação e os três
  helpers sem medida receberam testes ou execução dirigida. Todos
  atingiram pelo menos 80% após descontar os equivalentes documentados.
- G4 reproduziu e corrigiu o corte interbancário do SGS 12 em commit
  separado. O calendário de publicação do CSV do Tesouro segue com a
  regra existente enquanto se define a evidência de publicação em dias
  sem novas ofertas.
- Em `233d698`, 6512 testes passaram no WSL, Ruff sem apontamentos novos
  e golden idêntico. [Matriz e evidências](auditorias/bloco2-r2-mutacao-g4.md).

### R2 do bloco 2 — aceite da reauditoria independente em 11/12/2026

- **Executor:** codex (registro do aceite)
- O Antigravity emitiu veredito **APROVADO** para
  `4ca360aaccc4c5cb1157c2efeabb2782e509f964` em `v2/fase-4`, no intervalo
  `56648c5..4ca360a`. O aceite foi registrado após conferir o parecer e
  a correspondência do alvo com o HEAD local.
  [Parecer final](auditorias/bloco2-r2-final-antigravity.md).
- A decisão formal sobre publicação do CSV do Tesouro Direto em dias sem
  novas ofertas segue como ressalva não bloqueante em
  [pendencias.md](pendencias.md).
- O marco do piloto aguarda evidência do primeiro fechamento automático
  elegível após este aceite.

### Pré-piloto do bloco 2 — recuperação de fontes e tempos do fechamento

- **Executor:** codex
- **Status:** código e suíte completos em `de6084a..85051b2`. Novo aceite independente e primeira medição automática pendentes.
- **O que foi feito:** atualização incremental e revisão mensal do SGS, recuperação semanal de proventos por emissor e tempos monotônicos persistidos no estado do fechamento.
- **Testes:** 6532 aprovados, 1 skip, 1 xfail. Golden idêntico. Ruff com os mesmos 154 apontamentos da base. Reproduções, resultados e caminhos de evidência no [registro pré-piloto](auditorias/pre-piloto-2026-12-11.md).
- **Para o Marcos revisar:** o Agendador está em 08h00 e 12h00, diante de 06h00 e 10h00 na documentação. O motivo da ausência do registro de 07/12 segue indeterminado. Gatilhos e marco do piloto preservados.

### Pré-piloto do bloco 2 — aceite da reauditoria independente em 11/12/2026

- **Executor:** codex (registro do aceite)
- O Antigravity emitiu veredito **APROVADO**, sem bloqueios, em 11/12/2026 às 17h45min41s (UTC−03:00), na sessão `9700b2ad-e950-44ce-bb51-dfe616658706`, etapa 93. O alvo foi `de6084a927765eb25dd75cda1795594b68b8cf20..3b8ba050d7ec76e992a5222db3eb15ff626651eb` em `v2/fase-4`. Antes do registro, a árvore WSL estava limpa e o HEAD coincidia com o alvo, sem commits posteriores.
- O auditor conferiu diretamente a ancestralidade, o diff integral, `git diff --check`, os blobs do golden e do piloto e os hashes dos testes de regressão. No WSL, executou o recorte dirigido com 81 aprovados e 1 skip, comparou o Ruff à base sem diferenças e verificou em SQLite a aplicação das migrações 1 a 17, o upgrade de 15 para 17 com preservação de dados e a rejeição de chave estrangeira deferida no commit.
- A matriz de 688 mutantes foi recomposta independentemente. O auditor inspecionou as 41 variantes equivalentes de caixa do SQL. As pontuações ajustadas foram 80,37% no SGS, 89,64% em proventos, 95,10% na integração das fontes e 97,94% em tempos e execução.
- A suíte integral (6.532 aprovados, 1 skip, 1 xfail e 1 aviso), as rodadas do mutmut e a consulta ao Agendador foram conferidas pelos artefatos do executor, sem reexecução integral pelo auditor. [Registro pré-piloto e caminhos das evidências](auditorias/pre-piloto-2026-12-11.md).
- A medição de desempenho por fonte, fase e ativo segue pendente de execução automática com a versão aceita. O marco do piloto continua pendente e `piloto-bloco2.json` preserva o blob `a988653d5d1bc4f094f0d9d5b2a5b9ad1d0ef7de`.


### Pré-piloto de 15/12/2026 — recuperação em cópia e proteção dos proventos

- **Executor:** codex
- **Escopo:** pedido do Marcos após os incidentes de 14 e 15/12. Código e testes em `4592e45..1ce9611`. BUG-4-92 em `823f09e` e `1ce9611`, BUG-4-93 em `871ef60` e `5b32aba`.
- **Evidência:** [relatório das rodadas A a E](auditorias/fechamento-2026-12-15.md). O retroativo em cópia eliminou o órfão e preservou 684 linhas. Houve 23 divergências de proveniência. Três timeouts consecutivos interromperam o ciclo e a retomada simulada chegou a 339/339. Ganho médio de 19,52% na amostra. Atraso no dia conta no gate pela ficha §3.
- **Verificações:** 6.538 aprovações, um skip, um xfail. Ruff sem novos apontamentos, golden e piloto preservados. Mutação dirigida de 80,91% a 100%.
- **Pendente:** reauditoria independente antes de recuperação no banco real. Estudo de dois processos com memória medida pela duração de 15/12 acima de 3h45 (ficha §3). Banco real, agendamentos e marco do piloto preservados.

### Pré-piloto — aceite independente do Antigravity em 15/12/2026

- **Executor:** codex (registro documental do aceite)
- **Parecer:** pode seguir com ressalvas, sem bloqueios de código ou metodologia. Antigravity, sessão `c7f4a635-6e8f-42a2-abb6-4f309aa5d1d0`, etapa 141, em 15/12/2026 às 17h08min50s de Brasília (UTC−03:00). Alvo `4592e45b7aeeb966229679358ab385115b7263fd..080ccf67dbc8d2b30988a36a909f847bd927b984` em `v2/fase-4`. Antes deste registro a árvore estava limpa e o HEAD coincidia com o alvo, cinco commits e oito arquivos. [Relatório do ensaio](auditorias/fechamento-2026-12-15.md).
- **Evidência:** o auditor conferiu diretamente o diff, a suíte WSL (6.538 aprovações, um skip e um xfail), Ruff, golden, piloto, cópias SQLite, divergências, cortes e manifestos. Conferiu os tempos e a execução da mutação pelos artefatos.
- **R1 — Proveniência e recuperação.** Os ZIPs da CVM remontados usam o horário de modificação e o SHA-256 locais. No ensaio, as 23 divergências se limitaram a esses campos. O retroativo real foi aprovado tecnicamente com cópia independente atual verificada pela API SQLite, quick_check, manifesto e SHA-256, sem concorrência e com a watchlist de produção se existir. Usar o corte `2026-12-14T18:15:28.258639-03:00`. Nunca restaurar a cópia simulada. Após o retroativo, conferir cada divergência antes da baixa manual pelo mantenedor. O registro deste aceite não executa a recuperação.
- **R2 — Ciclo semanal.** Na segunda-feira a fila recomeça sem priorizar a cauda pendente. Um ciclo incompleto permanece aberto sem retomada, embora os dados adquiridos persistam. A falta de conclusão recente pode manter o incidente, impedir o backup diário e adiar o início automático do piloto.
- **R3 — Horários.** O Agendador usa 08h e 12h, diante de 06h e 10h documentados. Em 15/12 o término às 13h05 ultrapassou a meta e o disparo do backup. Agendamentos e marco do piloto preservados.
- **Sugestões S1 e S2:** normalizar também o caminho retornado pelo SQLite fora da CLI e ampliar testes para caminho relativo e restauração do contexto após exceção. Sem alteração de código neste aceite.

### F4-P01 — fila rotativa de proventos

- **Executor:** codex
- **Decisão:** D1 de 16/12/2026, BUG-4-94. A regressão reproduziu a perda de cobertura na virada semanal como xfail estrito e passou após a correção.
- **Entrega:** migração 018 preserva as tentativas e a confirmação mais recente por emissor. A watchlist tem prioridade no orçamento compartilhado. A cobertura recente determina o nível de saúde da fonte. O corte ponto-no-tempo passou no teste dirigido.
- **Revisão local:** resposta malformada foi isolada por emissor. O desempate entre nunca confirmados usa tentativas; a ordem exigida por confirmação antiga continua sujeita a três timeouts persistentes no topo da fila.
- **Verificação local:** 350 mutantes mortos em 400 variantes dirigidas (87,50%). Golden preservado.
- **Implantação:** migração exercitada em SQLite isolado. O aceite independente, a cópia externa verificada e a aplicação em produção são etapas posteriores.

### F4-P02 — backup de fechamento concluído com falhas

- **Executor:** codex
- **Decisão:** D2 de 16/12/2026, BUG-4-95. A dispensa anterior foi reproduzida como xfail estrito; a cópia e o checksum passaram após a correção.
- **Entrega:** os dois estados de conclusão habilitam backup e aviso de ausência. A falha anterior segue bloqueando até haver cópia verificada. Retenção e verificações preservadas.
- **Verificação local:** 53 testes dirigidos passaram. Mutação de `_preliminar` e `backup_anterior` com 119 mortos em 122 variantes (97,54%).

### F4-P03 — fechamento órfão e ensaio operacional

- **Executor:** codex
- **Decisão:** D3 de 16/12/2026, BUG-4-96. O bloqueio do próximo fechamento foi reproduzido como xfail estrito e retirado após correção.
- **Entrega:** trava do processo no arquivo SQLite e migração 019. Um dia anterior com trava vencida e sem processo vivo vai a `interrompido`. O incidente fica persistido no banco mesmo se a saída falhar; um pregão perdido ou interrompido quebra a sequência em sua própria data.
- **Verificação local:** 6.563 aprovados, um skip, um xfail anterior e um aviso anterior. Ruff sem novos apontamentos e golden preservado. Em D3, 192/220 mutantes dirigidos mortos (87,27%) e quatro quebras deliberadas da integração detectadas. O recorte adicional da ligação de D1 com o fechamento elevou o total auditado a 435/511 mortos (85,13%). D2 teve 119/122 mortos (97,54%).
- **Ensaio:** `tests/regressao/test_piloto_operacional_14d.py` copia uma base SQLite sintética anterior às migrações 018–019, injeta relógio e transporte, usa os serviços reais e verifica backups e gate. A cobertura atingiu 100% em 18/12. Dois dias com timeout concluíram com avisos. A segunda-feira perdida e a queda zeraram o gate. Os fechamentos seguintes concluíram e reiniciaram a contagem.
- **Implantação pendente:** novo aceite independente, cópia verificada em `/mnt/e` e ausência de processos da versão anterior. Banco, Agendador e registro oficial do piloto preservados.

### F4-P04 — arquivo separado para a trava do fechamento

- **Executor:** codex
- **Auditoria:** Claude de 16/12/2026, BUG-4-97. A trava está em `<banco>.fechamento.lock`, fica no disco e é ignorada pelo Git.
- **D27:** dois processos reais verificam exclusão, ausência de abertura direta do banco e conclusão do titular. A queda às 08h30 permite reiniciar D às 09h. As duas regressões foram xfail estritas e passaram após a correção.
- **Revisão local:** sem bloqueio novo. A atualização de produção exige ausência de processos da versão anterior e migração verificada antes de disparar a CLI.
- **Mutação:** 96/116 variantes mortas. Após excluir 18 equivalentes que alteram apenas caixa em SQL, 96/98 (97,96%) nas funções medidas.

### F4-P05 — rotação dos emissores confirmados após falha

- **Executor:** codex
- **Auditoria:** Claude de 16/12/2026, BUG-4-98. A migração 018 permanece pendente em produção e inclui `ultima_tentativa`. A fila preserva a prioridade dos nunca confirmados, depois ordena pelo instante mais recente entre confirmação e tentativa, do mais antigo ao mais novo.
- **D27:** xfail estrito reproduziu três emissores monopolizando as consultas. Em três dias a correção renovou os 50 emissores que responderam. Passaram a expirar apenas as três confirmações sem resposta, mantendo 94,34% de cobertura e saúde na faixa OK.
- **Revisão local:** sem novo bloqueio. A watchlist conserva a prioridade e partilha o orçamento. A falha persistente nos primeiros itens da watchlist continua capaz de esgotar o limite dessa execução.
- **Mutação:** 42/61 variantes mortas. Após excluir 18 equivalentes de caixa em SQL, 42/43 (97,67%) nas funções medidas.
- **Ensaio local de implantação:** snapshot do banco real pela API SQLite e aplicação das migrações 018 e 019 somente na cópia. `foreign_key_check` sem violações e `quick_check = ok`. Fila de 339 emissores, 79 confirmados na janela de 14 dias. O retroativo de 14/12 abriu uma segunda cópia migrada e chegou à seleção real de 763 listagens. A suíte passou com 6.566 aprovados, um skip e um xfail. Ruff sem novos apontamentos e golden preservado.

### F4-P06 — coleta de proventos separada do fechamento

- **Executor:** claude-code
- **Decisão:** Marcos, 17/12/2026, BUG-4-99. Em 15, 16 e 17/12 a fila parou em `ReadTimeout` às 08h. Os 79 emissores confirmados vêm das execuções de 12 e 13/12, iniciadas depois das 10h50.
- **Diagnóstico de rede (Marcos, 17/12, 14h47):** `curl -4` ao `GetDetail` do código CVM 20494 respondeu HTTP 200 em 0,30 s (DNS 0,16 s). `curl -6` falhou sem resolver, porque a B3 não tem registro AAAA. Não há problema de IPv6 nem da rede do WSL: os timeouts são de horário, do lado da B3. O cliente não força IPv4. Conferência do executor às 14h48 com o cliente Python real: três cadastros que deram timeout às 08h responderam em cerca de 0,3 s.
- **Entrega:** comando `proventos` da CLI e `scripts/proventos-wsl.sh`, só com a `Fila` (watchlist, universo, orçamento, corte de três timeouts e checkpoints), sem análise. A trava `<banco>.proventos.lock` separa coleta e fechamento: a coleta sai com 3 se estiver ocupada, e o fechamento espera até 20 min para não perder o dia quando as duas tarefas disparam no logon. O arquivo da trava entrou no `.gitignore`, senão a versão executada sairia nula.
- **Saídas da coleta:** 0 com alguma confirmação nova; 2 sem nenhuma confirmação, universo vazio ou banco ou índice ilegível; 3 com a trava ocupada. Falha de alguns emissores não reprova.
- **D27:** dez regressões xfail estritas antes do código, aprovadas depois. Os casos do script, do `.gitignore`, do banco padrão e da sobreposição imediata vieram com o código. Cobrem a coleta sem fechamento, o corte de timeouts com retomada, a prioridade da watchlist, o corte ponto-no-tempo (D abstém, D+1 usa) e a exclusão nos dois sentidos.
- **Revisão:** a primeira reprovou o item. Com watchlist de três ou mais emissores em timeout, o universo não era tentado e a coleta saía com 0. Corrigido com regressão que falhava antes; o critério passou a ser a existência de confirmação nova. Erro de banco ou de índice também passou a sair com 2 e motivo.
- **`tests/test_cli.py`:** testes novos comparam os argumentos completos e a ajuda de cada comando, porque `main` foi tocada.
- **Verificação:** suíte completa, Ruff e golden pelo `scripts/gate.py` antes da revisão. Golden igual e nenhum teste existente alterado.
- **Mutação:** 611 de 623 variantes mortas (98,1%) nas funções tocadas, com os testes dirigidos. O mutmut não muta `trava_da_coleta`, que é decorada: 12 de 12 quebras manuais detectadas.
- **Limite declarado:** nas coletas de 12 e 13/12, 95 das 179 tentativas falharam por identidade não comprovada ou cadastro incompleto, e só 5 por timeout. O novo horário não resolve essa parte, e a cobertura pode ficar abaixo de 75%.
- **Limite da watchlist:** a saúde de `proventos_watchlist` ainda é medida só pelas coletas do fechamento. Hoje não há arquivo de watchlist, e a fonte não vence.
- **Pendente:** registro da tarefa no Agendador, depois da autorização do Marcos (comando em `docs/operacao.md`). Banco real, Agendador e `piloto-bloco2.json` intactos.

### F4-P07 — backup chamado ao fim do fechamento

- **Executor:** claude-code
- **Decisão:** Marcos, 17/12/2026, BUG-4-100. O backup de horário fixo foi pulado em 12, 13, 15 e 17/12, dias em que o fechamento terminou depois das 12h.
- **Entrega:** `scripts/fechamento-wsl.sh` chama `scripts/backup-wsl.sh` quando o fechamento sai com 0 ou 2. O serviço de backup, sem mudança, confere no banco se o estado é apto e se o dia já tem cópia verificada. Com saída 3 ou falha do intérprete, o backup não é chamado. A saída do lançador continua a do fechamento. A tarefa das 12h00 fica como repescagem.
- **D27:** seis casos xfail estritos falharam com o lançador anterior e passaram com o novo. Outros dois (saídas 3 e 127) são controles que já passavam. Quatro casos usam o backup real por linha de comando, num banco temporário: uma só cópia depois da repescagem, nenhuma para um fechamento `falhou` e o cenário de 17/12 (repescagem com o fechamento rodando, backup no fim). Este último e o do backup sem pasta de log vieram com a revisão.
- **Teste existente:** o intérprete falso de `tests/test_fechamento.py` ignora a chamada do backup e recebe uma pasta própria para o log dele. Nenhuma asserção mudou.
- **Revisão:** aprovada com ajustes, feitos antes do commit. A chamada do backup tinha ficado dentro do bloco de log do fechamento; saiu dele. Um backup que falhe antes de criar o próprio log deixa agora `backup_codigo_saida=` no log do fechamento. A ficha do fechamento, a docstring do backup e as instruções de desativar a tarefa foram alinhadas.
- **Verificação:** suíte completa, Ruff e golden pelo `scripts/gate.py` depois dos ajustes. Golden igual.
- **Mutação:** o item só altera shell e uma docstring, fora do alcance do mutmut. 8 de 8 quebras manuais do lançador detectadas.
- **Limites declarados em `docs/operacao.md`:** fechamento que passa da meia-noite fica sem backup de D; o limite de 6 h da tarefa do fechamento agora inclui o backup, e a soma dos piores casos medidos é 6h49. O comando para 9 h está documentado e depende da autorização do Marcos.
- **Sobre o F4-P06 (`453ca9a`):** o gate e a mutação citados naquela seção são do código final, depois da correção da revisão: 6602 aprovados, um skip e um xfail, golden igual. Limite não declarado lá: uma coleta que só confirme depois da meia-noite sai com 2, embora os dados fiquem gravados.
- **Pendente:** Agendador intacto. Banco real e `piloto-bloco2.json` intactos.

### F4-P08 — proposta de baixa de incidentes antigos

- **Executor:** claude-code
- **Pedido:** Marcos, 17/12/2026: propor a baixa do bloqueio de 14/12 e das divergências comprovadamente restritas a hash e data de coleta dos ZIPs, com a lista antes de aplicar.
- **Conferência:** comparação campo a campo de todos os pares de resultados gravados por chave e dia, com o banco aberto só para leitura. Dos 72 incidentes de divergência, 53 atendem ao critério. Os outros 19 envolvem 08/12, quando mudaram também preço, janela ou o texto da abstenção por liquidez, e ficam fora.
- **Entrega:** [proposta](auditorias/proposta-baixa-incidentes-2026-12-17.md), com justificativa por grupo. Lista nominal dos 54 (53 e o bloqueio) em `outputs/`, fora do git.
- **Nada aplicado:** `incidentes.jsonl`, banco, Agendador e `piloto-bloco2.json` intactos. A baixa depende da autorização do Marcos.
- **Pendência baixada:** a de 09/12/2026 em `docs/loop/pendencias.md` (backup pulado com o PC ligado tarde), resolvida pelo F4-P07.

### F4-P09 — saúde dos proventos por resposta definitiva (D5)

- **Executor:** claude-code
- **Bug:** BUG-4-101. A cobertura contava só confirmações. Em 12 e 13/12, 179 tentativas deram 79 confirmações, 95 rejeições (88 de identidade, 7 de cadastro) e 5 timeouts: 44,1%. Além disso, o rejeitado nunca confirmado passava à frente dos confirmados na fila.
- **Decisão:** D5 do Marcos de 17/12/2026, em `docs/decisoes/decisoes-fase4.md` e na ficha do fechamento, §11.
- **O que foi feito:**
  - `RejeicaoDefinitiva` separa a recusa da guarda dos erros de transporte, de leiaute e de paginação. O `GetDetail` dos cadastros incompletos responde `{}` com HTTP 200 (conferido em dois emissores).
  - Recusa com campo fora do leiaute (cadastro, código CVM, ISINs, espécie, data com ou valor, ausente ou ilegível) conta como falha; o código CVM ausente não é conferido e não muda a classificação. Sem isso, um campo renomeado pela B3 levaria a cobertura a 100% sem alarme.
  - Migração 020: `rejeicao` e `rejeitado_em` em `proventos_fila`, sempre juntas. Uma confirmação nova apaga as duas.
  - Cobertura = confirmados + rejeitados na janela de 14 dias, cada emissor uma vez. A saúde, o digest e o resumo da coleta mostram os dois números.
  - Na fila, a prioridade passa a ser de quem nunca teve resposta definitiva.
  - A coleta separada só sai com 2 se não houver confirmação nem rejeição nova.
- **Interpretações minhas, para a auditoria conferir:** código CVM divergente no `GetDetail` conta como identidade não comprovada; emissor confirmado e depois rejeitado na mesma janela aparece como confirmado; rejeição sozinha não gera aviso na saúde do universo, nem com todos rejeitados.
- **Efeito na watchlist:** a falha dela já era aviso com 75% de cobertura (D1), e a conta agora inclui os rejeitados. Há teste.
- **Revisão:** a primeira rodada aprovou com ressalvas (leiaute, watchlist e cabeçalho do `scripts/proventos-wsl.sh`); a segunda reprovou, porque valor ilegível e código CVM não numérico ainda contavam como rejeição. Tudo tratado antes do commit, com 19 casos que falhavam no código revisado.
- **Conferência na B3:** 26 emissores recusados em 12 e 13/12, de todos os grupos de motivo, reconsultados sem gravar: os 26 seguiam como rejeição definitiva. Isso foi antes do ajuste de valor ilegível; esse critério foi conferido nos 19.420 proventos e 1.258 complementos gravados, todos no leiaute.
- **Rede:** às 18h10 de 17/12 o `GetDetail` voltou a dar `ReadTimeout` de 30 s em dois emissores que respondiam pouco antes das 18h. Os timeouts não são só das 08h, e as coletas das 14h00 e 20h00 também podem encontrá-los.
- **A análise não muda:** o rejeitado não ganha linha em `proventos_coletas`, e a lente abstém como antes.
- **D27:** 28 casos xfail estritos antes da correção; o principal falhava com 44,13% contra 97,21% esperados.
- **Testes existentes ajustados:** sete arquivos com expectativa exata (lista de migrações, campos do resumo e nome do erro). Nenhuma asserção foi retirada.
- **Mutação:** 666/722 (92,2%) nas quinze funções da coleta, da fila, da saúde e da divisão no digest; 153/158 (96,8%) em `markdown`; 733/822 (89,2%) em `fontes_padrao`. Três funções da fila ficam abaixo de 80% no número bruto (`_pendentes` 13/22, `_tentar` 36/49 e `cobertura` 16/22): todos os sobreviventes delas só trocam maiúsculas e minúsculas do SQL, o que o SQLite ignora. Por isso, 20 quebras manuais da semântica do SQL, da classificação e das ligações, com 20 detectadas.
- **Banco:** cópia de antes da migração em `/mnt/e/sentinela-backups/diario/20261217T174747100283Z/`, com o SHA-256 do manifesto reconferido. Comparada por inteiro com o banco (34.047.508.480 bytes): só 5 bytes diferem, os contadores de versão do cabeçalho do SQLite. O código foi desenvolvido num clone, e a migração 020 só entrou no checkout do Agendador depois dessa conferência.
- **Autorizações do Marcos aplicadas em 17/12/2026:**
  - Tarefa «Coleta de proventos» registrada no Agendador às 14h00 e 20h00, conferida depois do registro.
  - Limite da tarefa «Fechamento diario» ampliado de 6 h para 9 h.
  - 54 incidentes marcados como `resolvido` em `outputs/fechamento/incidentes.jsonl`, cada um com o grupo e a justificativa no campo `resolucao`. Cópia anterior em `outputs/fechamento/incidentes-antes-da-baixa-20261217.jsonl`.
    - **Grupo A (1):** o bloqueio de 14/12. A linha está `concluido_com_falhas` desde 16/12, às 02h04, e o motivo não existe mais.
    - **Grupo B (53):** divergências só de 14/12, restritas a hash e data de coleta dos ZIPs; valor, preço, premissas e motivo iguais em todos os pares gravados.
    - **Abertos (26):** as 19 divergências que envolvem 08/12 e 7 de fonte.
- **Limite:** as rejeições anteriores à migração não têm registro na fila e não contam até a reconsulta. Cobertura alta não significa proventos disponíveis.


### F4-P10 — repescagem do backup sem estado e backup encadeado com espera

- **Executor:** claude-code
- **Bug:** BUG-4-102, bloqueio da auditoria Codex 14 sobre o F4-P07. Na ordem que a auditoria reproduziu com `flock` real: a repescagem lia o fechamento `iniciado` sob a trava; o fechamento concluía; o backup encadeado encontrava a trava ocupada e saía com 3; a repescagem gravava `nao_executado`. O dia ficava sem cópia e sem nova tentativa.
- **Decisão:** Marcos, 17/12/2026 (noite), em `docs/decisoes/decisoes-fase4.md`.
- **Entrega:**
  - `backup_diario.executar` ganhou `espera_trava`. Com zero (repescagem e execução manual), o fechamento de D ainda `iniciado` faz o backup sair com 0 e `adiado` só na resposta, sem gravar estado. Com espera (o encadeado), as duas travas são tentadas a cada 5 s até o limite comum, e só então sai com 3 («depois de N s de espera»).
  - `--apos-fechamento` na CLI liga a espera de 20 min e escreve `backup: trava ocupada, aguardando até 20 min` no stderr, que vai para o log do backup. `scripts/backup-wsl.sh` repassa só esse argumento, e `scripts/fechamento-wsl.sh` o usa.
  - A tarefa das 12h00 continua chamando o script sem argumento: o Agendador não mudou.
- **Encadeado com o fechamento `iniciado`:** continua gravando `nao_executado`. Ele só roda depois do fechamento do mesmo lançador; `iniciado` ali é outro processo.
- **D27:** 12 casos xfail estritos falharam no código anterior; um controle (script sem argumento) já passava. Depois da primeira mutação entrou um caso de limite fracionário (5,5 s), que também falharia no código anterior pela falta do argumento. O principal força a ordem da auditoria com `flock` real: a repescagem roda num thread e segura a trava depois de ler `iniciado`. Só a solta quando o encadeado, num processo do lançador real, escreve a linha de espera no log, ou quando o lançador termina sem esperar, como no código anterior. Com limite de 60 s e retorno conferido, o teste ainda exige essa linha no fim. No código anterior, terminava com `nao_executado`. No novo, termina com uma cópia verificada de D (SHA-256 recalculado igual ao do manifesto e do estado), saída 2 do fechamento preservada e nenhum `backup_codigo_saida` no log.
- **Testes existentes ajustados:** quatro expectativas mudaram com a decisão, sem retirar asserção. `test_bug_4_100` (repescagem com fechamento rodando) agora confere que não há estado; dois casos de `tests/test_backup_diario.py` com fechamento `iniciado` passaram a rodar como encadeado; `tests/test_cli.py` ganhou o argumento novo na lista exata e na ajuda.
- **Limite da espera:** se a repescagem já estiver copiando D (cerca de 25 min, ou até 1h44 aos domingos), o encadeado desiste com 3 depois de 20 min e o log do fechamento traz `backup_codigo_saida=3`, embora a cópia saia. Declarado em `docs/operacao.md`.
- **Revisão:** a primeira rodada reprovou: o teste principal descartava o retorno da espera e podia soltar a repescagem antes da hora, passando no código anterior. Corrigido com a espera conferida e a linha de espera exigida no fim; contagem do D27 e o limite da espera acertados. A segunda reprovou uma frase do guia e do diário: o fechamento morto não gera aviso de backup. Corrigida, com o caso do fechamento ainda sem linha declarado.
- **Limite:** se o fechamento `iniciado` tiver morrido, a repescagem não grava nada e não há aviso de backup: o fechamento seguinte marca D como `interrompido`, que não é apto, e o sinal é o incidente de interrupção. Se a repescagem chegar antes de o fechamento criar a linha de D (as duas tarefas no logon), ela ainda grava `nao_executado` com «sem registro»; sai na hora, solta a trava, e o encadeado substitui o estado. Fechamento que passa da meia-noite segue sem backup de D (limite já declarado no F4-P07).
- **Mutação:** 682/697 (97,8%) nas funções tocadas, com os testes dirigidos: `executar` 125/133, `_travar` 17/17, `_preliminar` 57/57, `_em_curso` 12/13, `_uma_vez` 4/5, `cli._backup` 49/50 e `cli.main` 418/422. Os sobreviventes de `executar` são das linhas antigas da unidade E; o de `_uma_vez` troca `False` por `None`, equivalente. A primeira rodada deixou `cli._backup` em 40/53, o que levou aos testes do relógio, do banco padrão e da saída JSON.
- **Verificação:** suíte completa, Ruff e golden pelo `scripts/gate.py`. Golden igual. Banco real, Agendador e `piloto-bloco2.json` intactos.


### F4-P11 — leiaute da B3 conferido de modo estrito antes da rejeição

- **Executor:** claude-code
- **Bug:** BUG-4-103, bloqueio da auditoria Codex 14 sobre o F4-P09. `issuingCompany` como objeto, espécie vazia e lista de ISINs mista (um item válido e outro fora do leiaute) eram classificados como rejeição definitiva; cada cenário de um emissor terminava com 100% de cobertura, saúde `ok` e nenhum aviso. A conferência do cadastro só rodava quando faltava nome ou emissor, a da espécie aceitava qualquer texto e a dos ISINs aceitava a lista quando sobrava um item aproveitável.
- **Decisão:** Marcos, 17/12/2026 (noite), em `docs/decisoes/decisoes-fase4.md` e na ficha do fechamento, §11.
- **Entrega (`sentinela/data/providers/b3_proventos.py`):**
  - O cadastro é conferido antes de qualquer classificação: nome de pregão e emissor só podem ser texto ou nulo, ou o cadastro inteiro vazio (`{}`). Fora disso, `ValueError` («cadastro da B3 fora do leiaute») e nenhuma requisição seguinte.
  - `otherCodes` precisa ser nulo ou lista em que todo item traz um ISIN na forma (duas letras, nove letras ou dígitos e um dígito final; o verificador não é calculado). Um único item fora disso já é desvio, mesmo com outro ISIN aproveitável.
  - A espécie (`typeStock`) precisa ser texto não vazio.
- **Conferência nos dados reais, só leitura:** as 19.420 linhas de `proventos` têm espécie preenchida (11 espécies, de ON a PNH). O formato de `otherCodes` não fica gravado; se a B3 devolver algum item sem ISIN, o emissor passa a falha com motivo, sem rejeição: o lado da abstenção.
- **D27:** 15 casos xfail estritos falharam no código anterior: 12 de formato (cadastro, espécie e ISINs) e os três cenários da auditoria pela saúde do fechamento, com cobertura zero e estado `falha` exigidos. Cinco controles já passavam: nome de pregão numérico (já era falha) e quatro respostas no leiaute que continuam rejeição.
- **Revisão:** aprovada. Ajustes antes do commit: o texto do ISIN dizia «dígito verificador», que o código não calcula; o teste da saúde passou a exigir o estado exato. A revisão lembrou que, com o F4-P12, um item de `otherCodes` fora da forma também derruba uma confirmação; a amostra real fica para aquele item.
- **Mutação:** 316/334 (94,6%) nas funções tocadas, com os testes dirigidos: `_isins_no_leiaute` 10/10, `_cadastro_no_leiaute` 11/11, `_desvio_de_leiaute` 68/68 e `_coletar_sem_cache` 227/245. Os sobreviventes desta última ficam em linhas que o item não mudou (paginação, conferência do código CVM e textos de erro).
- **Verificação:** suíte completa, Ruff e golden pelo `scripts/gate.py`. Golden igual. Nenhum teste existente mudou. Banco real (só leitura), Agendador e `piloto-bloco2.json` intactos.


### F4-P12 — desvio de leiaute checado sempre, também com par válido

- **Executor:** claude-code
- **Bug:** BUG-4-104, bloqueio da auditoria Codex 14 sobre o F4-P09. O provedor sinalizava o desvio de leiaute, mas `_validar` só o consultava quando a guarda já tinha recusado a identidade. Uma relação com um par válido e outra linha sem a data com, ou com valor não finito, era confirmada e gravada em `proventos_coletas`.
- **Decisão:** Marcos, 17/12/2026 (noite), em `docs/decisoes/decisoes-fase4.md` e na ficha do fechamento, §11.
- **Entrega:** `_validar` (`sentinela/services/proventos_semanais.py`) confere o desvio de leiaute antes da paginação e da identidade. Vale para a fila (coleta separada e fechamento) e para o ciclo semanal, que usam a mesma função. A cascata de análise não passa por `_validar` e não muda.
- **Efeito:** a confirmação anterior do emissor fica como estava; a resposta malformada só conta como falha. Vale para todo desvio do provedor, não só data e valor: espécie vazia, `otherCodes` ausente ou com item fora da forma também recusam um par válido.
- **D27:** 6 casos xfail estritos falharam no código anterior: quatro linhas da relação (data ausente, data impossível, valor `NaN` e `Infinity`), a confirmação anterior preservada e o ciclo semanal. Três já passavam: o controle do par válido sozinho e as duas linhas ruins no complemento, em que a linha extra já derrubava a identidade e caía no desvio.
- **Teste existente invertido:** `test_desvio_de_leiaute_nao_recusa_relacao_comprovada`, do BUG-4-101, exigia a confirmação nesse cenário; virou `test_desvio_de_leiaute_recusa_ate_a_relacao_comprovada`, que exige a falha. É a expectativa que a decisão muda, apontada pela auditoria.
- **Amostra real, sem gravar:** com o F4-P11, um item de `otherCodes` fora da forma passa a derrubar também uma confirmação. Antes de fechar o item, o `GetDetail` de 20 emissores confirmados, sorteados da fila: 19 responderam, todos com a chave `otherCodes` e na forma (34 itens), e houve 1 timeout.
- **Revisão:** aprovada. Antes do commit entraram dois casos de par válido (espécie vazia e `otherCodes` ausente). São controles do alcance: já davam falha no código anterior, porque nesses desvios a identidade também cai; a ficha deixou explícito o alcance, e um auxiliar de teste com nome enganoso foi renomeado.
- **Mutação:** 27/29 (93,1%) em `_validar`, com os testes dirigidos. Os dois sobreviventes ficam na conferência de paginação, que o item não mudou.
- **Verificação:** suíte completa, Ruff e golden pelo `scripts/gate.py`. Golden igual. Banco real, Agendador e `piloto-bloco2.json` intactos.


### F4-P13 — coleta trava antes de abrir o banco padrão

- **Executor:** claude-code
- **Bug:** BUG-4-105, ressalva (a) da auditoria Codex 14 sobre o F4-P06. O lançador chama a CLI de coleta sem `--banco`, e `unico.caminho_padrao()` abria o banco e aplicava as migrações antes de a coleta saber se devia sair com 3. O teste de sobreposição usava banco explícito, e o do banco padrão substituía a função que abre o SQLite.
- **Decisão:** Marcos, 17/12/2026 (noite), ressalva com o mesmo rito.
- **Entrega:** `unico.caminho_sem_abrir` devolve o caminho do banco padrão sem abrir, criar nem migrar o arquivo, e recusa como antes a pasta que só tem os bancos antigos. `caminho_padrao` passa a usá-la e só então migra. A coleta (`cli._proventos`) trava pelo caminho sem abrir; a migração continua dentro da trava, como já era com `--banco`. Os demais comandos não mudam.
- **D27:** 4 casos xfail estritos falharam no código anterior: com a trava ocupada, o banco era criado; um banco existente era migrado (o cabeçalho mudava); `caminho_padrao` e `migracoes.aplicar` eram chamados; e a função nova não existia. Dois controles já passavam: com a trava livre, o banco padrão é aberto e migrado e a coleta confirma; a pasta com só os bancos antigos segue recusada sem criar o banco.
- **Teste existente ajustado:** `test_sem_banco_informado_usa_o_banco_unico` (BUG-4-99) substituía `caminho_padrao`; agora substitui `caminho_sem_abrir` e roda com a pasta temporária como diretório corrente, para nunca alcançar o banco da raiz. A asserção não mudou. Os testes novos também rodam numa pasta temporária.
- **Decisões:** o registro de 17/12 (noite) em `docs/decisoes/decisoes-fase4.md` lista as quatro ressalvas e o item de cada uma.
- **Revisão:** aprovada. Antes do commit, o registro das decisões deixou de afirmar no presente as ressalvas (b) a (d), ainda sem código, e o teste da função nova passou a rodar numa pasta temporária.
- **Mutação:** 67/70 (95,7%) nas funções tocadas, com os testes dirigidos: `caminho_sem_abrir` 14/14, `caminho_padrao` 6/6 e `cli._proventos` 47/50. Os sobreviventes ficam em linhas que o item não mudou (o `timeout` da conexão e o `ensure_ascii` da saída).
- **Verificação:** suíte completa, Ruff e golden pelo `scripts/gate.py`. Golden igual. Banco real, Agendador e `piloto-bloco2.json` intactos.


### F4-P14 — índice com estrutura inválida na coleta sai com 2 e motivo

- **Executor:** claude-code
- **Bug:** BUG-4-106, ressalva (b) da auditoria Codex 14 sobre o F4-P06. Com raiz `[]`, `registros` como lista ou registro nulo, a CLI de coleta caía em `AttributeError`, sem o resumo JSON. O teste existente só cobria JSON truncado.
- **Decisão:** Marcos, 17/12/2026 (noite), ressalva com o mesmo rito.
- **Entrega:** `cli._conferir_indice` lê o índice salvo e levanta `ValueError` com o motivo («índice fora do formato: …») quando a raiz, `registros` ou algum registro não é objeto, ou quando um código CVM não é nulo, inteiro ou texto só com dígitos. A coleta (`cli._proventos`) a chama antes de abrir o banco, já com a trava, e o `ValueError` vira o resumo `falhou` com saída 2, sem consulta à B3. Índice ausente, vazio ou sem `registros` passa, e a coleta segue saindo como universo vazio.
- **Escopo:** só a coleta separada, como pede a ressalva. A montagem das fontes (`_fontes_reais`) não mudou; no fechamento, um índice assim continua interrompendo o comando, como já acontece com o JSON truncado. A primeira versão validava dentro de `_fontes_reais`, mas a função, quase toda feita de ligações sem teste rápido, ficaria com 58% de mutação; a conferência foi para a coleta.
- **D27:** 5 casos xfail estritos falharam no código anterior, com `AttributeError`: raiz lista, raiz texto, `registros` lista, registro nulo e um registro lista ao lado de um válido. Quatro controles passam antes e depois: índice `{}`, ausente ou vazio (universo vazio) e índice válido, que segue para a coleta.
- **Revisão:** aprovada. Antes do commit entrou, como ela sugeriu, a conferência do código CVM: lista, objeto e infinito escapavam do resumo (`TypeError`, `OverflowError`); booleano e fracionário passavam calados (`true` virava o emissor 1, `1.5` o 1); texto não numérico já saía com 2, mas com o motivo genérico do `int`. Sete casos novos, que falham no código anterior, e quatro controles (inteiro, texto com dígitos e nulo). Zero ou inteiro negativo passam, como antes: `int` os lê sem perda. No índice real, os 2.552 registros têm código inteiro ou nulo.
- **Mutação:** 85/88 (96,6%) nas funções tocadas, com os testes dirigidos: `_conferir_indice` 37/37 e `cli._proventos` 48/51. Os sobreviventes ficam em linhas que o item não mudou (o `timeout` da conexão e o `ensure_ascii` da saída).
- **Verificação:** suíte completa, Ruff e golden pelo `scripts/gate.py`. Golden igual. Nenhum teste existente mudou. Banco real, Agendador e `piloto-bloco2.json` intactos.


### F4-P15 — resposta da watchlist fora do universo conta como resposta nova

- **Executor:** claude-code
- **Bug:** BUG-4-107, ressalva (c) da auditoria Codex 14 sobre o F4-P06 e o F4-P09. A coleta separada comparava só as últimas confirmação e rejeição dos emissores do universo. A confirmação ou a rejeição de um emissor da watchlist fora do universo (um BDR, por exemplo) era gravada, mas a coleta saía com 2, como `sem_confirmacao`.
- **Decisão:** Marcos, 17/12/2026 (noite), ressalva com o mesmo rito.
- **Entrega:**
  - `Fila.ultimas_respostas(codigos)` devolve os instantes da última confirmação e da última rejeição gravadas para os códigos dados, sem janela nem universo.
  - A fonte da watchlist ganhou `ultimas_respostas`, ligada em `fontes_padrao`.
  - `coleta_proventos.executar` compara, antes e depois, as respostas do universo e também as da watchlist. A cobertura e o denominador continuam só do universo.
- **D27:** 3 casos xfail estritos falharam no código anterior: confirmação só da watchlist, rejeição só da watchlist e uma segunda coleta sem resposta, que não pode contar de novo a resposta antiga. Um controle já passava: sem resposta nenhuma, a coleta continua saindo com 2.
- **Mutação:** 95/99 (96%) no que o item mudou, com os testes dirigidos: `coleta_proventos.executar` 76/78, `Fila.ultimas_respostas` 14/16 e os 5 mutantes de `fontes_padrao` na linha nova, 5/5. Os sobreviventes de `ultimas_respostas` só trocam maiúsculas e minúsculas do SQL. Os de `executar` são equivalentes: a troca de `(None, None)` por `None` vale dos dois lados da comparação, e o argumento de `vence` é ignorado pela watchlist da fila. O resto de `fontes_padrao` não mudou desde a medição completa do F4-P09 (733/822); com a linha nova, 738/827 (89,2%). Rodar a função inteira de novo levaria mais de 90 min.
- **Verificação:** suíte completa, Ruff e golden pelo `scripts/gate.py`. Golden igual. Nenhum teste existente mudou. Banco real, Agendador e `piloto-bloco2.json` intactos.


### F4-P16 — proposta de baixa com o estado do JSONL datado

- **Executor:** claude-code
- **Pedido:** ressalva documental (d) da auditoria Codex 14 sobre o F4-P08. O cabeçalho da proposta dizia que ela foi aplicada e, no mesmo parágrafo, que `incidentes.jsonl` não foi alterado.
- **Decisão:** Marcos, 17/12/2026 (noite).
- **Entrega:** o cabeçalho de `docs/loop/auditorias/proposta-baixa-incidentes-2026-12-17.md` diz que o arquivo estava intacto quando a proposta foi escrita (commit `c9b3a84`, 80 incidentes abertos) e que a baixa autorizada foi aplicada depois, no mesmo dia: 54 `resolvido` com a justificativa do grupo e 26 abertos. Contagem reconferida em `outputs/fechamento/incidentes.jsonl` antes do commit.
- **Sem código:** banco, Agendador, `incidentes.jsonl` e `piloto-bloco2.json` intactos.
- **Errata do F4-P15:** no diário do F4-P15, «tupla vazia» passou a «`(None, None)`», como apontou a revisão (o valor padrão de `ultimas_respostas`).


### F4-P17 — aviso de rejeição em massa (D6) e registro da D7 e da D8

- **Executor:** claude-code
- **Decisões:** Marcos, 17/12/2026 (noite). D6: aviso de saúde quando mais de 80% das respostas definitivas de uma rodada forem rejeições, sem mudar o cálculo da D5. D7: janela de cobertura mantida em «até 14 dias de idade». D8: o piloto começa no primeiro fechamento automático `concluido` com SHA igual ou descendente do novo aceite que virá da correção da auditoria Codex 14 (F4-P10 em diante); os concluídos anteriores são ensaio.
- **Entrega (D6), sem migração:**
  - Cada `Fila.coletar` grava a rodada (início, confirmados, rejeitados) em `<banco>.proventos.rodadas`, ao lado do banco e ignorado pelo git (`.gitignore`). Banco em memória não grava.
  - Com rejeição em massa, o resumo da coleta traz `aviso`. Uma falha ao gravar a rodada não derruba a coleta: o resumo traz `falha_registro_rodada`.
  - `Fila.rodadas_rejeitadas` lê as rodadas das 24 h até o início da coleta. O arquivo não derruba a saúde: sem leitura, nenhuma rodada; byte fora do UTF-8 não derruba a leitura, e a linha ilegível ou fora do formato (data sem fuso, contagem que não é inteiro não negativo, JSON aninhado demais) é ignorada (revisão). A fonte `proventos_universo` a recebe em `fontes_padrao`, e `_saude_proventos` acrescenta o motivo e o nível `aviso`, sem mudar a cobertura nem o estado.
  - O limite fica em `LIMITE_REJEICAO_RODADA = 0.8`, estrito: exatamente 80% não avisa.
  - Só conta a fila do universo. A watchlist fica de fora, e timeout não é resposta definitiva.
- **D7 e D8:** só documentação (ficha §12 e decisões). A janela não muda (`_janela`, D−14 a D). `piloto-bloco2.json` não foi alterado; a ficha diz que o Marcos o atualiza.
- **Testes:** `tests/test_rejeicao_em_massa.py`, com 20 casos: o limite (inclusive 1 de 1 e exatamente 80%), o arquivo, o banco em memória, a falha de gravação, a janela de 24 h com linhas ilegíveis ou fora do formato, o arquivo ilegível, a saúde com e sem aviso (cobertura e estado iguais aos da D5), várias rodadas juntas, a rodada da coleta separada da véspera, o resumo da CLI e o `.gitignore`.
- **Mutação:** 223/234 (95,3%) nas funções tocadas: `rejeicao_em_massa` 7/7, `aviso_da_rodada` 12/12, `Fila.coletar` 50/50, `_arquivo_de_rodadas` 8/10, `_registrar_rodada` 12/18, `rodadas_rejeitadas` 37/40 (refeita depois da revisão) e `_saude_proventos` 97/97. Os 11 sobreviventes são equivalentes: maiúsculas e minúsculas no `PRAGMA` e na codificação, codificação ou `ensure_ascii` num JSON só com ASCII, o `decode` sem argumento (UTF-8 é o padrão) e o texto do banco em memória trocado por outro que não é JSON. O teste de 1 de 1 e o de várias rodadas mataram os dois sobreviventes da primeira rodada. A linha nova de `fontes_padrao` é só a ligação, coberta pelos testes de saúde.
- **Verificação:** suíte completa, Ruff e golden pelo `scripts/gate.py`. Golden igual. Banco real, Agendador e `piloto-bloco2.json` intactos.


### F4-P18 — cadastro incompleto e malformado é falha de leiaute (BUG-4-108)

- **Executor:** claude-code
- **Bug:** BUG-4-108, bloqueio da auditoria Codex 15 (F4-P11 reaberto). Com `tradingName: null` e `otherCodes: {}`, ou `issuingCompany: ""` e `codeCVM: "ilegivel"`, a rejeição antecipada por falta de nome ou emissor vinha antes da conferência do código CVM e dos ISINs. Num universo de um emissor: saída 0, um rejeitado, cobertura de 100% e saúde `ok`.
- **Decisão:** Marcos, 18/12/2026.
- **Entrega:**
  - Em `b3_proventos`, `_desvio_do_cadastro` confere o código CVM e os ISINs do `GetDetail`. Roda antes da rejeição antecipada, que vira `ValueError` com o motivo de leiaute. `_desvio_de_leiaute` a reutiliza, sem mudar o caminho do cadastro completo.
  - O cadastro inteiro vazio (`{}`) segue rejeição legítima.
  - Espécie, datas e valores da relação continuam conferidos depois: sem nome de pregão, a relação nem é consultada.
  - Os scripts que chamam `b3_proventos.coletar` direto (`coletar_proventos_b3.py`, `levantamento_fase3.py`) recebem o mesmo `ValueError` nesses casos.
  - Mudança declarada: cadastro com nome e emissor nulos, sem `otherCodes` e diferente de `{}`, deixou de ser rejeição e virou falha de leiaute. Nos dados reais conhecidos, os 7 sem cadastro vieram como `{}` e os 88 sem ISIN com `otherCodes: []`: nenhum muda.
  - Documentação: a ficha (`docs/metodologia/fechamento.md`) diz que a conferência do cadastro vem antes de qualquer rejeição e troca «a cobertura subiria sem aviso» por «só com o aviso da D6»; `decisoes-fase4.md` ganhou a seção de 18/12/2026, com a leitura do controle a confirmar pelo Marcos; e `tests/regressao/README.md`, a linha do BUG-4-108. A decisão da retirada do `Ciclo` entra no F4-P19.
- **Controle do relatório (leitura a confirmar pelo Marcos):** o `{}` que a auditoria pede para preservar é o cadastro vazio. A instrução fala em «`otherCodes` `{}` com os demais campos bem formados», mas esse caso é falha de leiaute desde o BUG-4-103, e tratá-lo como rejeição reabriria o bug. Ele continua falha, agora fixado por um teste próprio no arquivo do BUG-4-108.
- **D27:** 6 casos falharam no código anterior (os dois cenários do relatório, cada um pela fila, pela saúde do fechamento e pela CLI de um emissor). O controle `{}` já passava.
- **Teste existente ajustado:** `test_cadastro_sem_nome_ou_emissor_e_erro`. O caso `{"tradingName": "", "issuingCompany": "X"}`, sem a chave `otherCodes`, era rejeição só porque a rejeição vinha antes da conferência; agora é falha de ISINs. O caso passou a trazer `otherCodes: None`, o leiaute válido, e o propósito do teste ficou igual. A entrada antiga ganhou um teste próprio, que exige a falha de ISINs e não a rejeição.
- **Mutação:** 298/320 (93,1%) nas funções tocadas: `_desvio_do_cadastro` 26/26, `_desvio_de_leiaute` 44/44 e `_coletar_sem_cache` 228/250. Os 22 sobreviventes estão em código anterior, como a comparação `codigo_confere`; nenhum está nas linhas novas.
- **Verificação:** suíte completa, Ruff e golden pelo `scripts/gate.py`. Banco real, Agendador e `piloto-bloco2.json` intactos.


### F4-P19 — retirada do ciclo semanal legado

- **Executor:** claude-code
- **Decisão:** Marcos, 18/12/2026. O ciclo semanal legado (`proventos_semanais.Ciclo`, inclusive `Ciclo.watchlist` e `Ciclo.coletar`) sai do escopo; a coleta de proventos é só a `Fila`.
- **Busca:** `git grep` em todo o código, scripts e lançadores (`scripts/*.sh`), fora dos testes. A única referência era o parâmetro opcional `ciclo_proventos` de `fechamento.fontes_padrao`, e a CLI (`cli._fontes_reais`) nunca o passa. Nenhum chamador de produção, CLI, script ou lançador. Só os testes usavam o `Ciclo`.
- **Retirado (refactor, sem mudança de comportamento da `Fila`):**
  - a classe `Ciclo`;
  - o parâmetro `ciclo_proventos` e o ramo dele em `fontes_padrao`;
  - o campo `Fonte.ultima_coleta_persistida` e o bloco `persistida` de `coletar_e_medir`, que só o ciclo preenchia. Com o campo sempre `None`, o bloco não fazia nada.
- **Testes:**
  - Saíram os testes que só exercitavam o `Ciclo`: os 13 de `test_pre_piloto_proventos.py`, com os auxiliares `_ciclo` e `_fechar`, e `test_ciclo_semanal_tambem_recusa` (BUG-4-104), 14 ao todo.
  - Dois deles cobriam a atomicidade da carga com o checkpoint (interrupção dentro de `gravar_proventos` e checkpoint recusado pelo banco), sem equivalente na `Fila`. Foram portados para a `Fila` no mesmo arquivo: a confirmação e a carga entram juntas ou não entram. Testes novos; nenhum existente mudou.
  - Os da `Fila` não mudaram.
  - `test_pre_piloto_proventos.py` mantém a B3 simulada, usada por oito arquivos, e ganhou `_legado`, que grava as linhas do ciclo nas tabelas antigas reaproveitando `_coletar_relacao`, `_validar` e `_gravar_relacao` da `Fila`.
  - Os dois testes de migração que usavam o `Ciclo` só para gerar dados legados (`test_migra_ambos_os_ciclos_…` e o `_copiar_base_pre_piloto` do piloto de 14 dias) passaram a usar `_legado`, com as mesmas asserções. Conferido antes: o dump de todas as tabelas, nas duas montagens e depois da migração, é idêntico byte a byte ao do `Ciclo`.
- **Regressão:** BUG-4-91 e BUG-4-92 tinham o teste no `Ciclo`. O registro aponta agora para os testes da `Fila` que cobrem o mesmo comportamento (tentativa diária e limite de timeouts com retomada). A ressalva do BUG-4-109 cai com o ciclo, sem teste.
- **Banco:** as tabelas antigas (`proventos_ciclos`, `proventos_ciclo_emissores`) não foram tocadas, e nenhuma migração.
- **Comentário:** `LIMITE_TIMEOUTS_CADASTRO` falava nos «900 s do ciclo»; agora, «da rodada».
- **Mutação:** `coletar_e_medir`, que perdeu o bloco `persistida`, ficou em 216/256 (84,4%): 204 com os quatro arquivos dirigidos, mais 12 dos 52 sobreviventes mortos quando foram rodados de novo com os 100 arquivos de teste que importam o fechamento. `fontes_padrao` só perdeu o ramo do ciclo; o resto não mudou desde a medição do F4-P15 (738/827, 89,2%).
- **Verificação:** suíte completa, Ruff e golden pelo `scripts/gate.py`: 6774 → 6762 passed (14 saem, 2 entram), 1 skipped e 1 xfailed iguais. Golden igual. `vulture` sem código morto novo.


### F4-P20 — leituras do F4-P18 decididas

- **Executor:** claude-code
- **Decisão:** Marcos, 18/12/2026. Confirmou as duas leituras que o F4-P18 deixou pendentes.
- **Entrega:** em `docs/decisoes/decisoes-fase4.md`, seção de 18/12/2026, as duas leituras passam a decididas:
  - o controle de rejeição legítima é o cadastro inteiro vazio `{}`; `otherCodes: {}` num cadastro completo é falha de leiaute (BUG-4-103);
  - a espécie fica fora da conferência antecipada porque vem na relação, e segue conferida depois.
- **Sem código:** o comportamento e os testes do F4-P18 já seguiam essas leituras. Banco, Agendador e `piloto-bloco2.json` intactos.


### F4-P21 — novo aceite do piloto (D8)

- **Executor:** claude-code
- **Decisão:** Marcos, 18/12/2026. Aceite independente de `e727f9d..81a040a` (correções das auditorias Codex 14, 15 e 16: backup sem disputa, leiaute estrito, BUG-4-108, retirada do Ciclo legado, D6 a D8), pela auditoria Codex 16 de 18/12/2026, com ressalvas.
- **Entrega:**
  - O texto do aceite está em `docs/decisoes/decisoes-fase4.md` e numa seção nova de `docs/operacao.md`. O commit deste registro é o aceite da D8: o piloto começa no primeiro fechamento automático `concluido` com SHA igual ou descendente dele, e os concluídos antes são ensaio. A seção «Início oficial do piloto» passou a citar a D8 no lugar da D4.
  - As ressalvas da auditoria Codex 16 foram para `docs/loop/pendencias.md`, sem nova rodada de correção. No bloco 2: forma do `codeCVM`, rito do `xfail` do BUG-4-108, evidência independente não reproduzida, gate de dez pregões, BUG-4-91/92 concentrados na `Fila` e BUG-4-48 aberto. No F4-D16: rodada inteira de `{}` com 100% de cobertura, só com o aviso da D6.
- **Agendador:** consultado só para leitura (`schtasks /query`). «Fechamento diario» e «Coleta de proventos» rodam os scripts de `/home/marcos/projetos/Sentinela_B3`, este checkout. Nada alterado; `piloto-bloco2.json` intacto.

### F4-P22 — registro das decisões D9 a D13 sobre a coleta de proventos

- **Executor:** claude-code
- **Status:** sucesso
- **Decisão:** Marcos, 18/12/2026, pelo diagnóstico do dia (só leitura e uma consulta ao vivo por endpoint): o `GetListedSupplementCompany` estoura os 30 s a qualquer hora; o corte de três timeouts só contava o `GetDetail`; as rodadas acabavam pelo prazo com 0, 0 e 6 confirmações (20h00 de 17/12, 08h00 e 14h00 de 18/12).
- **O que foi feito:** D9 a D13 em `decisoes-fase4.md` (seção nova de 18/12/2026) e na ficha do fechamento (§13), antes do código; itens F4-P22 a F4-P26 na fila, antes do checkpoint do bloco 2. Nenhum código mudou.
- **Testes:** sem mudança de código; gate pelo `scripts/gate.py`.
- **Resíduos:** nenhum.
- **Decisões que ficaram para o Marcos:** a alteração do limite da tarefa de coleta no Agendador (D11) espera a autorização dele.
- **Para o Marcos revisar:** o texto das cinco decisões.

### F4-P23 — timeout de leitura e corte por endpoint na coleta de proventos (BUG-4-110)

- **Executor:** claude-code
- **Status:** sucesso
- **Bug:** BUG-4-110, diagnóstico de 18/12/2026. O `GetListedSupplementCompany` estourava os 30 s a qualquer hora; o corte de três timeouts só contava o `GetDetail`, que respondia e zerava o contador. Cada emissor gastava cerca de 36 s, e as rodadas de 17/12 20h00, 18/12 08h00 e 14h00 acabaram pelo prazo de 900 s com 76, 72 e 77 requisições e 0, 0 e 6 confirmações.
- **Decisão:** Marcos, 18/12/2026 (D9 e D10).
- **O que foi feito:**
  - `b3_proventos`: `endpoint(url)` (o primeiro segmento depois da base, porque o base64 dos parâmetros pode conter "/"; achado da revisão) e `timeout_de(url)`; o `obter_json` lê com 30 s no `GetDetail` e no `GetListedCashDividends` e com 120 s no `GetListedSupplementCompany` (`TIMEOUT_COMPLEMENTO`). Vale para todo chamador do `obter_json`, inclusive os scripts.
  - `proventos_semanais.Orcamento`: o contador virou um por endpoint (`timeouts: dict`). Três `ReadTimeout` consecutivos do mesmo endpoint encerram a rodada (`LIMITE_TIMEOUTS_ENDPOINT`, que substitui `LIMITE_TIMEOUTS_CADASTRO`). Outra resposta do endpoint, sucesso ou outro erro, zera só o contador dele, como o `GetDetail` já fazia.
  - `docs/operacao.md` (coleta separada) e `tests/regressao/README.md` (BUG-4-110).
- **D27:** 4 casos em xfail estrito falharam no código anterior: complemento lento (a rodada seguia até o prazo, com 25 emissores), relação lenta, `GetDetail` que responde não zera o contador do complemento, e o timeout de 120 s do complemento. Dois controles já passavam: o corte do `GetDetail` e o sucesso do próprio endpoint que zera o contador. Marcas retiradas depois da correção.
- **Dificuldades:** o `ruff format` reformatava linhas alheias dos dois módulos (o formatador usa 88 colunas; os módulos seguem 100). Desfeito: o diff de produção traz só as linhas do item; o formato vale nos dois arquivos de teste novos. O teste do piloto de 14 dias roda num subprocesso e não serve na mutação; ficou fora da seleção dirigida.
- **Testes:** suíte pelo `scripts/gate.py`; 12 testes novos (6 na regressão, 6 em `tests/test_orcamento_proventos.py`, um deles com "/" no base64 do nome de pregão).
- **Mutação** (`outputs/F4-P23/mutar.py`, testes dirigidos): 45/57 (79%) → 56/58 (96,6%) com `tests/test_orcamento_proventos.py` e o `endpoint` corrigido: `endpoint` 8/10, `timeout_de` 5/5, `obter_json` 15/15, `Orcamento.encerrado` 3/3, `Orcamento.esgotado` 3/3 e `Orcamento.obter` 22/22. As 2 sobreviventes são equivalentes: `split("/")` e `split("/", 2)` dão o mesmo primeiro segmento.
- **Resíduos:** `outputs/F4-P23/` (mutar.py, rodar.sh e logs), fora do git.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** com o complemento em 120 s, um emissor lento pode levar até ~126 s; o corte por três timeouts do complemento limita a sequência a cerca de 6 min e 18 s. O prazo só é conferido antes de cada requisição: um complemento disparado perto do fim pode passar do prazo em até ~120 s (antes, ~30 s), dentro do limite da tarefa no Agendador.

### F4-P24 — orçamento de 1500 s nas coletas separadas de proventos (BUG-4-111)

- **Executor:** claude-code
- **Status:** sucesso
- **Bug:** BUG-4-111, diagnóstico de 18/12/2026. A coleta separada (14h00 e 20h00) tinha o mesmo prazo de 900 s do fechamento, curto com o complemento de 120 s (D9).
- **Decisão:** Marcos, 18/12/2026 (D11).
- **O que foi feito:**
  - `proventos_semanais.LIMITE_SEGUNDOS_COLETA = 1500`.
  - `cli.main`: o padrão de `--proventos-limite-segundos` passa a ser por comando: 1500 s em `proventos` e 900 s em `fechamento`; 300 requisições nos dois. A opção explícita continua valendo nos dois.
  - `docs/operacao.md`: o orçamento da coleta separada e o comando do Agendador para o limite de 40 min (`PT40M`), **não aplicado**: fica para a autorização do Marcos.
  - `tests/regressao/README.md`: BUG-4-111.
- **D27:** `test_coleta_separada_tem_1500_s` falhou no código anterior (a Fila da coleta recebia 900 s); o controle `test_fechamento_mantem_900_s` já passava. Marca retirada depois da correção.
- **Teste existente ajustado:** `test_argumentos_e_destino_de_cada_comando[proventos--lidas0]` fixava o padrão antigo de 900 s na coleta, que é o comportamento mudado pela D11. O esperado da coleta passou a 1500 s; o do fechamento segue 900 s, e o caso com opções explícitas não mudou.
- **Dificuldades:** a primeira tentativa passava o prazo por `_fontes_reais`, mas o parser já preenchia `proventos_limite_segundos` com 900 s, que tinha precedência. Desfeita; o padrão por comando no parser é a forma direta.
- **Testes:** suíte pelo `scripts/gate.py`; 2 testes novos.
- **Mutação** (`outputs/F4-P24/mutar.py`, `cli.main`, testes dirigidos): 418/422 (99,1%). As 4 sobreviventes estão em linhas anteriores ao item (textos de ajuda e o nome do comando `backfill`). A constante de módulo fica fora do mutmut.
- **Resíduos:** `outputs/F4-P24/`, fora do git.
- **Decisões que ficaram para o Marcos:** (1) autorizar o limite de 40 min da tarefa `\Sentinela\Coleta de proventos` (comando em `docs/operacao.md`); (2) a espera de 20 min do fechamento pela trava da coleta (`ESPERA_DA_COLETA`) ficou menor que a coleta de até 1500 s: pendência registrada.
- **Para o Marcos revisar:** a pendência da espera da trava.

### F4-P25 — registro por requisição nas rodadas de proventos (BUG-4-112)

- **Executor:** claude-code
- **Status:** sucesso
- **Bug:** BUG-4-112, diagnóstico de 18/12/2026. A rodada não registrava as requisições: o endpoint de cada timeout teve de ser reconstruído pelos intervalos de `ultima_tentativa` entre os emissores.
- **Decisão:** Marcos, 18/12/2026 (D12).
- **O que foi feito:**
  - `proventos_semanais.Orcamento`: cada requisição grava `endpoint`, `emissor` (código CVM em curso), `duracao_s` (3 casas, por um relógio próprio, `perf_counter`, com a pausa de 2 s do transporte) e `resultado`. Os resultados são `sucesso`, `timeout`, `http`, `leiaute` (corpo ilegível no transporte) e `conexao`. O último não estava na lista da D12, mas o erro de rede precisava de um nome.
  - A recusa de leiaute na coleta (cadastro, relação ou complemento fora do formato) marca como `leiaute` a última requisição do emissor (`recusar_leiaute`, chamado por `Fila._tentar_no_orcamento`). A rejeição definitiva não marca nada.
  - A linha da rodada em `<banco>.proventos.rodadas` ganhou `requisicoes`, com as requisições da watchlist e do universo na ordem em que saíram.
  - `rodadas_rejeitadas` (D6) devolve só o início e as contagens, como antes. Sem isso, a lista de requisições iria para a saúde do fechamento.
  - `docs/operacao.md` e `tests/regressao/README.md` (BUG-4-112).
- **D27:** `test_rodada_registra_cada_requisicao` falhou no código anterior (`KeyError: 'requisicoes'`) e passou depois da correção.
- **Teste existente ajustado:** o auxiliar `_rodadas` de `tests/test_rejeicao_em_massa.py` compara a linha inteira do arquivo. Agora tira `requisicoes`, exigindo que seja lista, e compara a visão da D6; o auxiliar ganhou essa conferência de tipo, e as asserções dos testes não mudaram. Os dois testes da saúde (`rodadas_com_rejeicao_em_massa`) passaram sem mudança, com a leitura limitada às três chaves.
- **Dificuldades:** a primeira versão media a duração com o `monotonic` do prazo, e o teste do BUG-4-94, que roteiriza as leituras desse relógio, quebrou no gate. A duração passou a usar o `perf_counter`; o prazo lê o relógio como antes, e nenhum teste existente mudou por isso.
- **Testes:** suíte pelo `scripts/gate.py`; 1 regressão e 2 testes novos em `tests/test_orcamento_proventos.py` (6 casos: 5 classificações e a recusa de leiaute).
- **Mutação** (`outputs/F4-P25/mutar.py`, testes dirigidos): 190/212 (89,6%) → 197/212 (92,9%) com os casos de classificação e de recusa. Por função: `_resultado` 8/8, `Orcamento.obter` 45/45, `_anotar` 15/15, `recusar_leiaute` 20/20, `_tentar_no_orcamento` 9/9, `Fila.coletar` 49/49, `rodadas_rejeitadas` 47/50 e `Fila.watchlist` 4/16. As 15 sobreviventes estão em linhas anteriores ao item: o `decode("utf-8")` das rodadas, equivalente, e as mensagens e chaves da `watchlist`, fora da seleção dirigida.
- **Resíduos:** `outputs/F4-P25/`, fora do git.
- **Decisões que ficaram para o Marcos:** nenhuma nova.
- **Para o Marcos revisar:** a recusa de leiaute marca a última requisição do emissor, que pode não ser a do campo defeituoso; a requisição barrada pelo orçamento não sai e não entra no registro; o resultado `conexao`, fora da lista da D12; e o tamanho da linha da rodada (~90 bytes por requisição, até ~27 KB com 300 requisições).

### F4-P26 — complemento vazio e degradado é falha de coleta, não rejeição (BUG-4-113)

- **Executor:** claude-code
- **Status:** sucesso
- **Bug:** BUG-4-113. Na rodada das 14h00 de 18/12/2026, 6 dos 9 rejeitados saíram por «complemento sem proventos para conferir», com o complemento lento, perto do timeout. Qualquer complemento com as duas listas vazias virava rejeição definitiva e contava na cobertura, mesmo sem a identificação do emissor.
- **Decisão:** Marcos, 18/12/2026 (D13).
- **O que foi feito:**
  - `b3_proventos`: `_complemento_completo` confere `code` igual ao emissor do `GetDetail`, `codeCVM` igual ao código consultado (zeros à esquerda ignorados), `tradingName` preenchido e as listas `cashDividends`, `stockDividends` e `subscriptions`. O resultado vai para `Relacao.complemento_completo`, com padrão `True` para quem monta a relação direto.
  - `proventos_semanais._validar`: com o código CVM conferido e sem o vazio comprovado, a rejeição por complemento sem proventos e com o complemento incompleto vira `ValueError("complemento da B3 incompleto: ...")`. É falha de coleta: sem rejeição gravada, sem cobertura, e o emissor volta na próxima rodada. As outras rejeições e o vazio comprovado não mudam.
  - O complemento truncado já era falha, porque o JSON não abre no `obter_json`.
  - `docs/operacao.md`, a ficha (§13, com a leitura de «completo») e `tests/regressao/README.md`.
- **D27:** os 7 casos degradados (sem identificação, `code` nulo ou de outro emissor, `codeCVM` de outro código, nome vazio, sem `subscriptions` ou com ela nula) falharam em xfail estrito no código anterior: viravam rejeição. Os 3 controles completos, inclusive o `codeCVM` com zeros à esquerda e inteiro, já passavam e seguem rejeição. Marcas retiradas depois da correção.
- **Verificação ao vivo (sem gravar, 16h20 a 16h34):** a reconsulta dos 6 rejeitados das 14h não chegou ao complemento, porque o `GetDetail` deu timeout para os seis. Dos 5 emissores da fila, 4 deram timeout no `GetDetail`; a VAMO respondeu e o complemento levou 89,6 s, completo, com 17 chaves (`code`, `codeCVM`, `tradingName` e as três listas). Nenhum HTTP 429 ou bloqueio.
- **Testes:** suíte pelo `scripts/gate.py`; 14 casos novos na regressão.
- **Mutação** (`outputs/F4-P26/mutar.py`, testes dirigidos): 72/84 (85,7%) → 74/84 (88,1%) com o código terminado em zero e a mensagem exata. `_complemento_completo` 37/43 e `_validar` 37/41. Sobreviventes equivalentes: o padrão do `get("codeCVM")` (`None`, `"XXXX"` ou nenhum, que não igualam um código), `lstrip(None)` e `lstrip("XX0XX")` em códigos só de dígitos sem espaço, e o `"XXXX"` no lugar da identidade nula. As do `_validar` na paginação são anteriores ao item.
- **Resíduos:** `outputs/F4-P26/`, fora do git; o roteiro da verificação ao vivo ficou na pasta de rascunho da sessão.
- **Decisões que ficaram para o Marcos:** o critério de «completo» é leitura do executor (pendência registrada).
- **Para o Marcos revisar:** não há amostra real de complemento degradado; o critério vem do formato do complemento completo.

### F4-P27 — registro das decisões D14 a D16 e limite de 40 min na tarefa de coleta

- **Executor:** claude-code
- **Status:** sucesso
- **Decisão:** Marcos, 18/12/2026 (noite).
- **O que foi feito:**
  - **Agendador (autorizado pelo Marcos):** a tarefa `\Sentinela\Coleta de proventos` passou de `PT30M` para `PT40M` pelo comando de `docs/operacao.md`. Conferido com `Get-ScheduledTask`: estado `Ready`, gatilhos das 14h00 e 20h00, `IgnoreNew`, `StartWhenAvailable`. `Get-ScheduledTaskInfo`: última execução às 14h00 de 18/12 com resultado 0, próxima às 20h00 de 18/12, nenhuma perdida.
  - `docs/operacao.md`: o bloco de registro do zero passou a 40 min, e o parágrafo do limite registra a aplicação.
  - `decisoes-fase4.md`: D14 (limite aplicado), D15 (espera de 45 min pela trava da coleta, implementada no F4-P28) e D16 (as 6 rejeições das 14h00 de 18/12 ficam e expiram pela janela de 14 dias).
  - Fila: F4-P27 e F4-P28.
- **Testes:** sem mudança de código; gate pelo `scripts/gate.py`.
- **Resíduos:** nenhum.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** a coleta das 20h00 de 18/12 já roda com o limite novo e com o código de `b9516a9`.

### F4-P28 — espera de 45 min do fechamento pela trava da coleta (BUG-4-114)

- **Executor:** claude-code
- **Status:** sucesso
- **Bug:** BUG-4-114, pendência do F4-P24. O fechamento esperava a trava da coleta de proventos só 20 min (`ESPERA_DA_COLETA = 1200`). A coleta separada pode durar até 1500 s, mais o último complemento de até 120 s, e a tarefa vai até 40 min (D14). Com as duas tarefas disparadas juntas no logon, o fechamento desistia com saída 3, sem linha em `fechamentos`.
- **Decisão:** Marcos, 18/12/2026 (noite), D15.
- **O que foi feito:**
  - `fechamento.ESPERA_DA_COLETA = 2700` (45 min), com o comentário da D15.
  - `docs/operacao.md` (coleta separada), a ficha (§13, D15) e `tests/regressao/README.md` (BUG-4-114).
  - `pendencias.md`: linha de resolução da pendência do F4-P24.
  - `scripts/fechamento-wsl.sh`: o comentário do cabeçalho sobre a saída 3 passou de 20 para 45 min (apontado pela revisão).
- **D27:** 5 casos em xfail estrito falharam com os 20 min: a coleta que solta a trava aos 21, 27, 40 e 44 min libera o fechamento, e a coleta presa desiste exatamente aos 45 min. Os 2 controles (5 e 19 min) já passavam. Marcas retiradas depois da correção.
- **Teste existente ajustado:** `test_coleta_presa_alem_do_prazo_vira_tentativa_registrada` (BUG-4-99) roteirizava o relógio com o prazo antigo fixo (`0, 1199, 1200`). Passou a ler `fechamento.ESPERA_DA_COLETA` (`0, prazo - 1, prazo`), com o mesmo propósito e as mesmas asserções.
- **Testes:** suíte pelo `scripts/gate.py`; 7 casos novos.
- **Mutação** (`outputs/F4-P28/mutar.py`, testes dirigidos): a mudança é uma constante de módulo, que o mutmut não muta. A regressão a fixa pelo comportamento (44 min libera, 45 min desiste). `_executar_com_trava`, que a usa, ficou em 56/65 (86,2%). As 9 sobreviventes estão no ramo do banco em memória, anterior ao item e fora da seleção dirigida, ou são trocas de caixa no `PRAGMA`. O `trava_da_coleta`, gerador decorado com `@contextmanager`, não gera mutantes.
- **Resíduos:** `outputs/F4-P28/`, fora do git.
- **Decisões que ficaram para o Marcos:** nenhuma.
- **Para o Marcos revisar:** com 45 min de espera, um fechamento disparado junto com a coleta pode começar até 45 min depois.

### F4-P29 — pesquisa do Focus em sexta de feriado (BUG-4-115)

- **Executor:** claude-code (nuvem)
- **Status:** sucesso
- **Bug:** BUG-4-115, achado P1 da revisão de 22/12/2026. A primeira correção (`c82402a`) era só local e se perdeu com o SSD; esta foi refeita do zero a partir do relatório.
- **Autorização:** Marcos, 24/12/2026, com push só em `claude/project-thread-nlsy1z`, sem PR.
- **O que foi feito:**
  - `macro.edicoes_focus`: a pesquisa recua da sexta de feriado ao dia útil anterior, pelo calendário interbancário já usado no CDI.
  - `macro._pib_do_banco`: por dia de publicação, vale a linha da coleta mais recente. Sem isso, a linha antiga com a data do feriado seguia escolhida.
- **D27:** 9 dos 10 casos falharam antes da correção; o controle (sexta útil) já passava.
- **Testes:** suíte completa com F4-P29 e F4-P30: 6821 passed, 1 skipped, 1 xfailed e 1 falha do ambiente (`test_script_wsl_log_sem_escrita_tem_codigo_proprio`, que só falha como root). Mutação não rodada.
- **Resíduos:** nenhum.
- **Para o Marcos revisar:** se a agenda do Focus de 2027 continuar vazia na API do BCB, a edição de 04/01 não aparece e a fonte passa da tolerância em 05/01. Isto não foi corrigido.

### F4-P30 — ZIPs da CVM na virada do ano (BUG-4-116)

- **Executor:** claude-code (nuvem)
- **Status:** sucesso
- **Bug:** BUG-4-116, achados P2 e F1 da revisão de 22/12/2026. A primeira correção (`f001219`) se perdeu com o SSD; esta foi refeita do zero a partir do relatório.
- **Autorização:** a mesma do F4-P29.
- **O que foi feito:** `fechamento._zips_da_cvm` baixa, para DFP, ITR, FCA, FRE e Informe, o ano anterior e o corrente, cada um na sua etapa; um ano que falha não impede o outro. `fechamento._zip_do_ano_corrente` aceita o 404 do ano corrente só enquanto nenhum arquivo dele foi carregado; depois disso, ou com outro erro, continua falha.
- **D27:** os 7 casos iniciais falharam antes da correção; o do `Backfill` real entrou depois dela.
- **Testes existentes ajustados:** `test_bug_4_87` e `test_etapas_do_backfill_reaproveitam_e_falham_com_o_motivo` esperavam só o ano de D; passaram a esperar os dois anos, com o mesmo propósito.
- **Testes:** suíte do F4-P29. Mutação não rodada.
- **Resíduos:** nenhum.
- **Para o Marcos revisar:** o fechamento passa a baixar cinco ZIPs a mais por dia; a carga pula o hash já carregado.

### F4-P31 — agenda do Focus vazia na virada do ano (BUG-4-117)

- **Executor:** claude-code (nuvem)
- **Status:** sucesso
- **Bug:** BUG-4-117, o risco aberto no F4-P29. Conferido em 24/12/2026: a agenda do BCB vai até 28/12/2026 e a de 2027 vem vazia.
- **Autorização:** pedido do Marcos de 24/12/2026 («prepare»).
- **O que foi feito:** `macro.edicoes_focus_inferidas`, usada em `MacroProvider.pib` e em `gravar_series`. Só com a agenda do ano da coleta vazia, a edição de cada semana é inferida no primeiro dia útil, às 8h30 (Quarta-feira de Cinzas, 14h). A linha leva aviso no detalhe, na proveniência e no log. Quando a agenda oficial sair, ela prevalece.
- **O que não muda:** o valor do PIB continua vindo só das linhas da pesquisa no BCB; sem elas, a leitura se abstém e a fonte vira incidente. Nenhuma tolerância mudou.
- **Conferência do padrão:** a regra reproduz as agendas oficiais inteiras de 2025 e 2026 (52 edições cada). Difere em 25/07/2023 e em 14 edições de 30/01 a 30/04/2024, publicadas depois do primeiro dia útil da semana.
- **D27:** os casos falharam antes da correção.
- **Testes:** suíte completa, em quatro partes paralelas: 6831 passed, 1 skipped, 1 xfailed e 1 falha do ambiente (`test_script_wsl_log_sem_escrita_tem_codigo_proprio`, que só falha como root). Mutação não rodada, sem revisão independente.
- **Resíduos:** nenhum.
- **Para o Marcos revisar:** se o BCB publicar um dia depois do inferido, a edição fica datada na segunda até a agenda oficial corrigir. A tolerância do Focus em semana de segunda-feira de feriado foi para `pendencias.md`.
