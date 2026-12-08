"""F3-3d [e2e]: o serviço numa data passada só lê o histórico do banco único.

Banco em memória com a DFP oficial de 2019 (00.776.574/0001-56: versão 1 entregue em
20/02/2020, versão 2 em 21/02/2020), um FCA sintético com o código de negociação entregue em
01/02/2020 e o COTAHIST sintético dos pregões antes de D. As fontes correntes (yfinance,
brapi, índice de referência atual e pares) são espiões que falham se forem chamados; o
cache de fundamentos saiu no F3-9b e o teste confere que não voltou. Valor corrente e
histórico diferentes: o preço corrente do espião (99,00) contra o do COTAHIST em D (20,50);
a DFP vista hoje (versão 2) contra a vista em D.
"""

import csv
import hashlib
import io
import json
import math
import os
import sqlite3
import zipfile
from contextlib import closing
from datetime import UTC, date, datetime, time
from unittest.mock import Mock
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

import pandas as pd
import pytest
from test_backtest_pit_e2e import PASTA as PUBLICAS
from test_backtest_pit_e2e import banco_publico  # noqa: F401 (fixture)
from test_carga_cvm import CIA, DFP
from test_universo_pit import _fca_sintetico, _negocio, _precos, _pregoes, _valor

import market_engine
from backtesting.backtest_pit import BacktestPIT
from fii_engine import FIIEngine
from sentinela.data.macro_por_data import data_sgs
from sentinela.data.pit import carga_cvm, remontagem
from sentinela.data.providers import b3_cotahist, tesouro
from sentinela.data.providers import macro as macro_provider
from sentinela.data.store import migracoes, resultados
from sentinela.methods.fii_yield import FiiYield
from sentinela.services import historico
from sentinela.services.analyze_asset import MOTIVO_PARES, AnalysisService
from technical_engine import TechnicalEngine
from valuation_engine import MOTIVO_BPP_INDISPONIVEL, ValuationEngine

ISIN = "BRAMERACNOR6"
HOJE = date(2026, 11, 12)
CADASTRO = pd.DataFrame(
    [{"CNPJ_CIA": CIA, "DENOM_SOCIAL": "AMERICANAS S.A.", "SIT": "ATIVO", "CD_CVM": "20990",
      "SETOR_ATIV": "Comércio (Atacado e Varejo)", "CONTROLE_ACIONARIO": "PRIVADO",
      "DT_REG": "1977-01-01", "DT_CANCEL": ""}]
)  # fmt: skip


@pytest.fixture
def banco(tmp_path):
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        carga_cvm.carregar(
            conn, DFP, tipo="DFP", fonte="cvm", coleta="2026-11-11T12:00:00+00:00"
        )
        acao = _valor(CNPJ_Companhia=CIA, Data_Referencia="2020-01-01",
                      Valor_Mobiliario="Ações Ordinárias", Codigo_Negociacao="AMER3",
                      Data_Inicio_Negociacao="2010-01-04")  # fmt: skip
        _fca_sintetico(
            conn, tmp_path, [(CIA, "2020-01-01", "1", "2020-02-01")], [acao], ano=2020
        )
        dias = _pregoes(date(2019, 11, 1), 86)  # até 28/02/2020
        _precos(conn, tmp_path, [
            _negocio(d, "AMER3", ISIN) if d < date(2020, 2, 28)
            else _negocio(d, "AMER3", ISIN).replace("0000000012345", "0000000002050")
            for d in dias
        ])  # fmt: skip
        yield conn


@pytest.fixture
def espioes(monkeypatch):
    falha = Mock(side_effect=AssertionError("fonte corrente consultada"))
    monkeypatch.setattr(market_engine.yf, "Ticker", falha)
    monkeypatch.setattr(market_engine.BrapiProvider, "get_fundamentals", falha)
    monkeypatch.setattr(market_engine.REFERENCIA_OFICIAL, "indice", falha)
    for nome in ("buscar_fundamentos_cache", "salvar_fundamentos_cache"):
        # F3-9b (DD-85): o cache de 7 dias saiu; voltar a existir é fonte corrente.
        assert not hasattr(market_engine.DatabaseManager, nome)
    return falha


