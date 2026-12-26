"""Os avisos que os motores produzem fora das lentes não apareciam no Terminal (F4B-16)."""

from pathlib import Path

from test_app_analysis_service import _preparar, _rodar

APP = Path(__file__).resolve().parents[2] / "app.py"


def _com_avisos(monkeypatch, tmp_path, avisos, dados=None):
    _, (mercado, val, *_), _ = _preparar(monkeypatch, tmp_path)
    analisar, buscar = (
        val.processar.side_effect,
        mercado.buscar_dados_ticker_em.side_effect,
    )
    val.processar.side_effect = lambda *a, **k: {**analisar(*a, **k), **avisos}
    mercado.buscar_dados_ticker_em.side_effect = lambda *a, **k: {
        **buscar(*a, **k),
        **(dados or {}),
    }
    return _rodar(APP.read_text(encoding="utf-8"))


def test_avisos_dos_motores_aparecem_uma_vez_cada(monkeypatch, tmp_path):
    at = _com_avisos(
        monkeypatch, tmp_path,
        {
            "riscos": ["Métodos divergentes", "Dívida elevada", "Métodos divergentes"],
            "aviso_liquidez": "liquidez não medida: R$ 1 a R$ 2",
            "aviso_alavancagem": "alavancagem não avaliada: ausente",
            "avisos_rendimento": ["rendimento parcial"],
        },
        {
            "perfil_fonte": {"aviso": "perfil pelo DY da cascata: sem relação"},
            "vp_fii": {"abstencao_pvp": "VP antigo"},
            "riscos_dados": ["fonte fora do ar"],
        },
    )  # fmt: skip
    (texto,) = [w.value for w in at.warning if "Avisos desta análise" in w.value]
    assert texto.split("\n")[2:] == [
        "- Métodos divergentes",
        "- Dívida elevada",
        "- liquidez não medida: R\\$ 1 a R\\$ 2",
        "- alavancagem não avaliada: ausente",
        "- rendimento parcial",
        "- perfil pelo DY da cascata: sem relação",
        "- P/VP fora do resultado: VP antigo",
    ]
    assert any("Há 1 aviso(s) sobre os dados" in c.value for c in at.caption)


def test_analise_sem_aviso_nao_mostra_o_quadro(monkeypatch, tmp_path):
    at = _com_avisos(monkeypatch, tmp_path, {})
    assert not any("Avisos desta análise" in w.value for w in at.warning)
    assert not any("aviso(s) sobre os dados" in c.value for c in at.caption)
