"""Tests de los helpers del CLI live (multi-activo)."""

import argparse

from app.live.cli import _parse_symbols, _session_path_for, _slug, _unslug


def test_slug_y_unslug_son_inversos():
    assert _slug("BTC/USDT") == "BTC-USDT"
    assert _unslug("BTC-USDT") == "BTC/USDT"
    assert _unslug(_slug("ETH/USDT")) == "ETH/USDT"


def test_session_path_por_simbolo_es_distinto():
    p_btc = _session_path_for("BTC/USDT")
    p_eth = _session_path_for("ETH/USDT")
    assert p_btc != p_eth
    assert p_btc.endswith("live_session_BTC-USDT.json")
    assert "ETH-USDT" in p_eth


def test_parse_symbols_prioriza_plural():
    args = argparse.Namespace(symbol="BTC/USDT", symbols="ETH/USDT,SOL/USDT")
    assert _parse_symbols(args) == ["ETH/USDT", "SOL/USDT"]


def test_parse_symbols_cae_a_singular():
    args = argparse.Namespace(symbol="BTC/USDT", symbols="")
    assert _parse_symbols(args) == ["BTC/USDT"]


def test_parse_symbols_limpia_espacios():
    args = argparse.Namespace(symbol="", symbols=" BTC/USDT , ETH/USDT ")
    assert _parse_symbols(args) == ["BTC/USDT", "ETH/USDT"]