def _servico(banco, tmp_path, resultados_conn):
    corrente = Mock()  # o motor corrente: nunca chamado com data passada
    corrente.buscar_dados_ticker.return_value = {"preco_atual": 99.0}
    corrente.buscar_dados_ticker_em.return_value = {"preco_atual": 99.0}
    pares = Mock()
    pares.comparar.side_effect = AssertionError("pares consultados com data passada")
    servico = AnalysisService(
        corrente, ValuationEngine(), FIIEngine(), TechnicalEngine(), pares,
        hoje=HOJE, conexao_resultados=resultados_conn,
        motor_historico=lambda as_of: historico.MotorHistorico(
            banco, as_of, tmp_path / "pit", CADASTRO
        ),
    )  # fmt: skip
    return servico, corrente, pares


@pytest.fixture
def resultados_conn():
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        yield conn


def test_data_passada_le_so_o_historico_do_banco(
    banco, espioes, tmp_path, resultados_conn
):
    servico, corrente, pares = _servico(banco, tmp_path, resultados_conn)
    d = datetime(2020, 3, 2, 15, tzinfo=UTC)
    r = servico.analisar("AMER3", d, use_ai=False)
    dados = r.raw
    assert dados["preco_atual"] == pytest.approx(20.50)  # corrente: 99,00
    assert dados["data_preco"] == "2020-02-28"
    assert dados["fonte_preco"] == historico.FONTE_PRECO
    assert dados["cnpj"] == CIA and dados["cd_cvm"] == 20990
    assert dados["modo_historico"] == "estrito"
    assert dados["cvm_disponivel"] is True
    assert dados["modelo_bpp_proveniencia"]["periodo_referencia"] == "2019-12-31"
    assert r.peers == {"abstencao": MOTIVO_PARES}
    pares.comparar.assert_not_called()
    corrente.buscar_dados_ticker.assert_not_called()
    corrente.buscar_dados_ticker_em.assert_not_called()
    espioes.assert_not_called()
    # o leitor histórico: o banco de teste não tem coleta da relação antes de D
    assert dados["proventos_b3"] == {
        "abstencao": "sem coleta da relação de proventos do emissor"
    }
    # macro: a semente corrente dos testes (NTN-B de 7%, `conftest`) não chega; chega o
    # registro do `series_macro` do banco em D, que não tem a série
    assert dados["taxa_real"] == {"abstencao": "series_macro sem NTN-B até a data"}
    assert resultados.buscar(resultados_conn, "AMER3", as_of=d)
    # decisão 40 (F3-3e): a DFP entregue antes de D vale, mesmo coletada hoje; as lentes
    # passam pelo escopo e respondem às regras dos próprios métodos (aqui, empresa em
    # situação especial), sem número
    lentes = dados["lentes"]
    assert set(lentes) == {"Graham", "Bazin", "Lynch", "Gordon", "Bancos"}
    motivos = {lente.get("abstencao") for lente in lentes.values()}
    assert MOTIVO_BPP_INDISPONIVEL not in motivos
    assert "Empresa em situação especial/distressed" in motivos
    # as janelas: a DFP de 2019 só, sem a Composição do Capital (anterior a 2020) e sem os
    # cinco exercícios; a passagem pela guarda de coleta é provada nos testes de unidade
    # (`test_disponibilidade_publicacao`, BUG-3-27)
    janelas = dados["janelas_fundamentais"]
    motivo = "ações do exercício 2015: sem Composição do Capital no documento do lucro"
    assert janelas["graham"]["abstencao"] == janelas["lynch"]["abstencao"] == motivo


def test_versao_entregue_depois_de_d_fica_fora_com_motivo(
    banco, espioes, tmp_path, resultados_conn
):
    servico, _, _ = _servico(banco, tmp_path, resultados_conn)
    d = datetime(2020, 2, 21, 15, tzinfo=UTC)  # a versão 2, lida hoje, saiu neste dia
    dados = servico.analisar("AMER3", d, use_ai=False).raw
    assert dados["preco_atual"] == pytest.approx(123.45)  # 20/02, antes do novo preço
    assert any(
        "documento da CVM de 2019-12-31 fora da leitura" in risco
        for risco in dados["riscos_dados"]
    )
    assert (
        dados.get("modelo_bpp_proveniencia", {}).get("periodo_referencia")
        != "2019-12-31"
    )
    espioes.assert_not_called()


