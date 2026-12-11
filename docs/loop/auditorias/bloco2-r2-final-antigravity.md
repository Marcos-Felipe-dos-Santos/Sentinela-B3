# Reauditoria Independente — Fase 4, Bloco 2 (R2 · Fechamento dos Bloqueios Remanescentes)

Editado só para remover caminhos locais do autor (11/12/2026)

- **Auditor:** Antigravity (somente leitura durante a verificação; arquivo gravado a pedido do mantenedor)
- **Data:** 11/12/2026
- **Branch / Alvo auditado:** `v2/fase-4` @ `4ca360aaccc4c5cb1157c2efeabb2782e509f964` (`HEAD` verificado exatamente em `4ca360a`)
- **Intervalo auditado:** `56648c577cee7d6a2b4153c10bb4be05d3b63ad2..4ca360aaccc4c5cb1157c2efeabb2782e509f964` (5 commits, `Executor: codex`)
- **Parecer de referência:** `outputs/auditorias/reauditoria-bloco2-r2-antigravity.md` (base `56648c5`)
- **Veredito final da R2:** **`APROVADO`** *(com decisão formal pendente / ressalva não bloqueante registrada para o calendário de publicação do CSV do Tesouro Direto em dia sem novas ofertas)*

---

## Commits do intervalo `56648c5..4ca360a`

1. `6702419` — `test: cover surviving R2 operational mutants`
2. `a0da1f7` — `fix: use the interbank calendar for the CDI publication cutoff`
3. `2feb66d` — `test: verify strict ZIP refresh and source diagnostics`
4. `233d698` — `test: read a valid quote across blank COTAHIST lines`
5. `4ca360a` — `docs: record block two mutation and publication evidence`

---

## 1. Confirmação das regressões e dos alvos antes sem medição

Todos os bloqueios de mutação apontados em `outputs/auditorias/reauditoria-bloco2-r2-antigravity.md` (linhas 65–75) foram convertidos em **testes versionados em `tests/`** (substituindo as sondas não versionadas da rodada anterior) e os três helpers antes `not checked` foram efetivamente medidos:

- **COTAHIST (`b3_cotahist.verificar_estrutura`):** `tests/regressao/test_bug_4_79_cotahist_sem_precos.py:44-83` (`6702419`, `2feb66d`, `233d698`) — exige mensagem exata `^COTAHIST sem trailer 99$` e `^COTAHIST sem cabeçalho 00 com data válida$`, rejeita arquivo só com trailer sem header `00`, e valida ZIP íntegro com linhas vazias antes e depois do trailer `99`, lendo também uma cotação posicional de 245 caracteres via `ler_zip`. Matou `mutmut_13`, `mutmut_15` (`b"XX99XX"`) e `mutmut_1..9, 12..19`. **Parecer: ENCERRADO.**
- **Montagem do `E:` (`backup_diario._drive_e_montado`):** `tests/regressao/test_bug_4_72_backup_sem_montagem_e.py:37-60` (`6702419`) — 7 casos parametrizados validando leitura de `/proc/self/mountinfo`, positivos (`drvfs` em `E:`, `9p` em `e:` com `aname=drvfs;`) e negativos (`9p` sem `aname=drvfs;`, `aname=drvfs2;`, `ext4`, origem `F:`, ponto `/mnt/f`). Matou `mutmut_39` (`return False` fixo) e os demais mutantes semânticos. **Parecer: ENCERRADO.**
- **Falha em dia sem pregão (`fechamento._falha_sem_pregao`):** `tests/regressao/test_bug_4_80_gate_estado_final.py:50-85` (`6702419`) — 9 casos parametrizados cobrindo coleta anterior, igual e posterior ao instante da falha (`10:59:59Z`, `11:00:00Z`, `11:00:01Z` contra `08:00:00-03:00`), cobertura de outra data, ausência de coleta, múltiplas falhas (`05` e `06`) e pregão (`04`) no intervalo antes de dia sem pregão. Matou todos os 13 mutantes do laço (`12..21, 24..26`). **Parecer: ENCERRADO.**
- **Corte macro (`macro.ultima_data_publicada` e `macro.ultima_data_publicada_cdi`):** `tests/regressao/test_bug_4_85_macro_corte_publicacao.py:46-73` (`6702419`) e `tests/regressao/test_bug_4_89_cdi_calendario_interbancario.py:1-21` (`a0da1f7`, isolado da fixture em `2feb66d`) — cobriram entrada em `UTC` e `Asia/Tokyo` com `TZ=UTC` (mata `mutmut_3`), feriado isolado em `21/04/2026` (mata `mutmut_14`), sexta-feira feriada `03/04/2026` preservando quinta `02/04` (mata `mutmut_24`) e o corte interbancário do CDI em `02/01/2023`. **Parecer: ENCERRADO.**
- **Alvos antes `not checked` (`carregar_fontes`, `_zip_do_ano`, `_git_piloto`):**
  - `tests/test_referencia_fontes.py:710-793` (`2feb66d`) — exercita `_zip_do_ano(..., atualizar=True)` com cache aquecido para falha de rede (`ConnectionError`) e ZIP inválido (`BadZipFile`) preservando a cópia anterior, e `carregar_fontes(..., atualizar=True)` renovando cadastro, FCA e Informe sobre cache quente e conferindo proveniência.
  - `tests/test_git_piloto.py:1-24` (`6702419`) — testa `_git_piloto` em repositório Git temporário (diretório de trabalho derivado de `REGISTRO_PILOTO` e propagação de `CalledProcessError` com `stderr`).
  - **Parecer: ENCERRADO** (todos medidos e `>= 80%` mesmo no bruto).

