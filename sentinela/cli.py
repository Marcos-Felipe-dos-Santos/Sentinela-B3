"""Entrada de linha de comando para o Sentinela B3."""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

FUSO_SP = ZoneInfo("America/Sao_Paulo")
RAIZ_REPO = Path(__file__).resolve().parents[1]


def _saida_protegida(texto: str) -> Path:
    import subprocess

    caminho = Path(texto)
    destino = caminho.resolve()
    if not (RAIZ_REPO / ".git").exists() or not destino.is_relative_to(RAIZ_REPO):
        return caminho
    relativo = destino.relative_to(RAIZ_REPO)
    try:
        ignorado = subprocess.run(
            ["git", "check-ignore", "--quiet", "--", relativo.as_posix() + "/"],
            cwd=RAIZ_REPO,
            check=False,
        ).returncode == 0
    except OSError:
        ignorado = False
    if not ignorado:
        raise argparse.ArgumentTypeError("a pasta de saída dentro do repositório deve ser ignorada pelo Git")
    return caminho


def _instante(texto: str) -> datetime:
    try:
        instante = datetime.fromisoformat(texto)
    except ValueError as erro:
        raise argparse.ArgumentTypeError("informe uma data ISO 8601 com fuso") from erro
    if instante.utcoffset() is None:
        raise argparse.ArgumentTypeError("as-of exige fuso horário")
    return instante


def _sem_nao_finitos(valor: object) -> object:
    """JSON estrito: número não finito sai como `null`, nunca como `NaN` ou `Infinity`."""
    if isinstance(valor, float) and not math.isfinite(valor):
        return None
    if isinstance(valor, dict):
        return {chave: _sem_nao_finitos(item) for chave, item in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_sem_nao_finitos(item) for item in valor]
    return valor


def _analisar(args: argparse.Namespace) -> int:
    from fii_engine import FIIEngine
    from market_engine import MarketEngine
    from sentinela.services.analyze_asset import AnalysisService
    from technical_engine import TechnicalEngine
    from valuation_engine import ValuationEngine

    agora = datetime.now(FUSO_SP)
    instante = args.as_of if args.as_of is not None else agora
    mercado = (
        None
        if args.offline or instante.astimezone(FUSO_SP).date() < agora.date()
        else MarketEngine()
    )
    servico = AnalysisService(
        mercado, ValuationEngine(), FIIEngine(), TechnicalEngine(), hoje=agora.date()
    )
    resultado = servico.analisar(
        args.ticker,
        instante,
        use_ai=False,
        offline=args.offline,
        banco_offline=args.banco,
    )
    saida = _sem_nao_finitos(resultado.to_dict())
    print(json.dumps(saida, default=str, ensure_ascii=False, allow_nan=False))
    return 0 if resultado.success else 1


def _versao_codigo() -> str | None:
    import subprocess

    raiz = Path(__file__).resolve().parents[1]
    try:
        saida = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True,
            cwd=raiz,
        )  # fmt: skip
        estado = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=normal"],
            capture_output=True, text=True, check=True, cwd=raiz,
        )
        if estado.stdout:
            return None
    except (OSError, subprocess.CalledProcessError):
        return None
    return saida.stdout.strip() or None


def _watchlist(caminho: Path | None) -> list[str]:
    """Um ticker por linha, num arquivo local fora do git (dado da carteira)."""
    if caminho is None:
        return []
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    return sorted({linha.strip().upper() for linha in linhas if linha.strip()})


