"""Tests de la configuracion.

Lo mas importante que probamos aca: la BARRERA que impide el trading real.
Si este test alguna vez falla, significa que alguien pudo activar modo live,
y eso es justamente lo que queremos que sea imposible por accidente.
"""

import pytest
from pydantic import ValidationError

from app.config import Settings, TradingMode


def test_defaults_son_paper():
    """Por defecto, sin tocar nada, la app debe estar en modo paper."""
    s = Settings(_env_file=None)
    assert s.trading_mode is TradingMode.PAPER
    assert s.is_paper is True


def test_modo_live_esta_bloqueado():
    """Activar live debe FALLAR. Es la barrera de seguridad principal."""
    with pytest.raises(ValidationError, match="BLOQUEADO"):
        Settings(_env_file=None, trading_mode="live")


def test_riesgo_negativo_falla():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, risk_per_trade=-0.01)


def test_riesgo_excesivo_falla():
    """Arriesgar mas del 10% por trade es absurdo; la config lo rechaza."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, risk_per_trade=0.5)


def test_timeframe_invalido_falla():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, timeframe="3h")


def test_log_level_se_normaliza():
    s = Settings(_env_file=None, log_level="debug")
    assert s.log_level == "DEBUG"


def test_redacted_oculta_secretos():
    s = Settings(_env_file=None, exchange_api_key="SECRETO123")
    dump = s.redacted()
    assert dump["exchange_api_key"] == "***REDACTED***"
    assert "SECRETO123" not in str(dump)
