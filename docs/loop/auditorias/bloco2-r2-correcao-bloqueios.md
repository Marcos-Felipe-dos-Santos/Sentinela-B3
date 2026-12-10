# Fase 4, bloco 2 — retorno aos bloqueios da R2

O intervalo do parecer solicitado é `d16e603..1d87e41`. A passagem disponível
termina em `1d87e41`. O arquivo local com nome de relatório Claude registra
limite de uso. A íntegra do parecer bloqueante ficou sem localização, e a
conferência partiu dos achados enumerados pelo Marcos e das decisões versionadas.

Base da correção `4eb277da8930b8b8bbf3593258dc227a62d3729e`, com árvore limpa,
os commits de saúde `be860c7` e `bd597c9` no histórico, e o stash anterior
preservado. O checkpoint continua aguardando a reauditoria.

## Bloqueios

| Item | Reprodução anterior | Verificação depois | Commits |
| --- | --- | --- | --- |
| C3 / BUG-4-75 | Em `4eb277d`, um arquivo ocupando o diretório de risco produzia `concluido`. | O fechamento termina `falhou`, registra o bloqueio em incidentes e a falha de saída no SQLite, fica fora do gate e apresenta ao backup um estado inelegível. 149 testes dirigidos passaram. | `ee90ec6` |
| C10 / BUG-4-84 | Em `ee90ec6`, falha automática seguida de sucesso manual deixou o gate em 1 com o registro sintético. | A conclusão automática em árvore limpa é persistida após publicação, com instante e SHA. O gate verifica o commit de aceite, a ancestralidade e a primeira conclusão posterior. A tentativa falha e a execução manual não criam essa prova. As sondas também confirmaram a rejeição de conclusão anterior ao aceite e de versão de árvore suja. 150 testes dirigidos passaram. | `2d02601` |
| C1 / BUG-4-74 | Quatro casos novos falharam em `ab826db`, pai de `0d6b8e6`: complemento sem `Versao` e geral sem `Data_Entrega`, nos consumidores de VP e DY. | O código já corrigido retorna ano, seção e coluna em abstenção, sem consultar o ano anterior. O arquivo de regressão passou com 8 casos. | `883c351`, `006d3da` |
| G2 / BUG-4-86 | Em `bb776de`, pai de `776565d`, os dois casos foram exercitados pela assinatura antiga. O índice dentro do TTL continuou velho e a indisponibilidade não subiu como erro. | O modo forçado reconstrói dentro do TTL. Em falha de rede, a exceção sobe com nenhum sucesso via cache e as cópias antigas são preservadas. O arquivo de regressão passou com 6 casos. | `becdda8` |

`4ccb545` só ordena imports de C1 e G2.

A decisão de 09/12 define o primeiro fechamento **automático** após o aceite.
A ficha aprova fechamentos em dias civis e conta apenas pregões. Assim, uma
conclusão automática em sábado pode marcar o piloto, com incremento zero
nesse sábado. A árvore suja ainda pode executar o fechamento, mas retorna
versão indeterminada para fins dessa prova. O campo futuro `aceite` documentado
em `docs/operacao.md` identifica o commit que encerra a reauditoria. O registro
versionado de início continua pendente.

## Sondas separadas

| Assunto | Regra conferida | Prova isolada |
| --- | --- | --- |
| COTAHIST | Cabeçalho 00 com data e trailer 99 para o fechamento. A cadência diário/mensal e a data de publicação da linha seguem as decisões de 05/12 e 08/12 e a ficha §2. | ZIP integral com linha branca final aceito. Ausência de cabeçalho ou trailer recusada. A prova do ZIP válido matou `verificar_estrutura` mutante 15, que troca o prefixo do trailer. |
| Montagem E: | Backup nesse destino exige montagem Windows E: no WSL. | `mountinfo` sintético aceitou `drvfs` e `9p` com `aname=drvfs;`. Recusou 9p alheio, ext4, outro ponto e drive F:. As sondas mataram `_drive_e_montado` mutantes 17 e 23. |
| Publicação macro | Decisão de 09/12, item 4, e F4-6. Tesouro às 07h21 do útil seguinte. CDI usa 14h16 como limite conservador observado, sem deduzir a hora exata. Igualdade excluída pelo corte estrito. | Sondas em UTC verificaram a igualdade e o primeiro segundo seguinte, fim de semana e Sexta-Feira da Paixão. Mataram `ultima_data_publicada` mutantes 22 e 24. Nenhum ajuste de calendário foi feito. |
| Falha em dia sem pregão | F4-9 exige interrupção se a carga do pregão anterior ficou sem prova. | Em SQLite temporário, a coleta da sexta anterior ou simultânea ao fim da falha no sábado preservou 2 pregões. Coleta posterior ou ausente deixou 1. A sonda matou `_falha_sem_pregao` mutante 16, que descarta a prova disponível. |

As sondas e os diffs dos mutantes ficam no cache do executor. Os seis resultados
adicionais são de execução individual pelo mecanismo do mutmut, separados da
contagem da bateria pytest dirigida.

