"""F4B-17: Groq e Gemini desligados até a Fase 8 (decisão do Marcos de 26/12/2026)."""

import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

import ai_core


@pytest.fixture
def nuvem(monkeypatch):
    """Chaves presentes e SDKs que acusam qualquer uso."""
    criar = Mock(side_effect=AssertionError("cliente de nuvem criado"))
    groq, google = ModuleType("groq"), ModuleType("google")
    groq.Groq, google.genai = criar, SimpleNamespace(Client=criar)
    monkeypatch.setitem(sys.modules, "groq", groq)
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setenv("GROQ_API_KEY", "chave-falsa")
    monkeypatch.setenv("GEMINI_API_KEY", "chave-falsa")
    return criar


def test_com_chaves_so_o_ollama_local_recebe_o_prompt(nuvem, monkeypatch):
    enviar = Mock(
        return_value=SimpleNamespace(
            status_code=200, json=lambda: {"response": "local"}
        )
    )
    monkeypatch.setattr(ai_core.requests, "post", enviar)
    ia = ai_core.SentinelaAI()
    assert ia.clients == {}
    assert ia.analisar("TSTA3", {}) == {"content": "local", "model": "Ollama Local"}
    nuvem.assert_not_called()
    (chamada,) = enviar.call_args_list
    assert chamada.args[0].startswith("http://localhost:")


def test_sem_ollama_a_tela_diz_que_a_nuvem_esta_desligada(nuvem, monkeypatch):
    monkeypatch.setattr(
        ai_core.requests, "post", Mock(side_effect=OSError("sem servidor"))
    )
    r = ai_core.SentinelaAI().analisar("TSTA3", {})
    assert r == {"content": ai_core.SEM_IA_LOCAL, "model": "Offline"}
    assert "desligada até a Fase 8" in r["content"]
