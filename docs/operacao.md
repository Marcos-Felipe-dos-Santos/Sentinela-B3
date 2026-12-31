# Operação diária

Como o fechamento diário (F4-2, ficha `docs/metodologia/fechamento.md`) roda sozinho no
Windows com WSL2 (F4-3). Decisão do Marcos de 08/12/2026: tarefa no Agendador do Windows,
via `wsl.exe`, diária, executada assim que possível depois de um horário perdido,
sem execução simultânea.

**Horários reais do Agendador** (conferidos em 16/12/2026 por `Get-ScheduledTask` e
`Get-ScheduledTaskInfo`): o fechamento dispara às 08h00 e o backup às 12h00, e não às 06h00
e 10h00 do registro de 09/12. Com disparo às 08h00, a meta da ficha de terminar antes das
10h00 (§3) não é cumprida: os fechamentos recentes duram cerca de 2h15 (16/12: das 08h00
às 10h15, por `inicio` e `fim` em `fechamentos`). Isso não afeta o gate do piloto: o
`no_prazo` depende de a execução não ser retroativa, ter coleta e terminar num estado do
gate, e não do horário de término (o dia 16/12 ficou com `no_prazo = 1`).

## Peças

| Peça | Papel |
|---|---|
| Agendador do Windows, tarefa `\Sentinela\Fechamento diario` | dispara às 08h00; se o PC estava desligado ou sem sessão, deve disparar assim que possível (não provado; ver «Registro e provas»); não inicia uma segunda instância (provado no ensaio) |
| `wsl.exe -d Ubuntu -u marcos -- …/scripts/fechamento-wsl.sh` | entra no WSL e roda o script |
| `scripts/fechamento-wsl.sh` | vai para a raiz do projeto, usa a `venv/`, grava um log por execução, chama o backup quando o fechamento termina (F4-P07) e devolve o código de saída do fechamento |
| `python -m sentinela.cli fechamento` | coleta, análise offline em D, digest, incidentes e estado no banco (`fechamentos`) |

A tarefa roda só com o Marcos conectado (logon interativo): o WSL precisa da sessão do
usuário. Com o PC desligado ou sem sessão às 08h00, a opção «executar assim que possível
após horário perdido» (`StartWhenAvailable`) deve disparar a tarefa no logon seguinte
(não provado em 09/12/2026; ver «Registro e provas»). O
fechamento grava então o estado «fora da janela» (ficha §3); no mesmo dia, ele conta no
gate normalmente.

**Ensaio antes do piloto** (decisão do Marcos de 09/12/2026). As execuções diárias antes
do início oficial do piloto são ensaio e não contam no gate. A contagem dos dez pregões só
começa depois de concluídos o F4-5 e o F4-6, com a versão estabilizada.

## Sobreposição

Duas camadas:

1. **Windows:** `MultipleInstances IgnoreNew`. Com a tarefa ainda rodando, o disparo novo
   é ignorado.
2. **Fechamento:** o arquivo `<banco>.fechamento.lock` protege o job até o fim do
   processo. Uma execução manual simultânea pela CLI registra a tentativa em
   `fechamento_tentativas` e sai com código 3. O arquivo de trava permanece no disco
   para que todas as execuções usem o mesmo arquivo.

## Log e código de saída

- **Log por execução:** em `outputs/fechamento/logs/fechamento-<AAAAMMDDTHHMMSS>-<pid>.log`
  (a pasta `outputs/` é ignorada pelo git). Traz `inicio=`, `raiz=`, o comando, a saída do
  fechamento (o resumo em JSON e os avisos) e, no fim, `fim=` e `codigo_saida=`.
- **Códigos:** 0 ok; 2 bloqueio ou falha (primeira linha do digest); 3 sobreposição ou coleta de proventos presa;
  4 falha do próprio script antes do fechamento (raiz, pasta de log ou `TMPDIR`, log sem
  escrita), sem log.
  Qualquer outro valor é falha do intérprete (por exemplo, 127 sem a `venv/`).