def _fechamento(args: argparse.Namespace) -> int:
    """Liga o fechamento diário (F4-2): coleta, análise offline em D, digest e estado.

    O retroativo (`--as-of` de um dia anterior a hoje) não coleta: a coleta de hoje não
    pode ser gravada como se fosse de D (relógio de aquisição, F4-H13); ele só analisa o
    banco até D. A coleta usa sempre o relógio real.
    """
    import sqlite3
    from contextlib import ExitStack, closing

    from fii_engine import FIIEngine
    from sentinela.data.referencia import universo
    from sentinela.data.store import migracoes, unico
    from sentinela.services import fechamento, historico, risco
    from sentinela.services.analyze_asset import AnalysisService
    from technical_engine import TechnicalEngine
    from valuation_engine import ValuationEngine

    agora = datetime.now(FUSO_SP)
    as_of = args.as_of if args.as_of is not None else agora
    dia = as_of.astimezone(FUSO_SP).date()
    if as_of > agora:
        print("fechamento para data futura indisponível", file=sys.stderr)
        return fechamento.SAIDA_BLOQUEIO
    banco = (args.banco or Path(unico.caminho_padrao())).resolve()
    vigiados = _watchlist(args.watchlist)
    servico = AnalysisService(
        None, ValuationEngine(), FIIEngine(), TechnicalEngine(), hoje=dia
    )

    # BUG-4-68: as análises do fechamento dividem as remontagens dos ZIPs da CVM, como no
    # backtest (F3-8e). O bloco abre na primeira análise, que `executar` só chama depois da
    # coleta: o banco da CVM não muda dentro dele.
    remontagens, abertas = ExitStack(), []

    def analisar(ticker: str):
        if not abertas:
            remontagens.enter_context(historico.indice_do_fechamento(banco, dia))
            abertas.append(
                remontagens.enter_context(historico.remontagens_compartilhadas())
            )
        return servico.analisar(
            ticker, as_of, use_ai=False, offline=True, banco_offline=banco
        )

    retroativo = dia < agora.date()
    if retroativo and not args.sem_coleta:
        print("fechamento retroativo: sem coleta, só o banco até D", file=sys.stderr)
    with remontagens, closing(sqlite3.connect(banco)) as conn:
        migracoes.aplicar(conn)
        coleta = not (args.sem_coleta or retroativo)
        fontes = _fontes_reais(conn, args, dia, agora, vigiados) if coleta else []

        tamanhos: list[int] = []

        def tickers() -> list[str]:
            do_universo = [linha["ticker"] for linha in universo.tickers_em(conn, dia)]
            tamanhos.append(len(do_universo))
            return sorted(set(do_universo) | set(vigiados))

        def concentracao(dia_do_risco):
            if retroativo:  # a carteira do banco não tem histórico datado
                return risco.concentracao_do_banco(
                    conn, dia_do_risco, None, retroativo=True
                )
            return risco.concentracao_do_banco(
                conn, dia_do_risco, risco.indice_do_banco(conn, dia_do_risco)
            )

        execucao = fechamento.executar(
            conn, as_of=as_of, agora=agora, tickers=tickers, analisar=analisar,
            fontes=fontes, saida=args.saida, versao_codigo=_versao_codigo(),
            retroativo=retroativo, watchlist=vigiados, sem_coleta=args.sem_coleta,
            relogio_fim=lambda: datetime.now(FUSO_SP), risco=concentracao,
            automatico=args.automatico and args.as_of is None,
            tamanho_do_universo=lambda: tamanhos[-1],
        )  # fmt: skip
    print(
        json.dumps(
            {"dia": execucao.dia.isoformat(), "estado": execucao.estado,
             "bloqueios": execucao.bloqueios, "contagens": execucao.contagens},
            ensure_ascii=False, default=str,
        )
    )  # fmt: skip
    return execucao.saida


def _proventos(args: argparse.Namespace) -> int:
    """Roda só a fila de proventos da B3, fora do fechamento (F4-P06)."""
    import sqlite3
    from contextlib import closing

    from sentinela.data.store import migracoes, unico
    from sentinela.services import coleta_proventos, fechamento

    agora = datetime.now(FUSO_SP)
    # Só o caminho: o banco é aberto e migrado depois da trava (BUG-4-105).
    banco = (args.banco or Path(unico.caminho_sem_abrir())).resolve()
    with fechamento.trava_da_coleta(banco) as livre:
        if livre:
            try:
                _conferir_indice(args.indice)  # antes do banco e da B3 (BUG-4-106)
                with closing(sqlite3.connect(banco, timeout=60)) as conn:
                    migracoes.aplicar(conn)
                    codigo, registro = coleta_proventos.executar(
                        _fontes_reais(
                            conn, args, agora.date(), agora, _watchlist(args.watchlist)
                        ),
                        agora=agora,
                        relogio_fim=lambda: datetime.now(FUSO_SP),
                    )
            except (sqlite3.Error, OSError, ValueError) as erro:
                codigo, registro = coleta_proventos.falhou(
                    agora, f"{type(erro).__name__}: {erro}", datetime.now(FUSO_SP)
                )
        else:
            codigo, registro = coleta_proventos.em_curso(agora)
    print(json.dumps(registro, ensure_ascii=False))
    return codigo


