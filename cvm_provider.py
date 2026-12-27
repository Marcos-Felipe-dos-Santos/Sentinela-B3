import calendar
import io
import logging
import math
import os
import re
import tempfile
import threading
import zipfile
from collections import OrderedDict
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from cvm_download import baixar_arquivo
from sentinela.data import (
    acoes_cvm,
    acoes_fre,
    contas_cvm,
    controladores,
    divida_liquida,
    gordon_cvm,
    individuais,
    proveniencia,
    series_cvm,
)
from sentinela.data.acoes_cvm import (
    MOTIVO_DOCUMENTO_DIFERENTE,
    MOTIVO_SEM_COMPOSICAO,
    Composicao,
    roe_dos_controladores,
)
from sentinela.data.cache_leitura import ler_csv_zip

logger = logging.getLogger(__name__)

_DFP_URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{ano}.zip"
_ITR_URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_{ano}.zip"

# Chave semântica → (campo da tabela de contas, demonstrativo). A leitura confere o par
# (código, descrição) pela tabela do F2A-33 (ADR-0003, D20); nunca só o código.
_CONTAS: dict[str, tuple[str, str]] = {
    "ativo_total":        ("ativo_total", "bpa"),
    "ativo_circulante":   ("ativo_circulante", "bpa"),
    "passivo_total":      ("passivo_total", "bpp"),
    "passivo_circulante": ("passivo_circulante", "bpp"),
    "patrimonio_liquido": ("pl_total", "bpp"),
    "receita_liquida":    ("receita_liquida", "dre"),
    "ebit":               ("ebit", "dre"),
    "lucro_liquido":      ("lucro_liquido", "dre"),
}

# F2A-9: campos sem significado para banco; abstêm-se com o motivo, nunca com outra conta.
_SEM_SIGNIFICADO_PARA_BANCO = frozenset({"receita_liquida"})
MOTIVO_SEM_SIGNIFICADO_BANCO = "sem significado para banco (modelo de instituição financeira)"

# F2A-8: demonstrativo de cada conta da dívida financeira líquida.
_DEMONSTRATIVO_DA_DIVIDA = {
    "emprestimos_circulante": "bpp",
    "emprestimos_nao_circulante": "bpp",
    "caixa": "bpa",
    "aplicacoes": "bpa",
}

_OUTPUT_COLS = ["CNPJ_CIA", "DT_REFER", "CD_CONTA", "DS_CONTA", "VL_CONTA"]

# Memoização por processo dos demonstrativos já filtrados (E-16). A chave inclui
# mtime e tamanho do ZIP: download novo invalida a entrada.
_CACHE_MAX_ENTRADAS = 32
_cache_parse: OrderedDict[tuple, pd.DataFrame] = OrderedDict()
_cache_trava = threading.Lock()
_travas_chave: dict[tuple, threading.Lock] = {}

# F2A-3: linhas 3.99 (LPA divulgado, em R$ por ação, sem a escala monetária) e Composição
# do Capital, por arquivo. A chave inclui mtime e tamanho, como a do parse.
_cache_por_acao: dict[tuple, tuple[pd.DataFrame, pd.DataFrame]] = {}
_CACHE_POR_ACAO_MAX = 8
# F2A-32: índice de entregas do ZIP (`<doc>_cia_aberta_<ano>.csv`, com `DT_RECEB`), por arquivo.
_cache_entregas: dict[tuple, list[dict]] = {}
_CACHE_ENTREGAS_MAX = 8
_COLUNAS_COMPOSICAO = {
    "on": "QT_ACAO_ORDIN_CAP_INTEGR",
    "pn": "QT_ACAO_PREF_CAP_INTEGR",
    "tesouraria_on": "QT_ACAO_ORDIN_TESOURO",
    "tesouraria_pn": "QT_ACAO_PREF_TESOURO",
    "tesouraria_total": "QT_ACAO_TOTAL_TESOURO",
}


# Vida da DFP mais recente, a mesma de `methods/gordon.py` e `methods/bancos.py`.
MESES_DA_DFP = 15
# F2B-32: sem PL de empresa nem de banco no BPP consolidado, ou com os dois (conflito).
MOTIVO_MODELO_DO_BPP = (
    "BPP consolidado sem PL só de empresa ou só de banco (ausente ou conflitante)"
)

# F2B-4 (decisão do Marcos de 25/10/2026): descrições, sem acento e em minúsculas, que
# indicam a estrutura seguradora no BPP consolidado (leiautes anterior e posterior ao IFRS 17).
_CONTAS_DE_SEGURADORA = r"provisoes tecnicas|contratos? de (?:res)?seguros?|atividade seguradora"


def _ler(df: pd.DataFrame, campo: str, modelo: str, individual: bool = False):
    return contas_cvm.ler_conta(
        df.to_dict("records"), campo, modelo, contas_cvm.tabela_do_perimetro(individual)
    )


def _escopo(individual: bool) -> str:
    """Sufixo dos CSVs da CVM: `_ind` só na exceção individual provada (F4-D14)."""
    return "ind" if individual else "con"


def _lucro_e_pl_do_emissor(
    dre_emp: pd.DataFrame, bpp_emp: pd.DataFrame, modelo: str
) -> tuple[controladores.Resultado, controladores.Resultado]:
    """Individual sem controladas: lucro e PL do próprio emissor pelos pares da ficha."""
    return (
        controladores.do_emissor(_ler(dre_emp, "lucro_liquido", modelo, True), "lucro"),
        controladores.do_emissor(_ler(bpp_emp, "pl_total", modelo, True), "PL"),
    )


def _modelo_do_bpp(bpp: pd.DataFrame, individual: bool = False) -> str | None:
    """Modelo "banco" ou "empresa" pelo par do PL no BPP; `None` sem nenhum ou com os dois."""
    banco, empresa = (
        isinstance(_ler(bpp, "pl_total", m, individual), contas_cvm.Leitura)
        for m in ("banco", "empresa")
    )
    if banco == empresa:
        return None
    return "banco" if banco else "empresa"


def _prova_individual(
    bpa_emp: pd.DataFrame, bpp_emp: pd.DataFrame, dre_emp: pd.DataFrame, dt_refer
) -> tuple[dict | None, str | None]:
    """A exceção individual de um documento (ficha F4-D01d): a prova ou o motivo.

    Modelo pela estrutura do BPP individual, DRE do exercício das contas patrimoniais e
    ausência de controladas no BPA individual do mesmo documento (linhas `ÚLTIMO`).
    """
    modelo = _modelo_do_bpp(bpp_emp, individual=True)
    if modelo is None:
        return None, individuais.MOTIVO_MODELO
    janelas = set(
        zip(dre_emp["DT_INI_EXERC"].astype(str), dre_emp["DT_FIM_EXERC"].astype(str))
    )
    if len(janelas) != 1:
        return None, individuais.MOTIVO_EXERCICIO
    ((inicio, fim),) = janelas
    try:
        meses = series_cvm._meses(date.fromisoformat(inicio), date.fromisoformat(fim))
    except ValueError:
        return None, individuais.MOTIVO_EXERCICIO
    if fim != str(dt_refer) or meses != 12:
        return None, individuais.MOTIVO_EXERCICIO
    prova = individuais.sem_controladas(
        bpa_emp.to_dict("records"), modelo, contas_cvm.tabela()
    )
    if isinstance(prova, str):
        return None, prova
    pares = {
        nome: f"{leitura.codigo} {leitura.descricao}"
        if isinstance(leitura := _ler(df, campo, modelo, True), contas_cvm.Leitura)
        else None
        for nome, df, campo in (
            ("pl", bpp_emp, "pl_total"), ("lucro", dre_emp, "lucro_liquido")
        )
    }
    return {
        "perimetro": individuais.PROVENIENCIA,
        "modelo": modelo,
        "controladas": list(prova.contas),
        "pares": pares,
    }, None


def _pares_de_todos_os_modelos(campo: str) -> tuple[contas_cvm.Conta, ...]:
    """Os pares do campo em qualquer modelo, sem repetir, na ordem da tabela.

    O caminho dos controladores do F2A-3 achava a linha pela descrição em qualquer modelo; a
    união preserva isso (o banco sem setor no índice segue achando "aos sócios").
    """
    vistos: dict[tuple[str, str], contas_cvm.Conta] = {}
    for conta in contas_cvm.tabela_do_perimetro():
        if conta.campo == campo:
            vistos.setdefault(
                (conta.codigo, conta.descricao), replace(conta, modelo="empresa")
            )
    return tuple(vistos.values())


def _ler_em_qualquer_modelo(df: pd.DataFrame, campo: str):
    return contas_cvm.ler_conta(
        df.to_dict("records"), campo, "empresa", _pares_de_todos_os_modelos(campo)
    )


def lucro_controladores_com_reserva(
    dre_emp: pd.DataFrame, bpp_emp: pd.DataFrame
) -> controladores.Resultado:
    """Lucro atribuído aos sócios da controladora (3.11.01, 3.09.01 ou 3.13.01), pela tabela.

    As reservas seguem a D20 e a decisão 7.2 da ficha (`sentinela.data.controladores`). As
    quatro leituras, inclusive a dos não controladores no balanço, são em qualquer modelo
    (F2A-41), por isso o modelo do setor não entra.
    """
    return controladores.lucro_dos_controladores(
        _ler_em_qualquer_modelo(dre_emp, "lucro_controladores"),
        _ler_em_qualquer_modelo(dre_emp, "lucro_nao_controladores"),
        _ler_em_qualquer_modelo(dre_emp, "lucro_liquido"),
        _ler_em_qualquer_modelo(bpp_emp, "pl_nao_controladores"),
    )


def pl_controladores_com_reserva(
    bpp_emp: pd.DataFrame, dre_emp: pd.DataFrame, modelo: str = "empresa"
) -> controladores.Resultado:
    """PL dos controladores: PL total menos não controladores, pela tabela de contas.

    Sem o par do PL no modelo (a 2.03 do banco é "Provisões", F2A-16), o valor é `None`: o PL
    certo dos bancos é do F2A-9.
    """
    return controladores.pl_dos_controladores(
        _ler(bpp_emp, "pl_total", modelo),
        _ler(bpp_emp, "pl_nao_controladores", modelo),
        _ler_em_qualquer_modelo(dre_emp, "lucro_nao_controladores"),
    )


def lpa_divulgado(linhas_399: pd.DataFrame) -> dict | None:
    """LPA básico divulgado no documento, pela espécie da descrição: ON, depois PN.

    O código da conta não define a espécie (a 3.99.01.01 é PN em algumas companhias); sem
    linha por espécie, vale a 3.99.01 e, por fim, a 3.99, se diferentes de zero.
    """
    if linhas_399.empty:
        return None
    basico = linhas_399[linhas_399["CD_CONTA"].str.startswith("3.99.01.")]
    descricao = basico["DS_CONTA"].fillna("").str.strip().str.upper()
    candidatos = [
        ("ON", basico[descricao == "ON"]),
        ("PN", basico[descricao.str.startswith("PN")]),
        ("BASICO", linhas_399[linhas_399["CD_CONTA"] == "3.99.01"]),
        ("BASICO", linhas_399[linhas_399["CD_CONTA"] == "3.99"]),
    ]
    for especie, linhas in candidatos:
        valores = pd.to_numeric(linhas["VL_CONTA"], errors="coerce")
        valores = valores[valores.notna() & (valores != 0)]
        if not valores.empty:
            return {
                "especie": especie,
                "conta": str(linhas.loc[valores.index[0], "CD_CONTA"]),
                "valor": float(valores.iloc[0]),
            }
    return None


_CLASSE_NA_DESCRICAO = re.compile(r"^(ON|PN[A-Z]?)$")