def test_codigo_sem_pregao_antes_de_d_abstem_sem_fonte_corrente(
    banco, espioes, tmp_path, resultados_conn
):
    servico, _, _ = _servico(banco, tmp_path, resultados_conn)
    r = servico.analisar("AMER3", datetime(2019, 6, 3, 15, tzinfo=UTC), use_ai=False)
    assert r.success is False
    espioes.assert_not_called()


def test_motor_historico_so_responde_pela_sua_data(banco, tmp_path):
    motor = historico.MotorHistorico(
        banco, datetime(2020, 3, 2, 15, tzinfo=UTC), tmp_path, CADASTRO
    )
    with pytest.raises(ValueError, match="só responde pela data"):
        motor.buscar_dados_ticker_em("AMER3", datetime(2020, 3, 3, 15, tzinfo=UTC))
    with pytest.raises(ValueError, match="modo desconhecido"):
        historico.MotorHistorico(banco, datetime(2020, 3, 2, 15, tzinfo=UTC), tmp_path,
                                 CADASTRO, modo="outro")  # fmt: skip


# F3-8e: a remontagem da CVM de um dia é feita uma vez e reaproveitada; o resultado
# é o mesmo da análise que remonta tudo, e outro D remonta o seu.
D_F38E = datetime(2020, 3, 2, 15, tzinfo=UTC)


@pytest.fixture
def chamadas(monkeypatch):
    feitas = []
    original = remontagem.zip_cia_em

    def espiao(conn, documento, ano, as_of, destino, **kw):
        feitas.append((documento, ano, as_of))
        return original(conn, documento, ano, as_of, destino, **kw)

    monkeypatch.setattr(remontagem, "zip_cia_em", espiao)
    return feitas


def _analisar(banco, conn_resultados, diretorio, as_of, remontagens=None):
    servico = AnalysisService(
        None,
        ValuationEngine(),
        FIIEngine(),
        TechnicalEngine(),
        hoje=HOJE,
        conexao_resultados=conn_resultados,
        motor_historico=lambda instante: historico.MotorHistorico(
            banco, instante, diretorio, CADASTRO, remontagens=remontagens
        ),
    )
    raw = servico.analisar("AMER3", as_of, use_ai=False).raw
    dados = dict(raw)
    # o que `executar` leva ao hash dos insumos: o raw sem histórico e fontes e sem a
    # proveniência instável (o instante da remontagem, `data_coleta`)
    dados.pop("historico", None)
    dados.pop("fontes", None)
    return BacktestPIT._hash(BacktestPIT._sem_proveniencia_instavel(dados)), raw


def test_compartilhada_da_o_mesmo_resultado_e_remonta_uma_vez(
    banco, espioes, resultados_conn, tmp_path, chamadas
):
    sozinha, _ = _analisar(banco, resultados_conn, tmp_path / "a", D_F38E)
    por_analise = len(chamadas)
    assert por_analise > 0
    assert len(set(chamadas)) == por_analise  # sem memória: um ZIP por documento e ano

    memoria = {}
    primeira, _ = _analisar(banco, resultados_conn, tmp_path / "b", D_F38E, memoria)
    segunda, _ = _analisar(banco, resultados_conn, tmp_path / "b", D_F38E, memoria)
    assert primeira == sozinha and segunda == sozinha
    assert len(chamadas) == 2 * por_analise  # a segunda análise não remontou nada
    espioes.assert_not_called()


