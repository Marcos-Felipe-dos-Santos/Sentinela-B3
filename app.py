import math
import numbers
import time
from datetime import UTC, datetime
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from database import DatabaseManager
from market_engine import MarketEngine
from valuation_engine import ValuationEngine
from fii_engine import FIIEngine
from technical_engine import TechnicalEngine
from peers_engine import PeersEngine
from ai_core import SentinelaAI
from config import APP_VERSION
from data_quality import DataQualityReport
from sentinela.services.analyze_asset import AnalysisService
from sentinela.services.asset_classifier import AssetClassifier

st.set_page_config(page_title=f"Sentinela B3 {APP_VERSION}", layout="wide", page_icon="🦅")


def _safe_df_for_display(df: pd.DataFrame) -> pd.DataFrame:
    """Converte colunas object/mixed para str, evitando ArrowInvalid no Streamlit.

    Arrow serialization falha quando uma coluna mistura float e str
    (ex: tech_data transposto com 'Neutro' e 50.0 na mesma coluna).
    Apenas colunas object são convertidas — numéricas permanecem intactas.
    """
    df = df.copy()
    for col in df.columns:
        if df[col].dtype == "object":
            df[col] = df[col].astype(str)
    return df


FIELD_PROVENANCE_ORDER = ("preco_atual", "dy", "pl", "pvp", "roe")


def _safe_text(value: Any, default: str = "-") -> str:
    if value is None or value == "":
        return default
    return str(value)


def _safe_warnings_text(warnings: Any) -> str:
    if not warnings:
        return "-"
    if isinstance(warnings, list):
        return ", ".join(str(warning) for warning in warnings) or "-"
    return str(warnings)


def _safe_confidence(value: Any) -> str:
    if value is None or value == "":
        return "-"
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return str(value)


def _texto_lente(lente: dict) -> tuple[str, str | None]:
    """Somente o valor desta lente; ausência conserva motivo, nunca vira zero."""
    valor = lente.get("valor")
    if (
        isinstance(valor, numbers.Real)
        and not isinstance(valor, bool)
        and math.isfinite(valor)
        and valor > 0
    ):
        return f"R$ {valor:.2f}", None
    return "—", lente.get("abstencao") or "Valor indisponível; motivo não informado."


def _linhas_lentes(analise: dict) -> list[dict]:
    """Referenciais separados; metadados ausentes são identificados, não inferidos."""
    linhas = []
    for nome, lente in analise.get("lentes", {}).items():
        valor, motivo = _texto_lente(lente)
        janela = lente.get("janela") or {}
        inicio = janela.get("inicio") or janela.get("inicio_exclusivo")
        fim = janela.get("fim") or janela.get("referencia")
        distancia = lente.get("distancia_ao_preco_pct")
        moeda = lente.get("moeda_base")
        linhas.append(
            {
                "Lente": nome,
                "Versão": lente.get("versao", "não informada"),
                "Corte": lente.get("as_of", "não informado"),
                "Referencial": lente.get("tipo_valor", "referencial da lente"),
                "Valor": valor,
                # F4B-13: a data dos reais do valor; o preço é o de hoje, sem correção
                "Moeda do valor": f"reais de {moeda[5:7]}/{moeda[:4]}" if moeda else "—",
                "Motivo": motivo or "",
                "Distância ao preço (%)": "—"
                if distancia is None
                else f"{distancia:.2f}%",
                "Regime": lente.get("regime", "não informado"),
                "Janela": f"{inicio or 'início não informado'} a {fim}"
                if fim
                else "não informada",
                "Hipótese": "; ".join(lente.get("premissas") or []),
                "Fonte do preço": lente.get("fonte_preco") or "não informada",
                "Data do preço": lente.get("data_preco") or "não informada",
                "DY bruto B3 (%)": "—"
                if lente.get("dy_bruto_12m") is None
                else f"{100 * lente['dy_bruto_12m']:.2f}%",
                "Preço-base do DY": "—"
                if lente.get("preco_do_dy") is None
                else f"R$ {lente['preco_do_dy']:.2f}",
                "Data-base do DY": (janela.get("referencia") or "não informada")
                if "dy_bruto_12m" in lente
                else "—",
                "Critério Bazin": lente.get("criterio_6pct")
                or lente.get("criterio_motivo")
                or "",
            }
        )
    return linhas


