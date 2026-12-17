#!/bin/sh
# Coleta separada de proventos da B3, chamada pelo Agendador do Windows via wsl.exe às 14h00
# e às 20h00 (F4-P06; docs/operacao.md).
#
# Roda da raiz do projeto, grava um log por execução em $SENTINELA_LOGS e termina com o código
# da coleta: 0 ok, 2 falha ou nenhuma resposta definitiva (a B3 não respondeu), 3 fechamento ou
# outra coleta em curso (nada é tocado). Falha do próprio script antes da coleta (raiz, pasta de
# log/TMPDIR ou log sem escrita) sai com 4, sem log.
#
# Variáveis (opcionais, para testes e operação):
#   SENTINELA_PYTHON     intérprete (padrão: venv/bin/python do projeto)
#   SENTINELA_LOGS       pasta dos logs (padrão: outputs/proventos/logs, ignorada pelo git)
#   SENTINELA_WATCHLIST  arquivo local da watchlist, fora do git
#                        (padrão: ~/.config/sentinela/watchlist.txt, se existir)
set -u

RAIZ=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd) || exit 4
cd "$RAIZ" || exit 4

PYTHON=${SENTINELA_PYTHON:-"$RAIZ/venv/bin/python"}
LOGS=${SENTINELA_LOGS:-"$RAIZ/outputs/proventos/logs"}
WATCHLIST=${SENTINELA_WATCHLIST:-"$HOME/.config/sentinela/watchlist.txt"}

# Nunca o /tmp: no WSL ele é tmpfs (DD-46).
TMPDIR=${TMPDIR:-"$HOME/.cache/sentinela-proventos"}
export TMPDIR
mkdir -p "$LOGS" "$TMPDIR" || exit 4

INICIO=$(date '+%Y-%m-%dT%H:%M:%S%z')
LOG="$LOGS/proventos-$(date '+%Y%m%dT%H%M%S')-$$.log"
touch "$LOG" || exit 4

set -- proventos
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

exit "$CODIGO"
