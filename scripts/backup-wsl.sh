#!/bin/sh
# Backup diário (F4-5; docs/operacao.md), chamado por scripts/fechamento-wsl.sh assim que o
# fechamento termina (F4-P07), com --apos-fechamento: esse backup encadeado espera até 20 min a
# trava de outro backup em curso, em vez de sair com 3 (BUG-4-102). A tarefa das 12h00 do
# Agendador do Windows, sem argumento, é só repescagem: um dia com cópia verificada não é
# repetido, com o backup em curso ela sai com 3, e com o fechamento de D ainda `iniciado` ela sai
# com 0 sem gravar estado, deixando a cópia para o encadeado.
#
# Roda da raiz do projeto, grava um log por execução em $SENTINELA_LOGS e termina com o código
# do backup: 0 backup verificado ou sem backup porque o fechamento do dia não está apto
# (aviso no estado), 2 falha do backup (Bloqueio no fechamento seguinte), 3 outro backup
# diário em curso (nada é tocado). Falha do próprio
# script antes do backup (raiz, pasta de log/TMPDIR ou log sem escrita) sai com 4, sem log.
#
# Variáveis (opcionais, para testes e operação):
#   SENTINELA_PYTHON   intérprete (padrão: venv/bin/python do projeto)
#   SENTINELA_LOGS     pasta dos logs (padrão: outputs/backup/logs, ignorada pelo git)
#   SENTINELA_DESTINO  raiz dos backups (padrão: /mnt/e/sentinela-backups)
set -u

RAIZ=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd) || exit 4
cd "$RAIZ" || exit 4

PYTHON=${SENTINELA_PYTHON:-"$RAIZ/venv/bin/python"}
LOGS=${SENTINELA_LOGS:-"$RAIZ/outputs/backup/logs"}
DESTINO=${SENTINELA_DESTINO:-"/mnt/e/sentinela-backups"}

# Nunca o /tmp: no WSL ele é tmpfs (DD-46). O snapshot e a restauração de teste vão para
# o `--local` da CLI (padrão ~/.cache/sentinela-backup); o TMPDIR só cobre o resto.
TMPDIR=${TMPDIR:-"$HOME/.cache/sentinela-backup"}
export TMPDIR
mkdir -p "$LOGS" "$TMPDIR" || exit 4

INICIO=$(date '+%Y-%m-%dT%H:%M:%S%z')
LOG="$LOGS/backup-$(date '+%Y%m%dT%H%M%S')-$$.log"
touch "$LOG" || exit 4

if [ "${1:-}" = --apos-fechamento ]; then
    set -- backup --destino "$DESTINO" --apos-fechamento
else
    set -- backup --destino "$DESTINO"
fi

{
    echo "inicio=$INICIO"
    echo "raiz=$RAIZ"
    echo "comando=$PYTHON -m sentinela.cli $*"
} > "$LOG"

"$PYTHON" -m sentinela.cli "$@" >> "$LOG" 2>&1
CODIGO=$?

{
    echo "fim=$(date '+%Y-%m-%dT%H:%M:%S%z')"
    echo "codigo_saida=$CODIGO"
} >> "$LOG"

exit "$CODIGO"