- **No Windows:** o `wsl.exe` devolve o código do script. Ele aparece em «Resultado da
  última execução» no Agendador, ou por
  `Get-ScheduledTaskInfo -TaskPath "\Sentinela\" -TaskName "Fechamento diario"`
  (`LastTaskResult`).
- **No banco:** o estado de cada dia fica em `fechamentos` (`estado`, `janela`, `no_prazo`).
  O incidente e o digest ficam em `outputs/` (ficha §4 e §5).

## Watchlist

O script passa `--watchlist ~/.config/sentinela/watchlist.txt` (um ticker por linha) só se
o arquivo existir. Ele fica fora do repositório, porque é dado da carteira; outro caminho
vai em `SENTINELA_WATCHLIST`. Sem o arquivo, o fechamento analisa só o universo em D.

## Registrar a tarefa (PowerShell do Windows, sem administrador)

```powershell
$repositorioWsl = "/caminho/absoluto/para/Sentinela_B3"
$acao = New-ScheduledTaskAction -Execute "C:\Windows\System32\wsl.exe" `
  -Argument "-d Ubuntu -- `"$repositorioWsl/scripts/fechamento-wsl.sh`""
$gatilho = New-ScheduledTaskTrigger -Daily -At 08:00
$config = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
  -ExecutionTimeLimit (New-TimeSpan -Hours 6) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
Register-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Fechamento diario" `
  -Action $acao -Trigger $gatilho -Settings $config -Principal $principal `
  -Description "Sentinela B3: fechamento diario (F4-3, docs/operacao.md)"
```

O limite de 6 h é folga sobre o fechamento manual medido em 3:01:06 (09/12/2026, com os downloads da CVM; diário do F4-3). A janela da ficha é das 06h00 às 10h00, e o critério é terminar antes das 10h00; com o disparo real às 08h00, esse critério não é cumprido (ver o início desta página). O Windows
encerra a tarefa que passar disso (o `wsl.exe`). Não está provado que o processo Python
dentro do WSL termine junto. Desde a D3 de 16/12, o processo vivo conserva a trava.
Assim que obtém a trava, o próximo fechamento marca os dias anteriores
ainda em `iniciado` como `interrompido` e registra um incidente por dia. Se a linha
for do próprio dia solicitado, a execução reinicia de imediato. Um pregão interrompido
quebra a contagem.

## Conferir, rodar à mão, desativar e remover

```powershell
Get-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Fechamento diario" | Select-Object -ExpandProperty Settings
Get-ScheduledTaskInfo -TaskPath "\Sentinela\" -TaskName "Fechamento diario"    # LastRunTime, LastTaskResult, NextRunTime, NumberOfMissedRuns
Start-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Fechamento diario"      # roda agora (fechamento real, cerca de 3 h)
```

**Desativar** (a tarefa fica registrada, mas não dispara; para pausar o fechamento):

```powershell
Disable-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Fechamento diario"
Enable-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Fechamento diario"     # reativar
```

Uma tarefa desativada não recupera depois o horário perdido: o `StartWhenAvailable` não
vale para ela (ensaio de 09/12/2026). Ao reativar, a próxima execução é a das 08h00
seguinte. Os dias sem fechamento viram `nao_executado` (ficha §3).

**Remover** (apaga a tarefa; para voltar, registre de novo pelo comando acima):

```powershell
Unregister-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Fechamento diario" -Confirm:$false
```

Para rodar o `.ps1` a partir do WSL, use
`powershell.exe -NoProfile -ExecutionPolicy Bypass -File <caminho do Windows>`. Com
`-Command -`, o PowerShell lê o comando de várias linhas pela entrada padrão sem
executá-lo, e não registra nada.

## Coleta separada de proventos (F4-P06)

A B3 não responde ao cadastro (`GetDetail`) no horário do fechamento: em 15, 16 e 17/12/2026
a fila parou nos três `ReadTimeout` às 08h. No mesmo dia 17/12, às 14h47, a mesma consulta
respondeu em 0,30 s. Não é IPv6 (o servidor não tem registro AAAA) nem a rede do WSL.