def _avisos_da_analise(analise: dict, dados: dict) -> list[str]:
    """Avisos que os motores produzem fora das lentes, sem repetição e na ordem deles."""
    perfil = dados.get("perfil_fonte") or {}
    vp_fii = dados.get("vp_fii") or {}
    pvp = vp_fii.get("abstencao_pvp")
    candidatos = [
        *(analise.get("riscos") or []),
        analise.get("aviso_liquidez"),
        analise.get("aviso_alavancagem"),
        *(analise.get("avisos_rendimento") or []),
        perfil.get("aviso"),
        *(perfil.get("avisos") or []),
        f"P/VP fora do resultado: {pvp}" if pvp else None,
    ]
    return list(dict.fromkeys(str(aviso) for aviso in candidatos if aviso))


def _cotacao(dados: Optional[Dict[str, Any]]) -> float | None:
    """Preço atual finito e positivo; sem ele, `None`, nunca zero."""
    preco = (dados or {}).get("preco_atual")
    if (
        isinstance(preco, numbers.Real)
        and not isinstance(preco, bool)
        and math.isfinite(preco)
        and preco > 0
    ):
        return float(preco)
    return None


def _linhas_carteira(carteira: list[dict], cotacoes: dict[str, float | None]) -> list[dict]:
    """Posições com o valor atual só onde há cotação; sem ela, situação própria."""
    linhas = []
    for posicao in carteira:
        preco, medio = cotacoes.get(posicao["ticker"]), posicao["preco_medio"]
        linhas.append(
            {
                "ticker": posicao["ticker"],
                "quantidade": posicao["quantidade"],
                "preco_medio": medio,
                "Preço Atual": preco,
                "Valor Atual": None if preco is None else posicao["quantidade"] * preco,
                "Rentabilidade %": (preco / medio - 1) * 100
                if preco is not None and medio > 0
                else None,
                "Situação": "sem cotação" if preco is None else "cotado",
            }
        )
    return linhas


def _plotar_metodos(lentes: dict, preco_atual: float):
    pares = [
        (nome, lente["valor"])
        for nome, lente in lentes.items()
        if lente.get("valor") is not None
    ]
    if not pares:
        return None
    nomes = [p[0] for p in pares]
    valores = [p[1] for p in pares]
    cores_bar = ["#7895ad" for _ in valores]
    fig = go.Figure(
        go.Bar(
            x=valores,
            y=nomes,
            orientation="h",
            marker_color=cores_bar,
            text=[f"R${v:.2f}" for v in valores],
            textposition="outside",
        )
    )
    fig.add_vline(
        x=preco_atual,
        line_dash="dash",
        line_color="white",
        annotation_text=f"Preço atual R${preco_atual:.2f}",
        annotation_position="top right",
    )
    fig.update_layout(
        height=120 + 40 * len(nomes),
        margin=dict(l=0, r=80, t=20, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color="white",
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=False),
    )
    return fig


def build_field_provenance_rows(field_provenance: Any) -> list[dict[str, Any]]:
    """Build compact UI rows from serialized field provenance metadata."""
    if not isinstance(field_provenance, dict):
        return []

    rows: list[dict[str, Any]] = []
    for field_name in FIELD_PROVENANCE_ORDER:
        field_data = field_provenance.get(field_name)
        if not isinstance(field_data, dict):
            continue

        provenance = field_data.get("provenance")
        if not isinstance(provenance, dict):
            provenance = {}

        rows.append(
            {
                "Campo": field_name,
                "Valor": _safe_text(field_data.get("value")),
                "Unidade": _safe_text(field_data.get("unit")),
                "Fonte": _safe_text(provenance.get("source")),
                "Confiança": _safe_confidence(provenance.get("confidence")),
                "Cache": bool(provenance.get("cached", False)),
                "Manual": bool(provenance.get("manual", False)),
                "Stale": bool(provenance.get("stale", False)),
                "Alertas": _safe_warnings_text(provenance.get("warnings")),
            }
        )

    return rows


def render_field_provenance_table(dados: dict) -> None:
    """Render field-level provenance in the existing data quality area."""
    rows = build_field_provenance_rows((dados or {}).get("field_provenance"))
    st.markdown("**Proveniência por campo**")
    if not rows:
        st.caption("Proveniência por campo ainda indisponível para esta análise.")
        return

    st.dataframe(_safe_df_for_display(pd.DataFrame(rows)), hide_index=True)


@st.cache_resource
def load_engines():
    try:
        db = DatabaseManager()
        market = MarketEngine()
        val = ValuationEngine()
        fii = FIIEngine()
        tech = TechnicalEngine()
        peers = PeersEngine(market)
        ai = SentinelaAI()
        asset_classifier = AssetClassifier()
        return db, market, val, fii, tech, peers, ai, asset_classifier
    except Exception as e:
        st.error(f"Erro Init: {e}")
        st.stop()

