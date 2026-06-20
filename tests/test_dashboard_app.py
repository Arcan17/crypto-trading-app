"""Smoke test del dashboard Streamlit.

Usa AppTest (framework oficial de Streamlit) para ejecutar la app completa y
verificar que renderiza sin lanzar excepciones. No prueba el aspecto visual,
pero garantiza que el codigo de la UI no esta roto.
"""

import pytest

from app.config import PROJECT_ROOT

APP_PATH = str(PROJECT_ROOT / "app" / "dashboard" / "streamlit_app.py")


def test_dashboard_renderiza_sin_excepciones():
    AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
    at = AppTest.from_file(APP_PATH, default_timeout=30).run()
    assert not at.exception, f"El dashboard lanzo una excepcion: {at.exception}"


def test_dashboard_tiene_titulo_y_tabs():
    AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
    at = AppTest.from_file(APP_PATH, default_timeout=30).run()
    titulos = [t.value for t in at.title]
    assert any("Dashboard" in t for t in titulos)
    assert len(at.tabs) >= 4  # Mercado, Señal, Backtest, Estado