## Evidência local e reprodução

Artefatos em `~/.cache/sentinela-testes-codex/reauditoria-r2/`. Os logs
incluem SHA, comandos expandidos e resultados. Nos vermelhos C1 e G2, os testes
foram copiados para uma árvore exportada do SHA anterior. Nos vermelhos C3 e
C10, a regressão foi executada antes de alterar produção.

| Verificação | Artefato |
| --- | --- |
| C3 antes e depois | `c3-red.txt`, `c3-green.txt` |
| C10 antes e depois | `c10-red.txt`, `c10-green.txt`, `c10-aceite-arvore-red.txt`, `c10-aceite-arvore-green.txt`, `provas-dirigidas.txt` |
| C1 antes e depois | `c1-red.txt`, `c1-green.txt`, `c1-diagnostico.txt` |
| G2 antes e depois | `g2-red-api.txt`, `g2-green.txt` |
| Provas de calendário, montagem e corte da coleta | `provas-dirigidas.py`, `provas-dirigidas.txt`, `mutantes-por-assunto.txt`, `sondas-mutadas.txt` |
| Suíte, Ruff, divergência e golden | `suite-final-c1.txt`, `ruff-base.txt`, `ruff-atual.txt`, `ruff-comparacao.txt`, `ruff-gates.txt`, `git-verificacao.txt` |
| Mutação | `mutacao.txt` `mutacao-c1-final.txt`, `trava-mutantes-equivalentes.txt` e `mutantes-c3-c10.txt` |

A bateria mutmut é executada em cópia isolada com o `[tool.mutmut]` de
produção, inclusão de `logging_config.py` em `also_copy`, seleção dos testes
pela área e `--max-children 2`. O log contém a configuração efetiva e os
seletores. A suíte e as regressões usam a venv e `TMPDIR` e `--basetemp`
no cache. Nenhum job operacional ou banco real foi acionado.

### Suíte e diff

SHA verificado `006d3da52e8539db52756aaf3c7968c8b09e512a`. Intervalo do
código, regressões e instruções operacionais `4eb277d..006d3da`.

- `venv/bin/python -m pytest -q tests/ -x --tb=short --basetemp=<cache>/pytest-final-c1`
  → 6486 passaram, 1 pulado, 1 xfail, 1 aviso preexistente.
- `venv/bin/ruff check . --output-format concise` → 154 apontamentos
  preexistentes, zero novos na comparação por arquivo e mensagem contra
  `4eb277d`. Ruff CI e Ruff completo em `sentinela/methods` e
  `sentinela/data` passaram.
- `git diff --check 4eb277d..006d3da` passou. O golden tem blob
  `35161299ae260e716855c3bba8068fa5b4681baf` nos dois extremos.
  O diff está limitado aos arquivos de fechamento, CLI, testes desses itens e
  instruções operacionais. O JSON do piloto ficou intacto.

### Mutação dirigida

A primeira rodada, em `becdda84b30e5b561076a265544998e359966026`, executou
964 mutantes selecionados, dos quais 786 morreram e 178 sobreviveram.
O inventário gerado tem 8476 mutantes. Os arquivos de produção da rodada
correspondem aos de `006d3da`.

| Alvo | Mortos / exercitados | Taxa |
| --- | ---: | ---: |
| C3/C10 — `executar` | 499 / 572 | 87,24% |
| C10 — `sequencia_do_gate` | 84 / 92 | 91,30% |
| C10 — `_versao_codigo` | 46 / 46 | 100% |
| C10 — `_travar`, rodada complementar | 39 / 54 | 72,22% bruto |
| C1 — `_ler_secao`, rodada complementar | 38 / 47 | 80,85% |
| G2 — `obter_indice` | 43 / 53 | 81,13% |
| G2 — auxiliar `_baixar_com_ttl` | 29 / 44 | 65,91% |
| COTAHIST — `verificar_estrutura` | 10 / 19 | 52,63% |
| Montagem E: — `_drive_e_montado` | 11 / 40 | 27,50% |
| Macro — `ultima_data_publicada` | 21 / 24 | 87,50% |
| Falha sem pregão — `_falha_sem_pregao` | 8 / 27 | 29,63% |

A rodada complementar usou os testes de `006d3da` na mesma cópia isolada.
Reexecutou os 47 mutantes de C1 e os 54 da trava. Em C1, a prova do
diagnóstico elevou o resultado de 35 para 38 mortos. Os 15 sobreviventes da
trava só alteram maiúsculas e minúsculas em SQL, sem alterar a operação em
SQLite. A taxa bruta fica registrada, com classificação separada de
39/39 mutantes semanticamente distintos do original.

As taxas baixas dos demais auxiliares permanecem registradas. Por exemplo, em
`_baixar_com_ttl` sobreviveram mutantes do limite exato do TTL normal,
timeout, mensagem de CRC e log de contingência. Nas sondas separadas, os
mutantes de contrato selecionados falharam, sem extrapolar a evidência
para todos os mutantes sobreviventes das funções.