---

## 2. Conferência da matriz de mutação (bruto vs. ajustado) e equivalentes

Conferimos diretamente os arquivos `.meta` e os fontes instrumentados em `../../.cache/sentinela-testes-codex/reauditoria-r2-final/mutacao.Zak0uh/mutants/` (gerados sobre `2feb66d` e reexecutado para `verificar_estrutura` em `233d698`), confrontando com `outputs/auditorias/reauditoria-bloco2-r2-evidencias/matriz-mutacao.txt` e `docs/loop/auditorias/bloco2-r2-mutacao-g4.md` (linhas 46–88). Todas as contagens conferem exatamente:

| Alvo (`módulo.função`) | Mortos / Total | Bruto | Sobreviventes no `.meta` | Equivalentes validados | Ajustado | Parecer |
| :--- | :---: | :---: | :--- | :--- | :---: | :--- |
| `b3_cotahist.verificar_estrutura` | `17 / 19` | **89,47%** | `10, 11` | `10, 11` (2) | **100,00%** | **APROVADO** |
| `backup_diario._drive_e_montado` | `33 / 40` | **82,50%** | `1, 6, 11, 12, 14, 21, 22` | `6, 11, 12, 14, 21, 22` (6) | **97,06%** | **APROVADO** |
| `fechamento._falha_sem_pregao` | `21 / 27` | **77,78%** | `7, 8, 10, 11, 22, 23` | `7, 8, 10, 11, 22, 23` (6) | **100,00%** | **APROVADO** |
| `macro.ultima_data_publicada` | `24 / 24` | **100,00%** | — | 0 | **100,00%** | **APROVADO** |
| `macro.ultima_data_publicada_cdi` | `6 / 6` | **100,00%** | — | 0 | **100,00%** | **APROVADO** |
| `fontes.carregar_fontes` | `252 / 285` | **88,42%** | 33 mutantes | `18, 19` (2) | **89,05%** | **APROVADO** |
| `fontes._zip_do_ano` | `40 / 45` | **88,89%** | `15, 27, 34, 38, 39` | `15` (1) | **90,91%** | **APROVADO** |
| `fechamento._git_piloto` | `16 / 16` | **100,00%** | — | 0 | **100,00%** | **APROVADO** |

### Validação direta dos equivalentes

1. **`_falha_sem_pregao` (`7, 8, 10, 11, 22, 23`) — PROCEDENTE (`77,78% -> 100,00%`):**
   Conferidos diretamente em `mutacao.Zak0uh/mutants/sentinela/services/fechamento.py` (linhas 9978–10293) e `fechamento.py.meta` (linhas 353–379):
   - `7` / `8`: `"select dia, coalesce(fim, inicio) from fechamentos "` / `"SELECT DIA, COALESCE(FIM, INICIO) FROM FECHAMENTOS "`
   - `10` / `11`: `"where dia > ? and dia < ? and estado in (?, ?)"` / `"WHERE DIA > ? AND DIA < ? AND ESTADO IN (?, ?)"`
   - `22` / `23`: `"select 1 from precos where data = ? and julianday(coleta) <= julianday(?) limit 1"` / `"SELECT 1 FROM PRECOS WHERE DATA = ? AND JULIANDAY(COLETA) <= JULIANDAY(?) LIMIT 1"`
   - Todos os 6 alteram **exclusivamente a caixa** de palavras-chave SQL, funções nativas (`COALESCE`, `julianday`) e identificadores ASCII não citados no SQLite; todos os valores são passados via `?` e não há caminhos JSON nem literais comparados. Semanticamente idênticos no SQLite — o ajuste de **77,78% bruto para 100% ajustado é plenamente justificado**.
