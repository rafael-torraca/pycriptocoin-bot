import pytest

from pycriptocoin_bot.market.interpretation import (
    build_asset_interpretation,
    to_decimal,
)


def test_to_decimal_converts_valid_value():
    assert str(to_decimal("25.50")) == "25.50"


@pytest.mark.parametrize(
    "value",
    [None, "invalid", "NaN", "Infinity"],
)
def test_to_decimal_returns_none_for_invalid_values(value):
    assert to_decimal(value) is None


# ============================================================
# INTERPRETAÇÃO GERAL DA CRIPTOMOEDA
# ============================================================

# ============================================================

def make_complete_analysis(
    short_trend: str = "bearish",
    long_trend: str = "bearish",
    macd_momentum: str = "bearish",
    macd_position: str = "below_zero",
    rsi: float = 45,
    volume_ratio: float = 1.2,
    change_5_candles: float = -1.0,
    ema_cross: str | None = None,
) -> dict:
    """Cria um payload completo para testar a interpretação geral."""

    return {
        "payload": {
            "short_trend": short_trend,
            "long_trend": long_trend,
            "macd_momentum": macd_momentum,
            "macd_position": macd_position,
            "rsi": rsi,
            "volume_ratio": volume_ratio,
            "change_5_candles": change_5_candles,
            "ema_cross": ema_cross,
        }
    }


def test_builds_general_interpretation_from_all_timeframes():
    analyses = {
        "1d": make_complete_analysis(),
        "4h": make_complete_analysis(),
        "1h": make_complete_analysis(),
        "15m": make_complete_analysis(),
        "5m": make_complete_analysis(
            short_trend="bullish",
            macd_momentum="bullish",
            change_5_candles=0.50,
        ),
        "1m": make_complete_analysis(),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "predominância de baixa" in result
    assert "MACD mostra momentum" in result
    assert "RSI" in result
    assert "volume relativo" in result.lower()
    assert "Variação acumulada" in result
    assert "períodos auxiliares divergem" in result


def test_general_interpretation_identifies_oversold_rsi():
    analyses = {
        "1d": make_complete_analysis(rsi=45),
        "4h": make_complete_analysis(rsi=40),
        "1h": make_complete_analysis(rsi=25),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "sobrevendida" in result
    assert "1h" in result


def test_general_interpretation_identifies_overbought_rsi():
    analyses = {
        "1d": make_complete_analysis(rsi=75),
        "4h": make_complete_analysis(rsi=60),
        "1h": make_complete_analysis(rsi=55),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "sobrecomprada" in result
    assert "diário" in result


def test_general_interpretation_formats_volume_in_brazilian_style():
    analyses = {
        "1d": make_complete_analysis(volume_ratio=2.5),
        "4h": make_complete_analysis(volume_ratio=1.5),
        "1h": make_complete_analysis(volume_ratio=0.5),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "2,50x" in result
    assert "1,50x" in result
    assert "0,50x" in result


def test_general_interpretation_formats_change_in_brazilian_style():
    analyses = {
        "1d": make_complete_analysis(change_5_candles=-2.5),
        "4h": make_complete_analysis(change_5_candles=1.25),
        "1h": make_complete_analysis(change_5_candles=-0.5),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "1d: -2,50%" in result
    assert "4h: +1,25%" in result
    assert "1h: -0,50%" in result
    assert "Há divergência nas variações recentes" in result


def test_general_interpretation_identifies_ema_crosses():
    analyses = {
        "1d": make_complete_analysis(
            ema_cross="bullish",
        ),
        "4h": make_complete_analysis(
            ema_cross="bearish",
        ),
        "1h": make_complete_analysis(),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "cruzamentos recentes das EMAs" in result
    assert "diário: cruzamento de alta" in result
    assert "4h: cruzamento de baixa" in result


def test_general_interpretation_identifies_auxiliary_divergence():
    analyses = {
        "1d": make_complete_analysis(
            short_trend="bearish",
        ),
        "4h": make_complete_analysis(
            short_trend="bearish",
        ),
        "1h": make_complete_analysis(
            short_trend="bearish",
        ),
        "5m": make_complete_analysis(
            short_trend="bullish",
        ),
        "1m": make_complete_analysis(
            short_trend="bullish",
        ),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "períodos auxiliares divergem" in result
    assert "5m: alta" in result
    assert "1m: alta" in result


def test_general_interpretation_handles_missing_data():
    result = build_asset_interpretation({})

    assert "Não há dados técnicos suficientes" in result


def test_general_interpretation_handles_partial_data():
    analyses = {
        "1h": make_complete_analysis(
            rsi=25,
            volume_ratio=2.5,
        ),
    }

    result = build_asset_interpretation(
        analyses
    )

    assert "RSI" in result
    assert "sobrevendida" in result
    assert "2,50x" in result
