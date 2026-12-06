from decimal import Decimal

from pycriptocoin_bot.features.analysis.indicators.ema import calculate_ema_series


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