db, market, val_engine, fii_engine, tech_engine, peers_engine, ai_engine, asset_classifier = load_engines()


@st.cache_data(ttl=300)
def buscar_dados_ticker_cached(ticker: str) -> Optional[Dict[str, Any]]:
    """Busca dados de mercado com cache curto para reduzir chamadas externas.

    Args:
        ticker: Código do ativo na B3.

    Returns:
        Dados fundamentalistas e histórico do ativo, quando disponíveis.
    """
    return market.buscar_dados_ticker(ticker)


st.sidebar.title("🦅 Sentinela B3")
modo = st.sidebar.radio("Menu", ["Terminal", "Carteira", "Config"])

# Quarentena da V1 (F0-9): vale para todas as telas, antes de qualquer resultado.
PLANO_URL = "https://github.com/Marcos-Felipe-dos-Santos/Sentinela-B3/blob/main/docs/PLANO.md"
st.warning(
    "**Resultados em revisão metodológica — não use para decisão.** "
    "Os métodos, as taxas e a classificação desta versão estão sendo refeitos "
    f"([`docs/PLANO.md`]({PLANO_URL})). Não é consultoria financeira.",
    icon="⚠️",
)

# ==========================================
# 1. TERMINAL
# ==========================================
if modo == "Terminal":
    st.title("🔎 Terminal de Análise")
    ticker = st.text_input("Ticker:").upper().strip()
    
    if st.button("Analisar") and ticker:
        status_box = st.empty()
        status_box.info(f"Analisando {ticker}...")
        with st.container():
            as_of = datetime.now(UTC)
            servico = AnalysisService(
                market,
                val_engine,
                fii_engine,
                tech_engine,
                peers_engine=peers_engine,
                ai_engine=ai_engine,
                asset_classifier=asset_classifier,
                hoje=as_of.astimezone(ZoneInfo("America/Sao_Paulo")).date(),
            )
            resultado = servico.analisar(ticker, as_of)
            dados = resultado.raw
            if not resultado.success:
                if not dados or "erro" in dados:
                    st.error("Ativo não encontrado.")
                elif resultado.is_fii:
                    st.error("FII sem dados suficientes para análise.")
                else:
                    st.error("Erro Valuation")
                st.stop()
            analise = resultado.extra["analise_motor"]
            peers_data = resultado.peers
            hist = dados.get("historico", pd.DataFrame())
            tech_data = dados["tech"]
            ia_resp = resultado.extra["resposta_ia"]
            status_box.empty()
            
            # --- RENDERIZAÇÃO ---
            erro_scraper = bool(dados.get("erro_scraper"))
            dados_parciais = bool(dados.get("dados_parciais"))
            dados_cache = bool(dados.get("dados_cache"))
            dados_manual = bool(dados.get("dados_manual"))
            campos_faltantes = dados.get("campos_faltantes") or []
            campos_faltantes_txt = (
                ", ".join(str(campo) for campo in campos_faltantes)
                if campos_faltantes else "Nenhum"
            )
            riscos_dados = dados.get("riscos_dados") or []
            riscos_dados_txt = (
                ", ".join(str(risco) for risco in riscos_dados)
                if riscos_dados else "Nenhum"
            )

            dqr = DataQualityReport(dados)
            comp = dqr.completude()
            alertas_dq = dqr.validacao_cruzada()
            badge = dqr.badge()

            st.metric("Preço observado", f"R$ {dados.get('preco_atual', 0):.2f}")

            col_b1, col_b2, col_b3, col_b4 = st.columns([1, 1, 1, 3])
            col_b1.markdown(f"**{badge}**")
            col_b2.markdown(f"📊 Completude: **{comp['completude_pct']}%**")
            col_b3.markdown(f"🎯 Confiança: **{comp['score_confianca']}/100**")
            if alertas_dq:
                col_b4.warning(" | ".join(alertas_dq))

            with st.expander("Qualidade dos Dados", expanded=False):
                st.markdown(f"#### {badge}")
                m1, m2 = st.columns(2)
                m1.metric("Completude", f"{comp['completude_pct']}%")
                m2.metric("Score de confiança", f"{comp['score_confianca']}/100")

                if alertas_dq:
                    for alerta in alertas_dq:
                        st.warning(f"⚠️ {alerta}")

                st.divider()
                # ── Flags de proveniência ──────────────────────────────────────
                q1, q2, q3, q4, q5, q6 = st.columns(6)
                q1.metric("Fonte Preço", dados.get('fonte_preco') or "-")
                q2.metric("Fonte Fund.", dados.get('fonte_fundamentos') or "-")
                q3.metric("Dados Parciais", "⚠️ Sim" if dados_parciais else "✅ Não")
                q4.metric("Erro Scraper", "⚠️ Sim" if erro_scraper else "✅ Não")
                q5.metric("Dados Cache", "⚠️ Sim" if dados_cache else "✅ Não")
                q6.metric("Dados Manual", "⚠️ Sim" if dados_manual else "✅ Não")

                st.caption(f"Campos faltantes: {campos_faltantes_txt}")
                st.caption(f"Riscos dos dados: {riscos_dados_txt}")
                if dados_parciais or campos_faltantes:
                    st.warning(
                        "Dados fundamentais incompletos. A interpretação deve "
                        "considerar as limitações da fonte."
                    )
                elif erro_scraper:
                    st.info(
                        "Fundamentus indisponível, mas os campos obrigatórios "
                        "foram preenchidos por outras fontes."
                    )
                else:
                    st.success("Dados suficientes para análise.")

                st.divider()
                render_field_provenance_table(dados)
            
            t1, t2, t3 = st.tabs(["Valuation & IA", "Técnica & Peers", "Gráfico"])
            
            with t1:
                st.info(f"Perfil: {analise.get('perfil', 'N/A')}")
                st.subheader("Referenciais por lente")
                st.dataframe(
                    _safe_df_for_display(pd.DataFrame(_linhas_lentes(analise))),
                    use_container_width=True,
                )
                avisos = _avisos_da_analise(analise, dados)
                if avisos:
                    # o cifrão escapado não vira fórmula no Markdown do Streamlit
                    lista = "\n".join(f"- {a}" for a in avisos).replace("$", "\\$")
                    st.warning(f"**Avisos desta análise**\n\n{lista}")
                if riscos_dados:
                    st.caption(
                        f"Há {len(riscos_dados)} aviso(s) sobre os dados em "
                        "“Qualidade dos Dados”, acima."
                    )
                fig_metodos = _plotar_metodos(
                    analise.get("lentes", {}), dados.get("preco_atual", 0)
                )
                if fig_metodos:
                    st.plotly_chart(fig_metodos, use_container_width=True)
                if analise.get("qualidade"):
                    from sentinela.reports.rastreabilidade import _apresentar_qualidade

                    quadro = _apresentar_qualidade(analise["qualidade"])
                    with st.expander("Qualidade empresarial — descritiva"):
                        st.caption(f"Cobertura: {quadro['cobertura']}")
                        st.caption(
                            "Quadro completo"
                            if analise["qualidade"]["cobertura"]["completa"]
                            else "Quadro parcial"
                        )
                        st.caption(
                            "Comparabilidade demonstrada"
                            if analise["qualidade"]["comparavel"]
                            else "Comparabilidade não demonstrada"
                        )
                        if quadro.get("motivo"):
                            st.info(quadro["motivo"])

                        st.dataframe(
                            pd.DataFrame(
                                quadro["indicadores"],
                                columns=["Indicador", "Observações"],
                            ),
                            use_container_width=True,
                        )
                st.divider()
                st.subheader("Hipóteses e limites — IA")
                st.write(dados["analise_ia"])
                st.caption(f"Modelo: {ia_resp.get('model', '-')}")

            with t2:
                c1, c2 = st.columns(2)
                with c1:
                    st.subheader("Análise Técnica")
                    st.dataframe(_safe_df_for_display(pd.DataFrame([tech_data]).T))
                with c2:
                    st.subheader("Comparação Setorial")
                    if 'erro' not in peers_data and peers_data:
                        st.markdown(f"**Setor:** {peers_data.get('Setor', '—')}")
                        col_p1, col_p2, col_p3 = st.columns(3)
                        pl_p = peers_data.get('PL_Media_Peers')
                        pvp_p = peers_data.get('PVP_Media_Peers')
                        dy_p = peers_data.get('DY_Media_Peers')
                        col_p1.metric("P/L médio peers", f"{pl_p:.1f}x" if pl_p is not None else "—")
                        col_p2.metric("P/VP médio peers", f"{pvp_p:.2f}x" if pvp_p is not None else "—")
                        col_p3.metric("DY médio peers", f"{dy_p * 100:.1f}%" if dy_p is not None else "—")
                        if peers_data.get('Peers_Utilizados'):
                            st.caption(f"Peers: {', '.join(peers_data['Peers_Utilizados'])}")
                    else:
                        st.warning("Sem peers.")
            
            with t3:
                # CORREÇÃO CRÍTICA v12.1: Crash Fix (None.empty)
                if hist is not None and not hist.empty:
                    required_columns = {'Open', 'High', 'Low', 'Close'}
                    missing_columns = required_columns.difference(hist.columns)
                    if missing_columns:
                        st.warning(
                            "Dados históricos incompletos para gráfico: "
                            f"colunas ausentes {', '.join(sorted(missing_columns))}."
                        )
                    else:
                        fig = go.Figure(data=[
                            go.Candlestick(
                                x=hist.index,
                                open=hist['Open'],
                                high=hist['High'],
                                low=hist['Low'],
                                close=hist['Close'],
                                name='OHLC',
                            ),
                            go.Scatter(
                                x=hist.index,
                                y=hist['Close'].rolling(50).mean(),
                                line=dict(color='#FFD700', width=1),
                                name='MA50',
                            ),
                            go.Scatter(
                                x=hist.index,
                                y=hist['Close'].rolling(200).mean(),
                                line=dict(color='#FFFFFF', width=1),
                                name='MA200',
                            ),
                        ])
                        fig.update_layout(xaxis_rangeslider_visible=False, height=400)
                        st.plotly_chart(fig, width="stretch")
                else:
                    st.warning("Sem dados históricos para gráfico.")