def test_outro_dia_com_a_mesma_memoria_remonta_o_seu(
    banco, espioes, resultados_conn, tmp_path, chamadas
):
    memoria = {}
    _analisar(banco, resultados_conn, tmp_path / "c", D_F38E, memoria)
    antes = len(chamadas)
    outro = datetime(2020, 2, 21, 15, tzinfo=UTC)
    _, dados = _analisar(banco, resultados_conn, tmp_path / "c", outro, memoria)
    # F4-H01: em 21/02 a DFP vigente não tem números; a série se abstém em vez de recuar
    # aos exercícios de 2015 a 2017, que só o dia 02/03 remonta; o TTM lê os mesmos anos
    assert sorted((doc, ano) for doc, ano, _ in chamadas[antes:]) == [
        ("DFP", 2018), ("DFP", 2019), ("DFP", 2020),
        ("ITR", 2018), ("ITR", 2019), ("ITR", 2020),
    ]
    assert sorted((doc, ano) for doc, ano, _ in chamadas[:antes]) == [
        ("DFP", ano) for ano in range(2015, 2021)
    ] + [("ITR", 2018), ("ITR", 2019), ("ITR", 2020)]
    assert {as_of for _, _, as_of in chamadas[antes:]} == {outro}
    assert "vigente em D sem números" in dados["serie_cvm"]["abstencao"]
    # a versão 2 da DFP saiu em 21/02: a remontagem desse dia não a herda de 02/03
    assert any(
        "documento da CVM de 2019-12-31 fora da leitura" in risco
        for risco in dados["riscos_dados"]
    )


def test_bloco_compartilhado_divide_as_remontagens_so_dentro_dele(
    banco, espioes, resultados_conn, tmp_path, chamadas
):
    with historico.remontagens_compartilhadas():
        _analisar(banco, resultados_conn, tmp_path / "d", D_F38E)
        por_analise = len(chamadas)
        _analisar(banco, resultados_conn, tmp_path / "d", D_F38E)
        assert len(chamadas) == por_analise
    _analisar(banco, resultados_conn, tmp_path / "d", D_F38E)
    assert len(chamadas) == 2 * por_analise  # fora do bloco, cada análise remonta


def test_executar_do_backtest_roda_dentro_do_bloco_compartilhado(monkeypatch):
    vistas = []

    def _executar(self, datas, *, horizontes, modo):
        vistas.append(historico._REMONTAGENS.get())
        return {"modo": modo, "horizontes": horizontes}

    monkeypatch.setattr(BacktestPIT, "_executar", _executar)
    executor = BacktestPIT(None, None, hoje=HOJE, cache_dir="c")
    assert executor.executar([date(2020, 3, 2)]) == {
        "modo": "estrito",
        "horizontes": (12, 24, 36),
    }
    assert vistas == [{}]  # a memória do bloco, vazia no início
    assert historico._REMONTAGENS.get() is None  # e só dentro dele


def test_informe_e_dfp_compartilhados_por_ano_e_com_o_modo(monkeypatch, tmp_path):
    feitas = []

    def informe(conn, ano, as_of, destino, *, modo):
        feitas.append(("fii", ano, modo))
        return destino / f"inf_{ano}.zip"

    def cia(conn, documento, ano, as_of, destino, *, modo):
        feitas.append((documento, ano, modo))
        return destino / f"{documento}_{ano}.zip", {}

    monkeypatch.setattr(remontagem, "zip_informe_em", informe)
    monkeypatch.setattr(remontagem, "zip_cia_em", cia)
    memoria = {}
    motores = [
        historico.MotorHistorico(
            None, D_F38E, tmp_path, CADASTRO, modo="exploratorio", remontagens=memoria
        )
        for _ in range(2)
    ]
    for motor in motores:
        assert motor.cvm_fii.baixar_informe(2019).name == "inf_2019.zip"
        assert motor.cvm_fii.baixar_informe(2020).name == "inf_2020.zip"
        assert motor.cvm.baixar_dfp(2019).name == "DFP_2019.zip"
    # uma remontagem por fonte e ano para os dois motores, sempre no modo do motor
    assert feitas == [
        ("fii", 2019, "exploratorio"),
        ("fii", 2020, "exploratorio"),
        ("DFP", 2019, "exploratorio"),
    ]


# --- F3-AUD-E2E: lente com número numa data passada, pelos produtores reais ------------

FUSO_SP = ZoneInfo("America/Sao_Paulo")


