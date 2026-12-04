
from dataclasses import dataclass
from decimal import Decimal

from pycriptocoin_bot.database.models import MarketCandle


@dataclass(frozen=True)
class MarketIndicators:
    rsi: Decimal | None
    volume_ratio: Decimal | None
    change_5m_percent: Decimal | None


@dataclass(frozen=True)
class TrendIndicators:
    ema_short: Decimal | None
    ema_medium: Decimal | None
    ema_long: Decimal | None

    macd_line: Decimal | None
    macd_signal: Decimal | None
    macd_histogram: Decimal | None

    short_trend: str | None
    long_trend: str | None

    # Momentum: compara MACD com a linha de sinal.
    macd_momentum: str | None

    # Posição: compara MACD com a linha zero.
    macd_position: str | None

    ema_cross: str | None


def calculate_rsi(
    closes: list[Decimal],
    period: int = 14,
) -> Decimal | None:
    """Calcula o RSI utilizando suavização de Wilder."""

    if period < 2 or len(closes) < period + 1:
        return None

    changes = [
        closes[index] - closes[index - 1]
        for index in range(1, len(closes))
    ]

    gains = [
        max(change, Decimal("0"))
        for change in changes
    ]

    losses = [
        max(-change, Decimal("0"))
        for change in changes
    ]

    average_gain = (
        sum(gains[:period], Decimal("0"))
        / Decimal(period)
    )

    average_loss = (
        sum(losses[:period], Decimal("0"))
        / Decimal(period)
    )

    for index in range(period, len(changes)):
        average_gain = (
            average_gain * Decimal(period - 1)
            + gains[index]
        ) / Decimal(period)

        average_loss = (
            average_loss * Decimal(period - 1)
            + losses[index]
        ) / Decimal(period)

    if average_gain == 0 and average_loss == 0:
        return Decimal("50")

    if average_loss == 0:
        return Decimal("100")

    relative_strength = average_gain / average_loss

    return (
        Decimal("100")
        - Decimal("100")
        / (Decimal("1") + relative_strength)
    )


def calculate_volume_ratio(
    candles: list[MarketCandle],
    lookback: int = 20,
) -> Decimal | None:
    """Compara o último volume com a média dos candles anteriores."""

    if lookback < 1 or len(candles) < lookback + 1:
        return None

    previous_candles = candles[-lookback - 1:-1]

    average_volume = (
        sum(
            (
                candle.quote_volume
                for candle in previous_candles
            ),
            Decimal("0"),
        )
        / Decimal(lookback)
    )

    if average_volume <= 0:
        return None

    current_volume = candles[-1].quote_volume

    return current_volume / average_volume


def calculate_change_percent(
    closes: list[Decimal],
    periods: int = 5,
) -> Decimal | None:
    """Calcula a variação de N candles."""

    if periods < 1 or len(closes) < periods + 1:
        return None

    previous_price = closes[-periods - 1]
    current_price = closes[-1]

    if previous_price <= 0:
        return None

    return (
        (current_price - previous_price)
        / previous_price
    ) * Decimal("100")


def calculate_ema_series(
    values: list[Decimal],
    period: int,
) -> list[Decimal | None]:
    """
    Calcula uma série de EMA utilizando a média simples
    dos primeiros períodos como valor inicial.

    Os valores iniciais sem histórico suficiente são None.
    """

    if period < 1:
        raise ValueError(
            "O período da EMA precisa ser positivo."
        )

    result: list[Decimal | None] = [
        None for _ in values
    ]

    if len(values) < period:
        return result

    # Inicialização com SMA.
    ema = (
        sum(values[:period], Decimal("0"))
        / Decimal(period)
    )

    result[period - 1] = ema

    # Fator de suavização.
    multiplier = (
        Decimal("2")
        / Decimal(period + 1)
    )

    for index in range(period, len(values)):
        ema = (
            (values[index] - ema) * multiplier
            + ema
        )

        result[index] = ema

    return result


def calculate_ema(
    values: list[Decimal],
    period: int,
) -> Decimal | None:
    """Retorna o último valor da EMA."""

    series = calculate_ema_series(
        values,
        period,
    )

    return series[-1] if series else None


def calculate_macd(
    closes: list[Decimal],
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
) -> tuple[Decimal, Decimal, Decimal] | None:
    """
    Calcula MACD, linha de sinal e histograma.

    MACD = EMA rápida - EMA lenta
    Sinal = EMA do MACD
    Histograma = MACD - Sinal
    """

    if not (
        fast_period >= 1
        and slow_period > fast_period
        and signal_period >= 1
    ):
        raise ValueError(
            "Os períodos do MACD são inválidos."
        )

    fast_series = calculate_ema_series(
        closes,
        fast_period,
    )

    slow_series = calculate_ema_series(
        closes,
        slow_period,
    )

    macd_values = []

    for fast, slow in zip(fast_series, slow_series):
        if fast is None or slow is None:
            continue

        macd_values.append(fast - slow)

    if len(macd_values) < signal_period:
        return None

    signal_series = calculate_ema_series(
        macd_values,
        signal_period,
    )

    macd_line = macd_values[-1]
    macd_signal = signal_series[-1]

    if macd_signal is None:
        return None

    histogram = macd_line - macd_signal

    return (
        macd_line,
        macd_signal,
        histogram,
    )


def detect_ema_cross(
    closes: list[Decimal],
    short_period: int = 9,
    medium_period: int = 21,
) -> str | None:
    """Detecta cruzamentos recentes entre duas EMAs."""

    if not 1 <= short_period < medium_period:
        raise ValueError(
            "Os períodos das EMAs são inválidos."
        )

    short_series = calculate_ema_series(
        closes,
        short_period,
    )

    medium_series = calculate_ema_series(
        closes,
        medium_period,
    )

    if len(closes) < medium_period + 1:
        return None

    previous_short = short_series[-2]
    previous_medium = medium_series[-2]

    current_short = short_series[-1]
    current_medium = medium_series[-1]

    if any(
        value is None
        for value in (
            previous_short,
            previous_medium,
            current_short,
            current_medium,
        )
    ):
        return None

    if (
        previous_short <= previous_medium
        and current_short > current_medium
    ):
        return "bullish"

    if (
        previous_short >= previous_medium
        and current_short < current_medium
    ):
        return "bearish"

    return None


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


def evaluate_smart_signal(
    indicators: MarketIndicators,
    rsi_overbought: Decimal,
    rsi_oversold: Decimal,
    volume_multiplier: Decimal,
    movement_threshold: Decimal,
) -> str | None:
    """Avalia sinais que combinam RSI, volume e movimento."""

    rsi = indicators.rsi
    volume_ratio = indicators.volume_ratio
    change = indicators.change_5m_percent

    if rsi is None or volume_ratio is None or change is None:
        return None

    if (
        rsi >= rsi_overbought
        and volume_ratio >= volume_multiplier
        and change >= movement_threshold
    ):
        return "bullish"

    if (
        rsi <= rsi_oversold
        and volume_ratio >= volume_multiplier
        and change <= -movement_threshold
    ):
        return "bearish"

    return None
