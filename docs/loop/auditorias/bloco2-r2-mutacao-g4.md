# Bloco 2 · mutação e calendário G4

O parecer `outputs/auditorias/reauditoria-bloco2-r2-antigravity.md` declara
`v2/fase-4` em `56648c577cee7d6a2b4153c10bb4be05d3b63ad2`, o mesmo HEAD
encontrado na retomada. Os commits de C10, C3, G2, C1 e da saúde de CVM e
proventos seguem no histórico. As regressões funcionais aprovadas foram
preservadas.

## Calendários de publicação

- **CDI/SGS 12.** Os arts. 3 e 6 da Resolução CMN 4.880 distinguem o
  expediente interbancário no último dia útil do ano do atendimento ao público.
  A metodologia da B3 também prevê DI em 24/12 quando é dia útil. A consulta
  oficial ao SGS 12 devolveu 0,050788% em 29 e 30/12/2022. Pela regressão
  BUG-3-32, o COTAHIST de 2022 termina no dia 29. O teste novo reproduziu a
  coleta de 02/01/2023 às 14h17 com corte indevido em 29/12. Com o calendário
  interbancário, o corte alcança 30/12. A coleta e o benchmark de risco usam
  o mesmo seletor de data-base. Foram preservados o limite conservador de
  14h16 observado em F4-6, o instante de corte e a cadência do fechamento.
  [CMN 4.880](https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?numero=4880&tipo=Resolu%C3%A7%C3%A3o+CMN)
  · [SGS 12](https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial=29/12/2022&dataFinal=03/01/2023)
  · [Metodologia DI da B3](https://b3.com.br/pt_br/market-data-e-indices/indices/indices-de-segmentos-e-setoriais/di/metodologia-de-apuracao-da-taxa/)
- **Tesouro Direto.** O CSV oficial confirma datas-base em 29/12/2022 e
  02/01/2023, com zero linhas em 30/12/2022. Em 2025 traz datas-base em
  23 e 30/12, com zero linhas em 24 e 31/12. O aviso de fim de ano descreve
  negociação e liquidação. O dicionário do CSV descreve data-base, sem um
  campo histórico de data e hora de publicação. Esses dados sustentam a
  distinção entre Tesouro e CDI nos dias examinados. A regra vigente das
  07h21 e o calendário usado pelo Tesouro foram preservados. Para substituir
  esse calendário, falta decidir qual evidência determina se o CSV pode ser
  publicado num dia sem novas ofertas, incluindo dias de suspensão e feriados.
  [CSV e metadados do Tesouro](https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3)
  · [Dicionário das taxas](https://tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/resource/1a8eb2e3-4902-4a38-a1eb-6410f23d90de/download/Taxa.pdf)
  · [Aviso oficial de fim de ano de 2025](https://www.tesourodireto.com.br/w/o-final-do-ano-est%C3%A1-chegando-fique-atento-a-programa%C3%A7%C3%A3o-do-fim-de-ano-de-2025)

## Mutação na suíte versionada

Rodada principal em `2feb66d13eef44870d739858067df79cda940eaf`. O alvo
`verificar_estrutura` foi reexecutado no SHA
`233d698bdebea16aac0b539667a9f3919d3c29e7`, cuja única diferença é o teste de
COTAHIST com cotação posicional de 245 caracteres. As rodadas usaram mutmut 3,
`--max-children 2`, a configuração versionada com `logging_config.py` em
`also_copy` e a seleção indicada nos logs. Os oito alvos foram exercitados
com testes selecionados, sem estado `not checked` nessas funções.

| Alvo | Mortos | Sobreviventes | Equivalentes | Bruto | Ajustado |
| --- | ---: | ---: | ---: | ---: | ---: |
| `verificar_estrutura` | 17 | 2 | 2 | 89,47% | 100% |
| `_drive_e_montado` | 33 | 7 | 6 | 82,50% | 97,06% |
| `_falha_sem_pregao` | 21 | 6 | 6 | 77,78% | 100% |
| `ultima_data_publicada` | 24 | 0 | 0 | 100% | 100% |
| `ultima_data_publicada_cdi` | 6 | 0 | 0 | 100% | 100% |
| `carregar_fontes` | 252 | 33 | 2 | 88,42% | 89,05% |
| `_zip_do_ano` | 40 | 5 | 1 | 88,89% | 90,91% |
| `_git_piloto` | 16 | 0 | 0 | 100% | 100% |

### Equivalentes e diferenças confirmadas pelo código

- **COTAHIST 10 e 11.** Alteram apenas o valor inicial de `ultima`. Um
  cabeçalho 00 datado já implica uma linha não vazia no membro lido e
  sobrescreve esse valor. No cache usado pelo parecer, o 13 inverte a
  condição do trailer e o 15 muda o prefixo 99. O teste com linhas vazias
  antes e depois do trailer também exige a leitura da cotação válida.
- **Montagem 6, 11, 12, 14, 21 e 22.** Os diffs mudam a caixa de UTF-8
  ou a estratégia de split de uma linha válida de `mountinfo`, que tem
  um separador de campos opcionais e três campos depois dele. O mutante
  1, que usa a codificação ambiente, permanece no denominador. Os
  cenários positivos e negativos exercitam montagem drvfs, 9p com e sem
  a opção drvfs, outra unidade e outro ponto.
  [Formato de mountinfo no kernel Linux](https://docs.kernel.org/6.1/filesystems/proc.html)
- **Falha sem pregão 7, 8, 10, 11, 22 e 23.** Alteram apenas caixa de
  palavras-chave e identificadores SQL não citados. Os testes exercitam
  coleta anterior, simultânea e posterior à falha, ausência de coleta,
  cobertura de outra data e múltiplas falhas, incluindo um pregão dentro
  do intervalo antes de um dia sem sessão.
- **Macro 3, 14 e 24 do parecer.** Confirmados no arquivo instrumentado
  anterior. Trocam São Paulo pelo fuso do sistema, recuam dois dias ao
  achar um feriado isolado ou pulam a quinta útil ao cruzar a sexta feriada.
  As regressões versionadas falharam contra cada mutante antigo. A rodada
  final matou todos os mutantes do seletor atual.
- **Referência.** `carregar_fontes` 18 e `_zip_do_ano` 15 passam
  `agora=None` para `_baixar_com_ttl` no modo forçado, que só usa o
  relógio no TTL normal. `carregar_fontes` 19 troca `eh_zip=False` por
  `None` no CSV, ambos falsos no único teste booleano desse argumento.
  Permanecem no denominador os demais sobreviventes de referência.
  Os testes novos forçam consultas de FCA e Informe sobre cache quente,
  verificam a proveniência e recusam reserva após falha de rede ou ZIP
  inválido. A consulta Git foi testada em repositório temporário.

## Rastros de verificação

Intervalo de implementação e testes `56648c5..233d698`. Os artefatos
locais estão em `outputs/auditorias/reauditoria-bloco2-r2-evidencias/` e no
cache `~/.cache/sentinela-testes-codex/reauditoria-r2-final/`. Cada rodada
tem SHA, linha de comando e resultado. O cache mantém a cópia instrumentada.

| Verificação | Artefato |
| --- | --- |
| BUG-4-89 antes da correção e fontes oficiais | `g4-red.txt`, `fontes-g4.txt`, `sgs12-2022.json` |
| Diffs dos mutantes antigos e execução contra as novas regressões | `diffs-auditados.txt`, `vermelhos-mutantes-auditados.txt` |
| Rodada dirigida, reexecução COTAHIST, equivalentes | `mutacao-final.txt`, `mutacao-cotahist.txt`, `diffs-sobreviventes-finais.txt`, `matriz-mutacao.txt` |
| Regressões, suíte completa WSL, Ruff e Git | `regressoes.txt`, `suite-cotahist.txt`, `ruff-comparacao.txt`, `ruff-gates.txt`, `git-verificacao.txt` |

O golden continua com blob `35161299ae260e716855c3bba8068fa5b4681baf`.
A execução de testes e mutação usou bancos de memória ou temporários.
O registro do piloto e os agendamentos permanecem intactos.

A suíte completa no WSL em `233d698` teve **6512 aprovados, 1 pulado,
1 xfail e 1 aviso preexistente**. A rodada dirigida em `2feb66d` teve
108 aprovados. O teste COTAHIST reforçado passou na suíte e na reexecução
dirigida de mutação. Ruff CI e os módulos protegidos passaram. A comparação
do Ruff completo manteve 154 apontamentos preexistentes e zero novos.
`git diff --check` passou no intervalo de implementação.