def lpa_basico_por_classe(
    linhas_399: pd.DataFrame,
) -> dict[str, list[float] | acoes_cvm.Abstencao]:
    """Valores das linhas de LPA básico (3.99.01.xx) por classe da descrição, sem zeros.

    Cada classe fica na sua chave (ON, PN, PNA, PNB…; F2A-36, D19, regra 3); linhas repetidas
    ficam todas, para a conferência de conflito (`acoes_cvm.divulgados_coerentes`).
    """
    if linhas_399.empty:
        return {}
    basico = linhas_399[linhas_399["CD_CONTA"].str.startswith("3.99.01.")]
    descricao = basico["DS_CONTA"].fillna("").str.strip().str.upper()
    valores = pd.to_numeric(basico["VL_CONTA"], errors="coerce")
    resultado: dict[str, list[float] | acoes_cvm.Abstencao] = {}
    for classe, valor in zip(descricao, valores):
        if not _CLASSE_NA_DESCRICAO.match(classe):
            continue
        if pd.isna(valor) or not math.isfinite(valor):
            resultado[classe] = acoes_cvm.Abstencao(acoes_cvm.MOTIVO_LPA_INVALIDO)
        elif valor != 0 and not isinstance(resultado.get(classe), acoes_cvm.Abstencao):
            resultado.setdefault(classe, []).append(float(valor))
    return resultado


def lpa_basico_agregado(linhas_399: pd.DataFrame) -> dict[str, float | acoes_cvm.Abstencao | None]:
    """Valores das linhas agregadas 3.99.01 e 3.99, sem espécie (ficha 1.1, 7.8); zero vira `None`."""
    resultado: dict[str, float | acoes_cvm.Abstencao | None] = {}
    for conta in ("3.99.01", "3.99"):
        linhas = linhas_399[linhas_399["CD_CONTA"] == conta] if not linhas_399.empty else linhas_399
        valores = pd.to_numeric(linhas["VL_CONTA"], errors="coerce") if not linhas.empty else []
        if any(pd.isna(v) or not math.isfinite(v) for v in valores):
            resultado[conta] = acoes_cvm.Abstencao(acoes_cvm.MOTIVO_LPA_INVALIDO)
            continue
        numeros = [float(v) for v in valores if pd.notna(v) and v != 0]
        resultado[conta] = (acoes_cvm.Abstencao(acoes_cvm.MOTIVO_LINHAS_CONFLITANTES)
                            if len(set(numeros)) > 1 else numeros[0] if numeros else None)
    return resultado


def lpa_basico_linhas(linhas_399: pd.DataFrame) -> list[dict]:
    """As linhas documentais do LPA básico (3.99.01.xx) como declaradas: a proveniência da
    conferência do FRE (F4-D12c, item 6 da ficha F4-D01c)."""
    if linhas_399.empty:
        return []
    basico = linhas_399[linhas_399["CD_CONTA"].str.startswith("3.99.01.")]
    return [
        {"conta": str(conta), "descricao": str(descricao), "valor": str(valor)}
        for conta, descricao, valor in zip(
            basico["CD_CONTA"], basico["DS_CONTA"], basico["VL_CONTA"], strict=True
        )
    ]


def lpa_divulgado_por_especie(linhas_399: pd.DataFrame) -> dict[str, float]:
    """Primeiro LPA básico divulgado de cada classe (ON, PN, PNA…), sem zeros (F2A-5)."""
    return {
        classe: valores[0] for classe, valores in lpa_basico_por_classe(linhas_399).items()
        if not isinstance(valores, acoes_cvm.Abstencao)
    }


def composicao_do_documento(
    cc: pd.DataFrame, cnpj: str | None, dt_refer: str | None, versao: str | None
) -> tuple[Composicao | None, str | None]:
    """Composição do Capital do mesmo documento (CNPJ, `DT_REFER`, `VERSAO`) ou o motivo da falta."""
    if cc.empty or not cnpj:
        return None, MOTIVO_SEM_COMPOSICAO
    da_cia = cc[cc["CNPJ_CIA"] == cnpj]
    if da_cia.empty:
        return None, MOTIVO_SEM_COMPOSICAO
    mesmo = da_cia[
        (da_cia["DT_REFER"].astype(str) == str(dt_refer))
        & (da_cia["VERSAO"].astype(str) == str(versao))
    ]
    if mesmo.empty:
        return None, MOTIVO_DOCUMENTO_DIFERENTE
    linha = mesmo.iloc[0]
    valores = {}
    for campo, coluna in _COLUNAS_COMPOSICAO.items():
        bruto = linha.get(coluna)
        if campo == "tesouraria_total" and (bruto is None or pd.isna(bruto)):
            continue
        numero = pd.to_numeric(bruto, errors="coerce")
        if (
            pd.api.types.is_bool(bruto) or pd.isna(numero) or not math.isfinite(numero)
            or numero < 0 or numero % 1
        ):
            return None, f"quantidade de ações ausente ou inválida: {coluna}"
        valores[campo] = float(numero)
    if "tesouraria_total" not in valores:
        # Sem o total da tesouraria, vale a soma das espécies.
        valores["tesouraria_total"] = valores["tesouraria_on"] + valores["tesouraria_pn"]
    if valores["tesouraria_on"] > valores["on"] or valores["tesouraria_pn"] > valores["pn"]:
        return None, "Composição do Capital inválida: tesouraria maior que a espécie"
    return (
        Composicao(
            **valores,
            dt_refer=str(linha["DT_REFER"]),
            versao=str(linha["VERSAO"]),
        ),
        None,
    )


class VigenteSemNumeros(OSError):
    """Período cuja entrega vigente em D não tem números legíveis (F4-H01, BUG-3-50).

    O bloqueio pertence ao período (decisão 47): o consumidor se abstém dele em vez de
    recuar a uma referência ou versão anterior.
    """


def _mais_meses(dia: date, meses: int) -> date:
    """O mesmo dia `meses` depois, ou o último do mês, se ele não existir."""
    ano, mes = divmod(dia.year * 12 + dia.month - 1 + meses, 12)
    return date(ano, mes + 1, min(dia.day, calendar.monthrange(ano, mes + 1)[1]))


def _menos_um_ano(dia: date) -> date:
    try:
        return dia.replace(year=dia.year - 1)
    except ValueError:  # 29 de fevereiro
        return dia.replace(year=dia.year - 1, day=28)


def versoes_vigentes(
    entregas: list[dict], cd_cvm: int, referencia: date, cnpjs: frozenset[str] = frozenset()
) -> dict[str, tuple[str, str]]:
    """Por período (`DT_REFER`) da companhia, `(CNPJ_CIA, VERSAO)` da última entrega antes do corte.

    F4-H01: prevalece a última `DT_RECEB` anterior à referência, mesmo com versão numérica
    menor; no mesmo dia, a maior versão. Cada linha do índice é lida sozinha: a ilegível
    (código, período, versão ou entrega) fica de fora sem anular as da companhia. Linha sem
    `CD_CVM` vale pelo CNPJ, se ele está em `cnpjs` (os da companhia nas demonstrações).
    """
    melhores: dict[str, tuple[tuple[date, int], str, str]] = {}
    for linha in entregas:
        cnpj = str(linha.get("CNPJ_CIA") or "").strip()
        try:
            codigo_bruto = str(linha.get("CD_CVM") or "").strip()
            if codigo_bruto.lower() in ("", "nan"):
                codigo = cd_cvm if cnpj in cnpjs else None
            else:
                codigo = int(float(codigo_bruto))
            dt_refer = str(linha["DT_REFER"]).strip()
            date.fromisoformat(dt_refer)
            recebida = date.fromisoformat(str(linha["DT_RECEB"]).strip()[:10])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        versao = _inteiro(linha.get("VERSAO"))
        if codigo != cd_cvm or versao < 0 or recebida >= referencia:
            continue
        ordem = (recebida, versao)
        if dt_refer not in melhores or ordem > melhores[dt_refer][0]:
            melhores[dt_refer] = (ordem, cnpj, str(versao))
    return {dt_refer: (cnpj, versao) for dt_refer, (_, cnpj, versao) in melhores.items()}


