"""Relatório estático de rastreabilidade v0 (F1-12): dados de fixture, sem rede."""

import json
import sqlite3
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from apoio_bazin import enriquecer_bazin
from apoio_escopo import de_empresa
from apoio_fii import enriquecer_fii
from apoio_gordon import AS_OF_GORDON, DiaGordon, enriquecer_gordon

from fii_engine import FIIEngine
from sentinela import cli
from sentinela.data.store import migracoes, resultados
from sentinela.methods import registry
from sentinela.reports import rastreabilidade
from sentinela.services import fechamento
from valuation_engine import ValuationEngine

HOJE = date(2026, 10, 2)
PROIBIDAS = ("recomendação", "recomendacao", "compra", "venda", "alocação sugerida")


def _prov(fonte, aviso=()):
    return {"source": fonte, "confidence": 0.9, "warnings": list(aviso)}


def _acao(**kw):
    dados = {
        "ticker": "TST3",
        "preco_atual": 100.0,
        "roe": 0.15,
        "pl": 10.0,
        "pvp": 1.5,
        "dy": 0.08,
        "divida_liq_ebitda": 1.2,
        "fonte_preco": "yfinance",
        "fonte_fundamentos": "CVM",
        "field_provenance": {
            "preco_atual": {
                "name": "preco_atual",
                "value": 100.0,
                "unit": "BRL",
                "provenance": _prov("yfinance"),
            },
            "dy": {
                "name": "dy",
                "value": 0.08,
                "unit": "ratio",
                "provenance": _prov("brapi"),
            },
            "pl": {
                "name": "pl",
                "value": 10.0,
                "unit": "ratio",
                "provenance": _prov("CVM"),
            },
            "pvp": {
                "name": "pvp",
                "value": 1.5,
                "unit": "ratio",
                "provenance": _prov("CVM"),
            },
            "roe": {
                "name": "roe",
                "value": 0.15,
                "unit": "ratio",
                "provenance": _prov("CVM"),
            },
        },
    }
    dados.update(kw)
    enriquecidos = enriquecer_bazin(enriquecer_gordon(de_empresa(dados)))
    if "taxa_real" in kw:
        enriquecidos["taxa_real"] = kw["taxa_real"]
    return enriquecidos


def _fii(**kw):
    dados = {
        "ticker": "TST11",
        "preco_atual": 100.0,
        "dy": 0.10,
        "pvp": 0.9,
        "tipo": "Tijolo",
        "fonte_preco": "yfinance",
        "fonte_fundamentos": "brapi",
        "field_provenance": {},
    }
    dados.update(kw)
    return enriquecer_fii(dados)  # F2B-2: Informe e B3 sintéticos


def _contexto(dados, eh_fii=False, selic=0.145):
    motor = ValuationEngine()
    original = motor.processar
    motor.processar = lambda dados: original(dados, as_of=AS_OF_GORDON)
    motor_fii = FIIEngine()
    analisar = motor_fii.analisar
    motor_fii.analisar = lambda dados: analisar(dados, as_of=AS_OF_GORDON)
    with (
        patch("valuation_engine.date", DiaGordon),
        patch("fii_engine.get_selic_atual", return_value=selic),
    ):
        return rastreabilidade.construir_contexto(dados, eh_fii, HOJE, motor, motor_fii)


def _html(dados, eh_fii=False):
    return rastreabilidade.renderizar(_contexto(dados, eh_fii))


def test_relatorio_mostra_cada_metodo_com_versao():
    html = _html(_acao())
    for nome in ("Graham", "Bazin", "Lynch", "Gordon"):
        assert nome in html
    for nome in ("Graham", "Bazin", "Lynch", "Gordon"):
        assert f"{nome} <small>versão {registry.obter(nome).version}" in html
    assert "SEM_TAXA" in html and "NOMINAL" in html
    # premissas, parâmetros e resultado de um método que calculou
    assert "raiz de 22,5" in html
    assert "<td><code>pl_limite</code></td><td>25.0</td>" not in html
    assert "lpa_medio_normalizado" in html
    assert "Janela, fonte e cobertura" in html
    assert "R$ 122,47" in html
    # F2B-31: nenhum método de ação usa a Selic; a taxa do Bazin e a fonte dos proventos
    assert "<h2>Selic usada</h2>" not in html
    assert "<tr><td>taxa_aplicada</td><td>6,00%</td></tr>" in html
    assert "Proventos do Bazin (relação B3, F2B-31)" in html
    assert "critério fixo de 6% (ficha Bazin 1.2)" in html
    assert "Mediana" not in html and "Score" not in html
    assert "Distância ao preço" in html


