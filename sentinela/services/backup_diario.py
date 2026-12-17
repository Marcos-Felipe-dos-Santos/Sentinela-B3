"""Backup diário verificado do banco único, depois do fechamento (F4-5).

Desenho do Marcos de 09/12/2026, com as mudanças de 16 e 17/12 (`docs/decisoes/decisoes-fase4.md`):
chamado pelo lançador ao fim do fechamento, com uma tarefa às 12h00 só de repescagem; só faz
backup se o fechamento do dia estiver `concluido` ou `concluido_com_falhas` (senão, aviso no
estado, sem backup); diário leve com snapshot consistente, manifesto e checksum; restauração
completa de teste aos domingos; retenção dos três backups verificados mais recentes; a
falha vira Bloqueio no fechamento seguinte (ficha `docs/metodologia/fechamento.md`, §4).

O snapshot é gravado primeiro no disco local (`local`, nunca o `/tmp`) e depois copiado
para `<raiz>/diario/<carimbo UTC>/`, com o SHA-256 conferido dos dois lados. O manifesto é o
último arquivo gravado: pasta sem manifesto não é backup verificado. A pasta em curso leva
o marcador `.em_andamento`; uma execução seguinte apaga as pastas que ficaram com ele
(retomável). A retenção só apaga pastas do backup diário, nunca as de outros backups.

O estado de cada dia fica em `<saida>/backup/<D>.json`, fora do banco: a cópia não contém
o próprio estado e o banco não precisa de migração. O relógio é lido só na borda (CLI).
"""

from __future__ import annotations

import fcntl
import json
import re
import shutil
import sqlite3
import tempfile
import time
from collections.abc import Callable
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from typing import Any

from sentinela.data.store import backup
from sentinela.services.fechamento import ESTADOS_APTOS_BACKUP, dia_local
from sentinela.services.fechamento import INICIADO as FECHAMENTO_INICIADO

PASTA_DIARIA = "diario"
MANIFESTO = "manifesto.json"
EM_ANDAMENTO = ".em_andamento"
TIPO = "backup_diario"
# Nome que `backup.pasta_da_execucao` dá à pasta (carimbo UTC, com `-2`, `-3`... se repetido).
NOME_DA_PASTA = re.compile(r"\d{8}T\d{12}Z(-\d+)?")
RETENCAO = 3
DOMINGO = 6
PONTO_DRIVE_E = Path("/mnt/e")

INICIADO = "iniciado"
CONCLUIDO = "concluido"
FALHOU = "falhou"
NAO_EXECUTADO = "nao_executado"
ADIADO = "adiado"  # só no retorno: a repescagem não grava estado (BUG-4-102)

SAIDA_OK = 0
SAIDA_FALHA = 2
SAIDA_SOBREPOSICAO = 3
TRAVA = ".trava"
# O backup encadeado ao fechamento espera a trava, em vez de sair com 3 (BUG-4-102).
ESPERA_ENCADEADO = 20 * 60
INTERVALO_ESPERA = 5
# O snapshot e a restauração nunca no /tmp, que no WSL é tmpfs (DD-46). Constante do
# módulo para os testes a apontarem para uma pasta deles: o CI roda o pytest no /tmp.
PASTA_PROIBIDA_PADRAO = Path("/tmp")
PASTA_PROIBIDA = PASTA_PROIBIDA_PADRAO


def caminho_do_estado(estados: Path, dia: date) -> Path:
    return Path(estados) / f"{dia.isoformat()}.json"


def estado_do_dia(estados: Path, dia: date) -> dict | None:
    """O estado gravado do backup de D, ou `None` se não houve backup nem aviso.

    Arquivo ilegível conta como falha: o fechamento seguinte o mostra como Bloqueio.
    """
    caminho = caminho_do_estado(estados, dia)
    if not caminho.is_file():
        return None
    try:
        conteudo = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError) as erro:
        return {"estado": FALHOU, "motivo": f"estado ilegível: {erro}"}
    if not isinstance(conteudo, dict):
        return {"estado": FALHOU, "motivo": "estado ilegível: não é objeto JSON"}
    return conteudo


