
from decimal import Decimal

from pycriptocoin_bot.database.models import MarketCandle

from pycriptocoin_bot.market.indicators import (
    MarketIndicators,
    analyze_trend,
    calculate_change_percent,
    calculate_ema,
    calculate_ema_series,
    calculate_macd,
    calculate_rsi,
    calculate_volume_ratio,
    detect_ema_cross,
    evaluate_smart_signal,
)


def make_candle(
    index: int,
    close: str,
    volume: str = "100",
) -> MarketCandle:

    close_price = Decimal(close)

    return MarketCandle(
        open_time=index * 60000,
        close_time=(index + 1) * 60000 - 1,
        open_price=close_price,
        high_price=close_price,
        low_price=close_price,
        close_price=close_price,
        quote_volume=Decimal(volume),
    )


# --------------------------------------------------
# RSI
# --------------------------------------------------


def test_rsi_with_only_gains():
    closes = [
        Decimal(str(100 + index))
        for index in range(16)
    ]

    result = calculate_rsi(closes, period=14)

    assert result == Decimal("100")


def test_rsi_with_only_losses():
    closes = [
        Decimal(str(100 - index))
        for index in range(16)
    ]

    result = calculate_rsi(closes, period=14)

    assert result == Decimal("0")


def test_rsi_with_flat_prices():
    closes = [
        Decimal("100")
        for _ in range(16)
    ]

    result = calculate_rsi(closes, period=14)

    assert result == Decimal("50")


def test_rsi_without_enough_history():
    closes = [
        Decimal("100"),
        Decimal("101"),
        Decimal("102"),
    ]

    result = calculate_rsi(closes, period=14)

    assert result is None


# --------------------------------------------------
# VOLUME E VARIAÇÃO
# --------------------------------------------------


def test_volume_ratio():
    candles = [
        make_candle(index, "100", "10")
        for index in range(20)
    ]

    candles.append(
        make_candle(20, "100", "20")
    )

    result = calculate_volume_ratio(
        candles,
        lookback=20,
    )

    assert result == Decimal("2")


def test_five_minute_percentage_change():
    closes = [
        Decimal("100"),
        Decimal("101"),
        Decimal("102"),
        Decimal("103"),
        Decimal("104"),
        Decimal("105"),
    ]

    result = calculate_change_percent(
        closes,
        periods=5,
    )

    assert result == Decimal("5")


# --------------------------------------------------
# EMA
# --------------------------------------------------


def test_ema_uses_sma_as_initial_value():
    values = [
        Decimal("10"),
        Decimal("11"),
        Decimal("12"),
        Decimal("13"),
    ]

    result = calculate_ema(
        values,
        period=3,
    )

    # SMA inicial: (10 + 11 + 12) / 3 = 11
    # Multiplicador: 2 / (3 + 1) = 0,5
    # Próxima EMA: 11 + (13 - 11) * 0,5 = 12

    assert result == Decimal("12")


def test_ema_series_preserves_initial_positions():
    values = [
        Decimal("10"),
        Decimal("11"),
        Decimal("12"),
        Decimal("13"),
    ]

    result = calculate_ema_series(
        values,
        period=3,
    )

    assert result == [
        None,
        None,
        Decimal("11"),
        Decimal("12"),
    ]


def test_ema_without_enough_history():
    values = [
        Decimal("10"),
        Decimal("11"),
    ]

    result = calculate_ema(
        values,
        period=3,
    )

    assert result is None


# --------------------------------------------------
# MACD
# --------------------------------------------------


def test_macd_calculation():
    closes = [
        Decimal(str(100 + index))
        for index in range(60)
    ]

    result = calculate_macd(
        closes,
        fast_period=12,
        slow_period=26,
        signal_period=9,
    )

    assert result is not None

    macd_line, signal_line, histogram = result

    assert macd_line > Decimal("0")
    assert signal_line > Decimal("0")

    assert histogram == macd_line - signal_line


def test_macd_without_enough_history():
    closes = [
        Decimal(str(100 + index))
        for index in range(5)
    ]

    result = calculate_macd(
        closes,
        fast_period=3,
        slow_period=5,
        signal_period=2,
    )

    assert result is None


# --------------------------------------------------
# CRUZAMENTOS DE EMAs
# --------------------------------------------------


def test_bullish_ema_cross():
    closes = [
        Decimal(value)
        for value in [
            "10", "9", "8", "7", "6",
            "5", "4", "3", "2", "1", "30",
        ]
    ]

    result = detect_ema_cross(
        closes,
        short_period=2,
        medium_period=3,
    )

    assert result == "bullish"


def test_bearish_ema_cross():
    closes = [
        Decimal(value)
        for value in [
            "1", "2", "3", "4", "5",
            "6", "7", "8", "9", "10", "0",
        ]
    ]

    result = detect_ema_cross(
        closes,
        short_period=2,
        medium_period=3,
    )

    assert result == "bearish"