2. **`verificar_estrutura` (`10, 11`) — PROCEDENTE (`89,47% -> 100,00%`):**
   Em `mutacao.Zak0uh/mutants/sentinela/data/providers/b3_cotahist.py` (linhas 2939–2962), `10` (`ultima = None`) e `11` (`ultima = b"XXXX"`) mudam apenas o valor inicial antes do laço; como `data_de_geracao(zip_path)` já validou que existe uma primeira linha com prefixo `"00"` e data válida (logo `linha.strip()` verdadeiro), `ultima` é invariavelmente sobrescrita antes de `ultima.startswith(b"99")`.
3. **`_drive_e_montado` (`6, 11, 12, 14, 21, 22`) — PROCEDENTE (`82,50% -> 97,06%`):**
   Em `mutacao.Zak0uh/mutants/sentinela/services/backup_diario.py` (linhas 4334–4639): `6` (`"UTF-8"`) é equivalente em Python; `11, 12, 14` (`split`/`rsplit`/`maxsplit=2` em `" - "`) e `21, 22` (`rsplit`/`maxsplit=3` em `sistema`) são equivalentes sob a especificação de `/proc/<pid>/mountinfo` do kernel Linux (um único separador `" - "` seguido por exatamente 3 campos sem espaço literal, pois espaços são escapados em octal `\040`). O mutante `1` (`encoding=None`) foi corretamente mantido no denominador. Mesmo sem descontar equivalentes, o bruto (`82,50%`) já supera `80%`.
4. **`carregar_fontes` (`18, 19`) e `_zip_do_ano` (`15`) — PROCEDENTE (`88,42% -> 89,05%` e `88,89% -> 90,91%`):**
   Em `sentinela/data/referencia/fontes.py:49-60`, com `atualizar=True`, `if not atualizar and ...` faz curto-circuito e nunca lê `agora` (justifica `carregar_fontes/18` e `_zip_do_ano/15`), e `if eh_zip:` trata `False` e `None` identicamente (justifica `carregar_fontes/19`). Ambos já superam `80%` no bruto.

---

## 3. Avaliação de G4 — CDI e Tesouro Direto separadamente

### 3.1 CDI (SGS 12) — **APROVADO / ENCERRADO**
- **Commit `a0da1f7` (`fix: use the interbank calendar for the CDI publication cutoff`):**
  - Introduziu `_feriados_interbancarios(ano)` e `_dia_util_cdi(data)` em `sentinela/data/providers/macro.py:74-109` (feriados nacionais fixos + 20/11 a partir de 2024 + Carnaval, Sexta-Feira Santa e Corpus Christi, preservando `24/12` útil e o último dia útil bancário do ano conforme Resolução CMN 4.880 arts. 3 e 6 e metodologia DI da B3), parametrizou `ultima_data_publicada(..., *, dia_util=_dia_util)` e criou `ultima_data_publicada_cdi(instante)`.
  - Atualizou os dois consumidores de corte do CDI: `sentinela/services/fechamento.py:1315` (`ate_cdi = macro.ultima_data_publicada_cdi(coleta)`) e `sentinela/services/risco.py:751` (`retorno_do_backtest`).
  - A regressão `BUG-4-89` em `tests/regressao/test_bug_4_89_cdi_calendario_interbancario.py:1-21` (criada em `a0da1f7` e desacoplada da fixture externa em `2feb66d`) reproduziu o vermelho em `56648c5` (`outputs/auditorias/reauditoria-bloco2-r2-evidencias/g4-red.txt`: `2022-12-29 != 2022-12-30` às `14:17` de `02/01/2023`) e passa com `date(2022, 12, 30)` após `a0da1f7`, sustentada pela resposta oficial do SGS 12 arquivada em `outputs/auditorias/reauditoria-bloco2-r2-evidencias/sgs12-2022.json` (`0.050788` em `29/12/2022` e `30/12/2022`) e por `tests/regressao/test_bug_3_32_cdi_em_dia_sem_pregao_b3.py`.
  - *Nota técnica não bloqueante:* `_dia_util_cdi` e `_feriados_interbancarios` ficaram fora do glob de mutação (`null` em `macro.py.meta`), enquanto `ultima_data_publicada_cdi` (`6/6`) e `ultima_data_publicada` (`24/24`) fecharam em 100%.

