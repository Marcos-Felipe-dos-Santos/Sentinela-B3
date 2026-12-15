# Recuperação pré-piloto de 15/12/2026

**Executor:** codex. Branch `v2/fase-4`. Intervalo para reauditoria de código e testes
`4592e45b7aeeb966229679358ab385115b7263fd..1ce9611e02c2965f21c467f37cb64fde66e36eff`.
Este relatório registra ensaios locais. O banco real continua com o registro de 14/12
em aberto. Nenhuma tarefa real foi disparada. O piloto continua pendente.

## A · Recuperação de 14/12

O serviço procura qualquer D anterior em `iniciado` com início ausente ou idade de
pelo menos seis horas. A expiração da trava não encerra a linha. Em 15/12 às 08h00
a linha de 14/12 às 18h15 já tinha quase 14 horas. A causa das interrupções
permanece indeterminada.

O snapshot pela API `Connection.backup` levou 119,55 s. Origem em `mode=ro`,
`immutable=1` e `query_only`, sem WAL presente na captura. A cópia começou com a
linha órfã de 14/12 e o estado final do dia 15. O ensaio usou a árvore exportada
de `871ef60`, sem watchlist, com cadastro CVM local, banco, WAL, trava, caches,
log, HOME e saídas separados. Uma guarda em Python rejeitou conexões SQLite
externas e de rede no retroativo. A CLI recebeu relógio injetado e o SHA da
exportação. A data isolada sem fuso seria rejeitada. Foi usado o início persistido
de 14/12 em Brasília.

```text
fechamento --as-of 2026-12-14T18:15:28.258639-03:00 --banco <cópia> --saida <saída isolada>
```

A CLI encerrou com código 0 e estado `concluido_com_falhas`. Ficaram
`retroativo=1`, `no_prazo=0` e nenhuma conclusão automática em 14/12. A avaliação
de 15/12 às 08h00 devolveu lista vazia de órfãos. O estado histórico de 15/12
permaneceu intacto. Os hashes das 684 linhas anteriores de 14/12 conferiram.
Ao final havia 2.583 originais e 23 recálculos. Dos 763 ativos, 121 tiveram
valor em alguma lente, 642 só abstenções e nenhum erro individual.

Os 23 incidentes de divergência (11 Graham, 9 Gordon e 3 Bancos) diferem apenas em
`hash_sha256` e `data_coleta` de documentos na janela. A comparação recursiva
dos JSONs não mostrou mudança de valores. A remontagem grava ZIPs novos e a
proveniência usa o mtime local. Atribuir cada alteração de hash exclusivamente
a metadados de arquivo exigiria comparar os arquivos originais. A evidência
foi preservada, sem filtrar campos do hash nem encerrar incidentes à mão.

O retroativo documentado resolve a ocorrência específica. Antes do uso real,
reauditar as divergências, a seleção do corte, a preservação da história e a
inelegibilidade automática. Conferir ausência de execução concorrente e produzir
cópia de segurança atual, íntegra e independente. A cópia de ensaio já recebeu
dados artificiais e nunca deve ser restaurada em produção.

## B e C · Proventos

Em 15/12 a relação foi de 29 requisições para 29 falhas de leitura de 30 s
em 29 emissores. A primeira chamada de cada emissor é GetDetail. Não houve
evidência de página válida descartada. Uma chamada pública por plataforma,
sem retry nem persistência da resposta, devolveu HTTP 200, 732 bytes e nome
de pregão e código válidos em ambas. Windows levou 0,521 s e WSL 7,642 s.
Usamos curl.exe e curl com HTTP/1.1, tempo máximo 30 s, método GET, mesmo host
`sistemaswebb3-listados.b3.com.br`, caminho `/listedCompaniesProxy/CompanyCall/GetDetail/`
seguido do Base64 do JSON `{"codeCVM": "5258", "language": "pt-br"}`, User-Agent
`python-requests/2.34.2`, Accept `*/*`, Accept-Encoding `gzip, deflate` e Connection
`keep-alive`. Isso não demonstra a causa dos timeouts anteriores nem estabilidade
da dependência externa. Não foi comprovado defeito de transporte.

O commit `823f09e` interrompe a coleta semanal após três ReadTimeout consecutivos
no cadastro, tolerando duas falhas e reservando cerca de 90 dos 900 segundos
para espera de leitura em indisponibilidade contínua, além da pausa e conexão.
O limite é de ocorrências, não de tempo total. Resposta ou erro diferente no
cadastro zera a sequência. O orçamento geral continua valendo. O teste vermelho
mostrou nove chamadas em vez de oito numa sequência mista. `1ce9611` cobre
também erro intercalado, motivo por emissor e orçamento de uma requisição.

