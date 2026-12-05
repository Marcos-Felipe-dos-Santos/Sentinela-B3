# Inventário de resíduos — Fase 0

**Gerado no F0-7, em 1/10/2026, sem remover nada.** O F0-8 executou só a categoria **remover já**; a seção 11 registra o resultado e as linhas executadas aparecem como "removido no F0-8".

Categorias:

- **remover já** — sem efeito em comportamento; o F0-8 remove.
- **remover na fase X** — depende de um item do `docs/PLANO.md`; o item está citado.
- **investigar** — uso incerto ou decisão do Marcos; o loop não remove.
- **manter** — falso positivo, com o motivo.

Escopo da análise: arquivos rastreados e código do repositório, exceto `venv/`, `mutants/`, `outputs/` e `data/`. Os arquivos intocáveis da Fase 0 (`valuation_engine.py`, `fii_engine.py`, `portfolio_engine.py` e as seções `MacroContext` e `_normalizar_dy` de `config.py`) aparecem quando têm achado, mas nenhum item deles entra em **remover já**.

Comandos usados (reproduzíveis):

```bash
python -m vulture . --min-confidence 80 --exclude "venv,mutants,outputs,$PWD/data/*"
python -m vulture . --min-confidence 60 --exclude "venv,mutants,outputs,$PWD/data/*"
ruff check --select F401,F841,ERA001 . --exclude venv,mutants,outputs,data
ruff check . --statistics --exclude venv,mutants,outputs,data
deptry . --exclude "venv|mutants|outputs|data"
git ls-files ; git branch -a --merged main
```

---

## 1. Código morto — vulture

### 1.1 Confiança ≥ 80% (7 achados, todos em `tests/`)

| Local | Achado | Categoria | Motivo |
|---|---|---|---|
| `tests/conftest.py:26` | `kwargs` não usado | manter | Stub de `requests.get` precisa aceitar a mesma assinatura. Vai para `vulture_whitelist.py` |
| `tests/test_backtest_engine.py:136` | `kwargs` | manter | Idem: dublê com a assinatura da função substituída |
| `tests/test_cvm_provider.py:155` | `kwargs` | manter | Idem |
| `tests/test_cvm_ticker_map.py:68` | `kwargs` | manter | Idem |
| `tests/test_market_engine.py:57, 623` | `kwargs` | manter | Idem |
| `tests/test_market_engine.py:85` | `max_age_days` | manter | Parâmetro do dublê de `buscar_fundamentos_cache` |

O `CLAUDE.md` prevê `vulture_whitelist.py` com o motivo de cada exceção. O F0-8 cria o arquivo com estes sete itens.

### 1.2 Confiança 60–79% (25 achados, em código de produção)

| Local | Achado | Categoria | Motivo / item |
|---|---|---|---|
| `auditar_recomendacoes.py:38-40` | `QUALITY_CAN_BE_BUY`, `CYCLICAL_NEEDS_CAUTION`, `FIIS` | removido no F0-8 | Definidos e nunca lidos (busca por nome em todo o repositório). Os nomes também usam vocabulário a aposentar |
| `config.py:33` | `TIMEOUT_API` | removido no F0-8 | Nenhum leitor no repositório, nem nos testes. Fora das seções intocáveis |
| `config.py:120` | `RISK_FREE_RATE_FALLBACK` | removido no F0-8 | Alias estático sem leitor; o próprio comentário manda usar `get_selic_atual()`. Fora das seções intocáveis |
| `market_engine.py:340, 342` | `fundamentus_ok` | removido no F0-8 | Variável atribuída e nunca lida (também é o F841). Remover a atribuição, mantendo a chamada `_buscar_fundamentus(...)`, que tem efeito colateral |
| `market_engine.py:678` | `buscar_noticias` | removido no F2A-13 | Nenhum chamador; a Fase 5 constrói o módulo de notícias. Decidido no checkpoint da Fase 0 (seção 3) |
| `brapi_provider.py:125` | `get_quote` | removido no F2A-13 | Nenhum chamador em produção; o preço reserva da brapi vem do `get_fundamentals` (`tests/test_market_engine.py::test_preco_reserva_da_brapi_vem_do_get_fundamentals`). Decidido no checkpoint da Fase 0 (seção 3) |
| `cvm_provider.py:63` | `baixar_itr` | remover na fase | Será usado pelo TTM — F2A-7 |
| `sentinela/domain/enums.py:10-11` | `ETF`, `BDR` | removido do whitelist no F2A-13 | Usados desde o F2A-1 e o F2A-29; saíram do `vulture_whitelist.py` |
| `sentinela/domain/models.py:73,74,101,103,105,165,167,205` | campos `fonte_preco`, `fonte_fundamentos`, `roic`, `div_liq_patrimonio`, `margem_bruta`, `score_final`, `metodos_usados`, `atr` | manter | Campos de dataclass lidos por serialização e pelos testes de domínio; fazem parte do modelo `sentinela/`, hoje desconectado (E-21, F3-6) |
| `sentinela/domain/provenance.py:101` | `with_warning` | manter | API do domínio da camada `sentinela/` ainda desconectada (E-21); sem chamador hoje, nem nos testes. Whitelist até o F3-6 decidir |
| `auditoria.py:663`, `cvm_ticker_map.py:91` (saiu no F2A-13), `limpar_banco.py:47`, `sentinela/repositories/analysis_repository.py:24` | `row_factory` | manter | Atribuição a atributo do `sqlite3.Connection`; o vulture não entende. Whitelist |

---

## 2. Imports e variáveis sem uso, código comentado — ruff

`ruff check --select F401,F841,ERA001` encontrou 15 achados.