### 3.2 Tesouro Direto — **DECISÃO FORMAL PENDENTE (RESSALVA NÃO BLOQUEANTE)**
- **Evidência coletada (`outputs/auditorias/reauditoria-bloco2-r2-evidencias/fontes-g4.txt`):** o CSV oficial `precotaxatesourodireto.csv` traz datas-base em `29/12/2022` (29 linhas), `02/01/2023` (27), `23/12/2025` (58), `30/12/2025` (58) e `02/01/2026` (57), e **zero linhas** em `30/12/2022`, `24/12/2025` e `31/12/2025`. Isso confirma que a **data-base** do Tesouro difere do CDI nesses dias. O que permanece sem comprovação nas fontes públicas consultadas (dicionário `Taxa.pdf` e aviso de fim de ano de 2025) é se o **arquivo CSV** no Tesouro Transparente é atualizado às `07h21` em um dia útil bancário sem novas ofertas (ex.: se a data-base `29/12/2022` já estaria publicada às `07h21` de `30/12/2022` ou apenas às `07h21` de `02/01/2023`).
- **Classificação e critério aplicável:**
  - **Não é bloqueio para a R2** — é uma **decisão formal pendente (ressalva registrada em `docs/loop/pendencias.md:540-547`)**.
  - **Critério 1 (`AGENTS.md` — Regra fundamental: especificação externa):** só se escreve código/teste quando há definição externa de "correto"; na ausência de prova sobre publicação do CSV em dia sem negociação, alterar o calendário do Tesouro por suposição violaria essa regra.
  - **Critério 2 (`docs/decisoes/decisoes-fase4.md:550-553` — Decisões de 09/12/2026, item 4):** o comportamento vigente (`ultima_data_publicada(..., PUBLICACAO_TESOURO)` com `_dia_util` listado) cumpre a regra das `07h21` e é **conservador** (no limite de vésperas sem pregão, adia a elegibilidade em vez de antecipá-la, sem risco de *look-ahead*).
- **Evidência que resolveria a dúvida:**
  1. **Captura empírica carimbada** dos metadados do recurso `precotaxatesourodireto.csv` no CKAN do Tesouro Transparente (`Last-Modified`, `ETag` e `last_modified`/`metadata_modified` via API `resource_show`, mais `MAX(Data Base)` do CSV) coletados **antes e depois das 07h21** em um dia útil bancário sem negociação/novas ofertas no Tesouro Direto (como `24/12` útil, último dia útil bancário de dezembro ou dia de suspensão anunciada); **ou**
  2. **Documentação ou resposta oficial da STN / Tesouro Transparente** informando se a rotina de publicação do dataset `df56aa42-484a-4a59-8184-7676580c81e3` segue o calendário bancário (ANBIMA/CMN) ou apenas dias com abertura de negociação no Tesouro Direto — seguida de decisão formal do mantenedor.

---

## 4. Rastreabilidade por SHA — Verificado Diretamente vs. Relatado pelo Executor

### Verificado diretamente nesta reauditoria
- **Git e integridade da árvore (`4ca360aaccc4c5cb1157c2efeabb2782e509f964`):**
  - `git rev-parse HEAD` = `4ca360aaccc4c5cb1157c2efeabb2782e509f964`.
  - `git diff --check 56648c5..4ca360a` -> `exit 0`.
  - `git diff --exit-code 233d698 4ca360a -- sentinela/ tests/ pyproject.toml pytest.ini` -> `exit 0` (`4ca360a` é estritamente documental; código e testes de `4ca360a` são byte a byte idênticos aos de `233d698`).
  - `git diff --exit-code 2feb66d 4ca360a -- sentinela/` -> `exit 0` (código de produção mutado em `2feb66d` é byte a byte idêntico ao de `233d698` e `4ca360a`).
  - `git diff --exit-code 56648c5 4ca360a -- docs/loop/auditorias/piloto-bloco2.json tests/regressao/test_bug_4_74_informe_com_cabecalho_invalido.py tests/regressao/test_bug_4_75_fechamento_publica_antes_do_estado.py tests/regressao/test_bug_4_84_gate_inicio_do_piloto.py tests/regressao/test_bug_4_86_saude_sem_data_de_coleta.py` -> `exit 0` (regressões aprovadas na rodada anterior e `piloto-bloco2.json` intactos).
  - Golden preservado: `git rev-parse <sha>:tests/fixtures/golden_motores.jsonl` = `35161299ae260e716855c3bba8068fa5b4681baf` em `56648c5` e `4ca360a`.