A tarefa `\Sentinela\Coleta de proventos` roda `scripts/proventos-wsl.sh` às 14h00 e às
20h00, que chama `python -m sentinela.cli proventos`:

- **Só a fila:** watchlist primeiro, depois o universo, com 300 requisições e 1500 s (D11 de
  18/12/2026; o fechamento mantém 900 s), o corte por timeouts e os checkpoints por emissor. Sem
  análise, digest ou linha em `fechamentos`. O fechamento das 08h continua tentando a fila.
- **Timeouts (D9 e D10, 18/12/2026):** leitura de 30 s no `GetDetail` e no
  `GetListedCashDividends`, e de 120 s no `GetListedSupplementCompany`, que estourava os 30 s a
  qualquer hora. Três timeouts de leitura consecutivos do mesmo endpoint encerram a rodada;
  outra resposta do endpoint zera só o contador dele. Antes, só o `GetDetail` contava: ele
  respondia, o complemento estourava, e a rodada acabava pelo prazo com quase nenhuma
  confirmação (BUG-4-110).
- **Ponto-no-tempo:** nada muda. A análise de D só usa coleta anterior a D, então o que
  entra às 14h ou às 20h de D vale a partir do fechamento de D+1.
- **Sem sobreposição:** a trava `<banco>.proventos.lock`. Com um fechamento ou outra coleta em
  curso, a coleta sai com 3 sem consultar a B3 e sem abrir nem migrar o banco: sem `--banco`,
  ela trava pelo caminho do banco padrão e só depois o abre (BUG-4-105). O fechamento que encontra uma coleta em
  curso espera por ela até 45 min (D15 de 18/12/2026, mais que o limite de 40 min da tarefa de
  coleta; antes, 20 min), por exemplo com as duas tarefas disparadas no logon.
  Passado esse prazo, registra a tentativa e sai com 3, sem linha em `fechamentos`: rode o
  fechamento à mão no mesmo dia, depois de conferir se há uma coleta presa
  (`pgrep -af "sentinela.cli proventos"`).
- **Log e saída:** um log por execução em `outputs/proventos/logs/`, com o resumo em JSON
  (confirmados, rejeitados, requisições, falhas por emissor e cobertura). Códigos: 0 ok, mesmo
  com falha de alguns emissores; 2 falha (universo vazio, banco ou índice ilegível, inclusive índice com JSON válido e estrutura
  inválida, conferido antes do banco e da B3, BUG-4-106) ou nenhuma
  resposta definitiva nova (confirmação ou rejeição), nem da watchlist; a de um emissor da watchlist
  fora do universo conta, sem entrar na cobertura (BUG-4-107); 3 trava ocupada; 4 falha do script.

**Registrar** (PowerShell do Windows, sem administrador; só com a autorização do Marcos). A tarefa
foi registrada em 17/12/2026, com a autorização dele:

```powershell
$repositorioWsl = "/caminho/absoluto/para/Sentinela_B3"
$acao = New-ScheduledTaskAction -Execute "C:\Windows\System32\wsl.exe" `
  -Argument "-d Ubuntu -- `"$repositorioWsl/scripts/proventos-wsl.sh`""
$gatilhos = @((New-ScheduledTaskTrigger -Daily -At 14:00), (New-ScheduledTaskTrigger -Daily -At 20:00))
$config = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
  -ExecutionTimeLimit (New-TimeSpan -Minutes 40) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
Register-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Coleta de proventos" `
  -Action $acao -Trigger $gatilhos -Settings $config -Principal $principal `
  -Description "Sentinela B3: coleta separada de proventos (F4-P06, docs/operacao.md)"
```

**Limite de 40 min (D11 de 18/12/2026).** Com 1500 s de orçamento, o limite de 30 min da tarefa
fica curto: a rodada pode passar do prazo em até ~2 min pelo complemento de 120 s, mais a
abertura do banco. O Marcos decidiu passar o limite a 40 min e autorizou a alteração em
18/12/2026 (noite); o limite foi aplicado nesse dia (`PT30M` → `PT40M`, conferido com
`Get-ScheduledTask` e `Get-ScheduledTaskInfo`). O bloco de registro acima já cria a tarefa com
40 min. Comando usado:

```powershell
$tarefa = Get-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Coleta de proventos"
$tarefa.Settings.ExecutionTimeLimit = "PT40M"
Set-ScheduledTask -InputObject $tarefa
```

**Conferir, rodar à mão e remover:**

```powershell
Get-ScheduledTaskInfo -TaskPath "\Sentinela\" -TaskName "Coleta de proventos"
Start-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Coleta de proventos"
Unregister-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Coleta de proventos" -Confirm:$false
```

**Rejeitados contam na cobertura (D5, F4-P09).** Nas coletas de 12 e 13/12/2026, 95 das 179
tentativas terminaram com resposta da B3 e recusa do coletor (identidade não comprovada ou
cadastro incompleto), e 5 por timeout. A recusa é resposta definitiva: fica em `proventos_fila`
(`rejeicao` e `rejeitado_em`), conta na cobertura de 14 dias e leva o emissor ao fim da fila.
Timeout, erro de rede e erro HTTP não contam. Cobertura alta não quer dizer proventos
disponíveis: o emissor rejeitado segue sem eles, e a lente abstém. O digest e a saúde mostram
confirmados e rejeitados separados. As rejeições anteriores à migração 020 não foram trazidas
para a fila: entram na reconsulta.

**Complemento vazio só rejeita completo (D13, 18/12/2026).** A rejeição por «complemento sem
proventos para conferir» só é definitiva quando o complemento veio completo: `code` igual ao
emissor do `GetDetail`, `codeCVM` igual ao código consultado (zeros à esquerda ignorados),
`tradingName` preenchido e as listas `cashDividends`, `stockDividends` e `subscriptions`. Sem
isso, é falha de coleta («complemento da B3 incompleto»), sem rejeição gravada e sem cobertura;
o emissor volta na próxima rodada (BUG-4-113). Complemento truncado já era falha, porque o JSON
não abre.

**A fila aceita o que a análise aceita (F4B-07, BUG-4B-15).** Com o código CVM conferido e ISIN da
companhia no cadastro, o complemento completo e vazio (F4-D09) e a espécie histórica sem ISIN
(F4-D06) são confirmados e gravados. O mesmo vale para o provento ainda fora da relação, anunciado
ou com data com no dia da coleta ou depois (F4-D10), e para a unit provada pela soma das ações da
composição no índice oficial (F4-D04). A linha guarda o motivo da regra de base em `proventos_coletas`. A
análise refaz a conferência com o ISIN de cada ticker e ainda pode abster.

**Rejeição em massa numa rodada (D6, F4-P17).** Cada execução da fila (no fechamento ou às 14h00
e 20h00) grava uma linha em `sentinela_store.db.proventos.rodadas`, na raiz do projeto e fora do
git: início, confirmados e rejeitados. Se mais de 80% das respostas definitivas de uma rodada
forem rejeições, o resumo da coleta traz `aviso`, e o fechamento seguinte (rodadas das últimas
24 h) acrescenta um aviso à saúde de `proventos_universo`, sem mudar cobertura nem estado. As
respostas da watchlist não entram nessa conta. O arquivo só cresce, uma linha por rodada; pode
ser apagado sem efeito na análise, e a saúde perde só as rodadas apagadas; ilegível, não derruba
o fechamento (linha fora do formato é ignorada). A mesma rodada pode avisar na própria coleta e de
novo em cada fechamento das 24 h seguintes.

**Registro por requisição (D12, 18/12/2026).** A linha de cada rodada traz também
`requisicoes`: uma entrada por requisição, com `endpoint`, `emissor` (código CVM), `duracao_s` e
`resultado` (`sucesso`, `timeout`, `http`, `leiaute` ou `conexao`). Entram as requisições da
watchlist e as do universo, na ordem em que saíram. A duração inclui a pausa de 2 s entre
requisições; a requisição barrada pelo orçamento não sai e não entra no registro. Uma resposta
que chegou, mas foi recusada pelo leiaute na coleta, marca como
`leiaute` a última requisição do emissor. A leitura da D6 continua só com o início e as
contagens; o registro serve ao diagnóstico (por exemplo, qual endpoint estourou o tempo).