| Local | Regra | Categoria | Motivo |
|---|---|---|---|
| `auditoria.py:220` | F401 `numpy` | removido no F0-8 | `import numpy as np` dentro de função; nenhum `np.` na função (conferido por leitura) |
| `auditoria.py:536` | F401 `numpy` | removido no F0-8 | Idem, em `auditar_tecnica` |
| `market_engine.py:342` | F841 `fundamentus_ok` | removido no F0-8 | Ver 1.2 |
| `tests/test_data_quality.py:5` | F401 `pytest` | removido no F0-8 | Import sem uso; não altera nenhum teste |
| `tests/test_peers_engine.py:5` | F401 `patch` | removido no F0-8 | Idem |
| `tests/test_peers_engine.py:7` | F401 `pytest` | removido no F0-8 | Idem |
| `tests/test_database.py:39` | F841 `wal_path` | removido no F0-8 | Variável atribuída e nunca lida no teste (as linhas seguintes só têm comentário e `db.reset_db()`) |
| `config.py:41, 44` | ERA001 | manter | Falso positivo: títulos de seção da lista de FIIs (`# Papel (CRI/CRA)`, `# Tijolo (Lajes/Galpões)`) |
| `tests/test_data_quality.py:62, 73, 192, 215` | ERA001 | manter | Falso positivo: rótulos de seção e comentários explicativos |
| `tests/test_valuation_engine.py:285, 287` | ERA001 | manter | Falso positivo: aritmética explicada em comentário (`# k = selic + 0.07 -> ...`) |

Conferir antes de remover: nenhum módulo acessa `fundamentus_ok` nem `np` por esses arquivos (o `app.py` tem cobertura 0%; ele não importa nada de `auditoria.py`).

---

## 3. Dívida do `ruff check .` completo

**332 erros** (301 em 1/10; os 31 a mais vêm de arquivos que o próprio loop criou: `scripts/dossie_fase2.py` com 30 e `tests/conftest.py` com 1). **247 têm correção automática.** O repositório não tem arquivo de configuração do ruff (`ruff.toml` ou `[tool.ruff]`), então as regras vêm do ambiente; versionar uma configuração é parte do F1-13.

### 3.1 Correções automáticas seguras (não mudam comportamento)

Anotações de tipo, ordem de imports, f-strings sem variável e `noqa` obsoleto. **Categoria: remover na fase 1 (F1-13, `ruff` completo no CI).**

| Regra | Total | Onde |
|---|---|---|
| UP045 (`Optional[X]` → `X \| None`) | 74 | `sentinela/domain/models.py` 21, `brapi_provider.py` 11, `market_engine.py` 11, `backtesting/backtest_engine.py` 10 |
| UP006 (`List`/`Dict` → `list`/`dict`) | 62 | `market_engine.py` 27, `auditar_recomendacoes.py` 16, `limpar_banco.py` 11, `brapi_provider.py` 7 |
| I001 (ordem de imports) | 25 | cerca de um por arquivo |
| F541 (f-string sem placeholder) | 18 | `auditar_recomendacoes.py` 10, `auditoria.py` 8 |
| UP037 (anotação entre aspas) | 11 | `sentinela/domain/models.py` 6, `provenance.py` 5 |
| RUF046 (`int()` desnecessário) | 10 | `backtesting/backtest_engine.py` — só depois do F3-8 (travado na Fase 3) |
| RUF100 (`noqa` obsoleto) | 8 | `scripts/dossie_fase2.py` 7, `tests/conftest.py` 1 — **remover já** (resíduo do próprio loop, ver 3.3) |
| F401 (import sem uso) | 5 | já na seção 2 |
| FURB188, PYI041 | 3 | `asset_classifier.py`, `backtest_engine.py`, teste de equivalência |

Atenção: UP045 e UP006 em `market_engine.py`, `brapi_provider.py` e `sentinela/` caem em arquivos travados nas Fases 2A e 1; entram no F1-13 só onde o arquivo não estiver travado, e nos demais a limpeza da fase correspondente.

### 3.2 Mudam comportamento ou exigem julgamento

**Categoria: investigar / remover na fase indicada.** Nenhuma entra no F0-8.

| Regra | Total | Onde | Risco / destino |
|---|---|---|---|
| BLE001 (`except` genérico) | 39 | `market_engine.py` 7, `ai_core.py` 6, `auditoria.py` 6, `config.py` 4, `fundamentus_scraper.py` 2 | Troca o tratamento de falha de rede e de LLM — E-15; tratar item a item na fase do módulo |
| DTZ005/006/011 (data sem fuso) | 19 | `database.py` 4, `auditoria.py` 3, `cvm_ticker_map.py` 3, providers CVM | Mudam o formato gravado no banco — F3-2 (SQLite único) |
| B023 (laço e fechamento) | 8 | `scripts/dossie_fase2.py` | Funções internas dentro de laço; revisar no script |
| PLR0124 (comparação consigo) | 5 | `auditoria.py:558-559` (`ma50 != ma50`, `ma200 != ma200`), `scripts/dossie_fase2.py` 3 | **Cuidado:** `x != x` é o teste de NaN; não "corrigir" |
| SIM117 | 13 | `database.py` 5, `cvm_ticker_map.py` 3 | `with` aninhado sobre conexões; refactor |
| C408, PERF102, RUF015, SIM102/103/202, RUF012/013, PT014, S110 | 31 | vários | Estilo; S110 (`try`/`except`/`pass`, 2) esconde falhas em `ai_core.py` e `fundamentus_scraper.py` |

### 3.3 Resíduo do próprio loop

`scripts/dossie_fase2.py` (30 achados), criado no F0-6: `noqa` obsoletos (7), `carteira(..., fii, ...)` com parâmetro `fii` sem uso, campos de `mercado()` que ninguém lê (`ex_div_12m`, `pl`, `roe`, `quote_type`). **Remover já**: os `noqa` obsoletos e o parâmetro sem uso. O resto é estilo de script de levantamento e fica para o F1-13.

---

## 4. Dependências — deptry

| Achado | Categoria | Motivo / item |
|---|---|---|
| DEP001 `cloudscraper` importado e ausente do `requirements.txt` (`fundamentus_scraper.py:14`) | investigar | Depende da decisão do F0-4 (declarar ou remover o scraper). Se o scraper sair, o import some junto |
| DEP002 `reportlab` declarado e sem uso | investigar | Nenhum `import` no repositório e o README não promete PDF. O `.gitignore` ignora `*.xlsx`, o que sugere exportação que existiu. Recomendação: remover do `requirements.txt` depois de o Marcos confirmar que não quer a exportação |
| DEP002 `openpyxl` declarado e sem uso | investigar | Idem (nenhum `to_excel` ou `read_excel`) |
| `pytest-cov` fora do `requirements.txt` | feito | Movido para `requirements-dev.txt` no F0-2 |