class CVMProvider:
    def __init__(self, cache_dir: str = "data/cvm"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Cache de arquivos
    # ------------------------------------------------------------------

    def _cache_path(self, nome: str) -> Path:
        return self.cache_dir / nome

    def baixar_dfp(self, ano: int) -> Path:
        """Baixa o ZIP de DFP do ano e retorna o Path local (com cache 7d), com a proveniência ao lado."""
        caminho = baixar_arquivo(_DFP_URL.format(ano=ano), self._cache_path(f"dfp_{ano}.zip"))
        proveniencia.registrar_sem_falhar(caminho, _DFP_URL.format(ano=ano), "DFP", str(ano))
        return caminho

    def baixar_itr(self, ano: int) -> Path:
        """Baixa o ZIP de ITR do ano e retorna o Path local (com cache 7d), com a proveniência ao lado."""
        caminho = baixar_arquivo(_ITR_URL.format(ano=ano), self._cache_path(f"itr_{ano}.zip"))
        proveniencia.registrar_sem_falhar(caminho, _ITR_URL.format(ano=ano), "ITR", str(ano))
        return caminho

    def fre_do_cnpj(self, cnpj: str) -> dict | None:
        """Linhas da conta `f` e índice de entregas do FRE da companhia, com o dia de D
        (F4-D12c). O provedor corrente não guarda o FRE: `None`, e a série segue sem ele."""
        return None

    def recorte_em(self, as_of: datetime) -> "CVMProvider":
        """O mesmo provedor vendo só o que a CVM recebeu antes do dia de D (F3-3d, DD-61).

        Corte estrito (decisão 3 de 09/11, D17): do índice de entregas, só as versões com
        `DT_RECEB` anterior ao dia local de D; de cada documento, só os números da entregue por
        último (no mesmo dia, a maior versão; F4-H01).
        Se o arquivo traz só uma versão entregue depois (a fonte aberta guarda a última, DD-34),
        o documento fica no índice sem números; sem o índice, sem números.
        """
        if as_of.utcoffset() is None:
            raise ValueError("as_of exige fuso horário")
        return _Recorte(self, as_of.astimezone(ZoneInfo("America/Sao_Paulo")).date())

    def _entregas(self, zip_path: Path) -> list[dict]:
        """Linhas do índice de entregas do ZIP (`dfp_cia_aberta_<ano>.csv` ou o do ITR)."""
        stat = Path(zip_path).stat()
        chave = (str(Path(zip_path).resolve()), stat.st_mtime_ns, stat.st_size)
        with _cache_trava:
            if chave in _cache_entregas:
                return _cache_entregas[chave]
        with zipfile.ZipFile(zip_path) as zf:
            nome = next(
                n for n in zf.namelist() if re.fullmatch(r"(dfp|itr)_cia_aberta_\d{4}\.csv", n)
            )
            with zf.open(nome) as f:
                linhas = pd.read_csv(
                    io.TextIOWrapper(f, encoding="latin-1"), sep=";", dtype=str
                ).to_dict("records")
        with _cache_trava:
            _cache_entregas[chave] = linhas
            while len(_cache_entregas) > _CACHE_ENTREGAS_MAX:
                _cache_entregas.pop(next(iter(_cache_entregas)))
        return linhas

    def _registrar_arquivo(self, *registro) -> proveniencia.Proveniencia:
        """Registro do arquivo lido; ponto em que o motor histórico vê a falha de disco."""
        return proveniencia.registrar_arquivo(*registro)

    def proveniencia_do_documento(
        self, zip_path: Path, ano: int, cnpj: str | None, dt_refer: str | None, versao: str | None
    ) -> dict | None:
        """Proveniência da DFP usada (F2A-32): período, entrega (`DT_RECEB`), versão, fonte e hash.

        `None` se o arquivo local não existe ou não é legível.
        """
        try:
            arquivo = self._registrar_arquivo(
                zip_path, _DFP_URL.format(ano=ano), "DFP", str(ano)
            )
        except OSError:
            return None
        try:
            entrega = proveniencia.entrega_no_indice(
                self._entregas(zip_path),
                {"CNPJ_CIA": cnpj, "DT_REFER": dt_refer, "VERSAO": versao},
            )
        except (OSError, StopIteration, ValueError, KeyError, zipfile.BadZipFile):
            entrega = None
        return arquivo.do_documento(
            dt_refer, versao, entrega, proveniencia.MOTIVO_DOCUMENTO_FORA_DO_INDICE
        ).para_dict()

    # ------------------------------------------------------------------
    # Leitura e parse de CSVs dentro do ZIP
    # ------------------------------------------------------------------

    def _find_csv_name(self, zip_path: Path, tipo: str) -> str:
        with zipfile.ZipFile(zip_path) as zf:
            for name in zf.namelist():
                if tipo in name and name.lower().endswith(".csv"):
                    return name
        raise FileNotFoundError(f"Tipo '{tipo}' não encontrado em {zip_path.name}")

    def _read_raw(self, zip_path: Path, tipo: str) -> pd.DataFrame:
        csv_name = self._find_csv_name(zip_path, tipo)
        return ler_csv_zip(zip_path, csv_name)

    def parsear_demonstrativo(
        self,
        zip_path: Path,
        tipo: str,
        include_cd_cvm: bool = False,
        include_versao: bool = False,
        include_periodo: bool = False,
    ) -> pd.DataFrame:
        """
        Lê o CSV do tipo dentro do ZIP e retorna DataFrame limpo.
        Por padrão, retorna 5 colunas:
        CNPJ_CIA, DT_REFER, CD_CONTA, DS_CONTA, VL_CONTA.

        Se include_cd_cvm for True, inclui a coluna CD_CVM. Se include_periodo for True,
        inclui DT_INI_EXERC e DT_FIM_EXERC (F2A-7: acumulado e trimestre do ITR).

        Aplica a escala monetária (MIL -> BRL) em VL_CONTA.

        Filtros aplicados:
        - ORDEM_EXERC == "ÚLTIMO"  (descarta reapresentações)
        - GRUPO_DFP contém "Consolidado" (ou "Individual" nos tipos `*_ind`, F4-D14)
        """
        stat = Path(zip_path).stat()
        chave = (
            str(Path(zip_path).resolve()),
            stat.st_mtime_ns,
            stat.st_size,
            tipo,
            include_cd_cvm,
            include_versao,
        )
        with _cache_trava:
            trava = _travas_chave.setdefault(chave[:1] + chave[3:], threading.Lock())
        with trava:
            with _cache_trava:
                if chave in _cache_parse:
                    _cache_parse.move_to_end(chave)
                    df = _cache_parse[chave]
                else:
                    df = None
            if df is None:
                # Guarda o período uma vez; cada consumidor recebe sua projeção.
                df = self._parsear_sem_cache(
                    zip_path, tipo, include_cd_cvm, include_versao, True
                )
                with _cache_trava:
                    _cache_parse[chave] = df
                    while len(_cache_parse) > _CACHE_MAX_ENTRADAS:
                        _cache_parse.popitem(last=False)
        if not include_periodo:
            return df.drop(
                columns=["DT_INI_EXERC", "DT_FIM_EXERC"], errors="ignore"
            ).copy()
        return df.copy()

    def _parsear_sem_cache(
        self,
        zip_path: Path,
        tipo: str,
        include_cd_cvm: bool,
        include_versao: bool,
        include_periodo: bool = False,
    ) -> pd.DataFrame:
        df = self._read_raw(zip_path, tipo)

        if "ORDEM_EXERC" in df.columns:
            df = df[df["ORDEM_EXERC"] == "ÚLTIMO"]
        if "GRUPO_DFP" in df.columns:
            grupo = "Individual" if tipo.endswith("_ind") else "Consolidado"
            df = df[df["GRUPO_DFP"].str.contains(grupo, na=False)]

        df["VL_CONTA"] = pd.to_numeric(df["VL_CONTA"], errors="coerce")

        if "CD_CVM" in df.columns:
            df["CD_CVM"] = pd.to_numeric(df["CD_CVM"], errors="coerce").astype("Int64")

        if "ESCALA_MOEDA" in df.columns:
            mask_mil = df["ESCALA_MOEDA"].str.upper() == "MIL"
            df.loc[mask_mil, "VL_CONTA"] = df.loc[mask_mil, "VL_CONTA"] * 1000

        cols = [c for c in _OUTPUT_COLS if c in df.columns]
        if include_cd_cvm and "CD_CVM" in df.columns:
            cols.append("CD_CVM")
        if include_versao and "VERSAO" in df.columns:
            cols.append("VERSAO")
        if include_periodo:
            cols += [c for c in ("DT_INI_EXERC", "DT_FIM_EXERC") if c in df.columns]

        return df[cols].reset_index(drop=True)

    def _dados_por_acao(
        self, zip_path: Path, individual: bool = False
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """(linhas 3.99 da DRE consolidada, sem escala monetária; Composição do Capital).

        Com `individual`, as linhas 3.99 da DRE individual (exceção provada, F4-D14).

        Frames vazios se o arquivo não existe ou não tem os CSVs: a CVM se abstém.
        """
        vazio = (pd.DataFrame(), pd.DataFrame())
        try:
            stat = Path(zip_path).stat()
        except OSError:
            return vazio
        chave = (
            str(Path(zip_path).resolve()), stat.st_mtime_ns, stat.st_size, individual
        )
        with _cache_trava:
            if chave in _cache_por_acao:
                return _cache_por_acao[chave]
        try:
            dre = self._read_raw(zip_path, f"DRE_{_escopo(individual)}")
            if "ORDEM_EXERC" in dre.columns:
                dre = dre[dre["ORDEM_EXERC"] == "ÚLTIMO"]
            linhas_399 = dre[dre["CD_CONTA"].astype(str).str.startswith("3.99")][
                ["CNPJ_CIA", "DT_REFER", "VERSAO", "CD_CONTA", "DS_CONTA", "VL_CONTA"]
            ].reset_index(drop=True)
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            return vazio
        # BUG-4-52: a DFP sem Composição do Capital (as abertas de 2010 a 2019) mantém o LPA
        # divulgado da DRE; a falta só abstém as ações e o VPA, com o motivo próprio.
        try:
            cc = self._read_raw(zip_path, "composicao_capital")
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            cc = pd.DataFrame()
        with _cache_trava:
            _cache_por_acao[chave] = (linhas_399, cc)
            while len(_cache_por_acao) > _CACHE_POR_ACAO_MAX:
                _cache_por_acao.pop(next(iter(_cache_por_acao)))
        return linhas_399, cc


    def _abertura_individual(
        self, zip_path: Path, cd_cvm: int, metadata: dict, modelo: str, inicio: str
    ) -> str | None:
        """Prova de abertura pelo BPA individual comparativo do mesmo documento (D5), no saldo
        do fim do exercício anterior (`inicio` − 1 dia, BUG-4-55), como o Gordon e o PL
        inicial."""
        try:
            saldo = (date.fromisoformat(inicio) - timedelta(days=1)).isoformat()
            bruto = self._read_raw(zip_path, "BPA_ind")
            doc = bruto[
                (pd.to_numeric(bruto["CD_CVM"], errors="coerce") == cd_cvm)
                & (bruto["DT_REFER"].astype(str) == str(metadata.get("cvm_dt_refer")))
                & (bruto["VERSAO"].astype(str) == str(metadata.get("cvm_versao")))
                & (bruto["ORDEM_EXERC"] == "PENÚLTIMO")
                & (bruto["DT_FIM_EXERC"].astype(str) == saldo)
            ]
        except (OSError, KeyError, TypeError, ValueError, zipfile.BadZipFile):
            return individuais.MOTIVO_ABERTURA_NAO_DEMONSTRADA
        return individuais.abertura(doc.to_dict("records"), modelo, contas_cvm.tabela())

    def _individual_ou_vazio(self, zip_path: Path, tipo: str) -> pd.DataFrame:
        """A DF individual do arquivo; sem o CSV, nenhuma linha (como antes do F4-D14)."""
        try:
            return self.parsear_demonstrativo(
                zip_path, tipo, include_cd_cvm=True, include_versao=True,
                include_periodo=tipo.startswith("DRE"),
            )
        except FileNotFoundError:
            return pd.DataFrame()

    def _dva_do_documento(
        self,
        zip_path: Path,
        cd_cvm: int,
        dt_refer: str | None,
        versao: str | None,
        individual: bool = False,
    ) -> pd.DataFrame:
        """Linhas da DVA consolidada (ou individual, F4-D14) do documento; frame vazio sem a
        DVA (a conta se abstém)."""
        try:
            dva = self.parsear_demonstrativo(
                zip_path, f"DVA_{_escopo(individual)}", include_cd_cvm=True,
                include_versao=True,
            )
            return dva[
                (dva["CD_CVM"] == cd_cvm)
                & (dva["DT_REFER"].astype(str) == str(dt_refer))
                & (dva["VERSAO"].astype(str) == str(versao))
            ]
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            return pd.DataFrame(columns=_OUTPUT_COLS)

    # ------------------------------------------------------------------
    # Cálculo de indicadores históricos
    # ------------------------------------------------------------------

    def calcular_indicadores(
        self, cd_cvm: int, anos: int = 5, modelo: str = "empresa", ano_final: int | None = None,
        *, as_of: datetime | None = None, versao_final: str | None = None,
        dt_refer_final: str | None = None,
    ) -> dict:
        """
        Retorna dict {ano: {indicador: valor}} para os últimos N anos, até `ano_final`
        (padrão: o ano anterior ao dia local de as_of, ou ao corrente na API legada).

        Indicadores: ativo_total, ativo_circulante, passivo_total,
        passivo_circulante, patrimonio_liquido, receita_liquida, ebit,
        lucro_liquido, roe, margem_liquida e, pelo F2A-8, divida_liquida, ebitda, divida_liq_ebitda,
        div_liq_patrimonio, alavancagem_motivos e alavancagem_regime.

        `modelo` é o modelo de demonstração (`contas_cvm.modelo_do_setor`). Cada conta é lida
        pelo par (código, descrição); sem correspondência, o campo fica `None` e o motivo vai
        para `contas_abstidas`. Banco lê o PL, o lucro e os não controladores pelas contas do
        modelo de instituição financeira (F2A-9); receita e margem não têm significado para
        banco e se abstêm com esse motivo. O lucro dos controladores procura os pares de todos
        os modelos, como o F2A-3 fazia pela descrição.
        """
        if ano_final is None:
            if as_of is not None and as_of.utcoffset() is None:
                raise ValueError("as_of exige fuso horário")
            dia = date.today() if as_of is None else as_of.astimezone(ZoneInfo("America/Sao_Paulo")).date()
            ano_final = dia.year - 1
        resultado: dict[int, dict] = {}

        for delta in range(anos):
            ano = ano_final - delta
            zip_path = None
            numeros_lidos = False
            try:
                zip_path = self.baixar_dfp(ano)
                bpa = self.parsear_demonstrativo(zip_path, "BPA_con", include_cd_cvm=True, include_versao=True)
                bpp = self.parsear_demonstrativo(zip_path, "BPP_con", include_cd_cvm=True, include_versao=True)
                dre = self.parsear_demonstrativo(zip_path, "DRE_con", include_cd_cvm=True, include_versao=True)
                numeros_lidos = True

                def _filtrar(df: pd.DataFrame) -> pd.DataFrame:
                    if "CD_CVM" in df.columns:
                        return df[df["CD_CVM"] == cd_cvm]
                    return df.iloc[0:0]

                bpa_emp = _filtrar(bpa)
                bpp_emp = _filtrar(bpp)
                dre_emp = _filtrar(dre)
                # F4-D14 (decisão 55): sem nenhuma linha consolidada da companhia, as
                # individuais candidatam o documento; a prova vem depois da seleção.
                individual = bpa_emp.empty and bpp_emp.empty and dre_emp.empty
                if individual:
                    bpa_emp, bpp_emp, dre_emp = (
                        _filtrar(self._individual_ou_vazio(zip_path, tipo))
                        for tipo in ("BPA_ind", "BPP_ind", "DRE_ind")
                    )

                # Descobre a maior VERSAO do DT_REFER mais recente
                metadata: dict = {}
                df_concat = pd.concat([bpa_emp, bpp_emp, dre_emp], ignore_index=True)
                if dt_refer_final is not None and ano == ano_final:
                    # A DRE fundamentou a seleção. Uma linha do balanço, sozinha,
                    # não confirma que o demonstrativo selecionado ainda é legível.
                    df_concat = dre_emp[dre_emp["DT_REFER"].astype(str) == dt_refer_final]
                if versao_final is not None and ano == ano_final:
                    # BUG-4-15: a versão comprovada no corte, não a maior do ZIP; se ela
                    # sumiu do arquivo (novo download), o exercício se abstém.
                    if "VERSAO" in df_concat.columns:
                        df_concat = df_concat[
                            df_concat["VERSAO"].astype(str) == versao_final
                        ]
                    if df_concat.empty or "VERSAO" not in df_concat.columns:
                        raise ValueError(
                            f"versão {versao_final} comprovada no corte ausente do arquivo"
                        )

                if not df_concat.empty and "DT_REFER" in df_concat.columns:
                    if "VERSAO" in df_concat.columns:
                        # Converte VERSAO para numérico temporariamente para ordenação correta (ex: "10" > "9")
                        df_concat["_VERSAO_NUM"] = pd.to_numeric(df_concat["VERSAO"], errors="coerce").fillna(0)
                        df_concat = df_concat.sort_values(by=["DT_REFER", "_VERSAO_NUM"], ascending=[False, False])
                        df_concat = df_concat.drop(columns=["_VERSAO_NUM"])
                    else:
                        df_concat = df_concat.sort_values(by=["DT_REFER"], ascending=[False])

                    row = df_concat.iloc[0]

                    dt_ref = str(row["DT_REFER"]) if pd.notna(row["DT_REFER"]) else None
                    ver = str(row["VERSAO"]) if "VERSAO" in row and pd.notna(row["VERSAO"]) else None

                    metadata["cvm_dt_refer"] = dt_ref
                    metadata["cvm_versao"] = ver

                    def _filtrar_versao(df: pd.DataFrame) -> pd.DataFrame:
                        if df.empty:
                            return df
                        if dt_ref and "DT_REFER" in df.columns:
                            df = df[df["DT_REFER"].astype(str) == dt_ref]
                        if ver and "VERSAO" in df.columns:
                            df = df[df["VERSAO"].astype(str) == ver]
                        return df

                    bpa_emp = _filtrar_versao(bpa_emp)
                    bpp_emp = _filtrar_versao(bpp_emp)
                    dre_emp = _filtrar_versao(dre_emp)

                if (
                    ano == ano_final
                    and dt_refer_final is None
                    and getattr(self, "por_publicacao", False)
                ):
                    # F4-H01: no recorte, o último período entregue no ano decide; sem os
                    # números da versão vigente, o exercício se abstém em vez de recuar.
                    bloqueio = self._bloqueio_do_periodo(
                        zip_path, cd_cvm, getattr(self, "dia", date.max), "DFP", ano
                    )
                    if bloqueio is not None:
                        raise bloqueio

                prova_individual, motivo_individual = None, None
                if individual and not (bpa_emp.empty and bpp_emp.empty and dre_emp.empty):
                    prova_individual, motivo_individual = _prova_individual(
                        bpa_emp, bpp_emp, dre_emp, metadata.get("cvm_dt_refer")
                    )
                if prova_individual is None:
                    # Sem a prova, a leitura fica como sem o documento: abstém como antes.
                    individual = False
                    if motivo_individual is not None:
                        bpa_emp, bpp_emp, dre_emp = (
                            df.iloc[0:0] for df in (bpa_emp, bpp_emp, dre_emp)
                        )
                        metadata = {}  # nenhum documento usado: sem identidade nem proveniência

                demonstrativos = {"bpa": bpa_emp, "bpp": bpp_emp, "dre": dre_emp}
                valores: dict[str, float | None] = {}
                leituras: dict[str, contas_cvm.Leitura | contas_cvm.Abstencao] = {}
                contas_abstidas: dict[str, str] = {}
                for chave, (campo, demonstrativo) in _CONTAS.items():
                    if modelo == "banco" and chave in _SEM_SIGNIFICADO_PARA_BANCO:
                        valores[chave] = None
                        leituras[chave] = contas_cvm.Abstencao(MOTIVO_SEM_SIGNIFICADO_BANCO)
                        contas_abstidas[chave] = MOTIVO_SEM_SIGNIFICADO_BANCO
                        if chave == "receita_liquida":
                            contas_abstidas["margem_liquida"] = MOTIVO_SEM_SIGNIFICADO_BANCO
                        continue
                    leitura = _ler(demonstrativos[demonstrativo], campo, modelo, individual)
                    leituras[chave] = leitura
                    if isinstance(leitura, contas_cvm.Leitura):
                        valores[chave] = leitura.valor
                        continue
                    valores[chave] = None
                    if leitura.motivo != contas_cvm.MOTIVO_LINHA_AUSENTE:
                        contas_abstidas[chave] = f"{leitura.motivo} ({leitura.detalhe})"
                ativo_total        = valores["ativo_total"]
                ativo_circulante   = valores["ativo_circulante"]
                passivo_total      = valores["passivo_total"]
                passivo_circulante = valores["passivo_circulante"]
                pl                 = valores["patrimonio_liquido"]
                receita            = valores["receita_liquida"]
                ebit               = valores["ebit"]
                lucro              = valores["lucro_liquido"]

                cnpj = next(
                    (str(df["CNPJ_CIA"].iloc[0]) for df in (dre_emp, bpp_emp, bpa_emp)
                     if not df.empty and "CNPJ_CIA" in df.columns),
                    None,
                )
                if prova_individual is not None:
                    lucro_res, pl_res = _lucro_e_pl_do_emissor(
                        dre_emp, bpp_emp, prova_individual["modelo"]
                    )
                else:
                    lucro_res = lucro_controladores_com_reserva(dre_emp, bpp_emp)
                    pl_res = pl_controladores_com_reserva(bpp_emp, dre_emp, modelo)
                lucro_ctrl, pl_ctrl = lucro_res.valor, pl_res.valor
                linhas_399, cc = self._dados_por_acao(zip_path, individual)
                if not linhas_399.empty and cnpj:
                    linhas_399 = linhas_399[
                        (linhas_399["CNPJ_CIA"] == cnpj)
                        & (linhas_399["DT_REFER"].astype(str) == str(metadata.get("cvm_dt_refer")))
                        & (linhas_399["VERSAO"].astype(str) == str(metadata.get("cvm_versao")))
                    ]
                else:
                    linhas_399 = pd.DataFrame()
                composicao, motivo_composicao = composicao_do_documento(
                    cc, cnpj, metadata.get("cvm_dt_refer"), metadata.get("cvm_versao")
                )
                roe_ctrl, motivo_roe = roe_dos_controladores(lucro_ctrl, pl_ctrl)
                if prova_individual is not None and roe_ctrl is not None:
                    # Ficha F4-D01d (D5): o ROE exige a prova também na abertura.
                    abertura = self._abertura_individual(
                        zip_path, cd_cvm, metadata, prova_individual["modelo"],
                        str(dre_emp["DT_INI_EXERC"].iloc[0]),
                    )
                    if abertura is not None:
                        roe_ctrl, motivo_roe = None, abertura
                alavancagem = divida_liquida.medir(
                    modelo=modelo,
                    contas={
                        campo: _ler(
                            demonstrativos[_DEMONSTRATIVO_DA_DIVIDA[campo]],
                            campo, "empresa", individual,
                        )
                        for campo in divida_liquida.CAMPOS_DA_DIVIDA
                    },
                    ebit=leituras["ebit"],
                    depreciacao=_ler(
                        self._dva_do_documento(
                            zip_path, cd_cvm, metadata.get("cvm_dt_refer"),
                            metadata.get("cvm_versao"), individual,
                        ),
                        "depreciacao_amortizacao",
                        "empresa",
                        individual,
                    ),
                    pl=pl,
                )
                if roe_ctrl is None:
                    # F2A-37: o motivo da abstenção do lucro ou do PL é mais preciso que o genérico.
                    motivo_roe = (
                        (lucro_res.motivo if lucro_ctrl is None else None)
                        or (pl_res.motivo if pl_ctrl is None else None)
                        or motivo_roe
                    )

                ind: dict = {
                    "ativo_total":        ativo_total,
                    "ativo_circulante":   ativo_circulante,
                    "passivo_total":      passivo_total,
                    "passivo_circulante": passivo_circulante,
                    "patrimonio_liquido": pl,
                    "receita_liquida":    receita,
                    "ebit":               ebit,
                    "lucro_liquido":      lucro,
                    "roe":                None,
                    "margem_liquida":     None,
                    "cvm_dt_refer":       metadata.get("cvm_dt_refer"),
                    "cvm_versao":         metadata.get("cvm_versao"),
                    "cnpj":               cnpj,
                    "lucro_controladores": lucro_ctrl,
                    "pl_controladores":   pl_ctrl,
                    "reservas_controladores": {
                        campo: r.reserva
                        for campo, r in (
                            ("lucro_controladores", lucro_res), ("pl_controladores", pl_res),
                        )
                        if r.reserva
                    },
                    "roe_motivo":         motivo_roe,
                    "divida_liquida":     alavancagem.divida_liquida,
                    "ebitda":             alavancagem.ebitda,
                    "divida_liq_ebitda":  alavancagem.divida_liq_ebitda,
                    "div_liq_patrimonio": alavancagem.div_liq_patrimonio,
                    "alavancagem_motivos": alavancagem.motivos,
                    "alavancagem_regime": alavancagem.regime,
                    "lpa_divulgado":      lpa_divulgado(linhas_399),
                    "lpa_divulgado_por_especie": lpa_divulgado_por_especie(linhas_399),
                    "lpa_basico_por_classe": lpa_basico_por_classe(linhas_399),
                    "lpa_basico_agregado": lpa_basico_agregado(linhas_399),
                    "lpa_basico_linhas": lpa_basico_linhas(linhas_399),
                    "composicao_capital": composicao,
                    "composicao_motivo":  motivo_composicao,
                    "contas_abstidas":    contas_abstidas,
                    "proveniencia":       self.proveniencia_do_documento(
                        zip_path, ano, cnpj,
                        metadata.get("cvm_dt_refer"), metadata.get("cvm_versao"),
                    ),
                }
                ind["roe"] = roe_ctrl
                if prova_individual is not None:
                    ind["individual"] = prova_individual
                    if isinstance(ind["proveniencia"], dict):
                        ind["proveniencia"] = {
                            **ind["proveniencia"], "perimetro": individuais.PROVENIENCIA
                        }
                elif motivo_individual is not None:
                    ind["individual_motivo"] = motivo_individual

                if receita and receita != 0 and lucro is not None:
                    ind["margem_liquida"] = lucro / receita

                resultado[ano] = ind

            except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
                if isinstance(exc, VigenteSemNumeros):
                    raise
                if dt_refer_final is not None and ano == ano_final:
                    raise OSError(
                        f"DFP comprovada ({dt_refer_final}, versão {versao_final}) indisponível"
                    ) from exc
                # O índice só decide a abstenção do exercício final no recorte PIT; a API
                # legada não o lê e conserva o aviso.
                entregue = False
                if (
                    ano == ano_final
                    and getattr(self, "por_publicacao", False)
                    and not numeros_lidos
                    and zip_path is not None
                ):
                    try:
                        # cada linha do índice é lida sozinha (F4-H01)
                        entregue = any(
                            dt_refer[:4] == str(ano)
                            for dt_refer in self._vigentes_do_arquivo(
                                zip_path, cd_cvm, date.max
                            )
                        )
                    except (
                        OSError, RuntimeError, NotImplementedError, StopIteration,
                        KeyError, TypeError, ValueError, zipfile.BadZipFile,
                    ):
                        pass
                if entregue:
                    raise VigenteSemNumeros(
                        f"documento vigente em D sem números legíveis para indicadores do ano {ano}"
                    ) from exc
                logger.warning("Erro ao calcular indicadores cd_cvm=%d ano=%d: %s", cd_cvm, ano, exc)

        return resultado

    # ------------------------------------------------------------------
    # Série de cinco anos e TTM (F2A-7)
    # ------------------------------------------------------------------

    def composicao_mais_recente(self, cnpj: str, as_of: datetime, ano_dfp: int) -> dict:
        """Última referência/versão ITR ou DFP entregue até o corte (Gordon1.1).

        Data de entrega sem hora entra após o fim do dia de Brasília. A seleção
        usa o índice de entregas, antes de ler a composição; falta na última
        entrega elegível não permite voltar silenciosamente a documento antigo.
        """
        from zoneinfo import ZoneInfo

        if as_of.tzinfo is None or as_of.utcoffset() is None:
            return {"abstencao": "as_of exige fuso horário"}
        dia = as_of.astimezone(ZoneInfo("America/Sao_Paulo")).date()
        candidatos = []
        for ano in range(ano_dfp, dia.year + 1):
            for documento, baixar, url in (
                ("DFP", self.baixar_dfp, _DFP_URL),
                ("ITR", self.baixar_itr, _ITR_URL),
            ):
                try:
                    caminho = baixar(ano)
                    arquivo = self._registrar_arquivo(
                        caminho, url.format(ano=ano), documento, str(ano)
                    )
                    if (
                        not getattr(self, "por_publicacao", False)
                        and datetime.fromisoformat(arquivo.data_coleta) > as_of
                    ):  # decisão 40: numa data passada, a entrega decide, não a coleta
                        return {
                            "abstencao": "composição recente com coleta posterior ao as_of"
                        }
                    for linha in self._entregas(caminho):
                        if linha.get("CNPJ_CIA") != cnpj:
                            continue
                        referencia = date.fromisoformat(linha["DT_REFER"])
                        entrega = proveniencia.entrega_no_indice(
                            [linha],
                            {k: linha[k] for k in ("CNPJ_CIA", "DT_REFER", "VERSAO")},
                        )
                        if (
                            entrega is None
                            or date.fromisoformat(entrega) >= dia
                            or referencia >= dia
                        ):
                            continue
                        candidatos.append(
                            (
                                referencia,
                                int(linha["VERSAO"]),
                                caminho,
                                arquivo.do_documento(
                                    referencia.isoformat(),
                                    linha["VERSAO"],
                                    entrega,
                                    proveniencia.MOTIVO_DOCUMENTO_FORA_DO_INDICE,
                                ),
                            )
                        )
                except OSError as erro:
                    # 404 atesta ausência do arquivo anual, não falha de consulta.
                    if (
                        getattr(getattr(erro, "response", None), "status_code", None)
                        == 404
                    ):
                        continue
                    return {
                        "abstencao": "não foi possível conferir a composição mais recente"
                    }
                except (
                    StopIteration,
                    KeyError,
                    TypeError,
                    ValueError,
                    zipfile.BadZipFile,
                ):
                    return {"abstencao": "índice da composição mais recente inválido"}
        if not candidatos:
            return {"abstencao": "composição recente sem documento elegível"}
        referencia, versao, caminho, prov = max(candidatos, key=lambda x: (x[0], x[1]))
        try:
            cc = self._read_raw(caminho, "composicao_capital")
            composicao, motivo = composicao_do_documento(
                cc, cnpj, referencia.isoformat(), str(versao)
            )
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            composicao, motivo = None, "composição recente indisponível"
        if composicao is None:
            return {"abstencao": motivo, "proveniencia": prov.para_dict()}
        return {
            "composicao": composicao,
            "escala": self._escala_da_composicao(
                caminho, cnpj, referencia.isoformat(), str(versao), composicao
            ),
            "proveniencia": prov.para_dict(),
        }

    def _escala_da_composicao(
        self,
        caminho: Path,
        cnpj: str,
        dt_refer: str,
        versao: str,
        composicao: Composicao,
    ) -> str | None:
        """Escala da quantidade de ações do documento recente (ficha por-ação 1.1; F2B-54).

        Pela regra da DFP (`acoes_cvm.inferir_escala`): lucro dos controladores do mesmo
        documento e período, com as reservas da D20 (`lucro_controladores_com_reserva`, com
        o BPP do mesmo documento), ÷ ações, contra o LPA divulgado. O período é o acumulado
        do exercício (menor `DT_INI_EXERC`) da linha "ÚLTIMO". `None` quando indeterminada.
        """

        def do_documento(tipo: str) -> pd.DataFrame:
            df = self._read_raw(caminho, tipo)
            if not {"CD_CONTA", "DS_CONTA", "VL_CONTA"}.issubset(df.columns):
                raise ValueError("demonstração sem colunas do contrato da escala")
            df = df[
                (df["CNPJ_CIA"] == cnpj)
                & (df["DT_REFER"].astype(str) == dt_refer)
                & (df["VERSAO"].astype(str) == versao)
            ]
            if "ORDEM_EXERC" in df.columns:
                df = df[df["ORDEM_EXERC"] == "ÚLTIMO"]
            return df.assign(VL_CONTA=pd.to_numeric(df["VL_CONTA"], errors="coerce"))

        def em_reais(df: pd.DataFrame) -> pd.DataFrame:
            if "ESCALA_MOEDA" not in df.columns:
                return df
            mil = df["ESCALA_MOEDA"].astype(str).str.upper() == "MIL"
            return df.assign(VL_CONTA=df["VL_CONTA"].where(~mil, df["VL_CONTA"] * 1000))

        try:
            dre = do_documento("DRE_con")
            if "DT_INI_EXERC" in dre.columns and not dre.empty:
                dre = dre[dre["DT_INI_EXERC"] == dre["DT_INI_EXERC"].min()]
            try:
                bpp = em_reais(do_documento("BPP_con"))
            except (OSError, KeyError, ValueError, zipfile.BadZipFile):
                bpp = pd.DataFrame(columns=["CD_CONTA", "DS_CONTA", "VL_CONTA"])
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            return None
        e_lpa = dre["CD_CONTA"].astype(str).str.startswith("3.99")
        divulgado = lpa_divulgado(dre[e_lpa])
        leitura_lucro = lucro_controladores_com_reserva(em_reais(dre[~e_lpa]), bpp)
        if leitura_lucro.reserva and bpp.empty:
            return None
        inferida = acoes_cvm.inferir_escala(
            leitura_lucro.valor, composicao.total, divulgado["valor"] if divulgado else None
        )
        return None if inferida is None else inferida[0].name

    def gordon_do_documento(self, cd_cvm: int, ind: dict, as_of: datetime) -> dict:
        """DVA anual e PL inicial do mesmo documento, com disponibilidade explícita.

        Não certifica eventos entre a DFP e o preço; essa evidência chega separada
        na fronteira de mercado. Ausência de prova não vira dado positivo.
        """
        from zoneinfo import ZoneInfo

        try:
            if as_of.tzinfo is None or as_of.utcoffset() is None:
                return {"abstencao": "as_of exige fuso horário"}
            dia = as_of.astimezone(ZoneInfo("America/Sao_Paulo")).date()
            referencia = date.fromisoformat(ind["cvm_dt_refer"])
            versao = ind["cvm_versao"]
            caminho = self.baixar_dfp(referencia.year)
            prov = self.proveniencia_do_documento(
                caminho, referencia.year, ind["cnpj"], referencia.isoformat(), versao
            )
            if (
                prov is None
                or prov.get("data_entrega") is None
                or date.fromisoformat(prov["data_entrega"]) >= dia
                # decisão 40: numa data passada, a entrega basta; a coleta não é critério
                or (
                    not getattr(self, "por_publicacao", False)
                    and datetime.fromisoformat(prov["data_coleta"]) > as_of
                )
            ):
                return {"abstencao": "disponibilidade histórica da DFP não demonstrada"}

            def linhas(tipo: str, ordem: str) -> pd.DataFrame:
                bruto = self._read_raw(caminho, tipo)
                doc = bruto[
                    (pd.to_numeric(bruto["CD_CVM"], errors="coerce") == cd_cvm)
                    & (bruto["DT_REFER"].astype(str) == referencia.isoformat())
                    & (pd.to_numeric(bruto["VERSAO"], errors="coerce") == float(versao))
                    & (bruto["ORDEM_EXERC"] == ordem)
                ].copy()
                if not doc.empty:
                    doc["VL_CONTA"] = pd.to_numeric(doc["VL_CONTA"], errors="coerce")
                    if (
                        "ESCALA_MOEDA" not in doc
                        or not doc["ESCALA_MOEDA"]
                        .isin(["REAL", "MIL", "UNIDADE"])
                        .all()
                    ):
                        raise ValueError("escala monetária da DFP indeterminada")
                    doc.loc[doc["ESCALA_MOEDA"] == "MIL", "VL_CONTA"] *= 1000
                return doc

            # F4-D14: na exceção individual provada, as DFs individuais do mesmo documento.
            individual = bool(ind.get("individual"))
            escopo = _escopo(individual)
            dre = linhas(f"DRE_{escopo}", "ÚLTIMO")
            bpp = linhas(f"BPP_{escopo}", "ÚLTIMO")
            dva = linhas(f"DVA_{escopo}", "ÚLTIMO")
            if dre.empty or bpp.empty or dva.empty:
                rotulo = "individual" if individual else "consolidada"
                return {"abstencao": f"DFP anual sem DRE, BPP ou DVA {rotulo}"}
            # F2B-32: o modelo banco lê as contas do próprio modelo (ficha bancos 1.1, §2);
            # o escopo de cada lente fica com o motor e a fronteira (`gordon_cvm.entradas`).
            modelo = _modelo_do_bpp(bpp, individual)
            if modelo is None:
                return {"abstencao": MOTIVO_MODELO_DO_BPP}
            janelas = set(
                zip(dre["DT_INI_EXERC"].astype(str), dre["DT_FIM_EXERC"].astype(str))
            )
            janelas_dva = set(
                zip(dva["DT_INI_EXERC"].astype(str), dva["DT_FIM_EXERC"].astype(str))
            )
            if len(janelas) != 1 or janelas_dva != janelas:
                return {"abstencao": "DRE e DVA com janelas incompatíveis"}
            inicio_texto, fim_texto = next(iter(janelas))
            inicio, fim = (
                date.fromisoformat(inicio_texto),
                date.fromisoformat(fim_texto),
            )
            if fim != referencia:
                return {"abstencao": "fim do exercício difere da referência da DFP"}
            saldo_inicial = (inicio - timedelta(days=1)).isoformat()

            def da_abertura(tipo: str) -> pd.DataFrame:
                doc = linhas(tipo, "PENÚLTIMO")
                return doc[doc["DT_FIM_EXERC"].astype(str) == saldo_inicial]

            inicial = da_abertura(f"BPP_{escopo}")
            if inicial.empty:
                return {"abstencao": "PL inicial ausente do comparativo da mesma DFP"}
            if individual:
                # D5: ausência de controladas provada também na abertura.
                motivo = individuais.abertura(
                    da_abertura("BPA_ind").to_dict("records"), modelo, contas_cvm.tabela()
                )
                if motivo is not None:
                    return {"abstencao": motivo}
                lucro, pl_inicial = _lucro_e_pl_do_emissor(dre, inicial, modelo)
            else:
                lucro = lucro_controladores_com_reserva(dre, bpp)
                pl_inicial = controladores.pl_dos_controladores(
                    _ler(inicial, "pl_total", modelo),
                    _ler(inicial, "pl_nao_controladores", modelo),
                    _ler(da_abertura("DRE_con"), "lucro_nao_controladores", modelo),
                )
            total = gordon_cvm.proventos_da_dva(
                _ler(dva, "dividendos", modelo, individual),
                _ler(dva, "jcp", modelo, individual),
                _ler(dva, "dva_nao_controladores", modelo, individual),
                _ler(dre, "lucro_nao_controladores", modelo, individual),
                _ler(bpp, "pl_nao_controladores", modelo, individual),
            )
            if isinstance(total, gordon_cvm.Abstencao):
                return {"abstencao": total.motivo}
            mencao_extraordinaria = (
                dva["DS_CONTA"]
                .astype(str)
                .str.contains("extraordin", case=False, na=False)
            )
            if not dva.loc[mencao_extraordinaria, "VL_CONTA"].map(math.isfinite).all():
                return {"abstencao": "distribuição extraordinária com valor inválido"}
            extraordinario = mencao_extraordinaria & (dva["VL_CONTA"] != 0)
            # A ficha §1 aceita a DVA anual como aproximação do fluxo recorrente.
            # Isto é hipótese do modelo, não certificado de ausência de eventos.
            # A guarda §3 exclui evento extraordinário ou estrutural identificado.
            anual = (
                inicio.day == 1
                and fim.day == calendar.monthrange(fim.year, fim.month)[1]
                and (fim.year - inicio.year) * 12 + fim.month - inicio.month == 11
            )
            mudanca_estrutural = ind.get("mudanca_estrutural_sem_reconciliacao") is True
            return {
                "modelo": modelo,
                "documento": "DFP",
                "inicio": inicio_texto,
                "fim": fim_texto,
                "data_entrega": prov["data_entrega"],
                "versao": str(versao),
                "cnpj": ind["cnpj"],
                "lucro_controladores": lucro.valor,
                "pl_inicial_controladores": pl_inicial.valor,
                "proventos_controladores": total,
                "hipotese_dva_anual": anual,
                "distribuicao_extraordinaria_identificada": bool(extraordinario.any()),
                "mudanca_estrutural_sem_reconciliacao": mudanca_estrutural,
                "fundamento_fluxo": "hipótese de DVA anual como aproximação do fluxo recorrente (ficha Gordon1.1, §1)",
                "proveniencia": prov,
            }
        except (KeyError, ValueError, TypeError, OSError, zipfile.BadZipFile) as erro:
            return {"abstencao": f"DFP anual do Gordon indisponível: {erro}"}

    def modelo_do_documento(self, cd_cvm: int, ind: dict) -> str | None:
        """Modelo de demonstração pelo BPP consolidado do documento de `ind` (F2B-31, F2B-4).

        "banco" com o PL no par do modelo de instituição financeira; com o par do modelo
        empresa, "seguradora" se alguma conta do BPP descreve provisões técnicas, contratos
        de seguro/resseguro ou a atividade seguradora (decisão do Marcos de 25/10/2026), e
        "empresa" sem elas (holdings inclusive). `None` sem o BPP do documento, sem nenhum
        dos dois pares ou com os dois (conflito). Não é o rótulo do setor. Na exceção individual
        provada (F4-D14), o BPP individual do mesmo documento, pelos pares da ficha.
        """
        individual = bool(ind.get("individual"))
        try:
            referencia = date.fromisoformat(ind["cvm_dt_refer"])
            bruto = self._read_raw(
                self.baixar_dfp(referencia.year), f"BPP_{_escopo(individual)}"
            )
            bpp = bruto[
                (pd.to_numeric(bruto["CD_CVM"], errors="coerce") == cd_cvm)
                & (bruto["DT_REFER"].astype(str) == referencia.isoformat())
                & (pd.to_numeric(bruto["VERSAO"], errors="coerce") == float(ind["cvm_versao"]))
                & (bruto["ORDEM_EXERC"] == "ÚLTIMO")
            ].copy()
        except (KeyError, ValueError, TypeError, OSError, zipfile.BadZipFile):
            return None
        if bpp.empty:
            return None
        bpp["VL_CONTA"] = pd.to_numeric(bpp["VL_CONTA"], errors="coerce")
        modelo = _modelo_do_bpp(bpp, individual)
        if modelo != "empresa":
            return modelo
        descricoes = bpp["DS_CONTA"].map(contas_cvm.normalizar_descricao)
        if descricoes.str.contains(_CONTAS_DE_SEGURADORA).any():
            return "seguradora"
        return "empresa"

    def proventos_do_documento(
        self,
        zip_path: Path,
        cd_cvm: int,
        dt_refer: str | None,
        versao: str | None,
        modelo: str = "empresa",
        individual: bool = False,
    ) -> dict:
        """Dividendos e JCP declarados na DVA consolidada do documento, pela tabela de contas
        (a DVA individual na exceção provada, F4-D14).

        Por competência (`series_cvm.COMPETENCIA`). Sem a linha ou a DVA, o campo fica `None`
        e o motivo vai para `proventos_motivos`.
        """
        try:
            dva = self.parsear_demonstrativo(
                zip_path, f"DVA_{_escopo(individual)}", include_cd_cvm=True,
                include_versao=True,
            )
            dva = dva[
                (dva["CD_CVM"] == cd_cvm)
                & (dva["DT_REFER"].astype(str) == str(dt_refer))
                & (dva["VERSAO"].astype(str) == str(versao))
            ]
        except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
            motivo = f"DVA indisponível ({exc})"
            return {"dividendos": None, "jcp": None,
                    "proventos_motivos": {"dividendos": motivo, "jcp": motivo}}
        if dva.empty:
            motivo = "DVA indisponível no documento"
            return {"dividendos": None, "jcp": None,
                    "proventos_motivos": {"dividendos": motivo, "jcp": motivo}}
        saida: dict = {"proventos_motivos": {}}
        for campo in ("dividendos", "jcp"):
            leitura = _ler(dva, campo, modelo, individual)
            if isinstance(leitura, contas_cvm.Leitura):
                saida[campo] = leitura.valor
            else:
                saida[campo] = None
                saida["proventos_motivos"][campo] = f"{leitura.motivo} {leitura.detalhe}".strip()
        return saida

    def exercicio_anual_mais_recente(self, cd_cvm: int, referencia: date) -> int:
        """Inclui exercício não civil encerrado com DFP entregue antes da referência.

        Sem índice de entregas, a série anual se abstém por falta de prova. Só o ano: sem
        exercício do ano comprovado, o anterior (as datas passadas leem pelo recorte, F3-3d) ou,
        enquanto a DFP dele não foi entregue, o de dois anos antes (`_dfp_da_espera`).
        """
        arquivo = self._dfp_do_ano(referencia.year)
        if arquivo is None:
            return self._ano_da_espera(cd_cvm, referencia)
        try:
            self._entregas(arquivo)
        except StopIteration as exc:
            raise OSError("DFP sem índice de entregas") from exc
        if not any(
            dt_refer[:4] == str(referencia.year)
            for dt_refer in self._vigentes_do_arquivo(arquivo, cd_cvm, referencia)
        ):
            # sem entrega da companhia no ano: o arquivo de outras não decide o exercício
            return self._ano_da_espera(cd_cvm, referencia)
        # F4-H01: o último período entregue sem números bloqueia; não recua ao anterior
        bloqueio = self._bloqueio_do_periodo(
            arquivo, cd_cvm, referencia, "DFP", referencia.year
        )
        if bloqueio is not None:
            raise bloqueio
        achado = self._versao_comprovada(arquivo, cd_cvm, referencia, referencia.year)
        return achado[0] if achado else referencia.year - 1

    def exercicio_e_versao_mais_recente(
        self, cd_cvm: int, referencia: date
    ) -> tuple[int, str]:
        """Exercício e versão para consumidores da interface anterior."""
        ano, versao, _ = self.documento_anual_mais_recente(cd_cvm, referencia)
        return ano, versao

    def documento_anual_mais_recente(
        self, cd_cvm: int, referencia: date
    ) -> tuple[int, str, str]:
        """Exercício, versão e DT_REFER da DFP comprovada no corte diário.

        Considera entregas com `DT_RECEB < referencia`. Sem documento anual comprovado
        no ano corrente, tenta o anterior. Se a DFP dele ainda não foi entregue, vale a
        última comprovada, dentro do prazo (`_dfp_da_espera`). Sem prova, a leitura se abstém.
        """
        arquivo = self._dfp_do_ano(referencia.year)
        if arquivo is not None:
            achado = self._versao_comprovada(
                arquivo, cd_cvm, referencia, referencia.year
            )
            if achado is not None:
                return achado
        anterior = referencia.year - 1
        achado = self._versao_comprovada(
            self.baixar_dfp(anterior), cd_cvm, referencia, anterior
        )
        if achado is None and not (
            arquivo is not None
            and any(
                dt_refer[:4] == str(referencia.year)
                for dt_refer in self._vigentes_do_arquivo(arquivo, cd_cvm, referencia)
            )
        ):
            achado = self._dfp_da_espera(cd_cvm, referencia)
        if achado is None:
            raise ValueError(
                f"DFP do exercício anterior ({anterior}) sem versão entregue antes do corte"
            )
        return achado

    def _ano_da_espera(self, cd_cvm: int, referencia: date) -> int:
        achado = self._dfp_da_espera(cd_cvm, referencia)
        return achado[0] if achado is not None else referencia.year - 1

    def _dfp_da_espera(self, cd_cvm: int, referencia: date) -> tuple[int, str, str] | None:
        """A DFP de dois anos antes, enquanto a do ano anterior não foi entregue.

        Decisão do Marcos de 27/12/2026, no lugar da abstenção sazonal da DD-101. Vale até 15
        meses depois do encerramento, o limite que Gordon e Bancos já aplicam: para o exercício
        civil, 31/03, o último dia do prazo da DFP. Um documento entregue no ano anterior, mesmo
        sem números legíveis (F4-H01), ou um arquivo sem índice de entregas impedem o recuo.
        """
        anterior = referencia.year - 1
        if referencia > _mais_meses(date(anterior - 1, 12, 31), MESES_DA_DFP):
            return None  # nenhum encerramento de dois anos antes ainda está no prazo
        arquivo = self._dfp_do_ano(anterior)
        if arquivo is None:
            return None
        antigo = self._dfp_do_ano(anterior - 1)
        if antigo is None:
            return None
        try:
            entregas = self._entregas(arquivo)
        except StopIteration:
            return None
        # o documento entregue sem números não traz o CNPJ nas demonstrações dele: vale o antigo
        cnpjs = self._cnpjs_da_companhia(arquivo, cd_cvm) | self._cnpjs_da_companhia(antigo, cd_cvm)
        if any(
            dt_refer[:4] == str(anterior)
            for dt_refer in versoes_vigentes(entregas, cd_cvm, referencia, cnpjs)
        ):
            return None
        achado = self._versao_comprovada(antigo, cd_cvm, referencia, anterior - 1)
        if achado is None or referencia > _mais_meses(date.fromisoformat(achado[2]), MESES_DA_DFP):
            return None
        return achado

    def _dfp_do_ano(self, ano: int) -> Path | None:
        """O ZIP anual da DFP; `None` só quando a fonte atesta a ausência (404)."""
        try:
            return self.baixar_dfp(ano)
        except OSError as exc:
            if getattr(getattr(exc, "response", None), "status_code", None) == 404:
                return None
            raise

    def _versao_comprovada(
        self, arquivo: Path, cd_cvm: int, referencia: date, ano: int
    ) -> tuple[int, str, str] | None:
        """A referência mais recente e sua maior versão entregue antes do corte.

        Sem nenhuma linha da DRE consolidada da companhia no arquivo, a DRE individual
        candidata o documento; a exceção individual é provada na leitura (F4-D14).
        """
        try:
            entregas = self._entregas(arquivo)
        except StopIteration as exc:
            raise OSError("DFP sem índice de entregas") from exc
        da_companhia = self._dre_da_companhia(arquivo, cd_cvm, "DRE_con")
        if da_companhia.empty:
            da_companhia = self._dre_da_companhia(arquivo, cd_cvm, "DRE_ind")
        comprovadas: list[tuple[str, int, str]] = []
        for _, linha in da_companhia.iterrows():
            inicio = date.fromisoformat(str(linha["DT_INI_EXERC"]))
            fim = date.fromisoformat(str(linha["DT_FIM_EXERC"]))
            if (
                fim.year != ano
                or fim > referencia
                or series_cvm._meses(inicio, fim) != 12
            ):
                continue
            entrega = proveniencia.entrega_no_indice(
                entregas,
                {chave: str(linha[chave]) for chave in ("CNPJ_CIA", "DT_REFER", "VERSAO")},
            )
            if entrega is None:
                continue
            try:
                recebida = date.fromisoformat(entrega)
            except ValueError:
                continue
            if recebida < referencia:
                versao = str(linha["VERSAO"])
                comprovadas.append((str(linha["DT_REFER"]), int(float(versao)), versao))
        if comprovadas:
            dt_refer, _, versao = max(comprovadas)
            return date.fromisoformat(dt_refer).year, versao, dt_refer
        return None

    def _vigentes_do_arquivo(
        self, arquivo: Path, cd_cvm: int, referencia: date
    ) -> dict[str, tuple[str, str]]:
        """`versoes_vigentes` do índice do arquivo, só de períodos encerrados até a referência."""
        try:
            entregas = self._entregas(arquivo)
        except StopIteration:
            return {}
        cnpjs: frozenset[str] = frozenset()
        if any(
            str(linha.get("CD_CVM") or "").strip().lower() in ("", "nan") for linha in entregas
        ):
            cnpjs = self._cnpjs_da_companhia(arquivo, cd_cvm)
        return {
            dt_refer: identidade
            for dt_refer, identidade in versoes_vigentes(
                entregas, cd_cvm, referencia, cnpjs
            ).items()
            if date.fromisoformat(dt_refer) <= referencia
        }

    def _cnpjs_da_companhia(self, arquivo: Path, cd_cvm: int) -> frozenset[str]:
        """CNPJs da companhia nas DREs do arquivo, para o índice sem `CD_CVM`."""
        cnpjs: set[str] = set()
        for tipo in ("DRE_con", "DRE_ind"):
            try:
                dre = self._dre_da_companhia(arquivo, cd_cvm, tipo)
            except (OSError, KeyError, ValueError, StopIteration, zipfile.BadZipFile):
                continue
            if "CNPJ_CIA" in dre.columns:
                cnpjs.update(str(c).strip() for c in dre["CNPJ_CIA"])
        return frozenset(cnpjs)

    def _periodos_com_numeros(self, arquivo: Path, cd_cvm: int) -> set[tuple[str, str]]:
        """`(DT_REFER, VERSAO)` com linhas na DRE consolidada ou na individual da companhia.

        As duas DREs somam: um período só com a individual tem números. DRE ilegível não prova
        nenhum período.
        """
        periodos = set()
        for tipo in ("DRE_con", "DRE_ind"):
            try:
                dre = self._dre_da_companhia(arquivo, cd_cvm, tipo)
            except (OSError, KeyError, ValueError, StopIteration, zipfile.BadZipFile):
                continue
            for dt_refer, versao in zip(
                dre.get("DT_REFER", []), dre.get("VERSAO", []), strict=False
            ):
                try:
                    periodos.add((str(dt_refer)[:10], str(int(float(versao)))))
                except (TypeError, ValueError, OverflowError):
                    continue
        return periodos

    def _bloqueio_do_periodo(
        self, arquivo: Path, cd_cvm: int, referencia: date, documento: str, ano: int
    ) -> VigenteSemNumeros | None:
        """O último período do ano entregue antes do corte, se a versão vigente não tem números."""
        vigentes = {
            dt_refer: identidade
            for dt_refer, identidade in self._vigentes_do_arquivo(
                arquivo, cd_cvm, referencia
            ).items()
            if dt_refer[:4] == str(ano)
        }
        if not vigentes:
            return None
        ultimo = max(vigentes)
        versao = vigentes[ultimo][1]
        if (ultimo, versao) in self._periodos_com_numeros(arquivo, cd_cvm):
            return None
        return VigenteSemNumeros(
            f"{documento} vigente em D sem números legíveis ({ultimo}, versão {versao})"
        )

    def _dre_da_companhia(self, arquivo: Path, cd_cvm: int, tipo: str) -> pd.DataFrame:
        """Linhas da DRE do tipo para a companhia; o arquivo sem a DRE individual não tem nenhuma."""
        try:
            dre = self.parsear_demonstrativo(
                arquivo, tipo, include_cd_cvm=True, include_versao=True, include_periodo=True
            )
        except FileNotFoundError:
            if tipo == "DRE_con":
                raise
            return pd.DataFrame()
        return dre[dre["CD_CVM"] == cd_cvm]

    def pl_inicial_do_documento(
        self,
        zip_path: Path,
        cd_cvm: int,
        dt_refer: str,
        versao: str,
        inicio: str,
        modelo: str,
        individual: dict | None = None,
    ) -> dict:
        """PL de abertura no comparativo da mesma DFP, sem exigir a DVA.

        Na exceção individual (`individual`, a prova do fechamento, F4-D14), o BPP individual
        do comparativo, com a ausência de controladas provada também na abertura (D5).
        """
        escopo = _escopo(bool(individual))
        try:
            data_saldo = (date.fromisoformat(inicio) - timedelta(days=1)).isoformat()

            def comparativo(tipo: str) -> pd.DataFrame:
                bruto = self._read_raw(zip_path, tipo)
                doc = bruto[
                    (pd.to_numeric(bruto["CD_CVM"], errors="coerce") == cd_cvm)
                    & (bruto["DT_REFER"].astype(str) == str(dt_refer))
                    & (pd.to_numeric(bruto["VERSAO"], errors="coerce") == float(versao))
                    & (bruto["ORDEM_EXERC"] == "PENÚLTIMO")
                    & (bruto["DT_FIM_EXERC"].astype(str) == data_saldo)
                ].copy()
                if not doc.empty:
                    if not doc["ESCALA_MOEDA"].isin(["REAL", "MIL", "UNIDADE"]).all():
                        raise ValueError(
                            "escala monetária do comparativo indeterminada"
                        )
                    doc["VL_CONTA"] = pd.to_numeric(doc["VL_CONTA"], errors="coerce")
                    doc.loc[doc["ESCALA_MOEDA"] == "MIL", "VL_CONTA"] *= 1000
                return doc

            bpp = comparativo(f"BPP_{escopo}")
            if bpp.empty:
                return {
                    "valor": None,
                    "motivo": "PL inicial ausente do comparativo da mesma DFP",
                }
            if individual:
                motivo = individuais.abertura(
                    comparativo("BPA_ind").to_dict("records"),
                    individual["modelo"],
                    contas_cvm.tabela(),
                )
                if motivo is not None:
                    return {"valor": None, "motivo": motivo}
                leitura = controladores.do_emissor(
                    _ler(bpp, "pl_total", individual["modelo"], True), "PL"
                )
            else:
                dre = comparativo("DRE_con")
                leitura = controladores.pl_dos_controladores(
                    _ler(bpp, "pl_total", modelo),
                    _ler(bpp, "pl_nao_controladores", modelo),
                    _ler(dre, "lucro_nao_controladores", modelo),
                )
            return {
                "valor": leitura.valor,
                "motivo": leitura.motivo,
                "proveniencia": {
                    "arquivo": zip_path.name,
                    "demonstrativo": f"BPP_{escopo} PENÚLTIMO",
                    "data_saldo": data_saldo,
                    "referencia": str(dt_refer),
                    "versao": str(versao),
                    "modelo": modelo,
                    "reserva": leitura.reserva,
                },
            }
        except (OSError, KeyError, ValueError, TypeError, zipfile.BadZipFile) as erro:
            return {"valor": None, "motivo": f"PL inicial não demonstrado: {erro}"}

    def indicadores_da_serie(
        self,
        cd_cvm: int,
        ano_final: int,
        modelo: str = "empresa",
        *,
        versao_final: str | None = None,
        dt_refer_final: str | None = None,
    ) -> dict[int, dict]:
        """`calcular_indicadores` dos cinco exercícios até `ano_final`, com os proventos da DVA.

        `versao_final` e `dt_refer_final` restringem o último exercício à DFP comprovada.
        """
        extra = {} if versao_final is None else {"versao_final": versao_final}
        if dt_refer_final is not None:
            extra["dt_refer_final"] = dt_refer_final
        indicadores = self.calcular_indicadores(
            cd_cvm,
            anos=series_cvm.MAX_EXERCICIOS,
            modelo=modelo,
            ano_final=ano_final,
            **extra,
        )
        for ano, ind in indicadores.items():
            individual = ind.get("individual")
            escopo = _escopo(bool(individual))
            try:
                dre_periodo = self.parsear_demonstrativo(self.baixar_dfp(ano), f"DRE_{escopo}", include_cd_cvm=True, include_versao=True, include_periodo=True)
                if {"CD_CVM", "DT_REFER", "VERSAO", "DT_INI_EXERC", "DT_FIM_EXERC"}.issubset(dre_periodo.columns):
                    doc = dre_periodo[(dre_periodo["CD_CVM"] == cd_cvm) & (dre_periodo["DT_REFER"].astype(str) == str(ind.get("cvm_dt_refer"))) & (dre_periodo["VERSAO"].astype(str) == str(ind.get("cvm_versao")))]
                    janelas = set(zip(doc["DT_INI_EXERC"].astype(str), doc["DT_FIM_EXERC"].astype(str), strict=True))
                    if len(janelas) == 1:
                        ind["inicio"], ind["fim"] = next(iter(janelas))
                        bpp = self.parsear_demonstrativo(
                            self.baixar_dfp(ano), f"BPP_{escopo}",
                            include_cd_cvm=True, include_versao=True,
                        )
                        bpp = bpp[
                            (bpp["CD_CVM"] == cd_cvm)
                            & (bpp["DT_REFER"].astype(str) == str(ind.get("cvm_dt_refer")))
                            & (bpp["VERSAO"].astype(str) == str(ind.get("cvm_versao")))
                        ]
                        prova = self._prova_comparabilidade(
                            doc, bpp, modelo, self.baixar_dfp(ano).name,
                            str(ind.get("cvm_dt_refer")), str(ind.get("cvm_versao")),
                            individual=bool(individual),
                        )
                        if prova:
                            ind.update(
                                perimetro=prova["perimetro"],
                                evidencia_comparabilidade=prova["evidencia_comparabilidade"],
                                aviso_comparabilidade=prova["aviso"],
                            )
            except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
                ind["janela_motivo"] = f"janela anual indisponível: {exc}"
            if (
                ind.get("composicao_capital") is None
                and ind.get("composicao_motivo") == MOTIVO_SEM_COMPOSICAO
                and acoes_fre.PRIMEIRO_EXERCICIO <= ano <= acoes_fre.ULTIMO_EXERCICIO
                and ind.get("cnpj")
            ):
                # F4-D12c (ficha F4-D01c, item 1): só sem Composição do Capital na DFP; a
                # composição presente, inválida ou de outro documento mantém a guarda própria
                fre = self.fre_do_cnpj(str(ind["cnpj"]))
                if fre is not None:
                    ind["fre"] = fre
            try:
                abertura = self.pl_inicial_do_documento(
                    self.baixar_dfp(ano),
                    cd_cvm,
                    ind.get("cvm_dt_refer"),
                    ind.get("cvm_versao"),
                    ind.get("inicio"),
                    modelo,
                    individual,
                )
            except (OSError, KeyError, ValueError, zipfile.BadZipFile) as erro:
                abertura = {"valor": None, "motivo": f"PL inicial indisponível: {erro}"}
            ind["modelo"] = modelo
            ind["pl_inicial_controladores"] = abertura["valor"]
            ind["pl_inicial_proveniencia"] = abertura.get("proveniencia")
            ind["pl_inicial_motivo"] = abertura.get("motivo")
            try:
                proventos = self.proventos_do_documento(
                    self.baixar_dfp(ano), cd_cvm,
                    ind.get("cvm_dt_refer"), ind.get("cvm_versao"), modelo,
                    bool(individual),
                )
            except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
                proventos = {
                    "dividendos": None,
                    "jcp": None,
                    "proventos_motivos": {
                        campo: f"DVA indisponível: {exc}" for campo in ("dividendos", "jcp")
                    },
                }
            ind.update(proventos)
        return indicadores

    @staticmethod
    def _prova_comparabilidade(
        dre: pd.DataFrame, bpp: pd.DataFrame, modelo: str,
        arquivo: str, referencia: str, versao: str, *, individual: bool = False,
    ) -> dict[str, str]:
        """Critério aprovado em09/11: identidade, modelo BPP e reservas D20 válidas.

        A contiguidade é conferida pelo consumidor. Não detecta reorganizações. Na exceção
        individual (F4-D14), lucro e PL do próprio emissor e o perímetro individual.
        """
        if dre.empty or bpp.empty or any("CNPJ_CIA" not in d for d in (dre, bpp)):
            return {}
        identidades = [
            {re.sub(r"\D", "", str(c)) for c in d["CNPJ_CIA"]}
            for d in (dre, bpp)
        ]
        if identidades[0] != identidades[1] or len(identidades[0]) != 1:
            return {}
        cnpj = next(iter(identidades[0]))
        if len(cnpj) != 14:
            return {}
        modelos = {
            m for m in ("empresa", "banco")
            if isinstance(_ler(bpp, "pl_total", m, individual), contas_cvm.Leitura)
        }
        if modelos != {modelo} or (
            modelo == "empresa"
            and bpp["DS_CONTA"].map(contas_cvm.normalizar_descricao)
            .str.contains(_CONTAS_DE_SEGURADORA).any()
        ):
            return {}
        if individual:
            lucro, pl = _lucro_e_pl_do_emissor(dre, bpp, modelo)
        else:
            lucro = lucro_controladores_com_reserva(dre, bpp)
            pl = pl_controladores_com_reserva(bpp, dre, modelo)
        if lucro.valor is None or pl.valor is None:
            return {}
        perimetro = individuais.PROVENIENCIA if individual else "controladores"
        base = (
            "lucro e PL do próprio emissor, sem controladas no BPA individual"
            if individual
            else f"reserva D20 validada (lucro={lucro.reserva}, PL={pl.reserva})"
        )
        return {
            "perimetro": f"{cnpj}/{modelo}/{perimetro}",
            "evidencia_comparabilidade": (
                f"mesmo CNPJ {cnpj}, modelo {modelo} demonstrado no BPP; {base}; "
                f"documento {arquivo}, referência {referencia}, versão {versao}; "
                "contiguidade exigida na janela"
            ),
            "aviso": "reorganização societária no período não é detectada",
        }

    def _acumulados_do_arquivo(
        self, zip_path: Path, documento: str, cd_cvm: int, modelo: str
    ) -> list[series_cvm.Acumulado]:
        """Acumulados do exercício (DRE e DVA consolidadas) de cada documento do arquivo.

        No ITR, o acumulado é a linha de `DT_INI_EXERC` mais antigo do documento; a outra é o
        trimestre isolado.
        """
        partes = []
        dva_indisponivel = None
        for tipo in ("DRE_con", "DVA_con"):
            try:
                df = self.parsear_demonstrativo(
                    zip_path, tipo, include_cd_cvm=True, include_versao=True, include_periodo=True
                )
            except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
                if tipo != "DVA_con":
                    raise
                dva_indisponivel = f"DVA indisponível ({exc})"
                continue
            partes.append(df[df["CD_CVM"] == cd_cvm])
        linhas = pd.concat(partes, ignore_index=True)
        if linhas.empty:
            return []
        # F2B-37 (BUG-2A-10): o balanço do mesmo documento, para a reserva da decisão 7.2.
        try:
            bpp = self.parsear_demonstrativo(
                zip_path, "BPP_con", include_cd_cvm=True, include_versao=True
            )
            exigidas = {"CD_CVM", "DT_REFER", "VERSAO", "CD_CONTA", "DS_CONTA", "VL_CONTA"}
            if not exigidas.issubset(bpp.columns):
                raise ValueError("BPP sem colunas do contrato")
            bpp = bpp[bpp["CD_CVM"] == cd_cvm]
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            bpp = pd.DataFrame(columns=["DT_REFER", "VERSAO", "CD_CONTA", "DS_CONTA", "VL_CONTA"])
        acumulados = []
        for (dt_refer, versao), doc in linhas.groupby(["DT_REFER", "VERSAO"]):
            inicio = doc["DT_INI_EXERC"].min()
            doc = doc[doc["DT_INI_EXERC"] == inicio]
            fim = doc["DT_FIM_EXERC"].max()
            valores, motivos = {}, {}
            for campo in series_cvm.CAMPOS_TTM:
                leitura = _ler(doc, campo, modelo)
                valores[campo] = leitura.valor if isinstance(leitura, contas_cvm.Leitura) else None
                if campo in ("dividendos", "jcp") and isinstance(leitura, contas_cvm.Abstencao):
                    if dva_indisponivel or not doc["CD_CONTA"].str.startswith("7.").any():
                        motivos[campo] = dva_indisponivel or "DVA indisponível no documento"
                    else:
                        motivos[campo] = f"{leitura.motivo} {leitura.detalhe}".strip()
            # F2B-37: o lucro dos controladores pela mesma leitura com reservas da série anual
            # (D20 e decisão 7.2), com o balanço do mesmo documento.
            bpp_doc = bpp[
                (bpp["DT_REFER"].astype(str) == str(dt_refer))
                & (bpp["VERSAO"].astype(str) == str(versao))
            ]
            controladores_doc = lucro_controladores_com_reserva(doc, bpp_doc)
            # F2C-30: rubrica ausente só autoriza reserva dentro de BPP efetivamente lido.
            # Uma leitura direta válida da DRE independe deste balanço de conferência.
            if bpp_doc.empty and controladores_doc.reserva:
                controladores_doc = controladores.Resultado(
                    None, motivo="BPP do mesmo documento indisponível para a reserva"
                )
            valores["lucro_controladores"] = controladores_doc.valor
            if controladores_doc.valor is None and controladores_doc.motivo:
                motivos["lucro_controladores"] = controladores_doc.motivo
            # Um marcador positivo de outro modelo não autoriza combinar trimestres.
            modelos_bpp = {
                candidato for candidato in ("empresa", "banco")
                if isinstance(_ler(bpp_doc, "pl_total", candidato), contas_cvm.Leitura)
            }
            if modelos_bpp and modelos_bpp != {modelo}:
                valores = dict.fromkeys(valores)
                motivos = dict.fromkeys(valores, "modelo do BPP incompatível com os fluxos do TTM")
                controladores_doc = controladores.Resultado(
                    None, motivo=motivos["lucro_controladores"]
                )
            fontes_campos = {
                campo: {
                    "arquivo": zip_path.name,
                    "demonstrativo": "DVA_con" if campo in ("dividendos", "jcp") else "DRE_con",
                    "modelo": modelo,
                    "inicio": str(inicio),
                    "fim": str(fim),
                    "motivo": motivos.get(campo),
                }
                for campo in valores
            }
            prova = self._prova_comparabilidade(
                doc, bpp_doc, modelo, zip_path.name, str(dt_refer), str(versao)
            )
            for campo, fonte in fontes_campos.items():
                fonte.update(prova)
                if prova and campo != "lucro_controladores":
                    fonte["perimetro"] = prova["perimetro"].replace(
                        "/controladores", "/consolidado"
                    )
            fontes_campos["lucro_controladores"].update(
                reserva=controladores_doc.reserva,
                bpp_correspondente_lido=not bpp_doc.empty,
            )
            acumulados.append(
                series_cvm.Acumulado(
                    documento=documento,
                    dt_refer=str(dt_refer),
                    versao=int(versao),
                    inicio=date.fromisoformat(str(inicio)),
                    fim=date.fromisoformat(str(fim)),
                    valores=valores,
                    motivos=motivos,
                    proveniencia=fontes_campos,
                )
            )
        return acumulados

    def acumulados_ttm(
        self, cd_cvm: int, data_referencia: date, modelo: str = "empresa"
    ) -> list[series_cvm.Acumulado]:
        """Acumulados dos ITR do ano da data e dos dois anteriores, e das DFPs dos dois anteriores.

        Antes de sair a DFP do ano anterior, o 4º trimestre mais recente é a DFP de dois anos
        antes menos o ITR de nove meses do mesmo ano. Arquivo que não baixa ou não abre fica de
        fora, com aviso no log.
        """
        fontes = [
            ("ITR", self.baixar_itr, data_referencia.year),
            ("ITR", self.baixar_itr, data_referencia.year - 1),
            ("ITR", self.baixar_itr, data_referencia.year - 2),
            ("DFP", self.baixar_dfp, data_referencia.year),
            ("DFP", self.baixar_dfp, data_referencia.year - 1),
            ("DFP", self.baixar_dfp, data_referencia.year - 2),
        ]
        acumulados: list[series_cvm.Acumulado] = []
        bloqueados: list[tuple[date, str, str]] = []
        fim_mais_recente: date | None = None
        for documento, baixar, ano in fontes:
            try:
                arquivo = baixar(ano)
                if getattr(self, "por_publicacao", False):
                    vigentes = self._vigentes_do_arquivo(arquivo, cd_cvm, data_referencia)
                    com_numeros = self._periodos_com_numeros(arquivo, cd_cvm) if vigentes else set()
                    for dt_refer, (_, versao) in vigentes.items():
                        fim = date.fromisoformat(dt_refer)
                        fim_mais_recente = max(fim_mais_recente or fim, fim)
                        if (dt_refer, versao) not in com_numeros:
                            bloqueados.append((fim, documento, versao))
                acumulados += self._acumulados_do_arquivo(arquivo, documento, cd_cvm, modelo)
            except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
                logger.warning(
                    "Sem %s %d para o TTM de cd_cvm=%d: %s", documento, ano, cd_cvm, exc
                )
        # F4-H01: no recorte, um período entregue sem números dentro dos doze meses que
        # terminam no último período entregue impede o TTM, em vez de recuar a outro fim.
        for fim, documento, versao in sorted(bloqueados, reverse=True):
            if fim_mais_recente is not None and fim >= _menos_um_ano(fim_mais_recente):
                raise VigenteSemNumeros(
                    f"{documento} vigente em D sem números legíveis para o TTM "
                    f"({fim.isoformat()}, versão {versao})"
                )
        return acumulados


class _Recorte(CVMProvider):
    """`CVMProvider.recorte_em`: os ZIPs do provedor de base recortados no dia de D."""

    por_publicacao = True  # decisão 40: numa data passada, a entrega prova a disponibilidade

    def __init__(self, base: CVMProvider, dia: date):
        self.cache_dir = base.cache_dir
        self._base = base
        self.dia = dia

    def recorte_em(self, as_of: datetime) -> CVMProvider:
        return self._base.recorte_em(as_of)

    def baixar_dfp(self, ano: int) -> Path:
        return self._recortar(self._base.baixar_dfp(ano), "dfp", ano)

    def baixar_itr(self, ano: int) -> Path:
        return self._recortar(self._base.baixar_itr(ano), "itr", ano)

    def _recortar(self, original: Path, doc: str, ano: int) -> Path:
        stat = Path(original).stat()
        destino = (
            self.cache_dir / "recorte" / self.dia.isoformat()
            / f"{Path(original).stem}_{stat.st_size}_{stat.st_mtime_ns}.zip"
        )
        if destino.exists():
            return destino
        destino.parent.mkdir(parents=True, exist_ok=True)
        descritor, nome_temporario = tempfile.mkstemp(dir=destino.parent, suffix=".tmp")
        os.close(descritor)
        temporario = Path(nome_temporario)
        try:
            self._escrever(original, temporario, doc, ano)
            # o mtime do baixado: a coleta registrada do recorte é a do download
            os.utime(temporario, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            temporario.replace(destino)
        finally:
            temporario.unlink(missing_ok=True)
        return destino

    def _escrever(self, original: Path, temporario: Path, doc: str, ano: int) -> None:
        with zipfile.ZipFile(original) as zi, zipfile.ZipFile(temporario, "w", zipfile.ZIP_DEFLATED) as zo:
            indice = f"{doc}_cia_aberta_{ano}.csv"
            # sem o índice, nenhuma entrega é demonstrada: os documentos ficam sem números
            linhas = _linhas(zi.read(indice)) if indice in zi.namelist() else []
            colunas = linhas[0].rstrip("\r\n").split(";") if linhas else []
            entregues, ultima = linhas[:1], {}
            for linha in linhas[1:]:
                campos = dict(zip(colunas, linha.rstrip("\r\n").split(";"), strict=False))
                if _recebido_antes(campos.get("DT_RECEB"), self.dia):
                    entregues.append(linha)
                    chave = (campos["CNPJ_CIA"], campos["DT_REFER"])
                    # F4-H01: vale a última entrega antes de D; no mesmo dia, a maior versão
                    ordem = (str(campos["DT_RECEB"]).strip()[:10], _inteiro(campos["VERSAO"]))
                    ultima[chave] = max(ultima.get(chave, ordem), ordem)
            vigente = {chave: versao for chave, (_, versao) in ultima.items()}
            if linhas:
                zo.writestr(indice, "".join(entregues).encode("latin-1"))
            for nome in zi.namelist():
                if nome != indice:
                    zo.writestr(nome, _so_vigentes(zi.read(nome), vigente))


def _linhas(conteudo: bytes) -> list[str]:
    """Linhas do CSV quebradas só em `\\r` e `\\n` (o latin-1 tem 0x85 e outros separadores)."""
    return [linha.decode("latin-1") for linha in conteudo.splitlines(keepends=True)]


def _recebido_antes(texto: str | None, dia: date) -> bool:
    try:
        return date.fromisoformat(str(texto).strip()[:10]) < dia
    except ValueError:
        return False  # entrega ilegível não prova disponibilidade


def _inteiro(texto: str) -> int:
    texto = str(texto).strip()
    return int(texto) if texto.isascii() and texto.isdigit() else -1


def _so_vigentes(conteudo: bytes, vigente: dict) -> bytes:
    """Linhas do CSV só da versão vigente de cada documento; o cabeçalho sempre."""
    linhas = _linhas(conteudo)
    if not linhas:
        return conteudo
    colunas = linhas[0].rstrip("\r\n").split(";")
    if not {"CNPJ_CIA", "DT_REFER", "VERSAO"} <= set(colunas):
        return conteudo
    i, j, k = (colunas.index(c) for c in ("CNPJ_CIA", "DT_REFER", "VERSAO"))
    mantidas = [linhas[0]]
    for linha in linhas[1:]:
        campos = linha.rstrip("\r\n").split(";")
        if len(campos) > max(i, j, k) and vigente.get((campos[i], campos[j])) == _inteiro(campos[k]):
            mantidas.append(linha)
    return "".join(mantidas).encode("latin-1")