def test_bloco_do_metodo_traz_alertas_escopo_e_parametros_de_qualquer_metodo():
    # F4-A07b: sem a exceção do "P/VP do FII", os alertas vêm do resultado, para todo método.
    from sentinela.domain.units import Ratio
    from sentinela.methods.base import MethodResult
    from sentinela.methods.bazin import Bazin, BazinParams
    from sentinela.methods.fii_nav import FiiNav, FiiNavParams

    params = BazinParams(dy_min=0.05, dy_armadilha=0.15)
    esperados = {
        "P/VP do FII": [],
        "Bazin": [("dy_min", "0.05"), ("dy_armadilha", "0.15")],
    }
    for inst, p in ((FiiNav(), FiiNavParams()), (Bazin(), params)):
        resultado = MethodResult(inst.nome, inst.version, Ratio(1.2), alertas=("x",))
        bloco = rastreabilidade._bloco_metodo((inst, None, p, resultado))
        assert bloco["params"] == esperados[inst.nome]
        assert bloco["alertas"] == ["x"]
        assert bloco["premissas"] == list(inst.assumptions)
        assert bloco["applies_to"] == rastreabilidade._escopo(inst)
        assert bloco["nao_calculado"] is None and bloco["abstencao"] is None


def test_relatorio_do_fii_mostra_rendimento_e_lente_de_pvp():
    html = _html(_fii(pvp=0.8), eh_fii=True)
    assert "Rendimento do FII" in html and "P/VP do FII" in html
    assert (
        "Rendimento do FII <small>versão 2.1.0" in html
        and "P/VP do FII <small>versão 1.3.0" in html
    )
    assert "desconto sobre o patrimônio" not in html
    assert "P/VP descritivo" in html
    # F2B-2: o spread datado e a NTN-B real formam a taxa; a Selic é só contexto
    assert "<td><code>spread</code></td>" in html
    assert "Taxa da lente do FII (F2B-2)" in html
    assert "a Selic não forma o preço justo" in html
    assert "selic_liquida (contexto)" in html


def test_relatorio_mostra_motivo_da_abstencao():
    html = _html(_acao())
    # perfil renda: o Lynch se abstém
    assert "Lynch" in html
    assert "Abstenção" in html
    assert "perfil renda" in html


def test_relatorio_mostra_insumo_ausente_e_metodo_nao_calculado():
    html = _html(_fii(dy=None), eh_fii=True)
    assert "DY ausente ou inválido" in html
    assert "não calculado" in html


def test_proveniencia_dos_cinco_campos_e_heranca_dos_demais():
    html = _html(_acao())
    assert "yfinance" in html
    assert "brapi" in html
    assert "herdada de fonte_fundamentos: CVM" in html
    # a Selic (E-6), que só o relatório do FII mostra desde o F2B-31
    assert "sem proveniência registrada" in _html(_fii(), eh_fii=True)


def test_relatorio_declara_os_limites_conhecidos_e_o_aviso():
    html = _html(_acao())
    assert "E-6" in html and "E-1" in html
    assert "revisão metodológica" in html
    assert "Não é consultoria financeira" in html


def test_relatorio_escapa_html():
    html = _html(_acao(fonte_fundamentos="<script>alert(1)</script>", ticker="TST3"))
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


@pytest.mark.parametrize(
    "dados_eh_fii",
    [(_acao(), False), (_fii(), True), (_acao(roe=0.25, dy=0.02), False)],
)
def test_relatorio_sem_vocabulario_proibido(dados_eh_fii):
    dados, eh_fii = dados_eh_fii
    html = _html(dados, eh_fii).lower()
    for palavra in PROIBIDAS:
        assert palavra not in html


