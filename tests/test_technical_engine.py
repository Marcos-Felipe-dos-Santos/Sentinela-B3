import numpy as np
import pandas as pd
import pytest

from technical_engine import TechnicalEngine


@pytest.fixture
def engine():
    return TechnicalEngine()

def test_technical_engine_valid_history(engine):
    # Create dummy data of 50 periods
    dates = pd.date_range('2023-01-01', periods=250)
    data = pd.DataFrame({
        'Close': np.linspace(10, 100, 250) # Uptrend
    }, index=dates)

    result = engine.calcular_indicadores(data)
    
    assert 'rsi' in result
    assert 'momento' in result
    assert 'tendencia' in result
    assert 'ma50' in result
    assert 'ma200' in result
    assert result['tendencia'] in ['Alta (Longo Prazo)', 'Baixa (Longo Prazo)', 'Alta (Curto Prazo)', 'Baixa (Curto Prazo)', 'Indefinida']

def test_technical_engine_missing_close_column(engine):
    data = pd.DataFrame({'Open': [10]*50})
    # The engine now handles missing 'Close' safely by returning default dict
    result = engine.calcular_indicadores(data)
    assert result['tendencia'] == 'Indefinida'
    assert result['ma50'] == 0

def test_technical_engine_short_history(engine):
    dates = pd.date_range('2023-01-01', periods=10)
    data = pd.DataFrame({'Close': [10]*10}, index=dates)
    
    result = engine.calcular_indicadores(data)
    assert result['tendencia'] == 'Indefinida'
    assert result['ma50'] == 0
    assert result['ma200'] == 0


@pytest.mark.parametrize(
    ("passo", "momento"), [(1.0, "Sobrecomprado"), (-1.0, "Sobrevendido")]
)
def test_momento_descreve_sem_sugerir(engine, passo, momento):
    # F4B-17: «Oportunidade» e «Alto Risco» soavam como recomendação.
    precos = 500 + passo * np.arange(250) + np.tile([0.0, 1.5], 125)
    r = engine.calcular_indicadores(pd.DataFrame({"Close": precos}))
    assert r["momento"] == momento