def _servico_historico(conn, tmp_path, cadastro, hoje=date(2026, 11, 13)):
    return AnalysisService(
        None, ValuationEngine(), FIIEngine(), TechnicalEngine(),
        hoje=hoje, conexao_resultados=conn,
        motor_historico=lambda instante: historico.MotorHistorico(
            conn, instante, tmp_path / "pit", cadastro
        ),
    )  # fmt: skip


def test_acao_nao_distressed_tem_lente_numerica_pelo_servico(banco_publico, tmp_path):  # noqa: F811
    """ABEV3 em 31/03/2022 pelas fontes públicas do F3-8b (DD-67): DFP e FCA 2021, COTAHIST,
    séries macro e a relação da B3, todos pelos produtores reais e pelo banco único; o
    serviço escolhe o motor histórico, sem mock intermediário (decisão do Marcos de 17/11,
    §4.6, e de 19/11). A rede é bloqueada pela fixture."""
    cadastro = pd.read_csv(
        PUBLICAS / "cad_cia_aberta_abev.csv", sep=";", encoding="latin-1", dtype=str
    )
    servico = _servico_historico(banco_publico, tmp_path, cadastro)
    as_of = datetime.combine(date(2022, 3, 31), time.max, tzinfo=FUSO_SP)
    dados = servico.analisar("ABEV3", as_of, use_ai=False).raw
    assert dados["fonte_preco"] == historico.FONTE_PRECO
    assert dados["disponibilidade_por_publicacao"] is True
    gordon = dados["lentes"]["Gordon"]
    assert gordon.get("abstencao") is None, gordon
    assert gordon["valor"] > 0 and math.isfinite(gordon["valor"])
    assert math.isfinite(gordon["distancia_ao_preco_pct"])


FII_PUBLICO = PUBLICAS.parent / "contratos" / "fii_pvbi11"
COLETA_FII = "2026-11-12T18:45:45.624206+00:00"  # coleta do backfill (proveniência)


def _macro_fii(tmp_path, monkeypatch):
    """Instantâneos macro do backfill, sem alteração, servidos ao `MacroProvider`."""
    with zipfile.ZipFile(FII_PUBLICO / "macro_2026.zip") as z:
        catalogo = json.loads(z.read("catalogo.json"))
        tesouro_meta = catalogo.pop("tesouro")
        sgs = json.loads(z.read(catalogo.pop("sgs_432")["membro"]))
        snapshots = {url: json.loads(z.read(nome)) for url, nome in catalogo.items()}
        texto_tesouro = z.read(tesouro_meta["membro"])
    caminho = tmp_path / "tesouro.csv"
    caminho.write_bytes(texto_tesouro)
    instante = datetime.fromisoformat(COLETA_FII).timestamp()
    os.utime(caminho, (instante, instante))
    monkeypatch.setattr(
        tesouro.TesouroProvider, "baixar", lambda self, agora: self._snapshot(caminho)
    )
    provedor = macro_provider.MacroProvider(cache_dir=tmp_path / "macro")

    def baixar(url, agora):
        if url in snapshots:
            return macro_provider.SnapshotMacro(**snapshots[url])
        if "/1737/" in url:
            # O SIDRA do backfill (IPCA) vale para qualquer período pedido; o FII não usa
            # IPCA no valor, e o IPCA posterior a D não entra no registro da taxa real.
            sidra = next(v for k, v in snapshots.items() if "/1737/" in k)
            return macro_provider.SnapshotMacro(**sidra)
        if "bcdata.sgs.432" in url:
            # Recorte do SGS 432 público na janela pedida, sem fabricar observação.
            q = parse_qs(urlparse(url).query)
            inicio, fim = data_sgs(q["dataInicial"][0]), data_sgs(q["dataFinal"][0])
            corpo = json.dumps([r for r in sgs if inicio <= data_sgs(r["data"]) <= fim])
            return macro_provider.SnapshotMacro(
                corpo,
                url,
                agora.isoformat(),
                hashlib.sha256(corpo.encode()).hexdigest(),
            )
        raise AssertionError(f"fonte não prevista na fixture pública: {url}")

    monkeypatch.setattr(provedor, "baixar", baixar)
    return provedor