def test_relatorio_nao_mostra_o_rotulo_de_classificacao_da_v1():
    html = _html(_acao())
    for rotulo in ("COMPRA", "NEUTRO", "VENDA", "QUALIDADE"):
        assert rotulo not in html


def test_gravar_cria_o_arquivo_em_outputs_por_ticker_e_data(tmp_path):
    caminho = rastreabilidade.gravar("<html></html>", "TST3", HOJE, tmp_path)
    assert caminho == tmp_path / "rastreabilidade" / "TST3-2026-10-02.html"
    assert caminho.read_text(encoding="utf-8") == "<html></html>"


@pytest.mark.parametrize("ruim", ["", "../x", "TST3/..", "tst 3", "T" * 12, "TST3;rm"])
def test_ticker_invalido_e_recusado(ruim):
    with pytest.raises(ValueError, match="ticker"):
        rastreabilidade.validar_ticker(ruim)


def test_ticker_valido_e_normalizado():
    assert rastreabilidade.validar_ticker(" tste3 ") == "TSTE3"
    assert rastreabilidade.validar_ticker("HGLG11") == "HGLG11"


def test_variacao_sobre_o_preco_esta_em_pontos_percentuais():
    # Mediana 122,47 (Graham; Bazin 133,33 a 6% desde o F2B-31; Gordon 50,252) sobre preço
    # 100: o motor já devolve o upside em pontos percentuais
    html = _html(_acao())
    assert "Distância ao preço: 22.474487%" in html
    assert "Distância ao preço: 33.333333%" in html
    assert "Distância ao preço: -49.748000%" in html
    assert "2.250" not in html


def test_variacao_do_fii_esta_em_pontos_percentuais():
    # F2B-2: 10 ÷ (7% + spread calibrado de 3,51%) = 95,19 contra o preço de 100.
    html = _html(_fii(), eh_fii=True)
    from config import MACRO

    esperado = 100 * (0.10 / (0.07 + MACRO.FII_SPREAD_TIJOLO) - 1)
    assert f"Distância ao preço: {esperado:.6f}%" in html


def test_dy_normalizado_aparece_ao_lado_do_bruto():
    # F2A-4: o DY chega em razão; o motor só aplica o invariante, e o texto diz isso.
    html = _html(_acao(dy=0.08))
    assert "<td>0,0800</td>" in html
    assert "dy (normalizado)" in html
    assert "a conversão de percentual é da fronteira do provedor (F2A-4)" in html


def test_dy_invalido_zerado_pelo_motor_fica_visivel():
    html = _html(_acao(dy=0.3))
    assert "dy (normalizado)" in html
    assert "<td>0,0000</td>" in html


def test_ticker_em_situacao_especial_nao_acusa_valor_nao_finito():
    with patch("valuation_engine.DISTRESSED_TICKERS", frozenset({"TST3"})):
        html = _html(_acao())
    assert "guarda de situação especial" in html
    assert "valor não finito" not in html


def test_sintese_sem_metodo_nao_chama_o_preco_de_mediana():
    html = _html(_acao(pl=0.0, pvp=0.0, dy=0.0, roe=0.0))
    assert "Lentes abstidas" in html
    assert "Mediana dos métodos calculados" not in html


def test_pvp_ausente_do_fii_e_sinalizado():
    # F2A-44: desde o F2A-11 a lente se abstém; o 1,0 e o provedor injetado saíram.
    html = _html(_fii(pvp=None), eh_fii=True)
    assert "ausente: a lente de P/VP se abstém e não pontua (F2A-11)" in html


def test_captura_nao_deixa_os_motores_instrumentados():
    import valuation_engine

    _html(_acao())
    assert "calcular" not in valuation_engine._GRAHAM.__dict__