- **Inspeção direta do diff (`56648c5..4ca360a`), dos commits (`a0da1f7`, `2feb66d`, `233d698`), dos testes versionados e dos artefatos brutos de mutação:**
  - Leitura direta dos `.meta` (`b3_cotahist.py.meta`, `backup_diario.py.meta`, `fechamento.py.meta`, `macro.py.meta`, `fontes.py.meta`) e das funções mutadas em `../../.cache/sentinela-testes-codex/reauditoria-r2-final/mutacao.Zak0uh/mutants/`, confirmando todas as contagens e todos os equivalentes (incluindo os 6 de caixa SQL em `_falha_sem_pregao`).

### Relatado pelo executor em logs carimbados (não reexecutado no WSL nesta sessão)
- **Suíte completa no WSL (`233d698` ≡ `4ca360a` em código/testes):** `6512 passed, 1 skipped, 1 xfailed, 1 warning` em `109,63s` (`outputs/auditorias/reauditoria-bloco2-r2-evidencias/suite-cotahist.txt`). *(Tentativa de reexecução local no Python Windows sobre `\\wsl$` foi abortada por lentidão/bloqueio de importação no UNC, sem alteração do repositório.)*
- **Rodada dirigida de regressões (`2feb66d`):** `108 passed` em `1,71s` (`outputs/auditorias/reauditoria-bloco2-r2-evidencias/regressoes.txt`).
- **Execução do `mutmut 3` no WSL:** `409` mortos / `53` sobreviventes nos 8 alvos (0 `not checked`, 0 `timeout`, 0 `suspicious`), em `2feb66d` (`mutacao-final.txt`) e reexecução de `verificar_estrutura` em `233d698` (`mutacao-cotahist.txt`); prova de falha dos 3 mutantes antigos de `ultima_data_publicada` (`3, 14, 24`) contra as novas regressões (`vermelhos-mutantes-auditados.txt`).
- **Ruff (`233d698` ≡ `4ca360a`):** `All checks passed!` nos gates (`--select E9,F63,F7,F82 .` e `sentinela/methods sentinela/data`) em `ruff-gates.txt`; `154` avisos pré-existentes estáveis em `006d3da -> 233d698` (`0` novos) em `ruff-comparacao.txt`.

---

## 5. Resumo por item e veredito final

| Item auditado | SHA vinculado | Parecer |
| :--- | :---: | :--- |
| 1. Regressões COTAHIST, montagem `E:`, falha sem pregão, corte macro | `6702419`, `2feb66d`, `233d698` | **APROVADO** |
| 1b. Medição de `carregar_fontes`, `_zip_do_ano`, `_git_piloto` | `6702419`, `2feb66d` | **APROVADO** |
| 2. Matriz de mutação (bruto/ajustado) e 6 equivalentes SQL de `_falha_sem_pregao` | `2feb66d`, `233d698`, `4ca360a` | **APROVADO** |
| 3a. G4 — CDI (calendário interbancário e regressão `BUG-4-89` de `02/01/2023`) | `a0da1f7`, `2feb66d` | **APROVADO** |
| 3b. G4 — Tesouro Direto (publicação do CSV em dia sem novas ofertas) | `4ca360a` | **DECISÃO FORMAL PENDENTE** *(ressalva não bloqueante)* |
| 4. Rastreabilidade ao SHA `4ca360a`, golden e preservação de `56648c5` | `56648c5..4ca360a` | **APROVADO** |

### Veredito Final para a R2 (`4ca360aaccc4c5cb1157c2efeabb2782e509f964`): **`APROVADO`**

Todos os bloqueios remanescentes apontados no parecer anterior sobre `56648c5` foram resolvidos com testes versionados na suíte, scores de mutação `>= 80%` (com equivalências devidamente comprovadas nos arquivos instrumentados) e correção do corte interbancário do CDI (`BUG-4-89`), restando apenas a decisão formal pendente (não bloqueante) sobre a evidência de publicação do CSV do Tesouro Direto em dias sem novas ofertas.