---

## 5. Módulos órfãos

Nenhum `.py` é órfão no sentido estrito. Os que ninguém importa em produção:

| Módulo | Quem usa | Categoria | Motivo |
|---|---|---|---|
| `app.py` | ponto de entrada (`streamlit run`) | manter | — |
| `auditoria.py`, `limpar_banco.py` | scripts de linha de comando | manter | `auditoria.py` é a segunda fonte de verdade a aposentar no F2C-8 |
| `auditar_recomendacoes.py` | CLI e teste | manter | Nome e vocabulário a trocar no F2C-4 |
| `backtesting/backtest_engine.py` | CLI e teste | remover na fase 3 | Backtest real no F3-8; os CSVs fabricados saem junto |
| `sentinela/services/analyze_asset.py`, `sentinela/repositories/analysis_repository.py` | só testes | remover na fase 3 | Camada nova desconectada (E-21); o F3-6 liga o `AnalysisService` ao `app.py` |
| `scripts/dossie_fase2.py` | execução manual | manter | Reproduz o dossiê da Fase 2 |
| `scripts/gerar_mapa_cvm.py` e `tests/fixtures/cvm_codigos_oficiais.csv` (criados no F1-15) | execução manual; a fixture também pelo teste do mapa e por `scripts/levantamento_fase2a.py` | gerador removido no F2A-13; fixture fica | O gerador saiu; a fixture fica enquanto `scripts/levantamento_fase2a.py` a lê (seção 13) |
| `scripts/invalidar_cache_cvm.py` e o teste dele (criados no F1-15) | execução manual, pelo Marcos, nos checkpoints | remover na fase 2B (F2B-5) | O passo 4 do [DECISÃO] da Fase 2A usa o script (decidido em 5/10/2026) |

---

## 6. Arquivos rastreados que deveriam estar fora do git

Nenhum `*.db`, `*.log`, `__pycache__`, `outputs/` ou `.env` está rastreado. Há 96 arquivos no índice.

| Arquivo | Categoria | Motivo |
|---|---|---|
| `backtesting/fundamentos_point_in_time.csv` | remover na fase 3 | 15 linhas fabricadas (F-1). Sai no F3-8 |
| `backtesting/backtest_results_v1.csv` | remover na fase 3 | Gerado por versão anterior do engine (F-29). Sai no F3-8 |

### Lacunas do `.gitignore`

Padrões testados com `git check-ignore`:

| Padrão | Estado | Categoria |
|---|---|---|
| `.mutmut-cache` | não ignorado | **remover já** (adicionar ao `.gitignore`); o mutmut 3 usa `mutants/`, mas versões anteriores usam este arquivo |
| `*.db-journal` | não ignorado | **remover já** (adicionar) |
| `*.sqlite-wal`, `*.sqlite-shm` | não ignorados (só `*.sqlite` e `*.sqlite3`) | **remover já** (adicionar) |
| `*.tmp` | não ignorado | **remover já** (adicionar) |
| `.coverage`, `.pytest_cache/`, `.ruff_cache/`, `mutants/`, `outputs/`, `data/`, `.env` | ignorados | — |

Entradas sem alvo local, inofensivas: `verificar_setup.bat`, `.agent/`, `.gemini/`, `.cursor/`, `.VSCodeCounter/`. **Manter** (protegem contra arquivos de ferramentas externas).

---

## 7. Duplicidades conhecidas

| Duplicidade | Categoria | Detalhe |
|---|---|---|
| `FII_MANUAL_FALLBACK` (`config.py:73`, 3 FIIs) × `VACANCIA_CONHECIDA` (`fii_engine.py:10`, 5 FIIs) | `VACANCIA_CONHECIDA` removida no F2A-13; `FII_MANUAL_FALLBACK`, sem leitor desde o F2A-23, sai no F2C-10 | Os 3 FIIs em comum têm a mesma vacância (CVBI11 25%, HGLG11 8%, MXRF11 5%). `FII_MANUAL_FALLBACK` é lido por `market_engine.py:622` e `VACANCIA_CONHECIDA` por `fii_engine.py`; `fii_engine.py` é intocável na Fase 0 |
| MGLU3 em `peers_engine.py:16` (par de varejo), `config.py:68` (`DISTRESSED_TICKERS`) e `auditar_recomendacoes.py:31` | remover na fase 2C (F2C-7) | Mesmo ticker é par setorial e bloqueado como distressed; `VIIA3`, na lista de `auditar_recomendacoes.py`, não existe desde 2023 (F-22) |
| Propriedades do `MacroContext` sem leitor em produção: `cdi`, `ipca_12m`, `ntnb_longa`, `cost_of_equity_real` | remover na fase 2B / 3 (F2B-1, F3-1) | Só os testes as leem. `ntnb_longa` é lido por `cost_of_equity_real`. A seção `MacroContext` é intocável na Fase 0 |
| Constantes do `MacroContext` sem leitor em produção | — | Nenhuma: toda constante tem leitor em produção; `DY_SANIDADE_MAX` é lida só dentro de `config._normalizar_dy` (intocável) |
| Três normalizadores de DY | remover na fase 2A (F2A-4) | `config.py:311`, `market_engine.py:377-379`, `brapi_provider.py:35` |

---

## 8. Documentação que cita arquivo, caminho ou comando inexistente