def _analisar_fii(tmp_path, monkeypatch, dia):
    """PVBI11 pelos recortes públicos, pelos produtores reais e pelo motor histórico."""
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        for ano in (2024, 2025):
            carga_cvm.carregar(
                conn, FII_PUBLICO / f"inf_mensal_fii_{ano}.zip", tipo="FII_INFORME",
                fonte=f"CVM inf_mensal_fii_{ano}; proveniencia.json", coleta=COLETA_FII,
            )  # fmt: skip
        b3_cotahist.carregar(
            conn, FII_PUBLICO / "COTAHIST_A2025.ZIP",
            fonte="B3 COTAHIST2025; proveniencia.json", coleta=COLETA_FII,
        )  # fmt: skip
        resumo = macro_provider.gravar_series(
            conn, _macro_fii(tmp_path, monkeypatch),
            coleta=datetime.fromisoformat(COLETA_FII), datas=[dia],
        )  # fmt: skip
        assert resumo["tesouro"] > 0 and resumo["anbima"] > 0 and resumo["focus"] > 0
        servico = _servico_historico(conn, tmp_path, CADASTRO.iloc[0:0])
        as_of = datetime.combine(dia, time.max, tzinfo=FUSO_SP)
        return servico.analisar("PVBI11", as_of, use_ai=False).raw


def _complemento_do_recorte():
    linhas = {}
    for ano in (2024, 2025):
        with zipfile.ZipFile(FII_PUBLICO / f"inf_mensal_fii_{ano}.zip") as z:
            texto = z.read(f"inf_mensal_fii_complemento_{ano}.csv").decode("latin-1")
        for linha in csv.DictReader(io.StringIO(texto), delimiter=";"):
            mes = linha["Data_Referencia"][:7]
            assert mes not in linhas, f"mais de uma versão de {mes} no recorte"
            linhas[mes] = linha
    return linhas


def test_recortes_do_fii_com_fontes_e_hashes_verificaveis():
    meta = json.loads((FII_PUBLICO / "proveniencia.json").read_text())
    assert set(meta["arquivos"]) == {
        "COTAHIST_A2025.ZIP", "inf_mensal_fii_2024.zip", "inf_mensal_fii_2025.zip",
        "macro_2026.zip",
    }  # fmt: skip
    for nome, item in meta["arquivos"].items():
        conteudo = (FII_PUBLICO / nome).read_bytes()
        assert hashlib.sha256(conteudo).hexdigest() == item["sha256_recorte"]
        if "sha256_original" in item:
            assert len(item["sha256_original"]) == 64
            int(item["sha256_original"], 16)
    with zipfile.ZipFile(FII_PUBLICO / "macro_2026.zip") as z:
        catalogo = json.loads(z.read("catalogo.json"))
        for url, nome in catalogo.items():
            if isinstance(nome, str):
                instantaneo = json.loads(z.read(nome))
                assert (
                    instantaneo["fonte"] == url
                    and len(instantaneo["hash_sha256"]) == 64
                )