Os dias abaixo são simulados às 08h00 de Brasília. O ensaio reabriu a mesma
cópia a cada data, com a fonte semanal de produção, transporte simulado e um
ativo sintético. A execução de 15/12 foi preservada. Cada sucesso requereu
cadastro, uma página e complemento. Com 300 chamadas por rodada, a recuperação
exigiu quatro disparos. O teste comparou exatamente a lista consultada com a
fila de pendentes e verificou as confirmações anteriores após cada reabertura.

| Dia | Estado | Completos | Pendentes | Tentativas acumuladas | Chamadas | Incidente da rodada |
|---|---|---:|---:|---:|---:|---|
| 16/12 | concluido_com_falhas | 0 | 339 | 71 | 3 | proventos_universo, timeout |
| 17/12 | concluido_com_falhas | 100 | 239 | 171 | 300 | ciclo parcial |
| 18/12 | concluido_com_falhas | 200 | 139 | 271 | 300 | ciclo parcial |
| 19/12 | concluido_com_falhas | 300 | 39 | 371 | 300 | ciclo parcial |
| 20/12 | concluido | 339 | 0 | 410 | 117 | nenhum novo |

Nenhum bloqueio em B ou C. O sucesso semanal só apareceu em 20/12 às 08h00min02s
do relógio injetado. A prova automática sintética desse dia existe só na cópia.
Os tempos monotônicos em segundos excluem a gravação final do estado. O ensaio
B/C não dormiu durante os timeouts e não mede a duração da operação real.

| Rodada | Preparação | Coleta | Seleção | Análise e gravação | Saídas | Total |
|---|---:|---:|---:|---:|---:|---:|
| A 14/12 | 0,0159 | 0,0009 | 7,9449 | 8382,4221 | 0,2900 | 8390,6739 |
| B 16/12 | 0,0048 | 0,0340 | <0,0001 | 0,0029 | 0,2472 | 0,2890 |
| C 17/12 | 0,0043 | 0,4315 | <0,0001 | 0,0035 | 0,2742 | 0,7136 |
| C 18/12 | 0,0051 | 0,4415 | <0,0001 | 0,0029 | 0,2944 | 0,7439 |
| C 19/12 | 0,0045 | 0,4040 | <0,0001 | 0,0031 | 0,2407 | 0,6523 |
| C 20/12 | 0,0046 | 0,1592 | <0,0001 | 0,0024 | 0,2857 | 0,4521 |

## D · Backup e prazo

No SQLite sintético de 15/12 às 12h00, tanto `iniciado` quanto
`concluido_com_falhas` persistiram `nao_executado`, aviso, código 0, sem artefato.
Somente `concluido` gerou cópia de 356.352 bytes. Manifesto, estado e SHA-256
recalculado coincidiram em
`eb0a6a3c3671733175835755c74ba43f3de4127175c8b970bd83b624467310e4`.
Restauração completa, integridade, esquema e contagens conferiram. O ensaio
não repôs o backup dispensado em produção.