def test_captura_desfaz_mesmo_se_um_metodo_levantar_excecao():
    import valuation_engine
    from sentinela.methods.graham import Graham

    with patch.object(Graham, "_calcular", side_effect=RuntimeError("falha simulada")):
        with pytest.raises(RuntimeError, match="falha simulada"):
            _contexto(_acao())
    assert "calcular" not in valuation_engine._GRAHAM.__dict__
    assert "calcular" not in valuation_engine._BAZIN.__dict__


def test_analise_vazia_vira_erro_claro():
    with pytest.raises(ValueError, match="dados insuficientes"):
        _contexto(_acao(preco_atual=0))


def test_sintese_do_fii_sem_dy_nao_chama_o_preco_de_preco_justo():
    html = _html(_fii(dy=None), eh_fii=True)
    # F2B-62 (BUG-2B-50): a abstenção do FII aparece como tal, sem o preço como valor.
    assert "Abstenção da lente" in html
    assert "Nenhum método calculou" not in html
    assert "Preço justo do rendimento" not in html


def test_dy_bruto_nao_e_rotulado_como_razao():
    html = _html(_acao(dy=8.0))
    assert "<td>8,0000</td><td>como veio da fonte</td>" in html


def _proveniencia_do_insumo(contexto, campo):
    return next(i["proveniencia"] for i in contexto["insumos"] if i["campo"] == campo)


def test_alavancagem_ausente_aparece_como_nao_avaliada():
    # F2A-8: sem o dado, o motor não penaliza (o 0,0 interno); o relatório diz por quê.
    dados = _acao(
        divida_liq_ebitda=None,
        alavancagem_cvm={
            "regime": "pós-IFRS 16, arrendamento incluído na dívida",
            "motivos": {"divida_liq_ebitda": "EBITDA ≤ 0"},
        },
    )
    texto = _proveniencia_do_insumo(_contexto(dados), "divida_liq_ebitda")
    assert "alavancagem não avaliada (EBITDA ≤ 0)" in texto
    assert "não aplica a penalidade" in texto
    # Fora da CVM (sem o bloco), o motivo é a ausência na cascata.
    sem_cvm = _proveniencia_do_insumo(
        _contexto(_acao(divida_liq_ebitda=None)), "divida_liq_ebitda"
    )
    assert "alavancagem não avaliada (sem dado na cascata)" in sem_cvm
    # Com o dado, nada de "não avaliada".
    com_dado = _proveniencia_do_insumo(_contexto(_acao()), "divida_liq_ebitda")
    assert "não avaliada" not in com_dado


def test_regime_da_divida_e_declarado():
    dados = _acao(
        alavancagem_cvm={
            "regime": "pós-IFRS 16, arrendamento incluído na dívida",
            "motivos": {},
        }
    )
    texto = _proveniencia_do_insumo(_contexto(dados), "divida_liq_ebitda")
    assert "regime da dívida: pós-IFRS 16, arrendamento incluído na dívida" in texto


def test_relatorio_mostra_a_taxa_real_e_a_fonte():
    registro = {
        "ntnb": 0.07,
        "custo_capital_real": 0.12,
        "premio": 0.05,
        "vertice": "vencimentos ≥2035",
        "data_base": "2026-10-15",
        "fonte": "Tesouro Transparente",
        "inflacao": {
            "valor": 0.0426,
            "inicio": "2025-01-01",
            "fim": "2025-12-31",
            "proveniencia": {"fonte": "IBGE SIDRA 1737"},
        },
    }
    html = _html(_acao(taxa_real=registro))
    for texto in (
        "Taxa real",
        "7,00%",
        "12,00%",
        "5,00%",
        "Tesouro Transparente",
        "2026-10-15",
        "2035",
        "4,26%",
        "2025-01-01",
        "IBGE SIDRA 1737",
    ):
        assert texto in html

    assert "<h2>Taxa real</h2>" in html
    assert "Selic usada" not in html
    assert "os métodos de ação não usam Selic" in html


def test_gordon_real_exibe_versao_intermediarios_e_dva():
    d = _acao()
    d["gordon_cvm"]["proveniencia"] = {"fonte": "CVM DFP/DVA", "hash_sha256": "a" * 64}
    d["taxa_real"]["fonte"] = "Tesouro Transparente"
    html = _html(d)
    for texto in (
        "2.1.0",
        "Gordon",
        "REAL",
        "12,00%",
        "2,00%",
        "CVM DFP/DVA",
        "Tesouro Transparente",
    ):
        assert texto in html


