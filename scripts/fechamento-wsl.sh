#!/bin/sh
# Fechamento diário chamado pelo Agendador do Windows via wsl.exe (F4-3; docs/operacao.md).
#
# Roda da raiz do projeto (os caminhos relativos do cadastro e do cache dependem dela),
# grava um log por execução em $SENTINELA_LOGS e termina com o código de saída do
# fechamento: 0 ok, 2 bloqueio ou falha, 3 sobreposição (outro fechamento ativo em D, ou
# coleta de proventos presa além de 45 min, D15).
# Falha do próprio script antes do fechamento (raiz, pasta de log/TMPDIR ou log sem
# escrita) sai com 4, sem log.
# A sobreposição é tratada pelo próprio fechamento (trava em D, tentativa registrada) e,
# no Windows, pela política «não iniciar nova instância».
#
# Terminado o fechamento (0 ou 2), chama scripts/backup-wsl.sh --apos-fechamento (F4-P07): o
# backup confere o estado no banco e só copia um dia `concluido` ou `concluido_com_falhas` ainda
# sem cópia verificada; com a repescagem em curso, espera até 20 min (BUG-4-102). O código de
# saída continua o do fechamento. O backup tem log próprio e estado em
# outputs/backup/<D>.json; se ele sair com outro código que não 0, este log termina com
# `backup_codigo_saida=`.
#
# Variáveis (opcionais, para testes e operação):
#   SENTINELA_PYTHON     intérprete (padrão: venv/bin/python do projeto)
#   SENTINELA_LOGS       pasta dos logs (padrão: outputs/fechamento/logs, ignorada pelo git)
#   SENTINELA_WATCHLIST  arquivo local da watchlist, um ticker por linha, fora do git
#                        (padrão: ~/.config/sentinela/watchlist.txt, se existir)
#   SENTINELA_LOGS_BACKUP  pasta dos logs do backup (padrão: outputs/backup/logs)
set -u

RAIZ=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd) || exit 4
cd "$RAIZ" || exit 4

PYTHON=${SENTINELA_PYTHON:-"$RAIZ/venv/bin/python"}
LOGS=${SENTINELA_LOGS:-"$RAIZ/outputs/fechamento/logs"}
WATCHLIST=${SENTINELA_WATCHLIST:-"$HOME/.config/sentinela/watchlist.txt"}

# Nunca o /tmp: no WSL ele é tmpfs (DD-46).
TMPDIR=${TMPDIR:-"$HOME/.cache/sentinela-fechamento"}
export TMPDIR
mkdir -p "$LOGS" "$TMPDIR" || exit 4

INICIO=$(date '+%Y-%m-%dT%H:%M:%S%z')
LOG="$LOGS/fechamento-$(date '+%Y%m%dT%H%M%S')-$$.log"
touch "$LOG" || exit 4

set -- fechamento --automatico
if [ -f "$WATCHLIST" ]; then
    set -- "$@" --watchlist "$WATCHLIST"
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

case $CODIGO in
    0 | 2)
        SENTINELA_LOGS=${SENTINELA_LOGS_BACKUP:-"$RAIZ/outputs/backup/logs"} \
            /bin/sh "$RAIZ/scripts/backup-wsl.sh" --apos-fechamento 2>> "$LOG" ||
            echo "backup_codigo_saida=$?" >> "$LOG"
        ;;
esac

exit "$CODIGO"