**Saúde da watchlist:** o fechamento mede a fonte `proventos_watchlist` só pelas coletas dos
fechamentos. Uma watchlist confirmada às 14h ou às 20h que falhe às 08h ainda acumula atraso e
pode abrir incidente; os dados coletados valem para a análise mesmo assim. Sem o arquivo da
watchlist, essa fonte não vence.

## Backup diário (F4-5)

Decisão do Marcos de 17/12/2026 (F4-P07): o backup não depende mais de horário fixo. O
`scripts/fechamento-wsl.sh` chama o `scripts/backup-wsl.sh --apos-fechamento` logo que o
fechamento termina com saída 0 ou 2, e o backup confere no banco se o estado de D é apto. Esse
backup encadeado, se encontrar a trava de outro backup (a repescagem, por exemplo), espera até
20 min por ela, com a linha `backup: trava ocupada, aguardando até 20 min` no log do backup, e só
depois sai com 3 (BUG-4-102, auditoria Codex 14). Limite: se a repescagem já estiver copiando D
(cerca de 25 min, ou até 1h44 aos domingos), o encadeado desiste antes e o log do fechamento
termina com `backup_codigo_saida=3`, embora a cópia de D saia pela repescagem; confira
`outputs/backup/<D>.json`. Com saída 3 (outro fechamento
ativo) ou falha do intérprete, ele não é chamado. A saída do lançador continua a do
fechamento; a do backup fica em `outputs/backup/logs/` e em `outputs/backup/<D>.json`. Se o
backup sair com outro código que não 0, o log do fechamento termina com `backup_codigo_saida=`.

A tarefa `\Sentinela\Backup diario`, às 12h00, fica só como repescagem, para o fechamento que
não disparou o backup. Ela não duplica a cópia: um dia já verificado sai com 0 sem copiar, e
com o backup em curso ela sai com 3. Com o fechamento de D ainda `iniciado`, ela sai com 0 sem
gravar estado (`adiado` só na saída da linha de comando) e deixa a cópia para o backup
encadeado; antes, gravava `nao_executado` e podia fazer o encadeado sair com 3 sem cópia
(BUG-4-102). Se esse fechamento tiver morrido, o dia fica sem estado de backup e sem aviso de
backup: o fechamento seguinte marca D como `interrompido`, que não é apto, e o sinal é o incidente
de fechamento interrompido. Se a repescagem chegar antes de o fechamento criar a linha de D, ela
ainda grava `nao_executado` («sem registro»), e o backup encadeado substitui esse estado. A tarefa
própria vem da decisão de 09/12/2026.

- **Com o fechamento de D `concluido` ou `concluido_com_falhas`** (D2 de 16/12/2026).
  Sem fechamento apto, grava o aviso em `outputs/backup/<D>.json`
  (`nao_executado`) e sai com 0, sem backup. À mão, no mesmo dia: `scripts/backup-wsl.sh`
  ou `python -m sentinela.cli backup`.
- **Diário leve:**
  - um snapshot consistente (API de backup do SQLite) no disco local (`--local`, padrão
    `~/.cache/sentinela-backup`; uma pasta no `/tmp`, que é tmpfs, faz o backup falhar), com `PRAGMA quick_check` e contagens por tabela;
  - a cópia vai para `/mnt/e/sentinela-backups/diario/<carimbo UTC>/`, com o SHA-256 lido
    na cópia e conferido de novo no arquivo gravado. A releitura passa pelo `/mnt/e` do
    WSL (drvfs) e pode vir do cache do Windows, não do disco físico: ela prova a cópia
    gravada, não a mídia. A restauração de teste abre a cópia só para leitura e imutável,
    sem escrever nada ao lado dela;
  - o `manifesto.json` (tipo, dia, bytes, SHA-256, integridade, contagens, início e fim) é o
    último arquivo gravado. Pasta sem manifesto não é backup verificado.
