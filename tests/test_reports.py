from decimal import Decimal

from pycriptocoin_bot.features.analysis.scoring.config import TIMEFRAME_WEIGHTS
from pycriptocoin_bot.interfaces.telegram.reports import format_timeframe_heading


def test_timeframe_heading_uses_the_configured_weight(monkeypatch):
    monkeypatch.setitem(
        TIMEFRAME_WEIGHTS,
        "1d",
        Decimal("42.5"),
    )

    assert format_timeframe_heading("1d") == (
        "📊 <b>DIÁRIO — 1d (42.5% da pontuação)</b>"
    )


def test_auxiliary_timeframe_heading_does_not_show_a_scoring_weight():
    assert format_timeframe_heading("5m") == (
        "📊 <b>5 MINUTOS — 5m (auxiliar)</b>"
    )


def test_unknown_timeframe_heading_falls_back_to_the_interval():
    assert format_timeframe_heading("3m") == "3m"