# --------------------------------------------------
# ANÁLISE DE TENDÊNCIA
# --------------------------------------------------


def test_analyze_trend_with_sufficient_history():
    candles = [
        make_candle(
            index,
            str(100 + index),
        )
        for index in range(300)
    ]

    result = analyze_trend(
        candles,
        ema_short_period=9,
        ema_medium_period=21,
        ema_long_period=200,
        macd_fast_period=12,
        macd_slow_period=26,
        macd_signal_period=9,
    )

    assert result.ema_short is not None
    assert result.ema_medium is not None
    assert result.ema_long is not None

    assert result.macd_line is not None
    assert result.macd_signal is not None
    assert result.macd_histogram is not None

    assert result.short_trend == "bullish"
    assert result.long_trend == "bullish"

    # O preço sobe continuamente, mas o momentum
    # já se estabilizou depois de muitos candles.
    assert result.macd_momentum == "neutral"
    assert result.macd_position == "above_zero"


def test_analyze_trend_without_ema200_history():
    candles = [
        make_candle(
            index,
            str(100 + index),
        )
        for index in range(100)
    ]

    result = analyze_trend(
        candles,
        ema_short_period=9,
        ema_medium_period=21,
        ema_long_period=200,
    )

    assert result.ema_short is not None
    assert result.ema_medium is not None
    assert result.ema_long is None
    assert result.long_trend is None


def test_macd_position_below_zero():
    """
    Uma sequência de preços decrescentes produz
    um MACD em território negativo.

    Como a queda é linear e persistente, o momentum
    pode se estabilizar e ficar neutro.
    """

    candles = [
        make_candle(
            index,
            str(1000 - index),
        )
        for index in range(300)
    ]

    result = analyze_trend(candles)

    assert result.macd_line is not None
    assert result.macd_line < 0

    assert result.macd_position == "below_zero"
    assert result.macd_momentum == "neutral"


def test_macd_position_at_zero():
    """
    Preços constantes produzem MACD e linha de sinal iguais a zero.
    """

    candles = [
        make_candle(index, "100")
        for index in range(300)
    ]

    result = analyze_trend(candles)

    assert result.macd_line == Decimal("0")
    assert result.macd_signal == Decimal("0")
    assert result.macd_histogram == Decimal("0")

    assert result.macd_momentum == "neutral"
    assert result.macd_position == "at_zero"


def test_bullish_macd_momentum_below_zero():
    """
    Após uma queda, o preço fica estável.

    O MACD começa a se recuperar e fica acima da linha
    de sinal, mas permanece abaixo de zero.
    """

    declining_candles = [
        make_candle(
            index,
            str(1000 - index),
        )
        for index in range(250)
    ]

    flat_candles = [
        make_candle(
            250 + index,
            "751",
        )
        for index in range(15)
    ]

    candles = declining_candles + flat_candles

    result = analyze_trend(candles)

    assert result.macd_line is not None
    assert result.macd_signal is not None

    assert result.macd_line < 0
    assert result.macd_line > result.macd_signal

    assert result.macd_momentum == "bullish"
    assert result.macd_position == "below_zero"


# --------------------------------------------------
# SINAIS INTELIGENTES
# --------------------------------------------------


def test_bullish_smart_signal():
    indicators = MarketIndicators(
        rsi=Decimal("75"),
        volume_ratio=Decimal("2.5"),
        change_5m_percent=Decimal("1.5"),
    )

    result = evaluate_smart_signal(
        indicators,
        rsi_overbought=Decimal("70"),
        rsi_oversold=Decimal("30"),
        volume_multiplier=Decimal("2"),
        movement_threshold=Decimal("1"),
    )

    assert result == "bullish"


def test_bearish_smart_signal():
    indicators = MarketIndicators(
        rsi=Decimal("25"),
        volume_ratio=Decimal("3"),
        change_5m_percent=Decimal("-1.5"),
    )

    result = evaluate_smart_signal(
        indicators,
        rsi_overbought=Decimal("70"),
        rsi_oversold=Decimal("30"),
        volume_multiplier=Decimal("2"),
        movement_threshold=Decimal("1"),
    )

    assert result == "bearish"


def test_no_smart_signal_without_all_conditions():
    indicators = MarketIndicators(
        rsi=Decimal("75"),
        volume_ratio=Decimal("1.2"),
        change_5m_percent=Decimal("1.5"),
    )

    result = evaluate_smart_signal(
        indicators,
        rsi_overbought=Decimal("70"),
        rsi_oversold=Decimal("30"),
        volume_multiplier=Decimal("2"),
        movement_threshold=Decimal("1"),
    )

    assert result is None