- **Domingo:** restauração completa de teste da cópia gravada num banco novo, local, conferida
  com o snapshot (integridade, esquema e contagens). O resultado vai para o manifesto. Um
  domingo sem fechamento apto fica sem restauração completa naquela semana. Para
  forçar a restauração noutro dia: `python -m sentinela.cli backup --restauracao-completa`.
- **Retenção:** ficam os 3 backups verificados mais recentes da pasta `diario/`. A retenção
  só apaga pastas com manifesto do backup diário; os backups manuais nas outras pastas de
  `/mnt/e/sentinela-backups/` não são tocados.
- **Falha e retomada:**
  - uma falha grava `falhou`, com o motivo, em `outputs/backup/<D>.json` e sai com 2;
  - a pasta incompleta fica com o marcador `.em_andamento` e é apagada pela execução
    seguinte;
  - rodar de novo no mesmo dia retoma do zero; um dia já `concluido` não é repetido;
  - no fechamento seguinte, o backup do último dia apto que falhou (ou ficou
    `iniciado`, ou com estado que o backup não grava) vira Bloqueio (primeira linha do
    digest e saída 2), sem tirar o fechamento
    de D de `concluido`: assim o backup de D roda e o Bloqueio não se repete. O backup
    ausente, ou dispensado num dia que depois ficou apto, vira aviso;
  - **sem sobreposição:** duas travas, `outputs/backup/.trava` (o estado) e
    `/mnt/e/sentinela-backups/diario/.trava` (o destino), liberadas também se o processo
    morrer, impedem dois backups ao mesmo tempo, por exemplo a tarefa e uma execução manual,
    mesmo rodada fora da raiz ou com outro `--saida`. O segundo sai com 3, sem gravar estado nem tocar nas cópias; o encadeado ao fechamento antes espera até 20 min. Um destino que não pode ser criado ou
    travado (disco E ausente, por exemplo) vira `falhou`, com Bloqueio no fechamento seguinte;
  - enquanto não houver backup verificado depois do backup que falhou, o Bloqueio se repete
    a cada fechamento: não há backup verificado desde então. Ele some com o primeiro backup
    verificado de um dia apto. O backup já verificado de um dia nunca é
    sobrescrito, nem por uma reexecução que tire o dia de `concluido`.
- **Disco local:** o snapshot ocupa o tamanho do banco na pasta local (cerca de 33 GB hoje);
  aos domingos, a restauração de teste ocupa outro tanto ao mesmo tempo (cerca de 67 GB no
  total, no disco do WSL). Os dois saem ao fim.
- **Códigos do script:** 0 backup verificado, dispensado ou adiado pela repescagem; 2 falha do
  backup; 3 outro backup em curso (no encadeado, depois de 20 min de espera); 4 falha do próprio script antes do backup, sem log. Logs em `outputs/backup/logs/`.
- **Medição (09/12/2026, banco real de 33,4 GB, com restauração completa, o pior caso):**
  1:44:31 no total. A cópia no `/mnt/e` ficou pronta em cerca de 25 min; o resto foi a
  releitura do SHA-256 e a restauração de teste. Pico de memória de 124 MB. A medição rodou
  junto com a mutação do F4-5 (`outputs/F4-5/`).

Registrar a tarefa (PowerShell do Windows, sem administrador):

```powershell
$repositorioWsl = "/caminho/absoluto/para/Sentinela_B3"
$acao = New-ScheduledTaskAction -Execute "C:\Windows\System32\wsl.exe" `
  -Argument "-d Ubuntu -- `"$repositorioWsl/scripts/backup-wsl.sh`""
$gatilho = New-ScheduledTaskTrigger -Daily -At 12:00
$config = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
  -ExecutionTimeLimit (New-TimeSpan -Hours 4) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
Register-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Backup diario" `
  -Action $acao -Trigger $gatilho -Settings $config -Principal $principal `
  -Description "Sentinela B3: backup diario verificado (F4-5, docs/operacao.md)"
```

