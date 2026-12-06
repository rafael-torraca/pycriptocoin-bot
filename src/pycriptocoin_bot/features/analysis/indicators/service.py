from pycriptocoin_bot.features.analysis.indicators.ema import (
    calculate_ema,
    detect_ema_cross,
)
from pycriptocoin_bot.features.analysis.indicators.macd import calculate_macd
from pycriptocoin_bot.features.analysis.indicators.price_change import (
    calculate_change_percent,
)
from pycriptocoin_bot.features.analysis.indicators.rsi import calculate_rsi
from pycriptocoin_bot.features.analysis.indicators.volume import (
    calculate_volume_ratio,
)
from pycriptocoin_bot.features.analysis.models import (
    MarketCandle,
    MarketIndicators,
    TrendIndicators,
)


def analyze_candles(
    candles: list[MarketCandle],
    rsi_period: int = 14,
) -> MarketIndicators:
    """Calcula os indicadores de mercado existentes."""

    closes = [
        candle.close_price
        for candle in candles
    ]

    return MarketIndicators(
        rsi=calculate_rsi(
            closes,
            period=rsi_period,
        ),
        volume_ratio=calculate_volume_ratio(
            candles,
            lookback=20,
        ),
        change_5m_percent=calculate_change_percent(
            closes,
            periods=5,
        ),
    )


def analyze_trend(
    candles: list[MarketCandle],
    ema_short_period: int = 9,
    ema_medium_period: int = 21,
    ema_long_period: int = 200,
    macd_fast_period: int = 12,
    macd_slow_period: int = 26,
    macd_signal_period: int = 9,
) -> TrendIndicators:
    """Analisa tendências utilizando EMAs e MACD."""

    closes = [
        candle.close_price
        for candle in candles
    ]

    ema_short = calculate_ema(
        closes,
        ema_short_period,
    )

    ema_medium = calculate_ema(
        closes,
        ema_medium_period,
    )

    ema_long = calculate_ema(
        closes,
        ema_long_period,
    )

    # Tendência de curto prazo.
    short_trend = None

    if ema_short is not None and ema_medium is not None:
        if ema_short > ema_medium:
            short_trend = "bullish"

        elif ema_short < ema_medium:
            short_trend = "bearish"

        else:
            short_trend = "neutral"

    # Posição do preço em relação à EMA longa.
    long_trend = None

    if closes and ema_long is not None:
        if closes[-1] > ema_long:
            long_trend = "bullish"

        elif closes[-1] < ema_long:
            long_trend = "bearish"

        else:
            long_trend = "neutral"

    # Calcula MACD.
    macd_result = calculate_macd(
        closes,
        fast_period=macd_fast_period,
        slow_period=macd_slow_period,
        signal_period=macd_signal_period,
    )

    macd_line = None
    macd_signal = None
    macd_histogram = None

    macd_momentum = None
    macd_position = None

    if macd_result is not None:
        (
            macd_line,
            macd_signal,
            macd_histogram,
        ) = macd_result

        # Momentum: compara MACD com a linha de sinal.
        if macd_line > macd_signal:
            macd_momentum = "bullish"

        elif macd_line < macd_signal:
            macd_momentum = "bearish"

        else:
            macd_momentum = "neutral"

        # Posição: compara MACD com a linha zero.
        if macd_line > 0:
            macd_position = "above_zero"

        elif macd_line < 0:
            macd_position = "below_zero"

        else:
            macd_position = "at_zero"

    # Detecta cruzamentos EMA.
    ema_cross = detect_ema_cross(
        closes,
        short_period=ema_short_period,
        medium_period=ema_medium_period,
    )

    return TrendIndicators(
        ema_short=ema_short,
        ema_medium=ema_medium,
        ema_long=ema_long,
        macd_line=macd_line,
        macd_signal=macd_signal,
        macd_histogram=macd_histogram,
        short_trend=short_trend,
        long_trend=long_trend,
        macd_momentum=macd_momentum,
        macd_position=macd_position,
        ema_cross=ema_cross,
    )
