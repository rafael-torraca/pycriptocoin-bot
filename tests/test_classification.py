
from decimal import Decimal

import pytest

from pycriptocoin_bot.features.analysis.classification import (
    classify_market,
)

from pycriptocoin_bot.features.analysis.scoring.service import (
    calculate_timeframe_assessment,
)


def make_timeframe_analysis(
    interval: str,
    profile: str,
    volume_ratio: str = "1.0",
) -> dict:
    """Cria uma análise simulada para testes."""

    profiles = {
        "strong_bullish": {
            "short_trend": "bullish",
            "long_trend": "bullish",
            "macd_momentum": "bullish",
            "macd_position": "above_zero",
            "rsi": "70",
            "change": "100",
        },
        "bullish": {
            "short_trend": "bullish",
            "long_trend": "bullish",
            "macd_momentum": "neutral",
            "macd_position": "at_zero",
            "rsi": "50",
            "change": "0",
        },
        "strong_bearish": {
            "short_trend": "bearish",
            "long_trend": "bearish",
            "macd_momentum": "bearish",
            "macd_position": "below_zero",
            "rsi": "30",
            "change": "-100",
        },
        "bearish": {
            "short_trend": "bearish",
            "long_trend": "bearish",
            "macd_momentum": "neutral",
            "macd_position": "at_zero",
            "rsi": "50",
            "change": "0",
        },
        "neutral": {
            "short_trend": "neutral",
            "long_trend": "neutral",
            "macd_momentum": "neutral",
            "macd_position": "at_zero",
            "rsi": "50",
            "change": "0",
        },
    }

    values = profiles[profile]

    return {
        "symbol": "BTCUSDT",
        "interval": interval,
        "payload": {
            "close_price": "100",
            "ema_short": "100",
            "ema_medium": "100",
            "ema_long": "100",
            "short_trend": values["short_trend"],
            "long_trend": values["long_trend"],
            "macd_line": "0",
            "macd_signal": "0",
            "macd_momentum": values["macd_momentum"],
            "macd_position": values["macd_position"],
            "rsi": values["rsi"],
            "change_5_candles": values["change"],
            "volume_ratio": volume_ratio,
        },
    }


def make_analyses(
    profiles: dict[str, str] | None = None,
) -> dict:
    """Cria as análises dos períodos principais."""

    profiles = profiles or {}

    intervals = (
        "1d",
        "4h",
        "1h",
        "15m",
    )

    return {
        interval: make_timeframe_analysis(
            interval,
            profiles.get(interval, "neutral"),
        )
        for interval in intervals
    }


@pytest.mark.parametrize(
    ("profiles", "expected_code", "expected_label"),
    [
        (
            {
                "1d": "strong_bullish",
                "4h": "strong_bullish",
                "1h": "strong_bullish",
                "15m": "strong_bullish",
            },
            "strong_bullish",
            "Forte tendência de alta",
        ),
        (
            {
                "1d": "bullish",
                "4h": "bullish",
                "1h": "bullish",
                "15m": "bullish",
            },
            "bullish",
            "Tendência de alta",
        ),
        (
            {
                "1d": "neutral",
                "4h": "bullish",
                "1h": "bullish",
                "15m": "neutral",
            },
            "early_recovery",
            "Recuperação inicial",
        ),
        (
            {
                "1d": "neutral",
                "4h": "neutral",
                "1h": "neutral",
                "15m": "neutral",
            },
            "sideways",
            "Mercado lateralizado",
        ),
        (
            {
                "1d": "bullish",
                "4h": "bearish",
                "1h": "bearish",
                "15m": "neutral",
            },
            "correction",
            "Correção",
        ),
        (
            {
                "1d": "bearish",
                "4h": "bearish",
                "1h": "bearish",
                "15m": "bearish",
            },
            "bearish",
            "Tendência de baixa",
        ),
        (
            {
                "1d": "strong_bearish",
                "4h": "strong_bearish",
                "1h": "strong_bearish",
                "15m": "strong_bearish",
            },
            "strong_bearish",
            "Forte tendência de baixa",
        ),
    ],
)
def test_classifies_all_seven_market_conditions(
    profiles,
    expected_code,
    expected_label,
):
    analyses = make_analyses(profiles)

    result = classify_market(analyses)

    assert result.available is True
    assert result.code == expected_code
    assert result.label == expected_label
    assert result.score is not None


def test_returns_insufficient_data_without_daily_analysis():
    analyses = make_analyses()

    del analyses["1d"]

    result = classify_market(analyses)

    assert result.available is False
    assert result.code == "insufficient_data"
    assert result.score is None
    assert "1d" in result.reason


def test_short_timeframes_do_not_change_main_score():
    analyses = make_analyses()

    result_without_auxiliary = classify_market(
        analyses
    )

    analyses["1m"] = make_timeframe_analysis(
        "1m",
        "strong_bullish",
    )

    analyses["5m"] = make_timeframe_analysis(
        "5m",
        "strong_bullish",
    )

    result_with_auxiliary = classify_market(
        analyses
    )

    assert (
        result_without_auxiliary.score
        == result_with_auxiliary.score
    )

    assert (
        result_without_auxiliary.code
        == result_with_auxiliary.code
    )


def test_volume_confirms_bullish_movement():
    analysis = make_timeframe_analysis(
        "1h",
        "strong_bullish",
        volume_ratio="2.5",
    )

    assessment = calculate_timeframe_assessment(
        "1h",
        analysis["payload"],
    )

    assert assessment is not None
    assert assessment.volume_confirmed is True


def test_volume_does_not_confirm_without_sufficient_activity():
    analysis = make_timeframe_analysis(
        "1h",
        "strong_bullish",
        volume_ratio="1.5",
    )

    assessment = calculate_timeframe_assessment(
        "1h",
        analysis["payload"],
    )

    assert assessment is not None
    assert assessment.volume_confirmed is False


def test_classification_uses_decimal_score():
    result = classify_market(
        make_analyses(
            {
                "1d": "bullish",
                "4h": "bullish",
                "1h": "bullish",
                "15m": "bullish",
            }
        )
    )

    assert isinstance(result.score, Decimal)