def _backup(args: argparse.Namespace) -> int:
    """Liga o backup diário de um fechamento terminado, inclusive com falhas."""
    from sentinela.data.store import unico
    from sentinela.services import backup_diario

    banco = (args.banco or Path(unico.caminho_padrao())).resolve()
    espera = backup_diario.ESPERA_ENCADEADO if args.apos_fechamento else 0

    def ao_esperar() -> None:
        minutos = backup_diario.ESPERA_ENCADEADO // 60
        print(f"backup: trava ocupada, aguardando até {minutos} min", file=sys.stderr)

    codigo, registro = backup_diario.executar(
        banco, raiz=args.destino, estados=args.saida / "backup", local=args.local,
        agora=datetime.now(FUSO_SP), relogio_fim=lambda: datetime.now(FUSO_SP),
        restauracao_completa=True if args.restauracao_completa else None,
        espera_trava=espera, ao_esperar=ao_esperar,
    )  # fmt: skip
    print(json.dumps(registro, ensure_ascii=False, default=str))
    return codigo


def _relatorio(args: argparse.Namespace) -> int:
    """Relatório do universo (F4-4): o histórico imutável dos fechamentos até D, só leitura."""
    import sqlite3
    from contextlib import closing
    from datetime import date

    from sentinela.data.store import resultados, unico
    from sentinela.reports import rastreabilidade

    agora = datetime.now(FUSO_SP)
    ate = date.fromisoformat(args.ate) if args.ate else agora.date()
    banco = (args.banco or Path(unico.caminho_padrao())).resolve()
    if not banco.is_file():
        print(f"banco não encontrado: {banco}", file=sys.stderr)
        return 1
    with closing(sqlite3.connect(f"{banco.as_uri()}?mode=ro", uri=True)) as conn:
        registros = resultados.historico_do_fechamento(conn, ate)
    contexto = rastreabilidade.construir_universo(
        registros, ate, agora.isoformat(timespec="seconds")
    )
    destino = rastreabilidade.gravar_universo(
        rastreabilidade.renderizar_universo(contexto), ate, args.saida
    )
    print(json.dumps({"arquivo": str(destino), "resumo": contexto["resumo"]},
                     ensure_ascii=False))  # fmt: skip
    return 0


def _risco(args: argparse.Namespace) -> int:
    """Risco descritivo da carteira em D (F4-7): só leitura do banco, saída local em `outputs/`."""
    import sqlite3
    from contextlib import closing
    from datetime import date

    from sentinela.data.store import unico
    from sentinela.services import risco

    agora = datetime.now(FUSO_SP)
    dia = date.fromisoformat(args.ate) if args.ate else agora.date()
    banco = (args.banco or Path(unico.caminho_padrao())).resolve()
    if not banco.is_file():
        print(f"banco não encontrado: {banco}", file=sys.stderr)
        return 1
    with closing(sqlite3.connect(f"{banco.as_uri()}?mode=ro", uri=True)) as conn:
        relatorio = risco.avaliar(
            conn, dia, risco.indice_do_banco(conn, dia),
            calcular_retorno=risco.retorno_do_backtest(conn, dia),
            retroativo=dia < agora.date(),
        )  # fmt: skip
    destino = args.saida / "risco" / f"relatorio-{dia.isoformat()}.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(relatorio, ensure_ascii=False, sort_keys=True, indent=1) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"arquivo": str(destino), "dia": relatorio["dia"],
                      "motivo": relatorio["concentracao"].get("motivo")},
                     ensure_ascii=False))  # fmt: skip
    return 0


def _conferir_indice(caminho: Path) -> None:
    """JSON válido com outra estrutura no índice salvo é `ValueError`, com o motivo (BUG-4-106).

    Índice ausente ou sem `registros` passa: a coleta sai como universo vazio. O código CVM é
    nulo, inteiro ou texto só com dígitos, o que `int` lê sem perda.
    """
    dados = caminho.read_bytes() if caminho.is_file() else b""
    indice = json.loads(dados) if dados else {}
    if not isinstance(indice, dict):
        raise ValueError("índice fora do formato: a raiz não é um objeto")  # noqa: TRY004
    registros = indice.get("registros", {})
    if not isinstance(registros, dict):
        raise ValueError("índice fora do formato: `registros` não é um objeto")  # noqa: TRY004
    for ticker, registro in registros.items():
        if not isinstance(registro, dict):
            raise ValueError(f"índice fora do formato: o registro {ticker} não é um objeto")  # noqa: TRY004
        codigo = registro.get("cd_cvm")
        if not (
            codigo is None
            or type(codigo) is int
            or (isinstance(codigo, str) and codigo.strip().isdecimal())
        ):
            raise ValueError(f"índice fora do formato: o código CVM de {ticker} não é inteiro")


