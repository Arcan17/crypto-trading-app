"""Tests del calendario economico (event-risk gate)."""

import json
from datetime import UTC, datetime, timedelta

from app.news.base import EconomicEvent, EventImpact
from app.news.static_calendar import StaticEventCalendar


def test_evento_is_within():
    now = datetime(2026, 6, 18, 12, 0, tzinfo=UTC)
    ev = EconomicEvent(name="FOMC", timestamp=now + timedelta(minutes=30), impact=EventImpact.HIGH)
    assert ev.is_within(now, timedelta(minutes=60)) is True
    assert ev.is_within(now, timedelta(minutes=15)) is False


def test_static_calendar_carga_y_filtra(tmp_path):
    now = datetime(2026, 6, 18, 12, 0, tzinfo=UTC)
    eventos = [
        {"name": "FOMC", "timestamp": (now + timedelta(minutes=20)).isoformat(), "impact": "high"},
        {"name": "lejano", "timestamp": (now + timedelta(days=2)).isoformat(), "impact": "high"},
        {
            "name": "medio",
            "timestamp": (now + timedelta(minutes=10)).isoformat(),
            "impact": "medium",
        },
    ]
    path = tmp_path / "cal.json"
    path.write_text(json.dumps(eventos), encoding="utf-8")

    cal = StaticEventCalendar(path)
    cercanos = cal.high_impact_near(now, timedelta(minutes=60))
    # Solo el FOMC cercano de alto impacto.
    assert len(cercanos) == 1
    assert cercanos[0].name == "FOMC"


def test_calendario_inexistente_va_vacio(tmp_path):
    cal = StaticEventCalendar(tmp_path / "no_existe.json")
    assert cal.all_events() == []