def test_fii_nao_distressed_tem_lente_numerica_pelo_servico(tmp_path, monkeypatch):
    """PVBI11 em 02/01/2026 pelos recortes públicos (F4-D03): Informe de 2024 e 2025,
    COTAHIST_A2025 (gerado em 30/12/2025, antes de D) e Tesouro, ANBIMA, Focus e IBGE do
    backfill, todos pelos produtores reais e pelo motor histórico; sem a B3 corrente, a
    continuidade vem da ficha FII 1.4 (D1 e D2). O valor é conferido por conta própria
    sobre as linhas dos recortes."""
    dados = _analisar_fii(tmp_path, monkeypatch, date(2026, 1, 2))
    lente = dados["lentes"][FiiYield.nome]
    assert lente["abstencao"] is None, lente
    # preço: o fechamento de 30/12/2025 no leiaute COTAHIST, PREULT(109–121)/100/FATCOT
    with zipfile.ZipFile(FII_PUBLICO / "COTAHIST_A2025.ZIP") as z:
        linhas = z.read(z.namelist()[0]).decode("latin-1").splitlines()
    ultima = next(linha for linha in linhas if linha.startswith("0120251230"))
    preco = int(ultima[108:121]) / 100 / int(ultima[210:217])
    assert (dados["fonte_preco"], dados["data_preco"]) == (
        historico.FONTE_PRECO,
        "2025-12-30",
    )
    assert dados["preco_atual"] == lente["preco"] == preco == 82.0
    # continuidade (ficha 1.4): D2 da âncora de novembro ao último pregão antes de D, e D1
    # com cotas constantes nos 12 pares
    janela = lente["janela"]
    continuidade = janela["continuidade_historica"]
    assert {k: continuidade["cobertura"][k] for k in ("ancora", "fim", "pregoes")} == {
        "ancora": "2025-11-28", "fim": "2025-12-30", "pregoes": 20,
    }  # fmt: skip
    assert [par["q"] for par in continuidade["pares"]] == [0.0] * 12
    assert (janela["tipo"], janela["mes_final"], janela["meses"]) == (
        "tijolo",
        "2025-11",
        12,
    )
    # rendimento: DY do mês (razão) × VP do fim do mês anterior, de 12/2024 a 11/2025
    informe = _complemento_do_recorte()
    meses = ["2024-12", *(f"2025-{m:02d}" for m in range(1, 12))]
    anteriores = ["2024-11", *meses[:-1]]
    numero = lambda texto: float(texto.replace(",", "."))
    rendimento = sum(
        numero(informe[m]["Percentual_Dividend_Yield_Mes"])
        * numero(informe[a]["Valor_Patrimonial_Cotas"])
        for m, a in zip(meses, anteriores, strict=True)
    )
    assert janela["rendimento_12m"] == pytest.approx(rendimento, rel=1e-12)
    # NTN-B: média de pesos iguais da taxa de compra da cesta (vencimento ≥ 2035) em 30/12
    with zipfile.ZipFile(FII_PUBLICO / "macro_2026.zip") as z:
        csv_tesouro = z.read("precotaxatesourodireto.csv").decode("utf-8-sig")
    taxas = [
        numero(campos[3]) / 100
        for campos in (linha.split(";") for linha in csv_tesouro.splitlines()[1:])
        if campos[0] in {"Tesouro IPCA+", "Tesouro IPCA+ com Juros Semestrais"}
        and campos[2] == "30/12/2025"
        and int(campos[1][-4:]) >= 2035
    ]
    assert len(taxas) == dados["taxa_real"]["quantidade"] == 10
    assert janela["ntnb_real"] == pytest.approx(sum(taxas) / len(taxas), abs=1e-12)
    valor = rendimento / (sum(taxas) / len(taxas) + 0.03505842448151178)
    assert lente["valor"] == pytest.approx(valor, rel=1e-12)
    assert lente["valor"] == pytest.approx(55.6722, abs=1e-4)
    assert lente["distancia_ao_preco_pct"] == pytest.approx(100 * (valor / preco - 1))


def test_fii_antes_da_geracao_do_cotahist_tem_lente_pelos_pregoes_publicados(
    tmp_path, monkeypatch
):
    """Em 30/12/2025, a única carga que cobre o mês final é a anual de 2025, gerada no próprio
    dia. Pela decisão do Marcos de 05/12/2026 (noite), os pregões anteriores a D valem pela
    data de publicação (a do pregão); antes do F4-D02e, o corte por geração abstém."""
    dados = _analisar_fii(tmp_path, monkeypatch, date(2025, 12, 30))
    lente = dados["lentes"][FiiYield.nome]
    assert lente["abstencao"] is None, lente
    cobertura = lente["janela"]["continuidade_historica"]["cobertura"]
    assert (cobertura["ancora"], cobertura["fim"]) == ("2025-11-28", "2025-12-29")
    assert lente["valor"] > 0


def _selic_gravada(conn, linhas):
    """Linhas `sgs_432` do `series_macro` (data, valor, coleta), como as grava o provedor."""
    conn.executemany(
        "INSERT INTO series_macro VALUES ('sgs_432', ?, ?, NULL, '{}', 'BCB SGS 432', ?, 'h')",
        linhas,
    )