@pytest.mark.parametrize(
    ("vp_fii", "pvp", "esperados"),
    [
        (
            {"competencia": "2026-05", "idade_meses": 4, "valor_cota": 100.0,
             "abstencao_pvp": "VP por cota com mais de três meses civis no corte "
             "(competência 2026-05, 4 meses)"},
            None,
            ["VP da competência 2026-05, idade no corte: 4 (meses civis)",
             "P/VP fora do resultado: VP por cota com mais de três meses civis no corte",
             "P/VP bruto de cada fonte, antes da regra: CVM 0,9000, yfinance 1,5000"],
        ),
        (
            {"competencia": "2026-08", "idade_meses": 1, "valor_cota": 100.0,
             "abstencao_pvp": None},
            0.9,
            ["VP da competência 2026-08, idade no corte: 1 (meses civis)",
             "P/VP bruto de cada fonte, antes da regra: CVM 0,9000, yfinance 1,5000"],
        ),
        (
            {"competencia": None, "idade_meses": None, "valor_cota": None,
             "abstencao_pvp": "VP por cota ausente ou inválido no corte"},
            None,
            ["; P/VP fora do resultado: VP por cota ausente ou inválido no corte"],
        ),
    ],
)  # fmt: skip
def test_pvp_do_fii_mostra_competencia_idade_motivo_e_bruto(vp_fii, pvp, esperados):
    """F4-10 (ficha FII 1.4, §3d): o insumo P/VP traz o VP datado e o bruto de cada fonte."""
    brutos = {"CVM": {"pvp": 0.9}, "yfinance": {"pvp": 1.5}}
    dados = _fii(pvp=pvp, vp_fii=vp_fii, valores_por_fonte=brutos)
    if vp_fii["competencia"] is None:
        dados["valores_por_fonte"] = {}
    (insumo,) = [
        i for i in _contexto(dados, eh_fii=True)["insumos"] if i["campo"] == "pvp"
    ]
    for esperado in esperados:
        assert esperado in insumo["proveniencia"]
    assert (
        "VP da competência" in insumo["proveniencia"] or vp_fii["competencia"] is None
    )
    assert "não pontua" not in insumo["proveniencia"]
    if vp_fii["competencia"] is None:
        assert "bruto" not in insumo["proveniencia"]


@pytest.mark.parametrize(
    ("dados", "esperado"),
    [
        ({"pvp": 0.9}, ""),
        ({"pvp": None}, "; ausente: a lente de P/VP se abstém e não pontua (F2A-11)"),
        (
            {"vp_fii": {"competencia": "2026-08", "idade_meses": None,
                        "abstencao_pvp": "base entre VP e preço indeterminada"},
             "valores_por_fonte": {"CVM": {"pvp": 0.9}, "brapi": {"dy": 0.1}, "x": None}},
            "; VP da competência 2026-08"
            "; P/VP fora do resultado: base entre VP e preço indeterminada"
            "; P/VP bruto de cada fonte, antes da regra: CVM 0,9000",
        ),
        ({"vp_fii": {"competencia": None}, "pvp": 0.9}, ""),
    ],
)  # fmt: skip
def test_texto_do_pvp_do_fii(dados, esperado):
    """F4-10: o texto exato; fonte sem P/VP ou registro que não é dicionário não entram."""
    assert rastreabilidade._texto_pvp_fii(dados) == esperado


# ── universo (F4-4) ───────────────────────────────────────────────────────────

FUSO = ZoneInfo("America/Sao_Paulo")
D1, D2 = date(2026, 12, 8), date(2026, 12, 9)
GRAHAM = {"versao": "2.1.0", "valor": 12.5, "unidade": "BRL",
          "distancia_ao_preco_pct": -10.0, "abstencao": None}  # fmt: skip