| Documento | Citação | Categoria | Motivo |
|---|---|---|---|
| `README.md:167` | `venv\Scripts\activate` | remover na fase 6 | Caminho do Windows ao lado de `source venv/bin/activate` (linha 170). O ambiente oficial é o WSL. O README fica travado na Fase 6; o ticket C-A do `docs/jules-backlog.md` já mexe no README e pode levar esta linha |
| `docs/cleanup_report.md` | `Readme.md`, `logs/auditoria_recomendacoes.txt`, `backtesting/backtest_results_v2.csv`, `v3.csv`, `.streamlit/secrets.toml`, `Thumbs.db` | investigar | Relatório de 8/5/2026 sobre a limpeza anterior; os arquivos citados já foram removidos. É histórico, mas aparece como documento vivo em `docs/`. Decidir entre mover para o histórico ou apagar |
| `CLAUDE.md` | `vulture_whitelist.py` | feito no F0-8 | Arquivo criado no F0-8, como o `CLAUDE.md` descreve |
| `docs/PLANO.md` | `docs/operacao.md`, `sentinela/cli.py` | manter | Arquivos futuros (Fase 4) |
| `docs/PLANO.md`, `docs/loop/fila.md`, `docs/jules-backlog.md` | `docs/loop/fila-faseN-proposta.md`, `docs/loop/pr-fase-N.md`, `tests/test_technical_engine_spec.py` e semelhantes | manter | Arquivos futuros, gerados pelo loop ou pelo Jules |
| `docs/decisoes/scraper-fundamentus.md` | `robots.txt` | manter | Menção genérica, não um caminho do repositório |