def _fontes_reais(conn, args: argparse.Namespace, dia, agora, vigiados: list[str]):
    """As cargas do backfill do ano de D, com o estado na pasta do fechamento de D.

    `agora` é o relógio de aquisição (instante real da coleta). O download é diário
    (`reaproveitar=False`): a carga pula o arquivo de hash já carregado (ficha §2).
    """
    from functools import partial

    from cvm_download import baixar_arquivo
    from scripts.backfill_fase3 import Backfill, Fontes
    from sentinela.data.providers import macro
    from sentinela.data.referencia.fontes import obter_indice
    from sentinela.data.referencia.indice import carregar_indice
    from sentinela.services import fechamento, proventos_semanais

    pasta = args.saida / "fechamento" / dia.isoformat() / "coleta"
    provedor = macro.MacroProvider(args.brutos / "macro", atualizar=True)
    backfill = Backfill(
        conn, args.brutos, pasta,
        Fontes(baixar=partial(baixar_arquivo, reaproveitar=False), macro=provedor,
               agora=lambda: agora),
        de=dia.year, ate=dia.year,
    )  # fmt: skip
    dados_indice = args.indice.read_bytes() if args.indice.is_file() else b""
    indice = json.loads(dados_indice) if dados_indice else {}
    registros = indice.get("registros", {})
    universo_cvm = sorted({
        int(r["cd_cvm"]) for r in registros.values()
        if r.get("classe") in ("STOCK", "UNIT") and r.get("cd_cvm") is not None
    })
    fila = proventos_semanais.Fila(
        conn, universo_cvm, agora, backfill._obter_pausado,
        limite_requisicoes=getattr(
            args, "proventos_limite_requisicoes", proventos_semanais.LIMITE_REQUISICOES
        ),
        limite_segundos=getattr(args, "proventos_limite_segundos", proventos_semanais.LIMITE_SEGUNDOS),
        acoes_por_unit={
            int(r["cd_cvm"]): r["acoes_por_unit"] for r in registros.values()
            if r.get("classe") == "UNIT" and r.get("cd_cvm") is not None and r.get("acoes_por_unit")
        },
    )
    watchlist_cvm = sorted(
        {int(registros[t]["cd_cvm"]) for t in vigiados
         if t in registros and registros[t].get("cd_cvm") is not None}
    )  # fmt: skip
    return fechamento.fontes_padrao(
        conn, backfill=backfill, provedor_macro=provedor,
        obter_indice=lambda: obter_indice(agora, args.indice.parent.parent, atualizar=True),
        indice_salvo=lambda: carregar_indice(args.indice.parent),
        dia=dia, coleta=agora, universo_cvm=universo_cvm, watchlist_cvm=watchlist_cvm,
        sgs_incremental=True, fila_proventos=fila,
    )  # fmt: skip


def _inteiro_positivo(texto: str) -> int:
    valor = int(texto)
    if valor <= 0:
        raise argparse.ArgumentTypeError("use um inteiro positivo")
    return valor