VP_ABSTIDO = {"competencia": "2026-09", "idade": 3, "valor_cota": 98.5,
              "abstencao_pvp": "VP com mais de 2 meses: competência 2026-09"}  # fmt: skip
VP_PROVADO = {"competencia": "2026-11", "idade": 1, "valor_cota": 101.0,
              "abstencao_pvp": None}  # fmt: skip


def _banco_universo(tmp_path):
    caminho = tmp_path / "sentinela_store.db"
    with closing(sqlite3.connect(caminho)) as conn:
        migracoes.aplicar(conn)
    return caminho


def _fechar(conn, dia, analises, *, retroativo=False):
    as_of = datetime(dia.year, dia.month, dia.day, 6, 5, tzinfo=FUSO)
    return fechamento.analisar_e_gravar(
        conn, sorted(analises), lambda t: analises[t], dia, as_of, retroativo
    )


def _analise(lentes, **dados):
    raw = {"lentes": lentes, "fonte_preco": "B3 COTAHIST", "data_preco": "2026-12-07"}
    return SimpleNamespace(raw=raw | dados, error=None)


def _cenario(conn):
    fii = {"Rendimento do FII": {"versao": "2.1.0", "abstencao": "Dados insuficientes"}}
    _fechar(conn, D1, {
        "AAAA3": _analise({"Graham": GRAHAM}),
        "FIII11": _analise(fii, vp_fii=VP_ABSTIDO),
        "SEMV11": _analise(fii),
    })  # fmt: skip
    _fechar(conn, D2, {
        "AAAA3": _analise({"Graham": GRAHAM | {"valor": 13.0}}, data_preco=None),
        "FIII11": _analise(fii, vp_fii=VP_PROVADO),
        "SEMV11": _analise(fii),
    }, retroativo=True)  # fmt: skip
    _fechar(conn, D2, {"AAAA3": _analise({"Graham": GRAHAM | {"valor": 14.0}})})


def test_fechamento_grava_o_pvp_do_fii_na_proveniencia(tmp_path):
    with closing(sqlite3.connect(_banco_universo(tmp_path))) as conn:
        _cenario(conn)
        (registro,) = resultados.buscar(conn, "FIII11", as_of=D1)
        assert registro.proveniencia["vp_fii"] == VP_ABSTIDO
        (sem_vp,) = resultados.buscar(conn, "SEMV11", as_of=D1)
        assert "vp_fii" not in sem_vp.proveniencia


def test_historico_traz_originais_e_recalculos_ate_d_so_do_fechamento(tmp_path):
    with closing(sqlite3.connect(_banco_universo(tmp_path))) as conn:
        _cenario(conn)
        resultados.gravar(
            conn, ticker="AAAA3", as_of=D1, metodo="Graham", versao="2.1.0",
            execucao_id="backtest-x", proveniencia={}, motivo_abstencao="fora",
        )  # fmt: skip
        ate_d1 = resultados.historico_do_fechamento(conn, D1)
        todos = resultados.historico_do_fechamento(conn, D2)
    assert [(r.ticker, r.as_of, r.tipo) for r in ate_d1] == [
        ("AAAA3", "2026-12-08", "original"),
        ("FIII11", "2026-12-08", "original"),
        ("SEMV11", "2026-12-08", "original"),
    ]
    assert [(r.ticker, r.as_of, r.tipo, (r.resultado or {}).get("valor")) for r in todos] == [
        ("AAAA3", "2026-12-08", "original", 12.5),
        ("AAAA3", "2026-12-09", "original", 13.0),
        ("AAAA3", "2026-12-09", "recalculo", 14.0),
        ("FIII11", "2026-12-08", "original", None),
        ("FIII11", "2026-12-09", "original", None),
        ("SEMV11", "2026-12-08", "original", None),
        ("SEMV11", "2026-12-09", "original", None),
    ]  # fmt: skip
    with pytest.raises(
        TypeError, match=r"^o histórico do fechamento vai até um dia D \(date\)$"
    ):
        resultados.historico_do_fechamento(None, datetime(2026, 12, 9, tzinfo=FUSO))