# ==========================================
# 2. CARTEIRA (RESTAURADA v12.1)
# ==========================================
elif modo == "Carteira":
    st.title("💰 Minha Carteira")
    
    with st.expander("Adicionar Ativo"):
        with st.form("add_ativo"):
            c1, c2, c3 = st.columns(3)
            t = c1.text_input("Ticker").upper()
            q = c2.number_input("Qtd", min_value=1, step=1)
            p = c3.number_input("Preço", min_value=0.01)
            if st.form_submit_button("Salvar"):
                try:
                    salvo = db.adicionar_posicao(t, q, p)
                except ValueError as erro:
                    st.error(f"Posição não salva: {erro}")
                else:
                    if salvo:
                        st.success("Salvo!")
                        time.sleep(0.5)
                        st.rerun()
                    else:
                        st.error("Posição não salva: erro no banco de dados.")
    
    carteira = db.listar_carteira()
    if carteira:
        cotacoes = {}
        with st.spinner("Atualizando cotações..."):
            for posicao in carteira:
                ticker = posicao["ticker"]
                cotacoes[ticker] = _cotacao(buscar_dados_ticker_cached(ticker))

        linhas = _linhas_carteira(carteira, cotacoes)
        numericas = ["preco_medio", "Preço Atual", "Valor Atual", "Rentabilidade %"]
        st.dataframe(
            _safe_df_for_display(pd.DataFrame(linhas).astype(dict.fromkeys(numericas, float))),
            column_config={
                "preco_medio": st.column_config.NumberColumn("PM", format="R$ %.2f"),
                "Preço Atual": st.column_config.NumberColumn("Preço Atual", format="R$ %.2f"),
                "Valor Atual": st.column_config.NumberColumn("Valor Total", format="R$ %.2f"),
                "Rentabilidade %": st.column_config.NumberColumn("Rentab.", format="%.2f%%"),
            },
            hide_index=True
        )

        sem_cotacao = [linha["ticker"] for linha in linhas if linha["Valor Atual"] is None]
        if sem_cotacao:
            st.warning(
                f"Sem cotação agora: {', '.join(sem_cotacao)}. "
                "Essas posições estão fora do total abaixo."
            )
        if len(sem_cotacao) == len(linhas):
            st.metric("Patrimônio Total", "—")
        else:
            total = sum(linha["Valor Atual"] or 0 for linha in linhas)
            st.metric(
                "Patrimônio com cotação (parcial)" if sem_cotacao else "Patrimônio Total",
                f"R$ {total:,.2f}",
            )

        with st.expander("🗑️ Remover Ativo da Carteira"):
            ticker_remover = st.text_input(
                "Ticker para remover:",
                key="remover_ticker"
            ).upper().strip()
            if st.button("Remover", key="btn_remover"):
                if ticker_remover and ticker_remover not in cotacoes:
                    st.error(f"{ticker_remover} não está na carteira: nada foi removido.")
                elif ticker_remover:
                    if db.remover_posicao(ticker_remover):
                        st.success(f"{ticker_remover} removido da carteira.")
                        time.sleep(0.5)
                        st.rerun()
                    else:
                        st.error("Remoção não feita: erro no banco de dados.")
                else:
                    st.warning("Digite o ticker antes de remover.")
        
    else:
        st.info("Carteira vazia.")

# ==========================================
# 4. CONFIG (RESTAURADA v12.1)
# ==========================================
elif modo == "Config":
    st.title("⚙️ Sistema")
    
    st.write("---")
    st.info("O banco único preserva o histórico de análises e os dados locais.")