A [ficha §3](../../metodologia/fechamento.md#L67) aceita execução tardia no
próprio dia para o gate. A migração 015 registra essa semântica de `no_prazo`.
O alvo de duração aprovado em 08/12 é terminar estritamente antes das 10h00.
Com início às 08h00, os términos às 09h59min59s, 10h00 e 10h00min01s deram
`no_prazo=1`. Só o primeiro atingiu a meta. Não há conflito para corrigir.
Uma execução iniciada às 08h00 continua com apenas duas horas para a meta.
A duração real superior a 3h45 aciona o item de estudo de dois processos
com medição de memória previsto na ficha. O agendamento não foi alterado.

## Desempenho

`871ef60` compartilha o índice de referência por caminho de banco e dia,
apenas dentro do fechamento após a coleta, sem guardar a conexão do primeiro
motor. `5b32aba` verifica pela CLI o descarte entre rodadas e os argumentos
de montagem. O perfil anterior registrou seis montagens em seis análises.
O custo inicial de nove remontagens de ZIPs foi 719,8 s no perfil instrumentado.
A execução A atingiu pico observado de 5,43 GiB de RSS.

Na mesma cópia e mesmo corte de 14/12, duas amostras fixas (seis códigos de
fundos e três ações) foram aquecidas e rodadas sem e com compartilhamento,
na ordem antes, depois, depois, antes. Tempos em segundos, somando as médias
de cada amostra. A leitura inclui a preparação dos dados e o índice. A parcela
de cálculo é o restante do serviço, incluindo orquestração, após descontar
leitura e montagem do motor. A gravação usa bases de saída vazias equivalentes.

| Medida | Antes | Depois |
|---|---:|---:|
| Montagem do motor | 0,397 | 0,490 |
| Leitura e preparação | 148,288 | 119,115 |
| Parcela da leitura dedicada ao índice | 54,083 | 13,471 |
| Cálculo e restante do serviço | 0,126 | 0,108 |
| Gravação | 0,112 | 0,128 |
| Total | 148,924 | 119,851 |

A redução média foi 19,52% na amostra. Os tempos individuais e hashes estão em
`performance.txt`. Houve concorrência de E/S com o retroativo e dispersão no
primeiro grupo (63,44 a 102,14 s antes). As 20 linhas gravadas, cinco com valor
e 15 abstenções, foram idênticas por ativo, método, versão, resultado, motivo
e proveniência nas quatro rodadas. Um código não gerou linha de lente.
O ganho não permite prever o horário final da próxima execução real.

## E · Verificações e evidências

A pasta privada `~/.cache/sentinela-testes-codex/rec1512/` contém os roteiros
e as evidências. A base de ensaio de 32 GiB em `copy.db` contém dados simulados.
Não versionar nem reutilizar para operação. Os comandos abaixo identificam
a rodada, sem necessidade de acesso ao banco de produção.

- `snapshot.log`, `history.json`, `A.py`, `A.log`, `A.err`, `confirm.txt`,
  `deltas.py` e `deltas.txt` registram a recuperação, o histórico e as diferenças.
- `BCD.py`, `BCD.log`, `saida/fechamento/` e `saida/D/` contêm as simulações,
  o estado por data e os artefatos de backup sintéticos.
- `bench.py`, `before` (cProfile), `b0`, `indice.log`, `perf.py`, `stocks.py`,
  `perf.log`, `stocks.log`, `compare.py` e `performance.txt` registram a medição.
- `red`, `green`, `red-index`, `index-tests` e `testCLI` cobrem as provas dirigidas.
  O primeiro teste do índice acusou ausência do contexto. A evidência do custo
  repetido vem do perfil anterior.
- `final.sh`, `reg.log`, `suite.log`, `gate`, `ruff0.log` e `ruff.log` cobrem
  o gate local no WSL em `1ce9611`. Regressões com 1.347 aprovações e um xfail.
  Suíte com 6.538 aprovações, um skip e um xfail em 122,55 s. Ruff CI e diretórios
  protegidos passaram. Os 154 apontamentos do Ruff geral são idênticos aos da
  base. O golden conserva o blob `35161299ae260e716855c3bba8068fa5b4681baf`.
  O piloto conserva o blob `a988653d5d1bc4f094f0d9d5b2a5b9ad1d0ef7de`.

```bash
export T="$HOME/.cache/sentinela-testes-codex"
export TMPDIR="$T" PYTHON_DOTENV_DISABLED=1
python -m pytest -q tests/regressao/ --tb=short --basetemp="$T/pytest"
python -m pytest -q tests/ --tb=short --basetemp="$T/pytest"
ruff check --select E9,F63,F7,F82 .
ruff check sentinela/methods sentinela/data
ruff check . --output-format concise
git diff --check 4592e45..HEAD
git diff --exit-code 4592e45 -- tests/fixtures/golden_motores.jsonl docs/loop/auditorias/piloto-bloco2.json
```

`mutation.sh` reproduz a seleção do mutmut 3.8.0 em exportações isoladas de
`1ce9611`, com os caminhos e testes dirigidos nos respectivos `pyproject.toml`.
Usou `python -m mutmut run --max-children 1` e `python -m mutmut export-cicd-stats`.
A execução serial evita disputa pela mesma pasta base do pytest. Os arquivos
`E-mp.log`, `E-mh.log` e `E-{mp,mh}/mutants/sentinela/**/*.py.meta` guardam os
resultados. Percentuais brutos, sem desconto por equivalência.

| Alvo | Mortos | Sobreviventes | Percentual |
|---|---:|---:|---:|
| proventos_semanais, módulo inteiro | 195 | 46 | 80,91% |
| historico, motor_do_banco e ReferenciaEm | 68 | 4 | 94,44% |
| cli, linha que abre o contexto, mutantes 33 a 37 | 5 | 0 | 100% |

O mutmut não gerou mutantes da função decorada `indice_do_fechamento`. Os testes
de troca de dia, banco, contexto e duas execuções da CLI exercitam seu ciclo de
vida. A reaplicação em produção depende de revisão independente da recuperação,
desse isolamento e da proteção do checkpoint. O intervalo aceito em 11/12
não cobre estas mudanças.