def _gravar_estado(estados: Path, dia: date, registro: dict) -> None:
    caminho = caminho_do_estado(estados, dia)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".json.parcial")
    temporario.write_text(
        json.dumps(registro, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporario.replace(caminho)


def _estado_do_fechamento(banco: Path, dia: date) -> str | None:
    if not banco.is_file():
        return None
    with closing(sqlite3.connect(f"file:{banco}?mode=ro", uri=True)) as conn:
        try:
            linha = conn.execute(
                "SELECT estado FROM fechamentos WHERE dia = ?", (dia.isoformat(),)
            ).fetchone()
        except sqlite3.OperationalError as erro:
            if "no such table" not in str(erro):
                raise
            return None  # banco sem a tabela do fechamento
    return None if linha is None else linha[0]


def _manifesto(pasta: Path) -> dict | None:
    caminho = pasta / MANIFESTO
    if not caminho.is_file():
        return None
    try:
        conteudo = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return conteudo if isinstance(conteudo, dict) else None


def _verificados(diaria: Path) -> dict[date, list[Path]]:
    """Agrupa por dia os backups cujo arquivo ainda confere com o manifesto."""
    if not diaria.is_dir():
        return {}
    verificados: dict[date, list[Path]] = {}
    for pasta in sorted(diaria.iterdir()):
        if pasta.is_symlink() or not pasta.is_dir() or (pasta / EM_ANDAMENTO).exists():
            continue
        manifesto = _manifesto(pasta) or {}
        if manifesto.get("tipo") != TIPO:
            continue
        nome = manifesto.get("arquivo")
        if not isinstance(nome, str) or not nome or Path(nome).name != nome:
            continue
        copia = pasta / nome
        if copia.is_symlink() or not copia.is_file():
            continue
        try:
            dia = date.fromisoformat(manifesto["dia"])
            confere = backup.sha256(copia) == manifesto.get("sha256")
        except (KeyError, TypeError, ValueError, OSError):
            continue
        if confere:
            verificados.setdefault(dia, []).append(pasta)
    return verificados


def limpar_incompletos(diaria: Path, exceto: Path | None = None) -> list[str]:
    """Apaga as pastas que um backup diário anterior deixou em andamento, ou vazias com o
    nome de carimbo (queda entre a criação da pasta e o marcador): o backup é retomável.
    Pasta alheia, sem marcador nem nome de carimbo, fica."""
    apagadas = []
    if not diaria.is_dir():
        return apagadas
    for pasta in sorted(diaria.iterdir()):
        if (
            pasta != exceto
            and pasta.is_dir()
            and (
                (pasta / EM_ANDAMENTO).is_file()
                or (NOME_DA_PASTA.fullmatch(pasta.name) and not any(pasta.iterdir()))
            )
        ):
            shutil.rmtree(pasta)
            apagadas.append(pasta.name)
    return apagadas


def aplicar_retencao(diaria: Path, manter: int = RETENCAO) -> list[str]:
    """Mantém cópias dos `manter` dias verificados mais recentes."""
    verificados = _verificados(diaria)
    dias_antigos = sorted(verificados)[: max(len(verificados) - manter, 0)]
    antigos = [pasta for dia in dias_antigos for pasta in verificados[dia]]
    for pasta in antigos:
        shutil.rmtree(pasta)
    return [pasta.name for pasta in antigos]


def _restaurar_e_conferir(copia: Path, local: Path, referencia: dict) -> dict:
    """Restauração completa de teste num banco novo, local, conferida com o manifesto."""
    restaurado = local / f"restaurado-{copia.name}"
    backup.instantaneo(copia, restaurado, somente_leitura=True)
    try:
        conferencia = {
            "integridade": backup.integridade(restaurado),
            "esquema_igual": [list(e) for e in backup.esquema(restaurado)]
            == referencia["esquema"],
            "contagens_iguais": backup.contagens(restaurado) == referencia["contagens"],
        }
    finally:
        restaurado.unlink(missing_ok=True)
    conferencia["iguais"] = (
        conferencia["integridade"] == "ok"
        and conferencia["esquema_igual"]
        and conferencia["contagens_iguais"]
    )
    return conferencia


def _drive_e_montado() -> bool:
    """Confere a montagem E: do WSL, inclusive o drvfs exposto como 9p no WSL2."""
    for linha in Path("/proc/self/mountinfo").read_text(encoding="utf-8").splitlines():
        montagem, sistema = linha.split(" - ", maxsplit=1)
        if montagem.split()[4] != str(PONTO_DRIVE_E):
            continue
        tipo, origem, opcoes = sistema.split(maxsplit=2)
        if origem.upper().startswith("E:") and (
            tipo == "drvfs" or (tipo == "9p" and "aname=drvfs;" in opcoes)
        ):
            return True
    return False


def executar(
    banco: Path | str,
    *,
    raiz: Path | str,
    estados: Path | str,
    local: Path | str,
    agora: datetime,
    relogio_fim: Callable[[], datetime] | None = None,
    restauracao_completa: bool | None = None,
    espera_trava: float = 0,
    relogio_espera: Callable[[], float] = time.monotonic,
    dormir: Callable[[float], None] = time.sleep,
    ao_esperar: Callable[[], None] = lambda: None,
) -> tuple[int, dict]:
    """O backup diário de D = dia local de `agora`; devolve o código de saída e o estado.

    `local` é a pasta do snapshot e da restauração de teste, no disco do WSL e nunca no
    `/tmp` (tmpfs, DD-46): no `/tmp`, o backup falha sem copiar. `restauracao_completa` vazio
    segue a regra (domingo). Falha em qualquer etapa grava o estado `falhou`, com o motivo, e
    deixa a pasta marcada para a execução seguinte apagar. Com outro backup diário em curso
    (a tarefa e uma execução manual), sai com 3, sem tocar em nada. Tudo, inclusive o aviso
    sem backup, roda sob a trava.

    `espera_trava` zero é a repescagem (tarefa das 12h00 ou execução manual): não espera a
    trava e, com o fechamento de D ainda `iniciado`, sai com 0 sem gravar estado, deixando a
    cópia para o backup encadeado (BUG-4-102). O encadeado ao fim do fechamento passa
    `ESPERA_ENCADEADO`: espera as travas até esse limite, chamando `ao_esperar` na primeira
    vez que as encontra ocupadas, e só então sai com 3.
    """
    banco, raiz, estados, local = Path(banco), Path(raiz), Path(estados), Path(local)
    dia = dia_local(agora)
    relogio_fim = relogio_fim or (lambda: agora)
    registro: dict[str, Any] = {"dia": dia.isoformat(), "inicio": agora.isoformat()}
    estados.mkdir(parents=True, exist_ok=True)
    limite = relogio_espera() + espera_trava
    avisar = _uma_vez(ao_esperar)

    def travar(arquivo) -> bool:
        return _travar(arquivo, limite, relogio_espera, dormir, avisar)

    # trava local: o estado lido pelo fechamento
    with (estados / TRAVA).open("a") as trava_estados:
        if not travar(trava_estados):
            return _em_curso(registro, espera_trava)
        # antes do destino: o dia verificado nunca é sobrescrito, e o fechamento não
        # concluído só avisa, mesmo com o disco E ausente
        preliminar = _preliminar(
            banco, estados, dia, registro, relogio_fim, adiar=espera_trava == 0
        )
        if preliminar is not None:
            return preliminar
        diaria = raiz / PASTA_DIARIA
        try:  # o destino (limpeza e retenção); disco E ausente vira falha com estado
            usa_drive_e = raiz.absolute().is_relative_to(PONTO_DRIVE_E) or (
                raiz.resolve().is_relative_to(PONTO_DRIVE_E)
            )
            if usa_drive_e and not _drive_e_montado():
                raise OSError("unidade E: não montada via drvfs")
            diaria.mkdir(parents=True, exist_ok=True)
            trava_destino = (diaria / TRAVA).open("a")
        except OSError as erro:
            motivo = f"destino indisponível: {type(erro).__name__}: {erro}"
            return _falhar(estados, dia, registro, motivo, relogio_fim)
        with trava_destino:
            try:
                if not travar(trava_destino):
                    return _em_curso(registro, espera_trava)
            except OSError as erro:  # trava sem suporte no drvfs, por exemplo
                motivo = f"destino indisponível: {type(erro).__name__}: {erro}"
                return _falhar(estados, dia, registro, motivo, relogio_fim)
            return _executar_travado(banco, raiz, estados, local, dia, agora, relogio_fim,
                                     restauracao_completa, registro)  # fmt: skip


def _uma_vez(funcao: Callable[[], None]) -> Callable[[], None]:
    chamada = False

    def chamar() -> None:
        nonlocal chamada
        if not chamada:
            chamada = True
            funcao()

    return chamar


def _travar(
    arquivo,
    limite: float,
    relogio: Callable[[], float],
    dormir: Callable[[float], None],
    ao_esperar: Callable[[], None],
) -> bool:
    """Trava exclusiva sem bloquear; ocupada, tenta de novo a cada `INTERVALO_ESPERA`
    até o `limite` do relógio. `False` se o limite passou com a trava ocupada."""
    while True:
        try:
            fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            restante = limite - relogio()
            if restante <= 0:
                return False
            ao_esperar()
            dormir(min(INTERVALO_ESPERA, restante))
        else:
            return True


def _preliminar(
    banco: Path,
    estados: Path,
    dia: date,
    registro: dict[str, Any],
    relogio_fim: Callable[[], datetime],
    *,
    adiar: bool,
) -> tuple[int, dict] | None:
    """Sob a trava local: o dia já verificado, o banco ilegível e o fechamento não
    concluído saem aqui, sem tocar no destino. `None` segue para o backup. Com `adiar`
    (repescagem), o fechamento de D ainda `iniciado` sai sem estado: o encadeado copia."""
    anterior = estado_do_dia(estados, dia)
    if anterior is not None and anterior.get("estado") == CONCLUIDO:
        return SAIDA_OK, anterior  # backup verificado de D: nada o sobrescreve
    try:
        fechamento = _estado_do_fechamento(banco, dia)
    except sqlite3.DatabaseError as erro:
        motivo = f"banco ilegível: {type(erro).__name__}: {erro}"
        return _falhar(estados, dia, registro, motivo, relogio_fim)
    if adiar and fechamento == FECHAMENTO_INICIADO:
        return SAIDA_OK, registro | {
            "estado": ADIADO,
            "motivo": f"fechamento de {dia} iniciado: a cópia fica para o backup encadeado",
        }  # fmt: skip
    if fechamento not in ESTADOS_APTOS_BACKUP:
        registro |= {
            "estado": NAO_EXECUTADO,
            "nivel": "aviso",
            "motivo": f"fechamento de {dia} {fechamento or 'sem registro'}: sem backup",
            "fim": relogio_fim().isoformat(),
        }
        _gravar_estado(estados, dia, registro)
        return SAIDA_OK, registro
    return None


def _em_curso(registro: dict[str, Any], espera: float = 0) -> tuple[int, dict]:
    """Outro backup diário em curso: não grava estado nem toca nas cópias."""
    motivo = "outro backup diário em curso"
    if espera:
        motivo += f" depois de {espera:g} s de espera"
    return SAIDA_SOBREPOSICAO, registro | {"estado": "em_curso", "motivo": motivo}


def _no_tmp(caminho: Path) -> bool:
    return caminho.resolve().is_relative_to(PASTA_PROIBIDA.resolve())


def _falhar(
    estados: Path, dia: date, registro: dict, motivo: str, relogio_fim: Callable
) -> tuple[int, dict]:
    registro |= {
        "estado": FALHOU,
        "nivel": "bloqueio",
        "motivo": motivo,
        "fim": relogio_fim().isoformat(),
    }
    _gravar_estado(estados, dia, registro)
    return SAIDA_FALHA, registro


def _executar_travado(
    banco: Path,
    raiz: Path,
    estados: Path,
    local: Path,
    dia: date,
    agora: datetime,
    relogio_fim: Callable[[], datetime],
    restauracao_completa: bool | None,
    registro: dict[str, Any],
) -> tuple[int, dict]:
    """O backup sob as travas de `<estados>/.trava` e `<raiz>/diario/.trava` (liberadas
    também se o processo morrer), depois de `_preliminar`."""
    if _no_tmp(local):
        motivo = f"pasta local no /tmp (tmpfs), recusada: {local}"
        return _falhar(estados, dia, registro, motivo, relogio_fim)
    if restauracao_completa is None:
        restauracao_completa = dia.weekday() == DOMINGO
    _gravar_estado(estados, dia, registro | {"estado": INICIADO})
    diaria = raiz / PASTA_DIARIA
    try:
        registro["apagadas_incompletas"] = limpar_incompletos(diaria)
        pasta = backup.pasta_da_execucao(diaria, agora)
        (pasta / EM_ANDAMENTO).touch()
        registro["pasta"] = str(pasta)
        local.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(
            prefix="sentinela-backup-", dir=local
        ) as temporario:
            local_da_execucao = Path(temporario)
            snapshot = local_da_execucao / banco.name
            backup.instantaneo(banco, snapshot)
            referencia = {
                "integridade": backup.integridade(snapshot),
                "esquema": [list(e) for e in backup.esquema(snapshot)],
                "contagens": backup.contagens(snapshot),
            }
            if referencia["integridade"] != "ok":
                raise RuntimeError(
                    f"snapshot sem integridade: {referencia['integridade']}"
                )
            copia = pasta / banco.name
            lido = backup.copiar_arquivo(snapshot, copia)
            gravado = backup.sha256(copia)
            if gravado != lido:
                raise RuntimeError(
                    f"checksum divergente na cópia: {gravado} gravado, {lido} lido"
                )
            restauracao = (
                _restaurar_e_conferir(copia, local_da_execucao, referencia)
                if restauracao_completa
                else None
            )
            if restauracao is not None and not restauracao["iguais"]:
                raise RuntimeError(f"restauração de teste divergente: {restauracao}")
        manifesto = {
            "tipo": TIPO,
            "dia": dia.isoformat(),
            "origem": str(banco),
            "arquivo": banco.name,
            "bytes": copia.stat().st_size,
            "sha256": gravado,
            "integridade": referencia["integridade"],
            "contagens": referencia["contagens"],
            "restauracao_completa": restauracao,
            "inicio": agora.isoformat(),
            "fim": relogio_fim().isoformat(),
        }
        with (pasta / MANIFESTO).open("x", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(manifesto, ensure_ascii=False, indent=2))
        (pasta / EM_ANDAMENTO).unlink()
        registro["apagadas_pela_retencao"] = aplicar_retencao(diaria)
    except Exception as erro:  # noqa: BLE001 - a falha vira estado e Bloqueio no fechamento
        motivo = f"{type(erro).__name__}: {erro}"
        return _falhar(estados, dia, registro, motivo, relogio_fim)
    registro |= {
        "estado": CONCLUIDO,
        "sha256": manifesto["sha256"],
        "bytes": manifesto["bytes"],
        "restauracao_completa": restauracao,
        "fim": manifesto["fim"],
    }
    _gravar_estado(estados, dia, registro)
    return SAIDA_OK, registro