O limite de 4 h é mais de duas vezes o pior caso medido.

**Registrada em 09/12/2026** com a autorização do Marcos, pelo comando acima. A conferência
com `Get-ScheduledTask` e `Get-ScheduledTaskInfo` deu:
- estado `Ready`, gatilho diário às 10h00 e `StartWhenAvailable`;
- `IgnoreNew`, limite `PT4H` e logon `Interactive`;
- próxima execução em 10/12/2026 às 10h00, e `LastTaskResult` 267011 («ainda não rodou»).

Em 16/12/2026 o gatilho estava às 12h00 (ver o início desta página).

Conferir e rodar à mão:

```powershell
Get-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Backup diario" | Select-Object -ExpandProperty Settings
Get-ScheduledTaskInfo -TaskPath "\Sentinela\" -TaskName "Backup diario"    # LastRunTime, LastTaskResult, NextRunTime
Start-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Backup diario"      # roda agora (até 1h44 aos domingos)
```

**Desativar a repescagem** (a tarefa fica registrada, mas não dispara). Isso não pausa o backup:
o lançador do fechamento continua a chamá-lo, e não há opção para desligar só essa chamada:

```powershell
Disable-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Backup diario"
Enable-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Backup diario"     # reativar
```

Como no fechamento, uma tarefa desativada não recupera o horário perdido. O fechamento
seguinte acusa um dia apto sem backup com um aviso (backup ausente).

**Remover a repescagem** (apaga a tarefa, não o backup chamado pelo fechamento; para voltar, registre de novo pelo comando acima):

```powershell
Unregister-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Backup diario" -Confirm:$false
```

**PC ligado depois das 12h00:**
- as duas tarefas disparam no logon (`StartWhenAvailable`), quase ao mesmo tempo;
- a repescagem encontra o fechamento de D ainda `iniciado` e sai com 0, sem gravar estado;
- o backup roda quando o fechamento terminar, chamado pelo lançador, e vira `concluido`;
- **limite:** o backup usa o dia em que começa. Se o fechamento passar da meia-noite, o backup
  de D não roda, e o fechamento seguinte avisa. A cópia do dia seguinte contém o banco inteiro.

**Limite de tempo da tarefa do fechamento:** ela agora inclui o backup. O limite passou de
6 h para 9 h em 17/12/2026, com a autorização do Marcos. O fechamento mais longo medido levou
5h05 (15/12/2026) e o backup mais longo, 1h44, o que soma 6h49. Se o Windows encerrar a tarefa no meio, o backup fica `iniciado` e vira Bloqueio no
fechamento seguinte. Comando usado:

```powershell
$tarefa = Get-ScheduledTask -TaskPath "\Sentinela\" -TaskName "Fechamento diario"
$tarefa.Settings.ExecutionTimeLimit = "PT9H"
Set-ScheduledTask -InputObject $tarefa
```

## Registro e provas (09/12/2026)

- **Registro:** a tarefa foi registrada em 09/12/2026, com autorização do Marcos. O
  `Get-ScheduledTask` confere a ação, o gatilho diário às 06h00, `StartWhenAvailable`,
  `IgnoreNew`, o limite de 6 h, as baterias e o logon `Interactive`. O `Get-ScheduledTaskInfo`
  mostra a próxima execução em 10/12/2026, às 06h00. Em 16/12/2026 o gatilho estava às
  08h00 (ver o início desta página).
- **Provas,** com uma tarefa de ensaio à parte (`\Sentinela\Ensaio F4-3`, removida depois),
  mesmas configurações e intérpretes falsos (`SENTINELA_PYTHON`):
  - **falha:** intérprete que sai com 2. O log registra `codigo_saida=2`, e o Agendador
    mostra `LastTaskResult` = 2;
  - **sem sobreposição:** com o intérprete lento ainda rodando (`Running`), um segundo
    `Start-ScheduledTask` não iniciou outra instância: saiu um só log, com `codigo_saida=0`.
    O `LastRunTime` (08:00:19) reflete o segundo disparo, o ignorado; o log começou às
    08:00:08;
  - **horário perdido:** com um gatilho único perdido enquanto a tarefa estava desativada,
    o Windows contou a perda (`NumberOfMissedRuns` = 1) mas não rodou a tarefa ao
    reativá-la.