Nenhum caminho `C:\` ou `E:\` aparece em código; fora dele, o `E:\` só aparece nos documentos do loop (checkpoint da fila e diário).

---

## 9. Branches

O loop não apaga branch. A lista abaixo é para o Marcos.

**Remotos já integrados à `main`** (`git branch -a --merged main`):

- `origin/feat/cvm-fii-provider`
- `origin/feat/cvm-provider`
- `origin/feat/macro-provider`
- `origin/feat/ui-improvements` (PR #8)
- `origin/refactor/economic-fixes`
- `origin/refactor/macro-context`

**Locais:** `main`; `chore/fase-0-preparacao` (à frente da `main`, não integrado); `v2/fase-0` (a fase em curso). Nenhum branch local está integrado e sobrando.

---

## 10. Lista de execução do F0-8 (só **remover já**)

1. Remover a atribuição `fundamentus_ok` em `market_engine.py:340,342`, mantendo a chamada.
2. Remover `import numpy as np` em `auditoria.py:220` e `:536`.
3. Remover as constantes `QUALITY_CAN_BE_BUY`, `CYCLICAL_NEEDS_CAUTION` e `FIIS` de `auditar_recomendacoes.py:38-40`.
4. Remover `TIMEOUT_API` (`config.py:33`) e `RISK_FREE_RATE_FALLBACK` (`config.py:120`).
5. Remover os imports sem uso em `tests/test_data_quality.py:5`, `tests/test_peers_engine.py:5,7` e a variável `wal_path` em `tests/test_database.py:39`.
6. Em `scripts/dossie_fase2.py`: tirar os `noqa` obsoletos e o parâmetro `fii` de `carteira()`. Os `noqa: E402` só são obsoletos com o conjunto de regras atual (sem configuração versionada); se o F1-13 versionar outro conjunto, podem voltar a ser necessários.
7. `.gitignore`: acrescentar `.mutmut-cache`, `*.db-journal`, `*.sqlite-wal`, `*.sqlite-shm` e `*.tmp`.
8. Criar `vulture_whitelist.py` com os falsos positivos das seções 1.1 e 1.2 (`kwargs`/`max_age_days` dos dublês, `row_factory`, campos de dataclass, `with_warning`, `ETF`/`BDR`), cada um com o motivo em comentário.
9. Reexecutar vulture, ruff e deptry e atualizar este inventário.

Nada acima toca `valuation_engine.py`, `fii_engine.py`, `portfolio_engine.py`, nem as seções `MacroContext` e `_normalizar_dy`. Os itens 3 e 4 estão em `config.py`/`auditar_recomendacoes.py` fora dessas seções.

---

## 11. Execução do F0-8

Executado em 1/10/2026, um commit (`chore: remove pure residue`). Antes de cada remoção, nova busca por nome em todo o repositório confirmou que nada usava o item.

| # | Item | Resultado |
|---|---|---|
| 1 | `fundamentus_ok` em `market_engine.py` | Atribuições removidas; a chamada `self._buscar_fundamentus(ticker, dados)` ficou |
| 2 | `import numpy as np` em `auditoria.py` (2 pontos) | Removidos |
| 3 | `QUALITY_CAN_BE_BUY`, `CYCLICAL_NEEDS_CAUTION`, `FIIS` | Removidos de `auditar_recomendacoes.py` |
| 4 | `TIMEOUT_API`, `RISK_FREE_RATE_FALLBACK` | Removidos de `config.py` (fora das seções intocáveis) |
| 5 | Imports sem uso em `tests/test_data_quality.py` e `tests/test_peers_engine.py`; `wal_path` em `tests/test_database.py` | Removidos; nenhum teste foi alterado ou enfraquecido |
| 6 | `noqa: E402` obsoletos em `scripts/dossie_fase2.py` e `tests/conftest.py`; parâmetro `fii` de `carteira()` | Removidos |
| 7 | `.gitignore` | Acrescentados `.mutmut-cache`, `*.db-journal`, `*.sqlite-wal`, `*.sqlite-shm`, `*.tmp` |
| 8 | `vulture_whitelist.py` | Criado, com o motivo de cada exceção (seções 1.1 e 1.2). Como o `ruff` acusa B018 em expressões soltas, as exceções são itens de uma lista (`USADOS`) |

Arquivos intocáveis (`valuation_engine.py`, `fii_engine.py`, `portfolio_engine.py`, `MacroContext`, `_normalizar_dy`): sem alteração.

Resultado das ferramentas depois da limpeza:

- `vulture --min-confidence 80` (com o whitelist): **sem achados**.
- `vulture --min-confidence 60`, fora dos testes: `get_quote`, `buscar_noticias` e `baixar_itr` (itens *investigar* ou *remover na fase*, mantidos de propósito) e `USADOS` (a própria lista do whitelist, ruído de 60%).
- `ruff check --select F401,F841`: sem achados. `ERA001` restam 8 falsos positivos (seção 2).
- `ruff check .` completo: **317 erros** (332 antes), 214 com correção automática.
- `deptry`: 3 achados, todos da categoria *investigar* (seção 4).
- Testes: 277 passam e 1 xfail estrito, igual a antes; as seções A, B e C de `tests/test_financeiro_pre_refactor.py` seguem iguais.

**Para o Marcos apagar à mão** (o loop nunca apaga arquivo não rastreado nem branch): `data/cvm/` (ZIPs do DFP, ~60 MB), `outputs/dossie_cache/` (só depois do F1-15, que gera o mapa a partir do cadastro e do FCA guardados ali), `mutants/` e os branches remotos da seção 9.

---

## 12. Execução do F1-13 (Fase 1)

Executado em 2/10/2026, um commit (`chore: clean up phase 1 residue`). As categorias *remover na fase 1* da seção 3.1 e os itens *investigar* decididos no checkpoint da Fase 0 (seção 3 de `docs/decisoes/checkpoint-fase0.md`).

| # | Item | Resultado |
|---|---|---|
| 1 | Correções automáticas seguras (UP045, UP006, UP037, I001, F541, FURB188, PYI041) | Aplicadas em `sentinela/`, `valuation_engine.py`, `technical_engine.py`, `database.py`, `ai_core.py`, `auditar_recomendacoes.py` (o `fundamentus_scraper.py` está no escopo, mas não tinha nada a corrigir); em `auditoria.py` e `limpar_banco.py` sem I001 (cobertura 0%); em `backtesting/` sem RUF046 (F3-8); em `scripts/` e `tests/`, fora os intocáveis da fase (o gate, o golden, os testes dos tickers do Jules e `tests/test_cvm_ticker_map.py`). Nenhuma asserção mudou: só imports, anotações, f-strings e um `removesuffix` |
| 2 | Imports que perderam uso com as correções (F401) | 10 removidos (`typing.Optional`, `List`, `Dict`, `Tuple` em 6 arquivos). Nenhuma sobra de método encontrada em `valuation_engine.py` nem em `fii_engine.py` (`ruff --select F` limpo) |
| 3 | `[tool.ruff]` no `pyproject.toml` | Reproduz o conjunto efetivo do ruff 0.16.9 sem configuração (413 regras, comparado por `ruff check --show-settings` antes e depois: idênticos), com `target-version = "py313"` e `extend-exclude` de `venv`, `mutants`, `outputs` e `./data` (a barra inicial evita excluir `sentinela/data/`). Com o alvo py313 o total subiu em 2 achados (218 → 220) |
| 4 | CI | Instala `requirements-dev.txt` e ganha três passos em modo relatório, com `continue-on-error`: `ruff check . --statistics --exit-zero`, `vulture` (confiança ≥ 80) e `deptry .`. O gate bloqueante segue sendo `ruff check --select E9,F63,F7,F82 .` e o pytest. YAML validado |
| 5 | `scripts/dossie_fase2.py` | Só as correções automáticas (nenhuma sobrou para ele). B023 (8), PLR0124 (3, `x != x` é teste de NaN), BLE001 (5), PERF102 (3), RUF015 (3) e DTZ011 (1) ficam: o script só se valida com rede |
| 6 | Itens *investigar* decididos | `reportlab` e `openpyxl` removidos do `requirements.txt`; `docs/cleanup_report.md` removido com `git rm`. `buscar_noticias` e `get_quote` ficam para o F2A-13 |
| 7 | `vulture_whitelist.py` | Nenhum falso positivo novo: sem alteração |

Antes → depois (as três ferramentas, depois da limpeza):

| Ferramenta | Antes | Depois |
|---|---|---|
| `ruff check .` completo | **326 erros**, 214 com correção automática | **205 erros**, 96 com correção automática |
| UP045 / UP006 | 74 / 62 | 30 / 35 (os restantes ficam em arquivos travados: `market_engine.py`, `brapi_provider.py`, `app.py`, `fii_engine.py`, `cvm_ticker_map.py`, providers CVM) |
| I001 | 25 | 10 (travados, e `auditoria.py`/`limpar_banco.py`) |
| F541 / UP037 / FURB188 / PYI041 | 18 / 11 / 2 / 1 | 0 / 0 / 0 / 0 |
| F401 | 0 | 0 |
| `vulture --min-confidence 80` (com o whitelist) | sem achados | sem achados |
| `deptry .` | 4 achados | **2** (`cloudscraper`, que depende do scraper, e `pytest`, que é dependência de teste no `requirements.txt`) |

Resultado do que ficou: os achados da seção 3.2 (BLE001, DTZ, SIM117, B023, PLR0124 e o estilo) seguem como estão; RUF046 (10) espera o F3-8.

**Alcance do `--exclude data` do vulture (resolvido em `05bb38f`):** o vulture trata o padrão sem curinga como `*data*` sobre o caminho inteiro, então o comando do `CLAUDE.md`, do CI e deste inventário também pulava `database.py`, `data_quality.py`, `tests/test_database.py`, `tests/test_data_quality.py` e `sentinela/data/`; o "sem achados" acima não cobre esses arquivos. O padrão virou `"$PWD/data/*"` no `CLAUDE.md` e no CI. O `./data/*` não serve: o vulture compara o padrão com o caminho absoluto, e ele não casa com nada.

**Lacuna do `.gitignore` achada na execução (resolvida em `05bb38f`):** a linha 172, `data/`, não era ancorada e também ignorava `sentinela/data/`, onde a proposta da Fase 2A põe código novo (`git check-ignore -v sentinela/data/x.py` → `.gitignore:172`). Virou `/data/`.

Testes: 653 passam, 1 pulado e 1 xfail estrito, igual a antes. As seções A, B e C e o golden seguem iguais.

## 13. Execução do F2A-13 (Fase 2A)

Executado em 15/10/2026, um commit (`chore: clean up phase 2A residue`).

| # | Item | Resultado |
|---|---|---|
| 1 | Vacância manual | `VACANCIA_CONHECIDA` removida do `fii_engine.py`, com o patch no harness do golden e os imports nos testes |
| 2 | Caminho de provedor do motor de FII | Saíram o parâmetro `cvm_provider`, `_obter_cvm_dados`, o import de `get_cnpj_fii`, a resolução de P/VP e de vacância pelo provedor e o ramo de vacância do score. O método de rendimento continua aceitando vacância (recebe `None`): ela volta com fonte oficial e decisão de método (F-10). Golden: 185 casos removidos, exatamente os que tinham `cvm`; nenhum alterado ou incluído |
| 3 | `CVMTickerMap` e gerador | A classe (`_seed_manual_map`, `refresh`, `ensure_seeded`), `get_cd_cvm`, `get_ticker` e os testes deles saíram; `scripts/gerar_mapa_cvm.py` saiu com `git rm` |
| 4 | Mapas manuais | Ficam só os dicionários (`_MANUAL_MAP`, `_TICKER_TO_CVM`, `FII_CNPJ_MAP`) e a fixture `tests/fixtures/cvm_codigos_oficiais.csv`: `scripts/levantamento_fase2a.py` os lê, e o índice falso de `tests/test_market_engine.py` também. Saíram `get_cnpj_fii`, `get_ticker_fii` e `_CNPJ_TO_TICKER`, com os testes deles. `scripts/dossie_fase2.py` não mudou |
| 5 | Itens *investigar* | `buscar_noticias` e `get_quote` removidos (seção 1.2) |
| 6 | Sobras do scraper | Flag `erro_scraper` do `MethodInputs` e a fonte `fundamentus` do `data_quality.py`. Ficam, como o item manda, o `erro_scraper` de `sentinela/domain/models.py`, `backtesting/`, `auditar_recomendacoes.py` e `app.py`; também o de `peers_engine.py` (Jules) e o da lista de chaves ignoradas no merge do `market_engine.py` |
| 7 | `dy_mes_decimal` do `CVMFIIProvider` | Removido (E-30) |
| 8 | `vulture_whitelist.py` | `ETF` e `BDR` saíram; as citações de `cvm_ticker_map.py` e `test_cvm_ticker_map` nos comentários, e a lista do *investigar*, também |
| 9 | Correções automáticas seguras | UP045, UP006, I001 em `market_engine.py`, `brapi_provider.py`, `cvm_provider.py`, `cvm_fii_provider.py`, `fii_engine.py`, `data_quality.py` e nos dois mapas (82 correções), e os 5 imports de `typing` que perderam uso |

Antes → depois:

| Ferramenta | Antes | Depois |
|---|---|---|
| `ruff check .` completo | **259 erros**, 133 com correção automática | **156 erros**, 42 com correção automática |
| UP006 / UP045 / UP035 / I001 | 55 / 32 / 3 / 8 | 1 / 1 / 1 / 4 (só em `app.py`, `auditoria.py`, `portfolio_engine.py` e `tests/test_peers_engine.py`) |
| BLE001 / DTZ005 / DTZ011 / SIM117 | 42 / 14 / 13 / 15 | 39 / 11 / 10 / 12 (saíram com a `CVMTickerMap`, o `buscar_noticias` e o caminho de provedor do motor de FII) |
| `vulture --min-confidence 80` (com o whitelist) | 2 achados em `tests/` (`chunk_size`) | os mesmos 2 |
| `vulture --min-confidence 60`, fora de `tests/` | `buscar_noticias`, `buscar_analise`, `quote_type` e `USADOS` | `buscar_analise`, `quote_type` e `USADOS` |
| `deptry .` | 1 achado (`pytest` no `requirements.txt`) | o mesmo |

Resíduos que ficam para outras fases: `FII_MANUAL_FALLBACK` (F2C-10); os dicionários dos mapas e a fixture, até `scripts/levantamento_fase2a.py` deixar de lê-los; `scripts/invalidar_cache_cvm.py` e o teste dele (F2B-5); `erro_scraper` fora do `MethodInputs` (F3 e F3-6); a linha de vacância do relatório do F1-12 (`sentinela/reports/rastreabilidade.py`, lê `vacancia_fonte`, que nenhum motor grava agora), sem efeito enquanto a vacância for `None`.

## 14. Execução do F2B-5 (Fase 2B)

Executado em 25/10/2026, um commit (`chore: clean up phase 2B residue`). Decisão do Marcos de 25/10/2026: `scripts/levantamento_fase2b.py` é exceção histórica do `git grep`, reproduzível no commit `4881b83`.

| # | Item | Resultado |
|---|---|---|
| 1 | Selic como taxa de desconto | Saíram `GORDON_PREMIO_RISCO` e `BAZIN_TAXA_MIN` do `MacroContext` e o campo `selic` do `MethodInputs`, com a checagem de método NOMINAL no contrato; o motor de ações deixou de ler a Selic (`get_selic_atual`), que só servia a esse campo, e o relatório do F1-12 perdeu a seção "Selic usada" (nenhum método a exigia desde o F2B-31). `FII_DY_SELIC_RATIO_MIN` fica: o score do FII não mudou (plano final, §9) |
| 2 | NTN-B antiga | Saíram `_fetch_ntnb`, `ntnb_longa`, `_ntnb_longa` e `NTNB_LONGA_FALLBACK`, com os dois testes de `tests/test_macro_context.py`. `cdi`, `ipca_12m` e as contingências deles ficam para o F3-1 |
| 3 | Script de invalidação | `scripts/invalidar_cache_cvm.py` e `tests/test_invalidar_cache_cvm.py` saíram com `git rm` (decisão de 5/10/2026) |
| 4 | Correções automáticas seguras | Nenhuma restante em `valuation_engine.py` e `config.py`: sobram BLE001, DTZ011 e SIM102, que pedem julgamento |

Antes → depois:

| Ferramenta | Antes | Depois |
|---|---|---|
| `ruff check .` completo | 170 erros | 169 (saiu o BLE001 do `_fetch_ntnb`) |
| `vulture --min-confidence 80` (com o whitelist) | 2 achados em `tests/` (`chunk_size`) | os mesmos 2 |
| `deptry .` | 1 achado (`pytest` no `requirements.txt`) | o mesmo |

Ocorrências que ficam dos nomes removidos: `docs/`; `README.md` (ticket C-A do Jules); `scripts/dossie_fase2.py` (tag da Fase 0) e `scripts/levantamento_fase2b.py` (commit `4881b83`), históricos; a lista de arquivos travados da seção "Fase atual" do `AGENTS.md` (cita `tests/test_invalidar_cache_cvm.py`), que é do Marcos. Resíduos para outras fases: `cdi`, `ipca_12m` e contingências (F3-1); `GORDON_DY_MIN`, `GORDON_ROE_MIN`, `GORDON_G_MAX` e `GORDON_PAYOUT_MAX`, sem leitor em produção desde o F2B-1 e fora da lista do item (o harness do golden lê os dois primeiros para as ids), para a limpeza da 2C; `get_selic_atual` e `SELIC_FALLBACK` (FII, Markowitz, E-6).

## F2C-10 — limpeza em 09/11/2026

Inventário antes → depois com os comandos da seção inicial: vulture≥80% **3→3** (argumentos de dublês em testes); deptry **83→83** (inclui falsos imports locais apoio_*; não representa 83 dependências novas); Ruff completo **161→161**. Logs /tmp/2c10-{vulture,deptry,ruff}-{before,after}.txt. Gates RuffCI e completos data/methods verdes. Nenhuma dependência instalada/removida.

Removidos somente tabela/helper/import do fallback FII sem chamada, o teste direto desse helper, quatro constantes GORDON sem leitor de produção, dois parâmetros monkeypatch sem uso e redundância maior/da_maior da composição já filtrada por versão. Bancos.requires não repete classe/modelo validados pelo contrato. F2B-5 já removeu os resíduos de desconto Selic; F2C-9 já retirou o otimizador.

**Mantidos:** dados_manual/manual_fii/manual_fallback em leitores e testes de compatibilidade histórica/proveniência (market/data_quality/models/app/CLI/relatório/repositório); não são novo produtor manual. DY_PERCENTUAL_THRESHOLD é usado pela grade, logo não elegível para remoção. Sem consolidação extra de QUEBRA ESPERADA nas seçõesA/C. Patches VACANCIA já ausentes.

Harness: GORDON_DY_MIN0,04/ROE_MIN0,10 substituídos por literais históricos, IDs/grade intactos; chave selic retirada só de2003casos de ação,288FII intactos. Comparação exata contra a7d4fc6 confirmou nenhuma mudança de entrada/saída/ID/ordem além dessa chave sem leitor. Não regenerado golden.

Bazin: citações vigentes em método/provider/relatório passam de ficha1.0 para1.2; testes textuais atualizados só nessa referência. Changelog1.0 e documentos históricos preservados. Aviso fixo de extraordinária já aplicado mesmo comD=0 em valuation_engine, fora de risco/classificação; nenhum comportamento novo. Comentário bancário cita ratificação25/10.

FNET: arquivos rastreados deBTCI11/TRPL11 agora conservam só linhasHTML literais de nome/CNPJ e ticker/ISIN, sem scripts/contatos de outras linhas. sha256 verifica recorte; sha256_original em cada documento/CSV conserva o hash da página íntegra, com URL/coleta. Metadata dos membros recalculada; leitores existentes verificam o recorte e vínculo cadastral pelo mesmo contrato. Nenhum arquivo apagado.

## Fechamento 2C — FC2C-69 (09/11/2026)

Decisão do Marcos: retirar constantes sem leitor, mantendo exceções históricas demonstradas. Busca por nome em todos os `.py` rastreados, inclusive testes/scripts, mais conferência de leitura interna no próprio config; Vulture global com whitelist a60% confirmou os12nomes abaixo. Nenhuma constante com leitor foi removida, nenhuma fórmula ativa ou `_normalizar_dy` mudou.

| Constantes retiradas | Evidência |
|---|---|
| `NTNB_VENCIMENTO_MIN` | alias sem leitor; seleção ativa usa a constante do módulo taxas |
| `SCORE_SIGMOID_AMPLITUDE`, `SCORE_SIGMOID_INCLINACAO` | sem leitor após retirada do score agregado |
| `ROE_BONUS_MIN` | sem leitor |
| `REC_SCORE_COMPRA`, `REC_CONFIANCA_COMPRA`, `REC_SCORE_FORTE`, `REC_CONFIANCA_FORTE`, `REC_UPSIDE_VENDA` | sem leitor após retirada da síntese |
| `FII_DY_SELIC_RATIO_MIN`, `FII_UPSIDE_COMPRA`, `FII_UPSIDE_VENDA` | sem leitor |

Exceções comprovadas, que não reativam método/score histórico:

| Constantes mantidas | Leitores e motivo |
|---|---|
| `LYNCH_PAYOUT_MAX`, `LYNCH_G_MAX`, `LYNCH_PL_MULTIPLICADOR`, `LYNCH_PL_MAX` | somente scripts históricos `scripts/dossie_fase2.py` e `scripts/levantamento_fase2b.py` |
| `GRAHAM_PVP_LIMITE_CRESCIMENTO`, `GRAHAM_PVP_LIMITE_RENDA`, `GRAHAM_PL_LIMITE`, `GRAHAM_PL_FLOOR` | script histórico `levantamento_fase2b.py` e grade protegida `tests/golden_motores.py`; PL_LIMITE também tem asserção de compatibilidade em `tests/test_macro_context.py` |
| `ROE_PENALIDADE_MAX` | ainda lida pela grade histórica protegida `tests/golden_motores.py:147`; não está sem leitor e não é usada pelo motor atual. A autorização de09/11 para o golden limita-se à remoção de um campo em40saídas; não autoriza mudar o harness/grade |
| `REC_UPSIDE_COMPRA` | leitura explícita em `tests/test_macro_context.py:33`, contrato de compatibilidade legado; sem leitor de decisão no motor atual. Mantida para não remover/enfraquecer essa asserção no item de constantes sem leitor |
| `DY_PERCENTUAL_THRESHOLD` | grade histórica protegida, exceção já registrada no F2C-10 |

TTL de Selic/taxa-real, prêmio de ações, normalizaçãoDY, liquidez, constantes com leitores ativos FII/perfil/divergência e spread/calibração permanecem. Um nome sem leitor externo pode ter uso interno: `SELIC_CACHE_TTL` e `_TAXA_REAL_TTL` continuam lidos pelo próprio config e não são resíduo.

Comandos: `python -m vulture . vulture_whitelist.py --min-confidence 60 --exclude 'venv,mutants,outputs,$PWD/data/*'`; busca por palavra inteira nos `.py` de `git ls-files`, com verificação do próprio config. Logs antes/depois e lista em `/tmp/2c69-*`; fora do versionamento.

Resultado global Vulture60%:30→18achados, exatamente as12declarações retiradas; sem achados novos. Ruff completo161→161; gates CI e data/methods verdes. Suíte3525PASS/1skip/8xfail, warning antigo. Nenhuma asserção removida ou enfraquecida para retirar constante.

## F3-9c — scripts aposentados (16/11/2026)

`limpar_banco.py` saiu (`git rm`): sem chamador nem import em código ou teste (busca por `limpar_banco` nos `.py`); as limpezas que fazia (análises com upside absurdo, classe por sufixo) são do esquema antigo, substituído pelas migrações e pelo banco único. Saíram as referências vigentes (`pyproject.toml` `also_copy`, comentário do `vulture_whitelist.py`, `CLAUDE.md` e a seção de critério de aceite do `AGENTS.md`); as citações em históricos, auditorias e diários ficam como registro. A citação na seção "Fase atual" do `AGENTS.md` é do Marcos.

Inventário antes → depois, com os comandos da seção inicial (logs em `outputs/f3-9c-*`): vulture ≥ 80% **7 → 7** (variáveis de dublês em testes); deptry **1 → 1** (`pytest` declarado em `requirements.txt` sem import no código); Ruff completo **155 → 155**. Os bancos antigos (`sentinela_v6.db`, `sentinela.db`) não são rastreados: ficam na lista do Marcos, só depois do backup e da migração verificados (F3-2a/F3-2c).

`auditar_recomendacoes.py` saiu no F3-9c-aud (decisão do Marcos de 16/11/2026, depois do `[!]`): `tickers_oficiais` foi para `sentinela/domain/ticker.py` antes; a invariante do BUG-2C-58 ganhou teste no apresentador das lentes do app; depois saíram o script, `tests/test_auditar_recomendacoes.py` e o teste da linha de comando do BUG-2C-58 (o teste do prompt da auditoria ficou). Inventário depois: vulture ≥ 80% 7 → 7, deptry 1 → 1, Ruff completo 155 → 152 (os achados do script, logs em `outputs/f3-9c-aud-*`).

## F4-A16 — indicador `divida_pl` (25/11/2026)

`divida_pl` (passivo total − PL, sobre o PL) saiu de `CVMProvider.calcular_indicadores` (achado 11 do Gemini): a busca nos `.py` não acha leitor de produção. O `market_engine` não o mapeia (comentário em `market_engine.py:67`), e a alavancagem vigente é a dívida líquida do F2A-8. Saíram a chave, o cálculo e as três asserções sobre ela (`tests/test_cvm_provider.py` e `tests/test_contas_cvm_consumidores.py`). Ficam como registro: o teste da seção B de `tests/test_financeiro_pre_refactor.py` (a chave não vira `div_liq_patrimonio` no `_CVM_TO_MARKET`), o comentário do `market_engine.py`, a docstring histórica de `tests/test_contas_cvm_consumidores.py` e a chave nos dublês de `tests/test_market_engine.py` e `tests/test_market_engine_acoes_cvm.py`, que não são asserções. Inventário antes → depois (`outputs/F4-A16/`): vulture ≥ 80% 9 → 9 linhas, deptry 2 → 2 achados, Ruff completo 153 → 153; remover uma chave de dicionário não muda nenhum dos três. A diferença para o F3-9c (7, 1 e 152) vem de itens posteriores a ele, não deste.

## F4-A18 — mapas aposentados na mutação e exceções do vulture (25/11/2026)

`cvm_fii_map.py` e `cvm_ticker_map.py` saem do `source_paths` do `[tool.mutmut]` (achado 18 do Gemini): a cascata não os lê desde o F2A-31. Os arquivos ficam, porque `scripts/levantamento_fase2a.py`, `scripts/dossie_fase2.py` e testes ainda os importam. Por isso entram no `also_copy`, copiados para `mutants/` sem mutação; sem isso, a suíte quebraria na coleta dentro da mutação. A sonda em `outputs/F4-A18/mutacao-sonda.txt` repete o resultado do F4-A11b. No `vulture_whitelist.py`, os comentários do F3-6 passam a dizer que a camada está ligada ao app pelo `AnalysisService` desde o F3-6b, e que o `with_warning` segue sem chamador de produção. A exceção `max_age_days` fica: sem ela, o vulture acusa os dublês de `buscar_fundamentos_cache` em `tests/test_market_engine.py:77` e `:453`. Inventário antes → depois (`outputs/F4-A18/`): vulture ≥ 80% 9 → 9 linhas, iguais; deptry 2 → 2 achados (`pyarrow` e `pytest`), iguais.

## F4-A07b — faixa de P/VP do FII aposentada (05/12/2026)

Pela ficha FII 1.4, aprovada pelo Marcos em 05/12/2026, o P/VP do FII é só contexto descritivo.

**O que saiu:**
- de `sentinela/methods/fii_nav.py`: as constantes `FAIXA_PREMIO_ALTO`, `FAIXA_PREMIO_MODERADO` e `FAIXA_DESCONTO`, a premissa da faixa e os campos `premio_alto`, `premio_moderado` e `desconto` de `FiiNavParams`. O dataclass fica vazio, como o `GrahamParams`, e o método sobe para a versão 1.3.0;
- de `fii_engine.py`: `FIIEngine._faixa_pvp`. O motor chama a lente sem parâmetros por `_lente_pvp`, para a rastreabilidade continuar registrando o P/VP;
- de `sentinela/reports/rastreabilidade.py`: a exceção do "P/VP do FII". A premissa descritiva passou a ser a do próprio método.

**Busca nos `.py`:** nenhum leitor das constantes `FAIXA_*`, de `_faixa_pvp` ou dos três campos.

**O que ficou:** `FII_PVP_PREMIO_ALTO`, `FII_PVP_PREMIO_MODERADO` e `FII_PVP_DESCONTO` no `MacroContext` (`config.py`). A grade do golden (`tests/golden_motores.py`) os usa como fronteiras de entrada do P/VP, e mexer nela mudaria o golden. A saída de produção não os lê mais. A retirada fica para o bloco 2, com a regravação da grade.

**Inventário antes → depois** (`outputs/F4-A07b/`): vulture ≥ 80% 13 → 13 linhas, Ruff completo 153 → 153, deptry 3 achados, sem dependência tocada.