def main(argv: list[str] | None = None) -> int:
    argumentos = list(sys.argv[1:] if argv is None else argv)
    if argumentos and argumentos[0] == "backfill":
        from scripts.backfill_fase3 import main as backfill

        return backfill(argumentos[1:])

    parser = argparse.ArgumentParser(prog="sentinela", description=__doc__)
    comandos = parser.add_subparsers(dest="comando", required=True)
    analisar = comandos.add_parser(
        "analisar", help="analisa um ativo no corte informado"
    )
    analisar.add_argument("ticker")
    analisar.add_argument("--as-of", type=_instante)
    analisar.add_argument(
        "--offline", action="store_true", help="lê somente o histórico local"
    )
    analisar.add_argument(
        "--banco", type=Path, help="arquivo SQLite para a análise offline"
    )
    comandos.add_parser("backfill", help="chama o produtor de dados históricos")
    fecha = comandos.add_parser("fechamento", help="fechamento diário e digest")
    fecha.add_argument("--as-of", type=_instante, help="retroativo, pedido pelo Marcos")
    fecha.add_argument("--banco", type=Path, help="banco único (padrão: o do projeto)")
    fecha.add_argument("--saida", type=_saida_protegida, default="outputs")
    fecha.add_argument(
        "--watchlist", type=Path, help="um ticker por linha, arquivo local"
    )
    from sentinela.services.proventos_semanais import (
        LIMITE_REQUISICOES,
        LIMITE_SEGUNDOS,
        LIMITE_SEGUNDOS_COLETA,
    )

    coleta = comandos.add_parser(
        "proventos", help="só a fila de proventos da B3, sem análise (F4-P06)"
    )
    coleta.add_argument("--banco", type=Path, help="banco único (padrão: o do projeto)")
    coleta.add_argument("--saida", type=_saida_protegida, default="outputs")
    coleta.add_argument(
        "--watchlist", type=Path, help="um ticker por linha, arquivo local"
    )
    # D11: a coleta separada tem 1500 s; o fechamento, 900 s.
    for comando, prazo in ((fecha, LIMITE_SEGUNDOS), (coleta, LIMITE_SEGUNDOS_COLETA)):
        comando.add_argument(
            "--proventos-limite-requisicoes", type=_inteiro_positivo, default=LIMITE_REQUISICOES
        )
        comando.add_argument(
            "--proventos-limite-segundos", type=_inteiro_positivo, default=prazo
        )
        comando.add_argument("--brutos", type=Path, default=Path("data/fontes/backfill"))
        comando.add_argument(
            "--indice", type=Path, default=Path("data/referencia/indice.json")
        )
    fecha.add_argument("--sem-coleta", action="store_true", help="só analisa o banco")
    fecha.add_argument("--automatico", action="store_true", help=argparse.SUPPRESS)
    copia = comandos.add_parser("backup", help="backup diário verificado (F4-5)")
    copia.add_argument("--banco", type=Path, help="banco único (padrão: o do projeto)")
    copia.add_argument(
        "--destino", type=Path, default=Path("/mnt/e/sentinela-backups"),
        help="raiz dos backups; o diário fica em <destino>/diario",
    )  # fmt: skip
    copia.add_argument("--saida", type=_saida_protegida, default="outputs")
    copia.add_argument(
        "--local", type=Path, default=Path.home() / ".cache" / "sentinela-backup",
        help="snapshot e restauração de teste, no disco do WSL (nunca o /tmp)",
    )  # fmt: skip
    copia.add_argument(
        "--restauracao-completa", action="store_true",
        help="faz a restauração completa de teste mesmo fora do domingo",
    )  # fmt: skip
    copia.add_argument(
        "--apos-fechamento", action="store_true",
        help="backup encadeado ao fechamento: espera até 20 min a trava de outro backup",
    )  # fmt: skip
    relatorio = comandos.add_parser(
        "relatorio",
        help="rastreabilidade do universo pelos fechamentos gravados (F4-4)",
    )
    relatorio.add_argument(
        "--banco", type=Path, help="banco único (padrão: o do projeto)"
    )
    relatorio.add_argument("--ate", help="último dia D (AAAA-MM-DD; padrão: hoje)")
    relatorio.add_argument("--saida", type=_saida_protegida, default="outputs")
    quadro = comandos.add_parser(
        "risco", help="risco descritivo da carteira em D, só local em outputs/ (F4-7)"
    )
    quadro.add_argument("--banco", type=Path, help="banco único (padrão: o do projeto)")
    quadro.add_argument("--ate", help="dia D (AAAA-MM-DD; padrão: hoje)")
    quadro.add_argument("--saida", type=_saida_protegida, default="outputs")
    args = parser.parse_args(argumentos)
    if args.comando == "risco":
        return _risco(args)
    if args.comando == "fechamento":
        return _fechamento(args)
    if args.comando == "proventos":
        return _proventos(args)
    if args.comando == "backup":
        return _backup(args)
    if args.comando == "relatorio":
        return _relatorio(args)
    if args.banco is not None and not args.offline:
        analisar.error("--banco exige --offline")
    return _analisar(args)


if __name__ == "__main__":
    raise SystemExit(main())