- **Lado do fechamento, provado:** a execução atrasada grava o atraso. Os fechamentos
  manuais de 08/12 (12h57) e 09/12 (00h05) ficaram com `janela = fora`.
- **Lado do Windows, não provado:** a recuperação com PC desligado ou sem sessão
  (`StartWhenAvailable`) não pôde ser simulada daqui. Ela é conferida na primeira perda
  real, pelo `LastRunTime` e pelo estado do dia.

Pelo WSL, o fechamento manual é o mesmo comando, com o backup no fim:
`scripts/fechamento-wsl.sh; echo $?`. Com `python -m sentinela.cli fechamento` (`venv/` ativa),
o backup não é chamado: rode `scripts/backup-wsl.sh` depois.

## Início oficial do piloto do bloco 2

O piloto começa no primeiro fechamento automático `concluido` com SHA igual ou descendente
do commit de aceite vigente (D8 de 17/12/2026, que substitui a D4 nessa contagem; o aceite
vigente está na seção de 18/12/2026, abaixo). O fechamento registra o instante de conclusão por SHA em
`contagens_json.conclusoes_automaticas` apenas quando termina com estado
`concluido` e a versão é identificável em uma árvore Git limpa. As reexecuções
preservam essa evidência. Um dia civil sem pregão pode marcar o início, mas só
pregões entram na contagem.

Depois dessa conclusão, registre o dia local, o SHA completo executado e o SHA
do commit de aceite nos campos `data`, `versao` e `aceite` de
`docs/loop/auditorias/piloto-bloco2.json` e versione o registro. O gate exige
que o aceite pertença ao histórico da versão executada e que a conclusão seja
posterior ao instante do commit de aceite. Sem esses campos ou sem a prova
da primeira conclusão, o gate permanece zerado.

```bash
sqlite3 -readonly "$BANCO" 'SELECT f.dia, a.key AS versao, a.value AS fim FROM fechamentos f, json_each(f.contagens_json, "$.conclusoes_automaticas") a ORDER BY f.dia, a.value;'
```


## Aceite de 18/12/2026 (D8)

Aceite independente de e727f9d..81a040a (correções das auditorias Codex 14, 15 e 16: backup sem disputa, leiaute estrito, BUG-4-108, retirada do Ciclo legado, D6 a D8), pela auditoria Codex 16 de 18/12/2026, com ressalvas.

O commit deste registro é o novo aceite do piloto pela D8: o piloto começa no primeiro
fechamento automático `concluido` com SHA igual ou descendente dele. Os fechamentos
concluídos antes são ensaio. As ressalvas da auditoria Codex 16 estão em
`docs/loop/pendencias.md` (bloco 2 e F4-D16), sem nova rodada de correção. O registro
`docs/loop/auditorias/piloto-bloco2.json` é atualizado pelo Marcos depois da primeira
conclusão, como descrito acima.

## Implantação das decisões de 16/12/2026

Aceite independente de 016dcc2..f2e34c6 (D1 fila rotativa, D2 backup em estado final, D3 órfão interrompido, trava em arquivo separado, ordem por última tentativa), pelo Claude chat em 16/12/2026, sem bloqueio.

O commit deste registro é o novo aceite do piloto pela D4.

A CLI aplica migrações pendentes ao abrir o banco de fechamento.
Para aplicar as migrações 018 e 019 em produção, verifique antes a cópia
independente em `/mnt/e` e a ausência de fechamentos ativos da versão anterior.
A trava de processo só é adquirida pelas versões que incluem a D3. O primeiro
fechamento automático apto depois do aceite pode fornecer a evidência do marco
do piloto.
