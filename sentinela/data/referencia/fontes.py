"""Download dos arquivos oficiais e construção do índice (F2A-1).

Rede só de leitura (CVM e B3), com cache e TTL. Se a rede falha, vale o arquivo ou o
índice já salvo, com aviso. O instante atual entra como parâmetro: o módulo não lê relógio.
"""

from __future__ import annotations

import io
import logging
import os
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import requests

from sentinela.data import proveniencia
from sentinela.data.providers import b3_cotahist
from sentinela.data.referencia.correcoes import (
    Correcao,
    ler_correcoes,
    ler_identidades_fii,
)
from sentinela.data.referencia.indice import carregar_indice, salvar_indice
from sentinela.data.referencia.montagem import montar_indice
from sentinela.data.referencia.registro import Indice

logger = logging.getLogger(__name__)

URL_CADASTRO = "https://dados.cvm.gov.br/dados/CIA_ABERTA/CAD/DADOS/cad_cia_aberta.csv"
URL_FCA = (
    "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_{ano}.zip"
)
URL_INFORME = (
    "https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/inf_mensal_fii_{ano}.zip"
)
TTL_SEGUNDOS = 7 * 24 * 3600
MESES_COTAHIST = 3


def _baixar_com_ttl(
    url: str, destino: Path, agora: datetime, eh_zip: bool, *, atualizar: bool = False
) -> Path:
    """Baixa com TTL de 7 dias; com a rede fora, vale a cópia antiga, com aviso."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    if not atualizar and destino.exists() and agora.timestamp() - destino.stat().st_mtime < TTL_SEGUNDOS:
        return destino
    temporario = destino.with_suffix(".tmp")
    try:
        resposta = requests.get(url, timeout=120)
        resposta.raise_for_status()
        temporario.write_bytes(resposta.content)
        if eh_zip:
            with zipfile.ZipFile(temporario) as zf:
                if zf.testzip() is not None:
                    raise zipfile.BadZipFile("membro ZIP com CRC inválido")
        os.replace(temporario, destino)
    except (requests.RequestException, zipfile.BadZipFile):
        temporario.unlink(missing_ok=True)
        if atualizar or not destino.exists():
            raise
        logger.warning("Falha ao baixar %s; usando a cópia antiga", url)
    return destino


def baixar_csv(url: str, destino: Path, agora: datetime) -> Path:
    return _baixar_com_ttl(url, destino, agora, eh_zip=False)


def baixar_zip(url: str, destino: Path, agora: datetime) -> Path:
    return _baixar_com_ttl(url, destino, agora, eh_zip=True)


def _nao_entregue(erro: Exception) -> bool:
    """Só o HTTP 404 quer dizer que o arquivo do ano ainda não existe; o resto é falha de rede."""
    resposta = getattr(erro, "response", None)
    return (
        isinstance(erro, requests.HTTPError)
        and resposta is not None
        and resposta.status_code == 404
    )


def _ler_csv(origem) -> pd.DataFrame:
    return pd.read_csv(origem, sep=";", encoding="latin-1", dtype=str)


def _ler_do_zip(caminho: Path, nome: str) -> pd.DataFrame:
    with zipfile.ZipFile(caminho) as zf:
        return _ler_csv(io.BytesIO(zf.read(nome)))


def _entregas_do_fca(caminho: Path, ano: int) -> list[pd.DataFrame]:
    """Índice de entregas do zip do FCA (BUG-3-24); ausente, aviso e a regra não se aplica."""
    try:
        return [_ler_do_zip(caminho, f"fca_cia_aberta_{ano}.csv")]
    except KeyError:
        logger.warning(
            "FCA %d sem o índice de entregas: referência sem valores não é conferida",
            ano,
        )
        return []


def _data_do_arquivo(caminho: Path) -> str:
    """Data em que o arquivo local foi baixado (mtime), em UTC."""
    return datetime.fromtimestamp(caminho.stat().st_mtime, tz=UTC).date().isoformat()


def _zip_do_ano(
    modelo: str, nome_csv: str, ano: int, cache: Path, agora: datetime, *, atualizar: bool = False
):
    """(caminho, DataFrame) do zip do ano, ou `None` se o ano ainda não foi entregue (HTTP 404).

    Qualquer outra falha (rede, zip ilegível, CSV ausente) sobe: o chamador volta para o
    índice salvo.
    """
    destino = cache / f"{Path(modelo).stem.split('{')[0]}{ano}.zip"
    try:
        url = modelo.format(ano=ano)
        caminho = (
            _baixar_com_ttl(url, destino, agora, eh_zip=True, atualizar=True)
            if atualizar else baixar_zip(url, destino, agora)
        )
    except requests.HTTPError as erro:
        if _nao_entregue(erro):
            logger.warning("Arquivo de %d ainda não entregue: %s", ano, modelo)
            return None
        raise
    return caminho, _ler_do_zip(caminho, nome_csv.format(ano=ano))


def _meses_recentes(agora: datetime, quantidade: int) -> list[tuple[int, int]]:
    """Os `quantidade` últimos meses fechados: o laço começa no mês anterior ao de `agora`."""
    ano, mes = agora.year, agora.month
    meses = []
    for _ in range(quantidade):
        ano, mes = (ano - 1, 12) if mes == 1 else (ano, mes - 1)
        meses.append((ano, mes))
    return meses


@dataclass
class Fontes:
    fcas: list
    cadastro: pd.DataFrame
    informe: pd.DataFrame
    cotacoes: list
    meta: dict
    data: str
    correcoes: list[Correcao]
    proveniencia: list[dict] = field(default_factory=list)
    entregas_fca: pd.DataFrame | None = None

    def meta_com_proveniencia(self) -> dict:
        """O `meta` com a proveniência de cada arquivo baixado, que vai para o índice salvo."""
        return {**self.meta, "proveniencia": self.proveniencia}


def _registrar(
    registros: list[dict],
    caminho: Path,
    url: str,
    documento: str,
    periodo: str | None,
    entrega: str | None = None,
    motivo: str = proveniencia.MOTIVO_ARQUIVO_AGREGADO,
) -> None:
    """Grava a proveniência ao lado do arquivo baixado e a guarda para o índice (F2A-32)."""
    registro = proveniencia.registrar_sem_falhar(
        caminho, url, documento, periodo, entrega, motivo
    )
    if registro is not None:
        registros.append({"arquivo": caminho.name, **registro.para_dict()})


def carregar_fontes(agora: datetime, pasta_dados: Path, *, atualizar: bool = False) -> Fontes:
    """Baixa (ou lê do cache) os arquivos oficiais e lê a tabela de correções."""
    correcoes = ler_correcoes()
    cache = pasta_dados / "fontes"
    data = agora.date().isoformat()
    registros: list[dict] = []
    destino_cadastro = cache / "cad_cia_aberta.csv"
    cadastro_csv = (
        _baixar_com_ttl(URL_CADASTRO, destino_cadastro, agora, eh_zip=False, atualizar=True)
        if atualizar else baixar_csv(URL_CADASTRO, destino_cadastro, agora)
    )
    cadastro = _ler_csv(cadastro_csv)
    _registrar(
        registros, cadastro_csv, URL_CADASTRO, "Cadastro", None,
        motivo=proveniencia.MOTIVO_SEM_ENTREGA_NA_FONTE,
    )  # fmt: skip
    fcas, fonte_fca, entregas = [], {}, []
    for ano in (agora.year - 1, agora.year):
        lido = _zip_do_ano(
            URL_FCA, "fca_cia_aberta_valor_mobiliario_{ano}.csv", ano, cache, agora,
            **({"atualizar": True} if atualizar else {}),
        )
        if lido is None:
            continue
        caminho, df = lido
        _registrar(registros, caminho, URL_FCA.format(ano=ano), "FCA", str(ano))
        fcas.append((ano, df))
        entregas += _entregas_do_fca(caminho, ano)
        fonte_fca[str(ano)] = {
            "arquivo": caminho.name,
            "data": _data_do_arquivo(caminho),
        }
    if not fcas:
        raise FileNotFoundError("Nenhum FCA disponível")
    informes, arquivos_informe, datas_informe = [], [], []
    for ano in (agora.year - 1, agora.year):
        lido = _zip_do_ano(
            URL_INFORME, "inf_mensal_fii_geral_{ano}.csv", ano, cache, agora,
            **({"atualizar": True} if atualizar else {}),
        )
        if lido is None:
            continue
        _registrar(
            registros, lido[0], URL_INFORME.format(ano=ano), "Informe Mensal", str(ano)
        )
        informes.append(lido[1])
        arquivos_informe.append(lido[0].name)
        datas_informe.append(_data_do_arquivo(lido[0]))
    if not informes:
        raise FileNotFoundError("Nenhum Informe Mensal de FII disponível")
    informe = pd.concat(informes, ignore_index=True)
    cotacoes, arquivos_cotahist, datas_cotahist = [], [], []
    for ano, mes in _meses_recentes(agora, MESES_COTAHIST):
        try:
            caminho = b3_cotahist.baixar_mes(
                ano, mes, agora, pasta_dados / "cotahist",
                **({"permitir_cache_antigo": False} if atualizar else {}),
            )
        except requests.HTTPError as erro:
            if not _nao_entregue(erro):
                raise
            logger.warning("COTAHIST %02d/%d ainda não publicado", mes, ano)
            continue
        cotacoes += b3_cotahist.ler_zip(caminho)
        _registrar(
            registros, caminho, b3_cotahist.URL_MENSAL.format(ano=ano, mes=mes),
            "COTAHIST", f"{ano}-{mes:02d}", b3_cotahist.data_de_geracao(caminho),
            proveniencia.MOTIVO_ENTREGA_ILEGIVEL,
        )  # fmt: skip
        arquivos_cotahist.append(caminho.name)
        datas_cotahist.append(_data_do_arquivo(caminho))
    if not cotacoes:
        raise FileNotFoundError("Nenhum COTAHIST disponível")
    fontes = {
        "fca": fonte_fca,
        "cadastro": {
            "arquivo": cadastro_csv.name,
            "data": _data_do_arquivo(cadastro_csv),
        },
        "informe_fii": {
            "arquivo": ", ".join(arquivos_informe),
            "data": max(datas_informe),
        },
        "cotahist": {
            "arquivo": ", ".join(arquivos_cotahist),
            "data": max(datas_cotahist),
        },
    }
    return Fontes(
        fcas, cadastro, informe, cotacoes, fontes, data, correcoes, registros,
        pd.concat(entregas, ignore_index=True) if entregas else None,
    )  # fmt: skip


def construir_indice(agora: datetime, pasta_dados: Path) -> Indice:
    """Baixa as fontes e monta o índice (não grava)."""
    return montar_das_fontes(carregar_fontes(agora, pasta_dados))


def montar_das_fontes(f: Fontes) -> Indice:
    """Monta o índice com enriquecimento e corte idênticos na CLI e na cascata."""
    try:
        identidades = [i for i in ler_identidades_fii() if i.get("data", "") <= f.data]
    except (OSError, ValueError):
        logger.warning(
            "Identidades complementares de FII indisponíveis; sem enriquecimento"
        )
        identidades = []
    return montar_indice(
        f.fcas,
        f.cadastro,
        f.informe,
        f.cotacoes,
        f.meta_com_proveniencia(),
        f.data,
        f.correcoes,
        identidades_fii=identidades,
        entregas_fca=f.entregas_fca,
    )


def obter_indice(agora: datetime, pasta_dados: Path, *, atualizar: bool = False) -> Indice:
    """Índice salvo, se ainda dentro do TTL; senão reconstrói; se a rede falha, vale o salvo."""
    pasta = pasta_dados / "referencia"
    if atualizar:
        novo = montar_das_fontes(carregar_fontes(agora, pasta_dados, atualizar=True))
        salvar_indice(novo, pasta)
        return novo
    caminho = pasta / "indice.json"
    try:
        salvo = carregar_indice(pasta)
    except (ValueError, KeyError, TypeError):
        logger.warning("Índice salvo ilegível em %s; será reconstruído", caminho)
        salvo = None
    if salvo is not None and agora.timestamp() - caminho.stat().st_mtime < TTL_SEGUNDOS:
        return salvo
    try:
        novo = construir_indice(agora, pasta_dados)
    except (
        requests.RequestException,
        OSError,
        FileNotFoundError,
        zipfile.BadZipFile,
        KeyError,
        ValueError,
    ):
        if salvo is None:
            raise
        logger.warning(
            "Falha ao reconstruir o índice; usando o salvo de %s", salvo.gerado_em
        )
        return salvo
    salvar_indice(novo, pasta)
    return novo