def test_universo_mostra_lente_versao_fonte_abstencao_e_pvp(tmp_path):
    with closing(sqlite3.connect(_banco_universo(tmp_path))) as conn:
        _cenario(conn)
        registros = resultados.historico_do_fechamento(conn, D2)
    contexto = rastreabilidade.construir_universo(registros, D2, "2026-12-09T11:00:00")
    assert contexto["resumo"] == {
        "ativos": 3, "registros": 7, "calculadas": 3, "abstencoes": 4, "recalculos": 1,
        "dias": ["2026-12-08", "2026-12-09"],
        "lentes": ["Graham", "Rendimento do FII"],
    }  # fmt: skip
    aaaa3, fiii11, semv11 = contexto["ativos"]
    primeira, segunda, recalculo = aaaa3["linhas"]
    assert primeira | {"execucao": None} == {
        "dia": "2026-12-08", "lente": "Graham", "versao": "2.1.0", "tipo": "original",
        "abstencao": None, "valor": "12,5000 BRL", "distancia": "-10,00%",
        "abertura": None, "fonte": "B3 COTAHIST, preço de 2026-12-07",
        "retroativo": False, "hash": primeira["hash"], "execucao": None,
    }  # fmt: skip
    assert primeira["execucao"].startswith("fechamento:2026-12-08:")
    assert len(primeira["hash"]) == 12
    assert segunda["retroativo"] is True
    assert segunda["fonte"] == "B3 COTAHIST; data do preço não informada"
    assert (recalculo["tipo"], recalculo["valor"]) == ("recalculo", "14,0000 BRL")
    assert fiii11["linhas"][0]["abstencao"] == "Dados insuficientes"
    assert fiii11["pvp"] == [
        {"dia": "2026-12-08", "competencia": "2026-09", "valor_cota": "98,5000",
         "motivo": "VP com mais de 2 meses: competência 2026-09"},
        {"dia": "2026-12-09", "competencia": "2026-11", "valor_cota": "101,0000",
         "motivo": rastreabilidade.PVP_PROVADO},
    ]  # fmt: skip
    assert semv11["pvp"] == [
        {"dia": d, "competencia": "ausente", "valor_cota": "ausente",
         "motivo": rastreabilidade.PVP_NAO_REGISTRADO}
        for d in ("2026-12-08", "2026-12-09")
    ]  # fmt: skip
    assert aaaa3["pvp"] == []


def _registro(**campos):
    base = {"id": 1, "ticker": "BANC3", "as_of": "2026-12-08", "metodo": "Bancos",
            "versao": "1.1.0", "execucao_id": "fechamento:x", "tipo": "original",
            "resultado": None, "motivo_abstencao": "m", "hash_resultado": "a" * 64,
            "proveniencia": {}}  # fmt: skip
    return resultados.Registro(**(base | campos))


def test_universo_mostra_a_abertura_individual_so_quando_registrada():
    provada = {"janela": {"perimetro": "individual, sem controladas",
                          "abertura": {"par": "1.02.02.01 Participações", "data_saldo": "2024-12-31"}}}  # fmt: skip
    sem_prova = {
        "janela": {"proveniencia": {"perimetro": "individual, sem controladas"}}
    }
    consolidado = {"janela": {"perimetro": "07526557000100/empresa/controladores"}}
    linhas = [
        rastreabilidade._linha_do_universo(
            _registro(resultado=r, motivo_abstencao=None)
        )
        for r in (provada, sem_prova, consolidado)
    ]
    assert [linha["abertura"] for linha in linhas] == [
        "par 1.02.02.01 Participações, saldo em 2024-12-31",
        rastreabilidade.ABERTURA_NAO_REGISTRADA,
        None,
    ]
    assert linhas[2]["valor"] == "valor ausente"


def test_universo_escapa_o_texto_gravado():
    registro = _registro(motivo_abstencao="<script>alert(1)</script>")
    html = rastreabilidade.renderizar_universo(
        rastreabilidade.construir_universo([registro], D1, "agora")
    )
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "Não é consultoria financeira" in html