@pytest.mark.parametrize(
    ("linhas", "esperado"),
    [
        # a última observação até D, na coleta mais recente; a data posterior a D fica de fora
        (
            [
                ("2024-01-18", 12.25, "2024-02-01T10:00:00+00:00"),
                ("2024-01-19", 11.0, "2024-01-25T10:00:00+00:00"),
                ("2024-01-19", 11.75, "2024-02-01T10:00:00+00:00"),
                ("2024-01-21", 10.0, "2024-02-01T10:00:00+00:00"),
            ],
            {
                "valor": pytest.approx(0.1175),
                "data": "2024-01-19",
                "proveniencia": {
                    "fonte": "BCB SGS 432",
                    "data_coleta": "2024-02-01T10:00:00+00:00",
                    "hash_sha256": "h",
                    "aviso": None,
                },
            },
        ),
        (
            [("2024-01-19", math.inf, "2024-02-01T10:00:00+00:00")],
            {"abstencao": "sgs_432 com valor não finito no banco em 2024-01-19"},
        ),
        (
            [("2024-01-19", None, "2024-02-01T10:00:00+00:00")],
            {"abstencao": "sgs_432 com valor não finito no banco em 2024-01-19"},
        ),
        (
            [("2024-01-21", 10.0, "2024-02-01T10:00:00+00:00")],
            {"abstencao": "sgs_432 sem observação no banco até 2024-01-20"},
        ),
    ],
)
def test_selic_do_banco_ate_d(linhas, esperado):
    """F4-H09a: a meta Selic em D só pelo `series_macro`, no dia local de São Paulo."""
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        _selic_gravada(conn, linhas)
        # 20/01 às 23h em São Paulo já é 21/01 em UTC: vale o dia local
        instante = datetime(2024, 1, 20, 23, 0, tzinfo=FUSO_SP)
        assert macro_provider.selic_do_banco(conn, instante) == esperado


def test_selic_do_banco_sem_fuso_abstem_com_o_motivo():
    """F4-H09a: o padrão de erro do provedor macro; instante sem fuso não sobe exceção."""
    with closing(sqlite3.connect(":memory:")) as conn:
        migracoes.aplicar(conn)
        sem_fuso = datetime(2024, 1, 20, 12, 0)  # noqa: DTZ001 - o caso testado
        assert macro_provider.selic_do_banco(conn, sem_fuso) == {
            "abstencao": "as_of exige fuso horário"
        }


def test_selic_do_banco_com_erro_do_codigo_abstem(monkeypatch):
    """F4-H09a: `KeyError`/`TypeError` viram o motivo genérico do provedor macro."""

    def quebra(*args, **kwargs):
        raise TypeError("linha malformada")

    monkeypatch.setattr(macro_provider, "_ultimas", quebra)
    instante = datetime(2024, 1, 20, 12, 0, tzinfo=FUSO_SP)
    assert macro_provider.selic_do_banco(None, instante) == {
        "abstencao": "erro inesperado no provedor macro: TypeError"
    }


def test_selic_contexto_usa_o_as_of_do_motor(monkeypatch):
    """F4-H09a: D é o `as_of` do motor, mesmo quando a cascata não repassa o argumento."""
    pedidos = []
    monkeypatch.setattr(
        macro_provider,
        "selic_do_banco",
        lambda conn, instante: pedidos.append(instante) or {},
    )
    motor = historico.MotorHistorico.__new__(historico.MotorHistorico)
    motor.conn = None
    motor.as_of = datetime(2024, 1, 20, 12, 0, tzinfo=FUSO_SP)
    motor._selic_contexto({})
    assert pedidos == [motor.as_of]


def test_selic_contexto_com_banco_indisponivel_abstem_so_o_contexto():
    """F4-H09a: erro do banco vira motivo do contexto, sem fonte corrente nem exceção."""
    conn = sqlite3.connect(":memory:")
    conn.close()
    motor = historico.MotorHistorico.__new__(historico.MotorHistorico)
    motor.conn = conn
    motor.as_of = datetime(2024, 1, 20, 12, 0, tzinfo=FUSO_SP)
    dados = {}
    motor._selic_contexto(dados)
    assert dados == {
        "selic_contexto": {
            "abstencao": "series_macro indisponível: Cannot operate on a closed database."
        }
    }