def test_universo_vazio():
    contexto = rastreabilidade.construir_universo([], D1, "agora")
    assert contexto["ativos"] == []
    assert "Nenhum registro de fechamento até 2026-12-08" in (
        rastreabilidade.renderizar_universo(contexto)
    )


def test_comando_relatorio_le_sem_recalcular_nem_escrever_no_banco(tmp_path, capsys):
    banco = _banco_universo(tmp_path)
    with closing(sqlite3.connect(banco)) as conn:
        _cenario(conn)
    antes = banco.read_bytes()
    proibido = AssertionError("o relatório do universo não chama motores")
    with (
        patch("valuation_engine.ValuationEngine", side_effect=proibido),
        patch("fii_engine.FIIEngine", side_effect=proibido),
        patch("market_engine.MarketEngine", side_effect=proibido),
    ):
        codigo = cli.main(["relatorio", "--banco", str(banco), "--ate", "2026-12-09",
                           "--saida", str(tmp_path / "saida")])  # fmt: skip
    assert codigo == 0
    saida = json.loads(capsys.readouterr().out)
    arquivo = tmp_path / "saida" / "rastreabilidade" / "universo-2026-12-09.html"
    assert saida["arquivo"] == str(arquivo)
    assert saida["resumo"]["registros"] == 7
    html = arquivo.read_text(encoding="utf-8")
    assert "FIII11" in html and "VP com mais de 2 meses" in html
    assert "recalculo" in html and "(retroativo)" in html
    assert banco.read_bytes() == antes
    assert cli.main(["relatorio", "--banco", str(banco), "--ate", "2026-12-08",
                     "--saida", str(tmp_path / "saida")]) == 0  # fmt: skip
    assert json.loads(capsys.readouterr().out)["resumo"]["registros"] == 3


def test_universo_casos_sem_fonte_unidade_distancia_ou_competencia():
    sem_nada = _registro(
        metodo="Rendimento do FII", motivo_abstencao=None, resultado={"valor": 9.5},
        proveniencia={"vp_fii": {"competencia": None, "valor_cota": None,
                                 "abstencao_pvp": "VP inválido"}},
    )  # fmt: skip
    linha = rastreabilidade._linha_do_universo(sem_nada)
    assert (linha["valor"], linha["distancia"]) == ("9,5000", None)
    assert linha["fonte"] == "fonte não registrada; data do preço não registrada"
    assert rastreabilidade._abertura_registrada({"janela": "não é objeto"}) is None
    (ativo,) = rastreabilidade.construir_universo([sem_nada], D1, "agora")["ativos"]
    assert ativo["pvp"] == [
        {
            "dia": "2026-12-08",
            "competencia": "ausente",
            "valor_cota": "ausente",
            "motivo": "VP inválido",
        }
    ]


def test_gravar_universo_sobrescreve_o_relatorio_do_mesmo_dia(tmp_path):
    for html in ("<p>um</p>", "<p>dois</p>"):
        destino = rastreabilidade.gravar_universo(html, D1, tmp_path)
    assert destino == tmp_path / "rastreabilidade" / "universo-2026-12-08.html"
    assert destino.read_text(encoding="utf-8") == "<p>dois</p>"


def test_comando_relatorio_padrao_hoje_e_banco_do_projeto(
    tmp_path, monkeypatch, capsys
):
    from sentinela.data.store import unico

    banco = _banco_universo(tmp_path)
    with closing(sqlite3.connect(banco)) as conn:
        _cenario(conn)
    monkeypatch.setattr(unico, "caminho_padrao", lambda: str(banco))
    assert cli.main(["relatorio", "--saida", str(tmp_path / "saida")]) == 0
    hoje = datetime.now(FUSO).date()
    saida = json.loads(capsys.readouterr().out)
    assert saida["arquivo"] == str(
        tmp_path / "saida" / "rastreabilidade" / f"universo-{hoje.isoformat()}.html"
    )
    assert saida["resumo"]["registros"] == 7  # D2 < hoje: tudo entra
    html = Path(saida["arquivo"]).read_text(encoding="utf-8")
    assert f"Gerado em {hoje.isoformat()}T" in html
